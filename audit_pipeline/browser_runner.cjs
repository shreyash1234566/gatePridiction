#!/usr/bin/env node
/** Browser-UI only audit worker. No provider API, hidden endpoint, or cookie copying. */
'use strict';

const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const { spawnSync } = require('node:child_process');
const readline = require('node:readline/promises');

const HERE = __dirname;
const WORK = path.join(HERE, 'work');
const PROFILE = path.join(WORK, 'browser_profile');
const STATE = path.join(WORK, 'browser_runner_state.json');
const LOCK = path.join(WORK, 'browser_runner.lock');
const HANDOFF = path.join(WORK, 'browser_answers');
const CONFIG = JSON.parse(fs.readFileSync(path.join(HERE, 'web_config.json'), 'utf8'));
const SITES = Object.fromEntries(CONFIG.slots.map(x => [x.slot, x.site]));
const START = {
  web_chatgpt: 'https://chatgpt.com/',
  web_deepseek: 'https://chat.deepseek.com/',
  web_glm: 'https://chat.z.ai/',
  web_gemini: 'https://gemini.google.com/app',
  web_claude: 'https://claude.ai/new',
};
const ANSWERS = {
  web_chatgpt: '[data-message-author-role="assistant"] .markdown',
  web_deepseek: '.ds-assistant-message-main-content',
  web_glm: '#response-content-container .markdown-prose',
  web_gemini: 'model-response message-content',
  web_claude: '[data-testid="assistant-message"] .font-claude-response',
};
const EDITORS = {
  web_chatgpt: '[role="textbox"][aria-label="Chat with ChatGPT"]',
  web_deepseek: 'textarea[placeholder="Message DeepSeek"]',
  web_glm: 'textarea#chat-input, textarea[placeholder="How can I help you today?"]',
  web_gemini: '[role="textbox"][aria-label="Enter a prompt for Gemini"]',
  web_claude: '[role="textbox"][aria-label="Write your prompt to Claude"]',
};
const TIMEOUT_MS = Number(process.env.AUDIT_RESPONSE_TIMEOUT_MS || 360000);
const POLL_MS = 1500;
const STABLE_POLLS = 3;

function playwright() {
  try { return require('playwright-core'); }
  catch (error) {
    const bundled = path.join(os.homedir(), '.cache', 'codex-runtimes',
      'codex-primary-runtime', 'dependencies', 'node', 'node_modules', 'playwright-core');
    if (fs.existsSync(bundled)) return require(bundled);
    throw new Error('playwright-core is missing. Run npm install in audit_pipeline.');
  }
}

function python() {
  if (process.env.AUDIT_PYTHON) return process.env.AUDIT_PYTHON;
  const bundled = path.join(os.homedir(), '.cache', 'codex-runtimes',
    'codex-primary-runtime', 'dependencies', 'python', 'python.exe');
  return fs.existsSync(bundled) ? bundled : 'python';
}

function pythonCli(script, args) {
  const result = spawnSync(python(), [path.join(HERE, script), ...args], {
    cwd: path.dirname(HERE), encoding: 'utf8', maxBuffer: 16 * 1024 * 1024,
  });
  if (result.error || result.status !== 0) {
    throw new Error(`Audit importer failed: ${(result.stderr || result.stdout || result.error?.message || '').trim()}`);
  }
  return result.stdout.trim();
}

function cli(args) { return pythonCli('web_review.py', args); }

function writeAtomic(file, value) {
  fs.mkdirSync(path.dirname(file), { recursive: true });
  const temp = `${file}.${process.pid}.tmp`;
  const fd = fs.openSync(temp, 'w');
  try {
    fs.writeFileSync(fd, JSON.stringify(value, null, 2), 'utf8');
    fs.fsyncSync(fd);
  } finally { fs.closeSync(fd); }
  fs.renameSync(temp, file);
}

function readState() {
  return fs.existsSync(STATE) ? JSON.parse(fs.readFileSync(STATE, 'utf8')) : { status: 'idle' };
}

function saveState(next) {
  writeAtomic(STATE, { ...next, updated_at_utc: new Date().toISOString() });
}

function lock() {
  fs.mkdirSync(WORK, { recursive: true });
  const fd = fs.openSync(LOCK, 'wx');
  fs.writeFileSync(fd, JSON.stringify({ pid: process.pid, started_at_utc: new Date().toISOString() }));
  fs.closeSync(fd);
  return () => fs.unlinkSync(LOCK);
}

function safeName(job) {
  const identity = job.id || `${job.subject}_${job.topic}`;
  return `${job.kind}_${identity}_${job.slot}`.replace(/[^a-zA-Z0-9_-]/g, '_').slice(0, 140);
}

