import React,{useEffect,useRef,useState} from 'react';
import {api,type Note} from './workspace';
import {historyPath,type RevisionList,type RevisionDetail,type RevisionSummary} from './history';

export function HistoryDialog({note,onCompare,onClose}:{note:Note;onCompare:(detail:RevisionDetail,id:number)=>void;onClose:()=>void}){
  const dialog=useRef<HTMLDialogElement>(null),controller=useRef<AbortController|null>(null);
  const [rows,setRows]=useState<RevisionSummary[]>([]),[selected,setSelected]=useState<number|null>(null);
  const [busy,setBusy]=useState(true),[error,setError]=useState('');
  useEffect(()=>{
    const el=dialog.current;
    el?.showModal();
    const request=new AbortController();controller.current=request;
    api<RevisionList>(historyPath(note),{signal:request.signal}).then(data=>{
      if(request.signal.aborted)return;
      if(data.note_id!==note.id||data.base_version!==note.updated_at||!Array.isArray(data.revisions))throw new Error('Document changed. Reload before comparing history.');
      setRows(data.revisions);
      setSelected(data.revisions[0]?.id??null);
    }).catch(e=>{if(!request.signal.aborted)setError(e instanceof Error?e.message:String(e))})
      .finally(()=>{if(!request.signal.aborted)setBusy(false)});
    return()=>{controller.current?.abort();if(el?.open)el.close()};
  },[note.id,note.updated_at]);
  async function compare(e:React.FormEvent){
    e.preventDefault();
    if(busy||selected===null)return;
    const id=selected,request=new AbortController();controller.current=request;
    setBusy(true);setError('');
    try{
      const detail=await api<RevisionDetail>(historyPath(note,id),{signal:request.signal});
      if(!request.signal.aborted)onCompare(detail,id);
    }catch(e){if(!request.signal.aborted)setError(e instanceof Error?e.message:String(e))}
    finally{if(!request.signal.aborted)setBusy(false)}
  }
  function close(){controller.current?.abort();onClose()}
  return <dialog ref={dialog} className="import-dialog" aria-label="Document history" onCancel={e=>{e.preventDefault();close()}}>
    <form onSubmit={compare}>
      <h2>Document history</h2>
      <p>{note.title}</p>
      <p>Compare the current saved body with one of the latest 100 saved snapshots. The draft can be edited or selectively recovered. Current title, location, tags and attachments stay unchanged.</p>
      <label>Saved revision<select aria-label="Saved revision" value={selected??''} disabled={busy||!rows.length} onChange={e=>setSelected(Number(e.target.value))}>
        {!rows.length&&<option value="">{busy?'Loading history…':'No saved revisions'}</option>}
        {rows.map(row=><option key={row.id} value={row.id}>#{row.id} · {row.created_at.replace('T',' ').slice(0,19)} UTC · {row.title}</option>)}
      </select></label>
      {error&&<p className="notice" role="alert">{error}</p>}
      {!busy&&!rows.length&&!error&&<p>No earlier snapshot is available for this document.</p>}
      <div className="actions"><button className="primary" type="submit" disabled={busy||selected===null}>Compare revision</button><button type="button" onClick={close}>Cancel</button></div>
    </form>
  </dialog>;
}
