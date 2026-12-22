import test from 'node:test';
import assert from 'node:assert/strict';
import {draftFor,proposalMatches,comparisonCheckpoint,restoreComparison,type Note} from './workspace.ts';
import {candidatePath,comparisonDocumentPath,validateCandidatePage,documentProposal,type ComparisonCandidate,type ComparisonDocument} from './documentComparison.ts';
import {compareMarkdown,selectedMarkdown} from './comparison.ts';

const note:Note={id:5,title:'Destination',content:'# Current\r\n\r\nKeep\r\n\r\nCurrent ending.',updated_at:'v:1',notebook_id:1,section_id:2,notebook:'Inbox',tags:['current'],deleted:false,archived:false,pinned:false,favourite:false,attachments:[]};
const draft=draftFor(note);
const source:ComparisonCandidate={id:8,title:'Donor',updated_at:'v:2',notebook_id:3,section_id:4,archived:true};
const detail:ComparisonDocument={note_id:5,base_version:'v:1',source:{id:8,title:'Donor',updated_at:'v:2',content:'# Donor\r\n\r\nKeep\r\n\r\nDonor ending.'}};
test('cross-document comparison requests bind both versions and encode title search',()=>{
  assert.equal(candidatePath(note,'50% & A',7),'api/v3/notes/5/compare-candidates?expected_updated_at=v%3A1&q=50%25%20%26%20A&after=7');
  assert.equal(comparisonDocumentPath(note,source),'api/v3/notes/5/compare-documents/8?expected_updated_at=v%3A1&expected_source_updated_at=v%3A2');
});
test('metadata page validates target, cursor progression and excludes itself',()=>{
  const page={note_id:5,base_version:'v:1',items:[source],next_after:8};
  assert.doesNotThrow(()=>validateCandidatePage(note,page,0));
  assert.throws(()=>validateCandidatePage(note,page,8));
  assert.throws(()=>validateCandidatePage(note,{...page,note_id:7},0));
  assert.throws(()=>validateCandidatePage(note,{...page,items:[{...source,id:5}]},0));
  assert.throws(()=>validateCandidatePage(note,{...page,next_after:9},0));
});
test('selected text is copied into target-bound proposal; current metadata and unselected text remain exact',()=>{
  const proposal=documentProposal(note,draft,detail,source);
  assert.ok(proposalMatches(proposal,note,draft));
  assert.equal(proposal.noteId,note.id);assert.equal(proposal.comparisonSource?.id,source.id);
  assert.equal(proposal.base.title,'Destination');assert.equal(proposal.base.tags,'current');
  const diff=compareMarkdown(draft.content,String(proposal.value));
  const changes=diff.chunks.map((c,i)=>c.kind==='change'?i:-1).filter(i=>i>=0);
  assert.equal(changes.length,2);
  assert.equal(selectedMarkdown(diff,new Set([changes[1]])),'# Donor\r\n\r\nKeep\r\n\r\nCurrent ending.');
  assert.equal(note.content,draft.content);
});
test('wrong destination, stale source, dirty source target, same document and overlong snapshot rejected',()=>{
  assert.throws(()=>documentProposal(note,draft,{...detail,note_id:6},source));
  assert.throws(()=>documentProposal(note,draft,{...detail,base_version:'old'},source));
  assert.throws(()=>documentProposal(note,draft,{...detail,source:{...detail.source,updated_at:'changed'}},source));
  assert.throws(()=>documentProposal(note,draft,{...detail,source:{...detail.source,id:9}},source));
  assert.throws(()=>documentProposal(note,{...draft,title:'Unsaved'},detail,source));
  assert.throws(()=>documentProposal(note,draft,detail,{...source,id:5}));
  assert.throws(()=>documentProposal(note,draft,{...detail,source:{...detail.source,content:'x'.repeat(200001)}},source));
  assert.throws(()=>documentProposal({...note,deleted:true},draft,detail,source));
});
test('tab recovery preserves the target-bound copied text, without persisting donor identity or title',()=>{
  const proposal=documentProposal(note,draft,detail,source);
  const checkpoint=comparisonCheckpoint(proposal,note,draft,'owner',1234);
  assert.ok(checkpoint);
  const raw=JSON.stringify(checkpoint);
  assert.ok(!raw.includes('comparisonSource'));assert.ok(!raw.includes('v:2'));
  const restored=restoreComparison(raw,note,'owner',1235);
  assert.ok(restored&&proposalMatches(restored,note,draft));assert.equal(restored?.value,detail.source.content);
  assert.equal(restored?.comparisonSource,undefined);
});