function hostOkay(url, slot) {
  const u = new URL(url);
  const site = SITES[slot];
  return u.protocol === 'https:' && (u.hostname === site || u.hostname.endsWith(`.${site}`));
}

function parseAnswer(body) {
  let text = body.trim();
  const fence = text.match(/^```(?:json)?\s*\n([\s\S]*?)\n```$/i);
  if (fence) text = fence[1].trim();
  const value = JSON.parse(text);
  if (!value || typeof value !== 'object' || Array.isArray(value)) {
    throw new Error('Answer is not one JSON object');
  }
  return value;
}

async function answerText(answer, slot) {
  if (slot !== 'web_glm') return (await answer.innerText()).trim();
  return answer.evaluate(element => {
    const copy = element.cloneNode(true);
    copy.querySelectorAll('.thinking-chain-container').forEach(node => node.remove());
    return copy.textContent.trim();
  });
}

async function ensureModel(page, slot) {
  if (slot === 'web_chatgpt') {
    const think = page.getByRole('button', { name: 'Think', exact: true });
    await think.waitFor({ state: 'visible', timeout: 15000 });
    if (await think.getAttribute('aria-pressed') !== 'true') await think.click();
    if (await think.getAttribute('aria-pressed') !== 'true') throw new Error('ChatGPT Think is not active');
    return 'ChatGPT Think';
  }
  if (slot === 'web_deepseek') {
    const toggle = page.locator('.ds-toggle-button:has-text("DeepThink")').last();
    await toggle.waitFor({ state: 'visible', timeout: 15000 });
    if (await toggle.getAttribute('aria-pressed') !== 'true') await toggle.click();
    if (await toggle.getAttribute('aria-pressed') !== 'true') throw new Error('DeepSeek DeepThink is not active');
    return 'DeepSeek DeepThink';
  }
  if (slot === 'web_glm') {
    const model = page.getByRole('button', { name: 'Select a model' });
    await model.waitFor({ state: 'visible', timeout: 15000 });
    const label = (await model.innerText()).trim();
    if (!/^GLM-5\.3(?:\s|$)/.test(label) || /Flash/i.test(label)) {
      throw new Error(`Expected GLM-5.3 flagship; website shows ${label || 'no model'}`);
    }
    if (await page.getByText('Max', { exact: true }).count()) {
      await page.getByText('Max', { exact: true }).last().click();
      await page.getByRole('button', { name: 'High', exact: true }).click();
    }
    const level = page.locator('[data-dropdown-menu-trigger]:has-text("Deep Think")').last();
    if (!/High/.test(await level.innerText())) throw new Error('Z.ai Deep Think High is not selected');
    if (!(await page.getByText('Deep Think', { exact: true }).count())) {
      throw new Error('Z.ai Deep Think control missing');
    }
    return `${label} Deep Think High`;
  }
  if (slot === 'web_gemini') {
    const picker = page.getByRole('button', { name: /Open mode picker, currently/ });
    await picker.waitFor({ state: 'visible', timeout: 15000 });
    if (!/currently Pro/.test(await picker.getAttribute('aria-label') || '')) {
      await picker.click();
      await page.getByText('Pro', { exact: true }).last().click();
    }
    if (!/currently Pro/.test(await picker.getAttribute('aria-label') || '')) {
      throw new Error('Gemini Pro mode is not active');
    }
    return 'Gemini Pro';
  }
  if (slot === 'web_claude') {
    const selector = page.locator('button[data-cds="ModelSelector"]');
    await selector.waitFor({ state: 'visible', timeout: 15000 });
    const label = (await selector.innerText()).replace(/\s+/g, ' ').trim();
    if (!/Sonnet.*High/i.test(label) || /Max/i.test(label)) {
      throw new Error(`Claude must be Sonnet High; website shows ${label || 'no model'}`);
    }
    return label;
  }
  throw new Error(`Unknown slot ${slot}`);
}

async function attachSourceImage(page, slot, filename) {
  if (!filename) return;
  const sourceRoot = path.resolve(WORK, 'sources');
  const image = path.resolve(filename);
  const relative = path.relative(sourceRoot, image);
  if (relative.startsWith('..') || path.isAbsolute(relative) ||
      path.extname(image).toLowerCase() !== '.png' || !fs.existsSync(image)) {
    throw new Error('Source image is missing or outside verified source directory');
  }
  const inputs = {
    web_chatgpt: 'input#upload-photos',
    web_deepseek: 'input[type="file"]',
    web_glm: 'input[type="file"]',
    web_claude: 'input[data-testid="file-upload"]',
  };
  if (slot === 'web_gemini') {
    await page.getByRole('button', { name: 'Upload and tools' }).click();
    const chooserPromise = page.waitForEvent('filechooser', { timeout: 10000 });
    await page.getByRole('menuitem', { name: /Upload files/ }).click();
    await (await chooserPromise).setFiles(image);
  } else {
    const input = page.locator(inputs[slot]).first();
    if (!await input.count()) throw new Error(`No image upload input on ${slot}`);
    await input.setInputFiles(image);
  }
  const basename = path.basename(image);
  await page.waitForFunction(name => {
    const visible = document.body.innerText.includes(name);
    const named = [...document.querySelectorAll('[title],[aria-label],[alt]')].some(element =>
      [element.getAttribute('title'), element.getAttribute('aria-label'),
        element.getAttribute('alt')].some(value => value?.includes(name)));
    return visible || named;
  }, basename, { timeout: 20000 });
}

