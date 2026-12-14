'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { hostOkay, safeName, makeServer } = require('./chrome_bridge.cjs');

test('bridge accepts only the exact HTTPS review host', () => {
  assert.equal(hostOkay('https://chat.z.ai/c/123', 'web_glm'), true);
  assert.equal(hostOkay('http://chat.z.ai/c/123', 'web_glm'), false);
  assert.equal(hostOkay('https://evilchat.z.ai.example/c/123', 'web_glm'), false);
});
test('diagnostic filename cannot escape work directory', () => {
  assert.equal(safeName({ kind: '../taxonomy', topic: '../x', slot: 'web_glm' }).includes('..'), false);
});
test('extension asks only for approved hosts and no debugger or cookie access', () => {
  const manifest = JSON.parse(fs.readFileSync(path.join(__dirname, 'chrome_extension', 'manifest.json')));
  assert.deepEqual(manifest.permissions.sort(), ['scripting', 'tabs']);
  assert.deepEqual(manifest.host_permissions.sort(), [
    'https://chatgpt.com/*', 'https://chat.deepseek.com/*', 'https://chat.z.ai/*',
    'https://gemini.google.com/*', 'https://claude.ai/*', 'http://127.0.0.1:47653/*',
  ].sort());
});
test('loopback bridge requires its token and a Chrome extension origin', async () => {
  const token = 'a'.repeat(64);
  const server = makeServer(token);
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  const base = `http://127.0.0.1:${server.address().port}/status`;
  try {
    const origin = `chrome-extension://${'a'.repeat(32)}`;
    const noToken = await fetch(base, { headers: { Origin: origin } });
    assert.equal(noToken.status, 401);
    const wrongOrigin = await fetch(base, { headers: { Origin: 'https://evil.example', 'x-audit-token': token } });
    assert.equal(wrongOrigin.status, 403);
    const okay = await fetch(base, { headers: { Origin: origin, 'x-audit-token': token } });
    assert.equal(okay.status, 200);
    assert.equal((await okay.json()).status, 'idle');
  } finally { await new Promise(resolve => server.close(resolve)); }
});
