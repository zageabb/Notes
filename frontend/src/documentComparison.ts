import {draftFor,sameDraft,comparisonRecoveryLimit,type Note,type Draft,type Proposal,type NavigationNote} from './workspace.ts';

export type ComparisonCandidate=NavigationNote&{archived:boolean};
export type ComparisonCandidates={note_id:number;base_version:string;items:ComparisonCandidate[];next_after:number|null};
export type ComparisonDocument={note_id:number;base_version:string;source:{id:number;title:string;updated_at:string;content:string}};

function baseQuery(note:Note):string{
  return 'expected_updated_at='+encodeURIComponent(note.updated_at);
}
export function candidatePath(note:Note,query:string,after=0):string{
  return 'api/v3/notes/'+note.id+'/compare-candidates?'+baseQuery(note)+'&q='+encodeURIComponent(query)+'&after='+after;
}
export function comparisonDocumentPath(note:Note,source:ComparisonCandidate):string{
  return 'api/v3/notes/'+note.id+'/compare-documents/'+source.id+'?'+baseQuery(note)+'&expected_source_updated_at='+encodeURIComponent(source.updated_at);
}
export function validateCandidatePage(note:Note,page:ComparisonCandidates,after:number):void{
  if(page?.note_id!==note.id||page.base_version!==note.updated_at||!Array.isArray(page.items)||page.items.length>50||
      page.items.some((item,i)=>!Number.isSafeInteger(item.id)||item.id===note.id||item.id<=(i?page.items[i-1].id:after)||
        typeof item.title!=='string'||typeof item.updated_at!=='string')||
      (page.next_after!==null&&(!Number.isSafeInteger(page.next_after)||page.next_after<=after||page.next_after!==page.items.at(-1)?.id))){
    throw new Error('Document list changed or is unavailable. Search again.');
  }
}
export function documentProposal(note:Note,draft:Draft,detail:ComparisonDocument,selected:ComparisonCandidate):Proposal{
  if(note.deleted||!sameDraft(draft,draftFor(note))||detail?.note_id!==note.id||detail.base_version!==note.updated_at||
      !Number.isSafeInteger(selected.id)||selected.id<=0||selected.id===note.id||
      detail.source?.id!==selected.id||detail.source.updated_at!==selected.updated_at||
      typeof detail.source.title!=='string'||typeof detail.source.content!=='string'||
      detail.source.content.length>comparisonRecoveryLimit||draft.content.length>comparisonRecoveryLimit){
    throw new Error('A document changed or is unavailable. Reload before comparing.');
  }
  return {noteId:note.id,baseVersion:note.updated_at,base:{...draft},kind:'content',value:detail.source.content,
    comparisonSource:{id:detail.source.id,title:detail.source.title,version:detail.source.updated_at}};
}
