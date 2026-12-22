import React,{useEffect,useRef,useState} from 'react';
import {api,sectionPath,type NavigationNote,type Notebook,type Section} from './workspace';

type Location={notebook_id:number;section_id:number|null;path:{id:number;name:string}[]};
type Source={id:number;title:string;content:string;updated_at:string;location:Location};
type Operation={action:'create'|'update';note_id?:number;title?:string;content?:string;move?:true};
type Result={action:'create'|'update';note_id:number;title:string;revision_id?:number};
type Plan={id:string;digest:string;status:string;created_at:string;expires_at:string;result:Result[];plan?:{snapshot:{sources:Record<string,Source>;destination:Location|null};operations:Operation[]}};
const endpoint='api/v3/ai/plans';
const path=(loc:Location|null)=>loc?.path.map(p=>p.name).join(' / ')??'No destination';

export function AiOperationsDialog({documents,notebooks,sections,currentId,onClose,onApplied}:{documents:NavigationNote[];notebooks:Notebook[];sections:Section[];currentId:number|null;onClose:()=>void;onApplied:(ids:number[])=>Promise<void>}){
 const dialog=useRef<HTMLDialogElement>(null);
 const [selected,setSelected]=useState<number[]>(currentId!==null&&documents.some(n=>n.id===currentId)?[currentId]:[]);
 const [filter,setFilter]=useState(''),[target,setTarget]=useState(''),[instruction,setInstruction]=useState('');
 const [send,setSend]=useState(false),[approve,setApprove]=useState(false),[busy,setBusy]=useState(false),[error,setError]=useState('');
 const [plan,setPlan]=useState<Plan|null>(null),[history,setHistory]=useState<Plan[]>([]);
 async function loadHistory(){try{setHistory((await api<{plans:Plan[]}>(endpoint)).plans)}catch(e){setError(String(e))}}
 useEffect(()=>{dialog.current?.showModal();void loadHistory()},[]);
 function toggle(id:number){setSelected(prev=>prev.includes(id)?prev.filter(x=>x!==id):prev.length<8?[...prev,id]:prev);setSend(false)}
 function reset(){setPlan(null);setApprove(false);setSend(false);setError('')}
 async function generate(){
  if(!send)return;setBusy(true);setError('');setApprove(false);
  try{
   let destination:null|{notebook_id:number;section_id:number|null}=null;
   if(target){const [n,s]=target.split(':');destination={notebook_id:Number(n),section_id:s?Number(s):null}}
   setPlan(await api<Plan>(endpoint,{method:'POST',body:JSON.stringify({note_ids:selected,destination,instruction,confirm_send:true})}));setSend(false);await loadHistory();
  }catch(e){setError(String(e))}finally{setBusy(false)}
 }
 async function reopen(id:string){
  setBusy(true);setError('');setApprove(false);
  try{setPlan(await api<Plan>(endpoint+'/'+id))}catch(e){setError(String(e))}finally{setBusy(false)}
 }
 async function apply(){
  if(!plan||!approve)return;setBusy(true);setError('');
  try{const result=await api<Plan>(endpoint+'/'+plan.id+'/apply',{method:'POST',body:JSON.stringify({digest:plan.digest,confirm:true})});setPlan(result);setApprove(false);await onApplied(result.result.map(r=>r.note_id));await loadHistory()}
  catch(e){setError(String(e));setApprove(false)}finally{setBusy(false)}
 }
 async function discard(){
  if(!plan)return;setBusy(true);setError('');
  try{setPlan(await api<Plan>(endpoint+'/'+plan.id+'/discard',{method:'POST',body:'{}'}));setApprove(false);await loadHistory()}catch(e){setError(String(e))}finally{setBusy(false)}
 }
 const visible=documents.filter(n=>n.title.toLocaleLowerCase().includes(filter.toLocaleLowerCase()));
 return <dialog ref={dialog} className="import-dialog ai-operations-dialog" aria-label="AI document operations" onCancel={e=>{e.preventDefault();if(!busy)onClose()}}>
  <div className="sidebar-head"><h2>AI document operations</h2><button onClick={onClose} disabled={busy}>Close</button></div>
  {error&&<p role="alert">{error}</p>}{busy&&<p role="status">Working…</p>}
  {!plan&&<>
   <p>Select up to eight saved documents. The assistant can propose creating, rewriting, renaming and moving documents in one batch. Sections and deletion are not available in this phase.</p>
   <div className="ai-operation-input">
    <section><h3>Source documents ({selected.length}/8)</h3><input aria-label="Filter source documents" value={filter} onChange={e=>setFilter(e.target.value)} placeholder="Filter by title"/>
     <div className="ai-source-list">{visible.map(n=><label className="knowledge-check" key={n.id}><input type="checkbox" checked={selected.includes(n.id)} disabled={busy||!selected.includes(n.id)&&selected.length>=8} onChange={()=>toggle(n.id)}/>{n.title} · {notebooks.find(b=>b.id===n.notebook_id)?.name??'Unassigned'}</label>)}</div>
    </section>
    <section><label>Destination for created or moved documents<select aria-label="Operation destination" value={target} disabled={busy} onChange={e=>{setTarget(e.target.value);setSend(false)}}><option value="">No destination (rewrite or rename only)</option>{notebooks.map(n=><optgroup key={n.id} label={n.name}><option value={n.id+':'}>{n.name} / root</option>{sections.filter(s=>s.notebook_id===n.id).map(s=><option key={s.id} value={n.id+':'+s.id}>{n.name} / {sectionPath(sections,s.id).map(p=>p.name).join(' / ')}</option>)}</optgroup>)}</select></label>
    <label>Instructions<textarea aria-label="Operation instructions" rows={5} maxLength={4000} value={instruction} disabled={busy} onChange={e=>{setInstruction(e.target.value);setSend(false)}} placeholder="Describe the changes to propose…"/></label>
    <label className="knowledge-check"><input type="checkbox" checked={send} disabled={busy} onChange={e=>setSend(e.target.checked)}/>I approve sending the selected saved document bodies, destination and instructions to the configured AI.</label>
    <button className="primary" disabled={busy||!send||!instruction.trim()||(!selected.length&&!target)} onClick={()=>void generate()}>Generate operation plan</button></section>
   </div>
  </>}
  {plan&&<>
   <h3>Plan · {plan.status}</h3>
   <p>Expires {new Date(plan.expires_at).toLocaleString()} · <small>SHA-256 {plan.digest}</small></p>
   {plan.plan&&plan.status==='pending'&&<>
    <p>Proposed changes are not saved. Review every operation and the selected destination. Applying commits all changes in one database transaction.</p>
    <div className="ai-plan-list">{plan.plan.operations.map((op,i)=>{
      const before=op.note_id?plan.plan!.snapshot.sources[String(op.note_id)]:undefined;
      const dest=op.action==='create'||op.move?plan.plan!.snapshot.destination:before?.location??null;
      return <article key={i} className="ai-plan-item"><h4>{i+1}. {op.action==='create'?'Create':'Update'} · {op.title??before?.title}</h4>
       {before&&<p>From: {path(before.location)} / {before.title}</p>}<p>To: {path(dest)} / {op.title??before?.title}</p>
       {op.content!==undefined&&<div className="ai-content-compare">{before&&<div><strong>Original Markdown</strong><pre>{before.content}</pre></div>}<div><strong>Proposed Markdown</strong><pre>{op.content}</pre></div></div>}
       {op.action==='update'&&op.content===undefined&&<p>Body unchanged.</p>}
      </article>
    })}</div>
    <label className="knowledge-check"><input type="checkbox" checked={approve} disabled={busy} onChange={e=>setApprove(e.target.checked)}/>I reviewed all operations and approve applying this exact plan to the library.</label>
    <div className="actions"><button className="primary" disabled={busy||!approve} onClick={()=>void apply()}>Apply approved plan</button><button disabled={busy} onClick={()=>void discard()}>Discard plan</button><button disabled={busy} onClick={reset}>Back to planning</button></div>
   </>}
   {plan.status==='applied'&&<section><h4>Applied changes</h4><ul>{plan.result.map(r=><li key={r.note_id}>{r.action==='create'?'Created':'Updated'} {r.title} · document {r.note_id}{r.revision_id?' · recovery revision '+r.revision_id:''}</li>)}</ul><p>Existing documents have a recovery revision. Newly created documents can be moved to Trash if not required.</p><button onClick={reset}>New plan</button></section>}
   {plan.status!=='pending'&&plan.status!=='applied'&&<button onClick={reset}>New plan</button>}
  </>}
  <details><summary>Recent operation plans ({history.length})</summary><div className="ai-plan-history">{history.map(p=><button key={p.id} disabled={busy} onClick={()=>void reopen(p.id)}>{p.status} · {new Date(p.created_at).toLocaleString()} · {p.id.slice(0,8)}</button>)}</div></details>
 </dialog>
}