async function waitAnswer(page, slot) {
  const answer = page.locator(ANSWERS[slot]).last();
  const started = Date.now();
  let previous = '';
  let stable = 0;
  while (Date.now() - started < TIMEOUT_MS) {
    if (!hostOkay(page.url(), slot)) throw new Error(`Unexpected navigation to ${page.url()}`);
    const alerts = await page.locator('[role="alert"]').allInnerTexts().catch(() => []);
    const error = alerts.find(x => /rate limit|too many requests|try again|error|unavailable|failed/i.test(x));
    if (error) throw new Error(`Website error: ${error.slice(0, 300)}`);
    if (await answer.count()) {
      const current = await answerText(answer, slot);
      if (current && current === previous) stable++;
      else stable = 0;
      previous = current;
      let streaming = false;
      if (slot === 'web_claude') {
        const outer = page.locator('[data-testid="assistant-message"]').last();
        streaming = await outer.getAttribute('data-is-streaming') !== 'false';
      } else {
        const stop = page.getByRole('button', { name: /stop (generating|response)|stop generating|stop response/i });
        streaming = await stop.count() > 0 && await stop.first().isVisible();
      }
      if (slot === 'web_chatgpt' &&
          !await page.getByRole('button', { name: 'Copy response' }).count()) streaming = true;
      if (slot === 'web_gemini' &&
          !await page.getByRole('button', { name: 'Redo' }).count()) streaming = true;
      if (stable >= STABLE_POLLS && !streaming) {
        try { parseAnswer(current); }
        catch (error) { error.rawAnswer = current; throw error; }
        return current;
      }
    }
    await page.waitForTimeout(POLL_MS);
  }
  const error = new Error(`No complete JSON answer from ${slot} within ${TIMEOUT_MS / 1000} seconds`);
  error.rawAnswer = previous;
  throw error;
}

async function runJob(context, job) {
  const page = await context.newPage();
  const tag = safeName(job);
  let phase = 'prepared';
  saveState({ status: 'running', phase, job: { ...job, prompt: undefined } });
  try {
    await page.goto(START[job.slot], { waitUntil: 'domcontentloaded', timeout: 30000 });
    if (!hostOkay(page.url(), job.slot)) throw new Error(`Unexpected website ${page.url()}`);
    const editor = page.locator(EDITORS[job.slot]).first();
    await editor.waitFor({ state: 'visible', timeout: 20000 });
    let model = await ensureModel(page, job.slot);
    await attachSourceImage(page, job.slot, job.source_image);
    await editor.fill(job.prompt);
    const entered = await editor.inputValue().catch(() => editor.innerText());
    if (entered.replace(/\r\n/g, '\n') !== job.prompt) throw new Error('Prompt was truncated in browser editor');
    // Mark as potentially sent before the click: a crash can never replay it silently.
    phase = 'sent_or_sending';
    saveState({ status: 'running', phase, job: { ...job, prompt: undefined }, model, url: page.url() });
    await editor.press('Enter');
    const response = await waitAnswer(page, job.slot);
    if (job.slot === 'web_chatgpt') {
      const slug = await page.locator('[data-message-author-role="assistant"]')
        .last().getAttribute('data-message-model-slug');
      if (slug) model += ` (${slug})`;
    }
    const url = page.url();
    if (!hostOkay(url, job.slot)) throw new Error(`Unexpected conversation URL ${url}`);
    fs.mkdirSync(HANDOFF, { recursive: true });
    const answerFile = path.join(HANDOFF, `${tag}.json`);
    fs.writeFileSync(answerFile, response + '\n', 'utf8');
    phase = 'answer_saved';
    saveState({ status: 'running', phase, job: { ...job, prompt: undefined }, model, url, answer_file: answerFile });
    const args = [job.kind + '-submit', '--slot', job.slot, '--model', model, '--url', url,
      '--file', answerFile];
    if (job.kind === 'question') args.push('--id', job.id);
    else args.push('--subject', job.subject, '--topic', job.topic);
    const result = cli(args);
    if (job.kind === 'question') pythonCli('audit.py', ['report']);
    saveState({ status: 'idle', completed: { kind: job.kind, id: job.id,
      subject: job.subject, topic: job.topic, slot: job.slot, url, model } });
    console.log(result);
  } catch (error) {
    fs.mkdirSync(HANDOFF, { recursive: true });
    let rawFile;
    if (error.rawAnswer) {
      rawFile = path.join(HANDOFF, `${tag}.unaccepted.txt`);
      fs.writeFileSync(rawFile, error.rawAnswer + '\n', 'utf8');
    }
    const shot = path.join(HANDOFF, `${tag}.error.png`);
    await page.screenshot({ path: shot, fullPage: false }).catch(() => {});
    const diagnostic = path.join(HANDOFF, `${tag}.error.txt`);
    fs.writeFileSync(diagnostic, `${error.stack || error}\n\nURL: ${page.url()}\n\n` +
      (await page.locator('body').innerText().catch(() => '')).slice(-12000), 'utf8');
    saveState({ status: 'halted', phase, job: { ...job, prompt: undefined },
      error: String(error.message || error), site: job.slot, url: page.url(),
      screenshot: shot, diagnostic, unaccepted_answer: rawFile });
    throw error;
  } finally { await page.close().catch(() => {}); }
}

