import React,{useEffect,useRef,useState} from 'react';
import {api,type Draft,type Note,type Proposal} from './workspace';
import {serverDraftPath,serverDraftPayload,type ServerDraftState} from './serverDraft';

export function ServerDraftDialog({note,draft,proposal,onRecover,onClose}:{note:Note;draft:Draft;proposal:Proposal|null;onRecover:(state:ServerDraftState)=>void;onClose:()=>void}){
  const dialog=useRef<HTMLDialogElement>(null),[state,setState]=useState<ServerDraftState|null>(null),[working,setWorking]=useState(true),[error,setError]=useState('');
  const path=serverDraftPath(note);
  useEffect(()=>{
    const node=dialog.current,controller=new AbortController();
    node?.showModal();
    api<ServerDraftState>(path,{signal:controller.signal}).then(data=>{if(!controller.signal.aborted)setState(data)}).catch(e=>{if(!controller.signal.aborted)setError(String(e))}).finally(()=>{if(!controller.signal.aborted)setWorking(false)});
    return()=>{controller.abort();if(node?.open)node.close()};
  },[path]);
  const payload=state?serverDraftPayload(note,draft,proposal,state.status==='none'?null:state.token):null;
  const close=()=>{if(!working)onClose()};
  async function mutate(method:'PUT'|'DELETE'){
    if(!state||working)return;
    const body=method==='PUT'?payload:state.status==='none'?null:{token:state.token,expected_updated_at:note.updated_at};
    if(!body)return;
    if(method==='PUT'&&state.status!=='none'&&!window.confirm('Replace the existing server recovery draft?'))return;
    if(method==='DELETE'&&!window.confirm('Delete the recovery copy from the server? The open comparison is not changed.'))return;
    setWorking(true);setError('');
    try{
      setState(await api<ServerDraftState>(path,{method,body:JSON.stringify(body)}));
    }catch(e){setError(String(e)+' Reopen this dialog to verify server state before retrying.');setState(null)}
    finally{setWorking(false)}
  }
  return <dialog ref={dialog} className="import-dialog" aria-label="Server draft recovery" onCancel={e=>{e.preventDefault();close()}}>
    <form onSubmit={e=>e.preventDefault()}>
      <h2>Server draft recovery</h2>
      <p>{note.title}</p>
      <p>Explicitly keep one comparison draft on the Notes server. It is not a saved document, is not sent to AI, and is available to the verified owner for up to 30 days. Save again to update it. Expired or stale copies can be deleted or replaced.</p>
      {working&&<p role="status">Working…</p>}
      {state&&<p role="status">{state.status==='none'?'No server recovery copy.':state.status==='ready'?'Recovery copy saved '+new Date(state.saved_at*1000).toLocaleString()+(state.incomplete?' · incomplete draft':''):state.status==='stale'?'Stored draft is for an older source version and cannot be recovered automatically.':'Stored recovery expired.'}</p>}
      {error&&<p role="alert" className="notice">{error}</p>}
      {state&&!payload&&<p className="import-hint">To save, open an edited comparison (up to 200,000 characters). Dedicated STE evidence proposals cannot be stored here.</p>}
      <div className="actions">
        <button type="button" className="primary" disabled={working||!payload} onClick={()=>void mutate('PUT')}>Save recovery draft</button>
        <button type="button" disabled={working||state?.status!=='ready'} onClick={()=>{if(state?.status==='ready')try{onRecover(state)}catch(e){setError(String(e))}}}>Recover draft</button>
        <button type="button" disabled={working||!state||state.status==='none'} onClick={()=>void mutate('DELETE')}>Delete server draft</button>
        <button type="button" disabled={working} onClick={close}>Close</button>
      </div>
    </form>
  </dialog>;
}
