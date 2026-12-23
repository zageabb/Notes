import test from 'node:test';
import assert from 'node:assert/strict';
import {encodeLogo,maxLogoBytes} from './exportLogo.ts';
test('local logo input accepts only bounded raster signatures',()=>{
  const p=new Uint8Array([137,80,78,71,13,10,26,10,1]);
  const j=new Uint8Array([255,216,255,1]);
  assert.deepEqual(encodeLogo(p),{base64:'iVBORw0KGgoB',mime:'image/png'});
  assert.equal(encodeLogo(j).mime,'image/jpeg');
  for(const invalid of [new Uint8Array(),new Uint8Array(maxLogoBytes+1),new TextEncoder().encode('<svg/>')]){
    assert.throws(()=>encodeLogo(invalid));
  }
});