async function browser() {
  return playwright().chromium.launchPersistentContext(PROFILE, {
    channel: 'chrome', headless: false, viewport: { width: 1440, height: 900 },
  });
}

async function setup() {
  const context = await browser();
  const pages = [];
  try {
    for (const slot of Object.keys(START)) {
      const page = await context.newPage();
      pages.push(page);
      await page.goto(START[slot], { waitUntil: 'domcontentloaded', timeout: 30000 });
    }
    console.log('Sign in to the five sites in this dedicated browser window. No passwords are stored by the runner.');
    const rl = readline.createInterface({ input: process.stdin, output: process.stdout });
    await rl.question('After all five are signed in, press Enter here to save the browser profile. ');
    rl.close();
  } finally { await context.close(); }
}

async function check() {
  const context = await browser();
  try {
    for (const slot of Object.keys(START)) {
      const page = await context.newPage();
      try {
        await page.goto(START[slot], { waitUntil: 'domcontentloaded', timeout: 30000 });
        await page.locator(EDITORS[slot]).first().waitFor({ state: 'visible', timeout: 20000 });
        console.log(`${slot}: ${await ensureModel(page, slot)} — ready`);
      } finally { await page.close(); }
    }
  } finally { await context.close(); }
}

async function run(args) {
  const current = readState();
  if (current.status === 'halted' || current.status === 'running') {
    throw new Error(`Previous job is ${current.status} (${current.phase}); inspect ${STATE}. No automatic replay.`);
  }
  const limitAt = args.indexOf('--limit');
  const limit = limitAt < 0 ? Infinity : Number(args[limitAt + 1]);
  if (!(limit > 0)) throw new Error('--limit must be a positive integer');
  const kindAt = args.indexOf('--kind');
  const kind = kindAt < 0 ? 'all' : args[kindAt + 1];
  if (!['all', 'taxonomy', 'question'].includes(kind)) throw new Error('Invalid --kind');
  const context = await browser();
  try {
    for (let done = 0; done < limit; done++) {
      const job = JSON.parse(cli(['job-next', '--kind', kind]));
      if (!job) {
        console.log(pythonCli('audit.py', ['report']));
        console.log('No more pending jobs. Final publication remains a separate step.');
        break;
      }
      console.log(`Reviewing ${job.kind} ${job.id || `${job.subject} / ${job.topic}`} with ${job.slot}`);
      await runJob(context, job);
    }
  } finally { await context.close(); }
}

async function main() {
  const [command, ...args] = process.argv.slice(2);
  if (command === 'status') {
    console.log(JSON.stringify(readState(), null, 2));
    console.log(cli(['progress']));
    return;
  }
  if (!['setup', 'check', 'run'].includes(command)) {
    throw new Error('Use setup, check, run [--kind all|taxonomy|question] [--limit N], or status');
  }
  const unlock = lock();
  try {
    if (command === 'setup') await setup();
    else if (command === 'check') await check();
    else await run(args);
  } finally { unlock(); }
}

if (require.main === module) main().catch(error => {
  if (error.code !== 'EEXIST') {
    const prior = readState();
    if (prior.status !== 'halted') saveState({ ...prior, status: 'halted',
      phase: prior.phase || 'orchestrator', error: String(error.message || error) });
  }
  console.error(`AUDIT HALTED: ${error.message || error}`);
  process.exitCode = 1;
});
module.exports = { parseAnswer, hostOkay, safeName };
