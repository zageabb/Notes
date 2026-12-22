import assert from 'node:assert/strict';
import test from 'node:test';
import {inlineMathSource,inlineMathLimit} from './inlineMath.ts';
import {equationOptions} from './blocks.ts';

test('explicit math delimiters preserve exact TeX and avoid currency',()=>{
  assert.equal(inlineMathSource(String.raw`\(\frac{V}{I}=R\)`),String.raw`\frac{V}{I}=R`);
  assert.equal(inlineMathSource(String.raw`\(a\\b\)`),String.raw`a\\b`);
  for(const input of ['$12 and $30',String.raw`\(a\\)`,String.raw`\(\)`,String.raw`\(\(nested\)\)`,String.raw`\(unterminated`,'\\(a\nb\\)'])assert.equal(inlineMathSource(input),null);
});
test('limits and isolated untrusted inline options',()=>{
  assert.equal(inlineMathLimit,100);
  assert.equal(inlineMathSource('\\('+'x'.repeat(10000)+'\\)')?.length,10000);
  assert.equal(inlineMathSource('\\('+'x'.repeat(10001)+'\\)'),null);
  const options=equationOptions('x',false);
  assert.equal(options.displayMode,false);
  assert.equal(options.trust,false);
  assert.equal(options.strict,'error');
  assert.equal(options.maxExpand,1000);
  assert.notEqual(options.macros,equationOptions('x',false).macros);
  assert.equal(equationOptions('x').displayMode,true);
});
