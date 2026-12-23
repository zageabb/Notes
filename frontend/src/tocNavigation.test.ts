import assert from 'node:assert/strict';
import test from 'node:test';
import {headingKey} from './tocNavigation.ts';

test('TOC accepts only canonical bounded local heading keys',()=>{
  for(const value of ['1','9','100','200'])assert.equal(headingKey(value),value);
  for(const value of [null,'','0','01','201','999','1.0','1e2','-1',' 1','1 ','1\n','#1','[data-heading]','javascript:alert(1)'])assert.equal(headingKey(value),null);
});
