import {draftFor,sameDraft,proposalMatches,comparisonRecoveryLimit,type Note,type Draft,type Proposal} from './workspace.ts';

export type ServerDraftState =
  | {status:'none'}
  | {status:'ready'|'stale'|'expired';note_id:number;base_version:string;token:string;saved_at:number;content?:string;incomplete?:boolean;history_revision?:number|null};
export function serverDraftPath(note:Note):string{
  return 'api/v3/notes/'+note.id+'/comparison-draft?expected_updated_at='+encodeURIComponent(note.updated_at);
}
export function serverDraftPayload(note:Note,draft:Draft,proposal:Proposal|null,token:string|null){
  if(!proposal||note.deleted||!sameDraft(draft,draftFor(note))||!proposalMatches(proposal,note,draft)||
      proposal.kind!=='content'||proposal.steComparison||typeof proposal.value!=='string'||
      proposal.value===draft.content||proposal.value.length>comparisonRecoveryLimit||(proposal.incomplete&&!proposal.value.trim()))return null;
  return {expected_updated_at:note.updated_at,expected_token:token,content:proposal.value,
    incomplete:proposal.incomplete===true,history_revision:proposal.historyRevision??null};
}
export function restoreServerDraft(note:Note,draft:Draft,state:ServerDraftState):Proposal{
  if(state.status!=='ready'||note.deleted||!sameDraft(draft,draftFor(note))||
      state.note_id!==note.id||state.base_version!==note.updated_at||typeof state.content!=='string'||
      state.content.length>comparisonRecoveryLimit||typeof state.incomplete!=='boolean'||
      (state.incomplete&&!state.content.trim())||
      (state.history_revision!==null&&(typeof state.history_revision!=='number'||!Number.isSafeInteger(state.history_revision)||state.history_revision<1))){
    throw new Error('Server recovery is unavailable or the document changed. Reload before recovering.');
  }
  return {noteId:note.id,baseVersion:note.updated_at,base:{...draft},kind:'content',value:state.content,
    ...(state.incomplete?{incomplete:true}:{}),...(state.history_revision?{historyRevision:state.history_revision}:{})};
}
