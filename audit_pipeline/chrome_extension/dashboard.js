'use strict';
const BASE = 'http://127.0.0.1:47653';
const START = {
  web_chatgpt: 'https://chatgpt.com/', web_deepseek: 'https://chat.deepseek.com/',
  web_glm: 'https://chat.z.ai/', web_gemini: 'https://gemini.google.com/app',
  web_claude: 'https://claude.ai/new',
};
let token = ''; let running = false; let stopAfterCurrent = false;
const log = document.querySelector('#log');
function say(message) { log.textContent = `${new Date().toLocaleTimeString()}  ${message}\n${log.textContent}`.slice(0, 15000); }
async function bridge(route, method = 'GET', body) {
  const response = await fetch(BASE + route, { method, headers: {
    'x-audit-token': token, ...(body ? { 'content-type': 'application/json' } : {}),
  }, body: body ? JSON.stringify(body) : undefined, cache: 'no-store' });
  const value = await response.json();
  if (!response.ok) throw new Error(value.error || `Bridge error ${response.status}`);
  return value;
}
function buttons(connected) {
  for (const id of ['pilot', 'taxonomy', 'all']) document.getElementById(id).disabled = !connected || running;
  document.getElementById('stop').disabled = !running;
}
document.getElementById('connect').onclick = async () => {
  token = document.getElementById('token').value.trim();
  if (!/^[0-9a-f]{64}$/.test(token)) { say('Bridge token must be 64 hexadecimal characters.'); return; }
  try { const current = await bridge('/status');
    if (current.status !== 'idle') say(`Checkpoint is ${current.status} (${current.phase || ''}). Inspect before continuing.`);
    else say('Connected. Ready for a bounded pilot or syllabus review.');
    buttons(current.status === 'idle');
  } catch (error) { say(`Connection failed: ${error.message}`); buttons(false); }
};
document.getElementById('stop').onclick = () => { stopAfterCurrent = true; say('Will stop after the current reply is saved.'); };
document.getElementById('pilot').onclick = () => run(3, 'taxonomy');
document.getElementById('taxonomy').onclick = () => run(Infinity, 'taxonomy');
document.getElementById('all').onclick = () => run(Infinity, 'all');

async function run(limit, kind) {
  if (running) return;
  running = true; stopAfterCurrent = false; buttons(true);
  try {
    for (let count = 0; count < limit && !stopAfterCurrent; count++) {
      const { job } = await bridge('/reserve', 'POST', { kind });
      if (!job) { say('No pending jobs. Final publication remains separately gated.'); break; }
      say(`Reserved ${job.kind}: ${job.subject || job.id} / ${job.topic || ''} → ${job.slot}`);
      let tab;
      try {
        tab = await chrome.tabs.create({ url: START[job.slot], active: true });
        await waitTab(tab.id);
        const loaded = await chrome.scripting.executeScript({ target: { tabId: tab.id }, files: ['site_worker.js'] });
        if (!loaded.length) throw new Error('Could not load site worker');
        const ready = await chrome.tabs.sendMessage(tab.id, { type: 'prepare', job });
        if (!ready?.ok) throw new Error(ready?.error || 'Site preparation failed');
        await bridge('/sent', 'POST', { job, model: ready.model, url: ready.url });
        const outcome = await chrome.tabs.sendMessage(tab.id, { type: 'submitAndWait', job });
        if (!outcome?.ok) throw new Error(outcome?.error || 'Site returned no result');
        await bridge('/result', 'POST', { job, answer: outcome.answer, url: outcome.url });
        say(`Saved ${job.slot}: ${outcome.url}`);
        await chrome.tabs.remove(tab.id);
      } catch (error) {
        say(`HALTED at ${job.slot}: ${error.message}. Failed tab stays open.`);
        try { await bridge('/halt', 'POST', { job, error: error.message,
          url: tab ? (await chrome.tabs.get(tab.id)).url : '' }); } catch {}
        break;
      }
    }
  } catch (error) { say(`Stopped: ${error.message}`); }
  finally {
    running = false;
    try { buttons((await bridge('/status')).status === 'idle'); }
    catch { buttons(false); }
  }
}
async function waitTab(id) {
  const deadline = Date.now() + 45000;
  while (Date.now() < deadline) {
    const tab = await chrome.tabs.get(id);
    if (tab.status === 'complete') return;
    await new Promise(resolve => setTimeout(resolve, 500));
  }
  throw new Error('Fresh site tab did not load within 45 seconds');
}
