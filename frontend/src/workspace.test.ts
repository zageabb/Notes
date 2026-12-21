import test from 'node:test';
import assert from 'node:assert/strict';
import {buildTable, draftFor, proposalMatches, type Note} from './workspace.ts';
test('table generation creates header, separator and requested rows',()=>{
  assert.equal(buildTable(2,3).split('\n').length,4);
  assert.match(buildTable(1,2),/\| Column 1 \| Column 2 \|/);
  assert.throws(()=>buildTable(51,2));
  assert.throws(()=>buildTable(1,0));
});
test('AI proposal is bound to note identity, revision and exact draft',()=>{
  const note: Note={id:7,title:'A',content:'Original',updated_at:'1',notebook_id:1,notebook:'Inbox',tags:[],deleted:false,archived:false,pinned:false,favourite:false,attachments:[]};
  const draft=draftFor(note), proposal={noteId:7,baseVersion:'1',base:draft,kind:'content',value:'Revised'};
  assert.ok(proposalMatches(proposal,note,draft));
  assert.ok(!proposalMatches(proposal,{...note,id:8},draft));
  assert.ok(!proposalMatches(proposal,{...note,updated_at:'2'},draft));
  assert.ok(!proposalMatches(proposal,note,{...draft,content:'New edit'}));
});
