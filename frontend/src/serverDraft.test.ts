import test from 'node:test';
import assert from 'node:assert/strict';
import {draftFor,type Note,type Proposal} from './workspace.ts';
import {serverDraftPath,serverDraftPayload,restoreServerDraft,type ServerDraftState} from './serverDraft.ts';

const note:Note={id:7,title:'Current',content:'Original',updated_at:'v1',notebook_id:1,notebook:'Inbox',tags:[],deleted:false,archived:false,pinned:false,favourite:false,attachments:[]};
const draft=draftFor(note),proposal:Proposal={noteId:7,baseVersion:'v1',base:draft,kind:'content',value:'Partial',incomplete:true,historyRevision:20};
const saved:ServerDraftState={status:'ready',note_id:7,base_version:'v1',token:'fixture',saved_at:100,content:'Partial',incomplete:true,history_revision:20};
test('server save is explicitly revision-token bound and preserves incomplete and history markers',()=>{
  assert.equal(serverDraftPath(note),'api/v3/notes/7/comparison-draft?expected_updated_at=v1');
  assert.deepEqual(serverDraftPayload(note,draft,proposal,null),{expected_updated_at:'v1',expected_token:null,content:'Partial',incomplete:true,history_revision:20});
  assert.equal(serverDraftPayload(note,draft,proposal,'existing')?.expected_token,'existing');
});
test('server draft excludes stale, unchanged, dirty, STE and oversized proposals',()=>{
  assert.equal(serverDraftPayload(note,draft,{...proposal,baseVersion:'old'},null),null);
  assert.equal(serverDraftPayload(note,{...draft,title:'Dirty'},proposal,null),null);
  assert.equal(serverDraftPayload(note,draft,{...proposal,value:'Original'},null),null);
  assert.equal(serverDraftPayload(note,draft,{...proposal,steComparison:{} as any},null),null);
  assert.equal(serverDraftPayload(note,draft,{...proposal,value:'x'.repeat(200001)},null),null);
});
test('server recovery checks identity, current exact draft and status, and never marks partial complete',()=>{
  assert.deepEqual(restoreServerDraft(note,draft,saved),proposal);
  assert.throws(()=>restoreServerDraft(note,draft,{...saved,status:'stale'}));
  assert.throws(()=>restoreServerDraft(note,draft,{...saved,note_id:8}));
  assert.throws(()=>restoreServerDraft(note,draft,{...saved,base_version:'v2'}));
  assert.throws(()=>restoreServerDraft(note,draft,{...saved,history_revision:-1}));
  assert.throws(()=>restoreServerDraft(note,{...draft,title:'Dirty'},saved));
});
