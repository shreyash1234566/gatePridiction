'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const { parseAnswer, hostOkay, safeName } = require('./browser_runner.cjs');

test('accepts only one complete JSON object', () => {
  assert.deepEqual(parseAnswer('{"status":"accepted"}'), { status: 'accepted' });
  assert.deepEqual(parseAnswer('```json\n{"status":"accepted"}\n```'), { status: 'accepted' });
  assert.throws(() => parseAnswer('Here is the answer: {"status":"accepted"}'));
  assert.throws(() => parseAnswer('[{"status":"accepted"}]'));
  assert.throws(() => parseAnswer('{"status":"accepted"} trailing'));
});

test('accepts only a matching HTTPS provider host', () => {
  assert.equal(hostOkay('https://chatgpt.com/c/abc', 'web_chatgpt'), true);
  assert.equal(hostOkay('https://evil.chatgpt.com.example/c/abc', 'web_chatgpt'), false);
  assert.equal(hostOkay('http://chatgpt.com/c/abc', 'web_chatgpt'), false);
});

test('uses a filesystem-safe evidence name', () => {
  assert.match(safeName({ kind: 'taxonomy', subject: 'A/B', topic: 'C:D', slot: 'web_glm' }),
    /^taxonomy_A_B_C_D_web_glm$/);
});
