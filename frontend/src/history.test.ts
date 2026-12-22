import test from 'node:test';
import assert from 'node:assert/strict';
import {historyPath,historicalProposal,type RevisionDetail} from './history.ts';
import {draftFor,proposalMatches,comparisonCheckpoint,restoreComparison,type Note} from './workspace.ts';
import {compareMarkdown,selectedMarkdown} from './comparison.ts';

const note:Note={id:8,title:'Current',content:'# Current\r\n\r\nKeep\r\n\r\nNew ending.\r\n',updated_at:'2026-12-22T20:00:00',notebook_id:2,section_id:3,notebook:'Fixture',tags:['current tag'],deleted:false,archived:false,pinned:false,favourite:false,attachments:[]};
const draft=draftFor(note);
const detail:RevisionDetail={note_id:8,base_version:note.updated_at,revision:{id:15,title:'Old title',created_at:'2026-12-20T12:00:00',content:'# Older\r\n\r\nKeep\r\n\r\nOld ending.\r\n'}};
test('history loads only a chosen revision with exact source revision in request',()=>{
  const path=historyPath(note,15);
  assert.equal(path,'api/v3/notes/8/history/15?expected_updated_at=2026-12-22T20%3A00%3A00');
  assert.equal(historyPath(note),'api/v3/notes/8/history?expected_updated_at=2026-12-22T20%3A00%3A00');
});
test('historical proposal is bound to current metadata and exact older body, and supports selective recovery',()=>{
  const proposal=historicalProposal(note,draft,detail,15);
  assert.ok(proposalMatches(proposal,note,draft));assert.equal(proposal.historyRevision,15);
  assert.equal(proposal.value,detail.revision.content);assert.deepEqual(proposal.base,draft);
  const diff=compareMarkdown(draft.content,String(proposal.value));
  const changes=diff.chunks.map((c,i)=>c.kind==='change'?i:-1).filter(i=>i>=0);
  assert.equal(changes.length,2);
  assert.equal(selectedMarkdown(diff,new Set([changes[1]])),'# Older\r\n\r\nKeep\r\n\r\nNew ending.\r\n');
  assert.equal(draft.title,'Current');assert.equal(draft.tags,'current tag');
});
test('history rejects wrong note, wrong revision, stale or dirty source, Trash and oversize without truncating',()=>{
  assert.throws(()=>historicalProposal(note,draft,{...detail,note_id:9},15));
  assert.throws(()=>historicalProposal(note,draft,{...detail,base_version:'stale'},15));
  assert.throws(()=>historicalProposal(note,draft,detail,16));
  assert.throws(()=>historicalProposal(note,{...draft,title:'Unsaved'},detail,15));
  assert.throws(()=>historicalProposal({...note,deleted:true},draft,detail,15));
  assert.throws(()=>historicalProposal(note,draft,{...detail,revision:{...detail.revision,content:'x'.repeat(200001)}},15));
  assert.equal(historicalProposal(note,draft,{...detail,revision:{...detail.revision,content:''}},15).value,'');
});
test('opt-in tab recovery preserves historical revision identity but not old metadata',()=>{
  const proposal=historicalProposal(note,draft,detail,15);
  const record=comparisonCheckpoint(proposal,note,draft,'owner',1000);
  assert.ok(record);const raw=JSON.stringify(record);
  assert.ok(!raw.includes('Old title'));assert.ok(!raw.includes(note.content));
  assert.deepEqual(restoreComparison(raw,note,'owner',1001),proposal);
  assert.equal(restoreComparison(JSON.stringify({...record,historyRevision:-1}),note,'owner',1001),null);
  assert.equal(restoreComparison(raw,{...note,updated_at:'newer'},'owner',1001),null);
});
