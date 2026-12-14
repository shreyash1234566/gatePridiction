#!/usr/bin/env node
/** Loopback-only handoff between the signed-in Chrome extension and audit CLI. */
'use strict';

const fs = require('node:fs');
const path = require('node:path');
const http = require('node:http');
const crypto = require('node:crypto');
const { spawnSync } = require('node:child_process');

const HERE = __dirname;
const WORK = path.join(HERE, 'work');
const STATE = path.join(WORK, 'browser_runner_state.json');
const LOCK = path.join(WORK, 'browser_runner.lock');
const SECRET = path.join(WORK, 'chrome_bridge_secret.json');
const ANSWERS = path.join(WORK, 'browser_answers');
const PORT = 47653;
const SITES = Object.fromEntries(JSON.parse(fs.readFileSync(path.join(HERE, 'web_config.json'), 'utf8'))
  .slots.map(row => [row.slot, row.site]));

function atomic(file, value) {
  fs.mkdirSync(path.dirname(file), { recursive: true });
  const temp = `${file}.${process.pid}.tmp`;
  const fd = fs.openSync(temp, 'wx', 0o600);
  try { fs.writeFileSync(fd, JSON.stringify(value, null, 2)); fs.fsyncSync(fd); }
  finally { fs.closeSync(fd); }
  fs.renameSync(temp, file);
}
function state() { return fs.existsSync(STATE) ? JSON.parse(fs.readFileSync(STATE, 'utf8')) : { status: 'idle' }; }
function save(value) { atomic(STATE, { ...value, updated_at_utc: new Date().toISOString() }); }
function python() {
  if (process.env.AUDIT_PYTHON) return process.env.AUDIT_PYTHON;
  const bundled = path.join(require('node:os').homedir(), '.cache', 'codex-runtimes',
    'codex-primary-runtime', 'dependencies', 'python', 'python.exe');
  return fs.existsSync(bundled) ? bundled : 'python';
}
function cli(script, args) {
  const result = spawnSync(python(), [path.join(HERE, script), ...args], {
    cwd: path.dirname(HERE), encoding: 'utf8', maxBuffer: 32 * 1024 * 1024,
  });
  if (result.error || result.status !== 0) throw new Error((result.stderr || result.stdout ||
    result.error?.message || 'Importer failed').trim());
  return result.stdout.trim();
}
function sameJob(left, right) { return left && right && left.prompt_hash === right.prompt_hash &&
  left.slot === right.slot && left.kind === right.kind; }
function publicJob(job) { const { prompt, ...rest } = job; return rest; }
function hostOkay(url, slot) {
  try { const parsed = new URL(url); const host = SITES[slot];
    return parsed.protocol === 'https:' && !!host &&
      (parsed.hostname === host || parsed.hostname.endsWith(`.${host}`));
  } catch { return false; }
}
function safeName(job) { return `${job.kind}_${job.id || `${job.subject}_${job.topic}`}_${job.slot}`
  .replace(/[^a-zA-Z0-9_-]/g, '_').slice(0, 140); }
function readBody(req) { return new Promise((resolve, reject) => {
  let body = ''; req.on('data', chunk => { body += chunk; if (body.length > 8 * 1024 * 1024) {
    reject(new Error('Request is too large')); req.destroy(); } });
  req.on('end', () => { try { resolve(body ? JSON.parse(body) : {}); } catch { reject(new Error('Invalid JSON request')); } });
  req.on('error', reject);
}); }
function reply(res, status, value) {
  res.writeHead(status, { 'Content-Type': 'application/json; charset=utf-8',
    'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff' });
  res.end(JSON.stringify(value));
}
function saveFailure(current, body) {
  fs.mkdirSync(ANSWERS, { recursive: true });
  const tag = safeName(current.job || { kind: 'unknown', slot: 'unknown' });
  let raw;
  if (typeof body.raw_answer === 'string' && body.raw_answer) {
    raw = path.join(ANSWERS, `${tag}.unaccepted.txt`);
    fs.writeFileSync(raw, body.raw_answer.slice(0, 2_000_000), 'utf8');
  }
  const diagnostic = path.join(ANSWERS, `${tag}.error.txt`);
  fs.writeFileSync(diagnostic, `${String(body.error || 'Unknown browser error').slice(0, 2000)}\n` +
    `URL: ${String(body.url || '').slice(0, 1000)}\n`, 'utf8');
  save({ ...current, status: 'halted', error: String(body.error || 'Unknown browser error').slice(0, 2000),
    url: body.url || current.url, diagnostic, unaccepted_answer: raw });
}

