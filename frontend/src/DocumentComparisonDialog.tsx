import React,{useEffect,useRef,useState} from 'react';
import {api,sectionPath,type Note,type Notebook,type Section} from './workspace';
import {candidatePath,comparisonDocumentPath,validateCandidatePage,type ComparisonCandidate,type ComparisonCandidates,type ComparisonDocument} from './documentComparison';

export function DocumentComparisonDialog({note,notebooks,sections,onCompare,onClose}:{note:Note;notebooks:Notebook[];sections:Section[];onCompare:(detail:ComparisonDocument,selected:ComparisonCandidate)=>void;onClose:()=>void}){
  const dialog=useRef<HTMLDialogElement>(null),controller=useRef<AbortController|null>(null);
  const [query,setQuery]=useState(''),[applied,setApplied]=useState(''),[rows,setRows]=useState<ComparisonCandidate[]>([]);
  const [selected,setSelected]=useState<number|null>(null),[next,setNext]=useState<number|null>(null),[busy,setBusy]=useState(true),[error,setError]=useState('');
  async function load(term:string,after=0){
    controller.current?.abort();
    const request=new AbortController();controller.current=request;
    setBusy(true);setError('');
    if(!after){setRows([]);setSelected(null);setNext(null);setApplied(term)}
    try{
      const page=await api<ComparisonCandidates>(candidatePath(note,term,after),{signal:request.signal});
      if(request.signal.aborted)return;
      validateCandidatePage(note,page,after);
      setRows(previous=>after?[...previous,...page.items]:page.items);setNext(page.next_after);
    }catch(e){if(!request.signal.aborted)setError(e instanceof Error?e.message:String(e))}
    finally{if(!request.signal.aborted)setBusy(false)}
  }
  useEffect(()=>{
    const node=dialog.current;node?.showModal();
    void load('');
    return()=>{controller.current?.abort();if(node?.open)node.close()};
  },[note.id,note.updated_at]);
  async function compare(e:React.FormEvent){
    e.preventDefault();
    const source=rows.find(r=>r.id===selected);
    if(busy||!source)return;
    const request=new AbortController();controller.current=request;setBusy(true);setError('');
    try{
      const data=await api<ComparisonDocument>(comparisonDocumentPath(note,source),{signal:request.signal});
      if(!request.signal.aborted)onCompare(data,source);
    }catch(e){if(!request.signal.aborted)setError(e instanceof Error?e.message:String(e))}
    finally{if(!request.signal.aborted)setBusy(false)}
  }
  function close(){controller.current?.abort();onClose()}
  return <dialog ref={dialog} className="import-dialog" aria-label="Compare documents" onCancel={e=>{e.preventDefault();close()}}>
    <form onSubmit={compare}>
      <h2>Compare documents</h2>
      <p>Destination: <strong>{note.title}</strong></p>
      <p>Choose another saved document as the source for the editable comparison draft. Neither document is changed until you apply and save the draft. Source attachments are not copied; check any attachment links.</p>
      <label>Find by title<input value={query} maxLength={200} onChange={e=>setQuery(e.target.value)} onKeyDown={e=>{if(e.key==='Enter'){e.preventDefault();if(!busy)void load(query.trim())}}}/></label>
      <button type="button" disabled={busy} onClick={()=>void load(query.trim())}>Find documents</button>
      <label>Source document<select aria-label="Source document" value={selected??''} disabled={busy||!rows.length} onChange={e=>setSelected(e.target.value?Number(e.target.value):null)}>
        <option value="">{busy&&!rows.length?'Loading documents…':'Choose a document'}</option>
        {rows.map(row=><option key={row.id} value={row.id}>#{row.id} · {row.title} · {[notebooks.find(n=>n.id===row.notebook_id)?.name||'Unassigned',...sectionPath(sections,row.section_id).map(s=>s.name)].join(' / ')}{row.archived?' · Archived':''}</option>)}
      </select></label>
      {next!==null&&<button type="button" disabled={busy} onClick={()=>void load(applied,next)}>Load more documents</button>}
      {!busy&&!rows.length&&!error&&<p>No matching documents.</p>}
      {error&&<p role="alert" className="notice">{error}</p>}
      <div className="actions"><button type="submit" className="primary" disabled={busy||selected===null}>Compare selected document</button><button type="button" onClick={close}>Cancel</button></div>
    </form>
  </dialog>;
}
