'use strict';
// Visible DOM only. This script never calls a provider API or reads cookies.
(() => {
  if (globalThis.__gateAuditWorkerLoaded) return;
  globalThis.__gateAuditWorkerLoaded = true;
  const EDITORS = {
    web_chatgpt: '[role="textbox"][aria-label="Chat with ChatGPT"]',
    web_deepseek: 'textarea[placeholder="Message DeepSeek"]',
    web_glm: 'textarea#chat-input',
    web_gemini: '[role="textbox"][aria-label="Enter a prompt for Gemini"]',
    web_claude: '[role="textbox"][aria-label="Write your prompt to Claude"]',
  };
  const ANSWERS = {
    web_chatgpt: '[data-message-author-role="assistant"] .markdown',
    web_deepseek: '.ds-assistant-message-main-content',
    web_glm: '#response-content-container .markdown-prose',
    web_gemini: 'model-response message-content',
    web_claude: '[data-testid="assistant-message"] .font-claude-response',
  };
  let prepared = null;
  const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
  const text = element => (element?.innerText || element?.textContent || '').trim();
  const last = selector => [...document.querySelectorAll(selector)].at(-1);
  const visible = element => !!element && !!(element.offsetWidth || element.offsetHeight || element.getClientRects().length);
  async function waitFor(selector, ms = 20000) {
    const deadline = Date.now() + ms;
    while (Date.now() < deadline) {
      const element = document.querySelector(selector);
      if (visible(element)) return element;
      await sleep(300);
    }
    throw new Error(`Required site control missing: ${selector}`);
  }
  function findButton(label, exact = true) {
    return [...document.querySelectorAll('button,[role="button"]')].find(element => visible(element) &&
      [text(element), element.getAttribute('aria-label') || '', element.getAttribute('title') || '']
        .some(value => exact ? value === label : value.includes(label)));
  }
  function press(element) { if (!visible(element)) throw new Error('Required site button is not visible'); element.click(); }
  async function model(slot) {
    if (slot === 'web_chatgpt') {
      const think = await waitFor('button[aria-pressed]');
      const pill = [...document.querySelectorAll('button[aria-pressed]')].find(element => text(element) === 'Think');
      if (!pill) throw new Error('ChatGPT Think button missing');
      if (pill.getAttribute('aria-pressed') !== 'true') press(pill);
      await sleep(300);
      if (pill.getAttribute('aria-pressed') !== 'true') throw new Error('ChatGPT Think is not active');
      return 'ChatGPT Think';
    }
    if (slot === 'web_deepseek') {
      const toggle = await waitFor('.ds-toggle-button');
      const deep = [...document.querySelectorAll('.ds-toggle-button')].find(element => text(element).includes('DeepThink'));
      if (!deep) throw new Error('DeepSeek DeepThink toggle missing');
      if (deep.getAttribute('aria-pressed') !== 'true') press(deep);
      await sleep(300);
      if (deep.getAttribute('aria-pressed') !== 'true') throw new Error('DeepSeek DeepThink is not active');
      return 'DeepSeek DeepThink';
    }
    if (slot === 'web_glm') {
      const picker = await waitFor('button[aria-label="Select a model"]');
      const label = text(picker);
      if (!/^GLM-5\.3(?:\s|$)/.test(label) || /Flash/i.test(label))
        throw new Error(`Expected GLM-5.3 flagship, found ${label || 'none'}`);
      let level = [...document.querySelectorAll('[data-dropdown-menu-trigger]')]
        .find(element => text(element).includes('Deep Think'));
      if (!level) throw new Error('Z.ai Deep Think control missing');
      if (!text(level).includes('High')) {
        press(level);
        const high = await waitFor('button');
        const choice = [...document.querySelectorAll('button')].find(element => text(element) === 'High' && visible(element));
        if (!choice) throw new Error('Z.ai High option missing');
        press(choice); await sleep(300);
        level = [...document.querySelectorAll('[data-dropdown-menu-trigger]')]
          .find(element => text(element).includes('Deep Think'));
      }
      if (!text(level).includes('High')) throw new Error('Z.ai Deep Think High not selected');
      return `${label} Deep Think High`;
    }
    if (slot === 'web_gemini') {
      let picker = [...document.querySelectorAll('button[aria-label]')]
        .find(element => element.getAttribute('aria-label')?.startsWith('Open mode picker, currently'));
      if (!picker) throw new Error('Gemini mode picker missing');
      if (!/currently Pro/.test(picker.getAttribute('aria-label'))) {
        press(picker); await sleep(300);
        const pro = [...document.querySelectorAll('[role="menuitem"]')]
          .find(element => /^3\.1 Pro\b/.test(text(element)) && visible(element));
        if (!pro) throw new Error('Gemini Pro option missing');
        press(pro); await sleep(300);
        picker = [...document.querySelectorAll('button[aria-label]')]
          .find(element => element.getAttribute('aria-label')?.startsWith('Open mode picker, currently'));
      }
      if (!picker || !/currently Pro/.test(picker.getAttribute('aria-label')))
        throw new Error('Gemini Pro is not active');
      return 'Gemini Pro';
    }
    if (slot === 'web_claude') {
      let picker = await waitFor('button[data-cds="ModelSelector"],button[data-testid="model-selector-dropdown"]');
      let label = text(picker).replace(/\s+/g, ' ');
      if (!/Sonnet 5/i.test(label)) throw new Error(`Claude Sonnet 5 is not selected: ${label || 'none'}`);
      if (!/High/i.test(label)) {
        press(picker); await sleep(300);
        const effort = [...document.querySelectorAll('[role="menuitem"]')]
          .find(element => /^Effort\b/.test(text(element)) && visible(element));
        if (!effort) throw new Error('Claude effort control missing');
        press(effort); await sleep(300);
        const high = [...document.querySelectorAll('[role="menuitemradio"]')]
          .find(element => text(element) === 'High' && visible(element));
        if (!high) throw new Error('Claude High effort option missing');
        press(high); await sleep(300);
        picker = await waitFor('button[data-cds="ModelSelector"],button[data-testid="model-selector-dropdown"]');
        label = text(picker).replace(/\s+/g, ' ');
      }
      if (!/Sonnet 5.*High/i.test(label) || /Max|Extra/i.test(label))
        throw new Error(`Claude must be Sonnet High; found ${label || 'none'}`);
      return label;
    }
    throw new Error(`Unknown slot ${slot}`);
  }
  function fill(editor, prompt) {
    if (editor instanceof HTMLTextAreaElement) {
      Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value').set.call(editor, prompt);
      editor.dispatchEvent(new Event('input', { bubbles: true }));
      if (editor.value !== prompt) throw new Error('Prompt truncated in textarea');
    } else {
      editor.focus();
      document.execCommand('selectAll', false);
      if (!document.execCommand('insertText', false, prompt)) throw new Error('Site editor rejected prompt');
      if (editor.innerText.replace(/\r\n/g, '\n').trim() !== prompt.trim())
        throw new Error('Prompt truncated in rich-text editor');
    }
  }
  function sendButton(slot) {
    if (slot === 'web_chatgpt') return document.querySelector('button[data-testid="send-button"]');
    if (slot === 'web_deepseek') return last('.ds-button--primary.ds-button--circle');
    if (slot === 'web_glm') return document.querySelector('form button[type="submit"]') ||
      document.querySelector('[aria-label="Send Message"] button');
    if (slot === 'web_gemini') return document.querySelector('button[aria-label="Send message"]') ||
      document.querySelector('button[aria-label="Send"]') || document.querySelector('button.send-button');
    if (slot === 'web_claude') return document.querySelector('[data-testid="chat-input-send"]');
  }
  function answerText(slot) {
    const node = last(ANSWERS[slot]);
    if (!node) return '';
    if (slot !== 'web_glm') return text(node);
    const copy = node.cloneNode(true);
    copy.querySelectorAll('.thinking-chain-container').forEach(element => element.remove());
    return text(copy);
  }
  function parseAnswer(body) {
    let content = body.trim();
    const fence = content.match(/^```(?:json)?\s*\n([\s\S]*?)\n```$/i);
    if (fence) content = fence[1].trim();
    const answer = JSON.parse(content);
    if (!answer || typeof answer !== 'object' || Array.isArray(answer)) throw new Error('Answer is not one JSON object');
    return answer;
  }
  function streaming(slot) {
    if (slot === 'web_claude') return last('[data-testid="assistant-message"]')?.getAttribute('data-is-streaming') !== 'false';
    if (slot === 'web_chatgpt' && !findButton('Copy response')) return true;
    if (slot === 'web_gemini' && !findButton('Redo')) return true;
    return [...document.querySelectorAll('button[aria-label],button[title]')].some(element =>
      visible(element) && /stop (generating|response)|stop generation/i.test(
        `${element.getAttribute('aria-label') || ''} ${element.getAttribute('title') || ''}`));
  }
  async function awaitAnswer(slot) {
    const deadline = Date.now() + 360000;
    let previous = ''; let stable = 0; let raw = '';
    while (Date.now() < deadline) {
      const allowedHost = ({ web_chatgpt: 'chatgpt.com', web_deepseek: 'chat.deepseek.com',
        web_glm: 'chat.z.ai', web_gemini: 'gemini.google.com', web_claude: 'claude.ai' })[slot];
      if (location.hostname !== allowedHost && !location.hostname.endsWith(`.${allowedHost}`))
        throw new Error('Unexpected site navigation');
      const alerts = [...document.querySelectorAll('[role="alert"]')].map(text).join(' ');
      if (/rate limit|too many requests|try again|unavailable|failed/i.test(alerts))
        throw new Error(`Website error: ${alerts.slice(0, 300)}`);
      raw = answerText(slot);
      if (raw && raw === previous) stable++; else stable = 0;
      previous = raw;
      if (stable >= 6 && !streaming(slot)) { parseAnswer(raw); return raw; }
      await sleep(1500);
    }
    throw new Error(`No complete JSON answer within 360 seconds; last text: ${raw.slice(0, 300)}`);
  }
  chrome.runtime.onMessage.addListener((message, _sender, respond) => {
    if (message?.type === 'prepare') {
      (async () => {
        const { job } = message;
        if (job.source_image) throw new Error('Verified source image attachment needs a tested uploader; stopped before sending');
        const editor = await waitFor(EDITORS[job.slot]);
        const selected = await model(job.slot);
        fill(editor, job.prompt);
        prepared = { hash: job.prompt_hash, slot: job.slot, model: selected };
        return { ok: true, model: selected, url: location.href };
      })().then(respond, error => respond({ ok: false, error: error.message }));
      return true;
    }
    if (message?.type === 'submitAndWait') {
      (async () => {
        const { job } = message;
        if (!prepared || prepared.hash !== job.prompt_hash || prepared.slot !== job.slot)
          throw new Error('No matching prepared prompt');
        const editor = await waitFor(EDITORS[job.slot], 5000);
        if ((editor.value || editor.innerText).replace(/\r\n/g, '\n').trim() !== job.prompt.trim())
          throw new Error('Prompt changed before send');
        const send = sendButton(job.slot);
        if (!visible(send) || send.getAttribute('aria-disabled') === 'true' ||
            send.classList.contains('ds-button--disabled')) throw new Error('Send control unavailable');
        press(send);
        prepared = null;
        const answer = await awaitAnswer(job.slot);
        return { ok: true, answer, url: location.href };
      })().then(respond, error => respond({ ok: false, error: error.message }));
      return true;
    }
  });
})();