function makeServer(token) { return http.createServer(async (req, res) => {
  const origin = req.headers.origin || '';
  // Only the installed extension page may make browser-origin requests.
  if (origin && !/^chrome-extension:\/\/[a-p]{32}$/.test(origin)) return reply(res, 403, { error: 'Extension origin required' });
  if (origin) res.setHeader('Access-Control-Allow-Origin', origin);
  res.setHeader('Access-Control-Allow-Headers', 'content-type,x-audit-token');
  res.setHeader('Access-Control-Allow-Methods', 'GET,POST,OPTIONS');
  if (req.method === 'OPTIONS') return reply(res, 200, { ok: true });
  const supplied = req.headers['x-audit-token'];
  if (typeof supplied !== 'string' || supplied.length !== token.length ||
      !crypto.timingSafeEqual(Buffer.from(supplied), Buffer.from(token)))
    return reply(res, 401, { error: 'Bridge token required' });
  try {
    const url = new URL(req.url, `http://127.0.0.1:${PORT}`);
    if (req.method === 'GET' && url.pathname === '/status') return reply(res, 200, state());
    if (req.method === 'POST' && url.pathname === '/reserve') {
      const before = state();
      if (before.status !== 'idle') throw new Error(`Previous job is ${before.status}; inspect checkpoint before retry`);
      const body = await readBody(req);
      const kind = body.kind || 'all';
      if (!['all', 'taxonomy', 'question'].includes(kind)) throw new Error('Invalid job kind');
      const job = JSON.parse(cli('web_review.py', ['job-next', '--kind', kind]));
      if (!job) return reply(res, 200, { job: null });
      save({ status: 'running', phase: 'prepared', job: publicJob(job) });
      return reply(res, 200, { job });
    }
    if (req.method === 'POST' && url.pathname === '/sent') {
      const body = await readBody(req); const current = state();
      if (current.status !== 'running' || current.phase !== 'prepared' || !sameJob(current.job, body.job))
        throw new Error('No matching prepared job');
      if (!hostOkay(body.url, current.job.slot)) throw new Error('Unexpected website URL');
      if (typeof body.model !== 'string' || !body.model.trim()) throw new Error('Model not verified');
      save({ ...current, phase: 'sent_or_sending', url: body.url, model: body.model });
      return reply(res, 200, { ok: true });
    }
    if (req.method === 'POST' && url.pathname === '/result') {
      const body = await readBody(req); const current = state();
      if (current.status !== 'running' || current.phase !== 'sent_or_sending' ||
          !sameJob(current.job, body.job)) throw new Error('No matching sent job');
      if (!hostOkay(body.url, current.job.slot)) throw new Error('Unexpected conversation URL');
      if (typeof body.answer !== 'string' || body.answer.length > 2_000_000)
        throw new Error('Invalid answer length');
      const tag = safeName(current.job);
      fs.mkdirSync(ANSWERS, { recursive: true });
      const file = path.join(ANSWERS, `${tag}.json`);
      fs.writeFileSync(file, body.answer + '\n', 'utf8');
      save({ ...current, phase: 'answer_saved', answer_file: file, url: body.url });
      const job = current.job;
      const args = [`${job.kind}-submit`, '--slot', job.slot, '--model', current.model,
        '--url', body.url, '--file', file];
      if (job.kind === 'question') args.push('--id', job.id);
      else args.push('--subject', job.subject, '--topic', job.topic);
      const imported = cli('web_review.py', args);
      if (job.kind === 'question') cli('audit.py', ['report']);
      save({ status: 'idle', completed: { ...job, url: body.url, model: current.model } });
      return reply(res, 200, { ok: true, imported });
    }
    if (req.method === 'POST' && url.pathname === '/halt') {
      const body = await readBody(req); const current = state();
      if (current.status !== 'running' || !sameJob(current.job, body.job))
        throw new Error('No matching active job');
      saveFailure(current, body);
      return reply(res, 200, { ok: true });
    }
    return reply(res, 404, { error: 'Unknown route' });
  } catch (error) {
    const current = state();
    if (current.status === 'running') saveFailure(current, { error: error.message });
    return reply(res, 409, { error: error.message });
  }
}); }

function main() {
  fs.mkdirSync(WORK, { recursive: true });
  const lock = fs.openSync(LOCK, 'wx', 0o600);
  fs.writeFileSync(lock, JSON.stringify({ pid: process.pid, owner: 'chrome_bridge' }));
  fs.closeSync(lock);
  let token;
  if (fs.existsSync(SECRET)) token = JSON.parse(fs.readFileSync(SECRET, 'utf8')).token;
  else { token = crypto.randomBytes(32).toString('hex'); atomic(SECRET, { token }); }
  const server = makeServer(token);
  const cleanup = () => { server.close(); try { fs.unlinkSync(LOCK); } catch {} };
  server.on('error', error => { cleanup(); console.error(`AUDIT BRIDGE HALTED: ${error.message}`); process.exitCode = 1; });
  process.once('SIGINT', cleanup); process.once('SIGTERM', cleanup);
  server.listen(PORT, '127.0.0.1', () => console.log(`Audit bridge listening on 127.0.0.1:${PORT}. Token: ${token}`));
}
if (require.main === module) main();
module.exports = { makeServer, hostOkay, safeName };
