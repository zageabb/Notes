import assert from 'node:assert/strict';
import test from 'node:test';
import {taskMarkerState} from './taskMarkers.ts';

test('task markers recognize only exact explicit states',()=>{
  assert.equal(taskMarkerState('[ ]'),false);
  assert.equal(taskMarkerState('[x]'),true);
  assert.equal(taskMarkerState('[X]'),true);
  for(const value of ['[?]','[  ]','[x] extra',' [x]','[x]\n','<input>',''])assert.equal(taskMarkerState(value),null);
});
