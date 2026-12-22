import {draftFor,sameDraft,type Draft,type Note,type Proposal} from './workspace.ts';

export type RevisionSummary={id:number;title:string;created_at:string};
export type RevisionList={note_id:number;base_version:string;revisions:RevisionSummary[]};
export type RevisionDetail={note_id:number;base_version:string;revision:RevisionSummary&{content:string}};
export const historyLimit=200000;

export function historyPath(note:Note,revisionId?:number):string{
  return 'api/v3/notes/'+note.id+'/history'+(revisionId===undefined?'':'/'+revisionId)+'?expected_updated_at='+encodeURIComponent(note.updated_at);
}
export function historicalProposal(note:Note,draft:Draft,detail:RevisionDetail,selectedId:number):Proposal{
  if(note.deleted||!sameDraft(draft,draftFor(note))||detail?.note_id!==note.id||detail.base_version!==note.updated_at||
      !Number.isSafeInteger(selectedId)||selectedId<1||detail.revision?.id!==selectedId||
      typeof detail.revision.content!=='string'||detail.revision.content.length>historyLimit||draft.content.length>historyLimit){
    throw new Error('The revision is unavailable or the document changed. Reload before comparing history.');
  }
  return {noteId:note.id,baseVersion:note.updated_at,base:{...draft},kind:'content',value:detail.revision.content,historyRevision:selectedId};
}
