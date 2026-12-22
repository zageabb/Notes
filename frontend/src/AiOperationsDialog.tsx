import React,{useEffect,useRef,useState} from 'react';
import {api,sectionPath,type NavigationNote,type Notebook,type Section} from './workspace';

type Location={notebook_id:number;section_id:number|null;path:{id:number;name:string}[]};
type Source={id:number;title:string;content:string;updated_at:string;location:Location};
type SectionSource={root:Section;location:Location;sections:Section[];documents:{id:number;title:string;section_id:number;archived:boolean;deleted_at:string|null}[]};
type Operation={action:'create'|'update'|'merge'|'split'|'section_create'|'section_update';note_id?:number;section_id?:number;source_ids?:number[];name?:string;title?:string;content?:string;move?:true};
type Result={action:Operation['action'];note_id?:number;section_id?:number;title:string;revision_id?:number;affected_documents?:number[];before_location?:Location;location?:Location;recovery?:{note_id:number;revision_id:number}[];undo_revision_id?:number};
type Plan={id:string;digest:string;status:string;created_at:string;expires_at:string;result:Result[];can_undo?:boolean;plan?:{snapshot:{sources:Record<string,Source>;destination:Location|null;sections?:Record<string,SectionSource>};operations:Operation[]}};
const endpoint='api/v3/ai/plans';
const path=(loc:Location|null)=>loc?.path.map(p=>p.name).join(' / ')??'No destination';

export function AiOperationsDialog({documents,notebooks,sections,currentId,onClose,onApplied}:{documents:NavigationNote[];notebooks:Notebook[];sections:Section[];currentId:number|null;onClose:()=>void;onApplied:(ids:number[])=>Promise<void>}){
 const dialog=useRef<HTMLDialogElement>(null);
 const [selected,setSelected]=useState<number[]>(currentId!==null&&documents.some(n=>n.id===currentId)?[currentId]:[]);
 const [selectedSections,setSelectedSections]=useState<number[]>([]);
 const [filter,setFilter]=useState(''),[target,setTarget]=useState(''),[instruction,setInstruction]=useState('');
 const [send,setSend]=useState(false),[approve,setApprove]=useState(false),[busy,setBusy]=useState(false),[error,setError]=useState('');
 const [plan,setPlan]=useState<Plan|null>(null),[history,setHistory]=useState<Plan[]>([]);
 async function loadHistory(){try{setHistory((await api<{plans:Plan[]}>(endpoint)).plans)}catch(e){setError(String(e))}}
 useEffect(()=>{dialog.current?.showModal();void loadHistory()},[]);
 function toggle(id:number){setSelected(prev=>prev.includes(id)?prev.filter(x=>x!==id):prev.length<12?[...prev,id]:prev);setSend(false)}
 function reset(){setPlan(null);setApprove(false);setSend(false);setError('')}
 async function generate(){
  if(!send)return;setBusy(true);setError('');setApprove(false);
  try{
   let destination:null|{notebook_id:number;section_id:number|null}=null;
   if(target){const [n,s]=target.split(':');destination={notebook_id:Number(n),section_id:s?Number(s):null}}
   setPlan(await api<Plan>(endpoint,{method:'POST',body:JSON.stringify({note_ids:selected,section_ids:selectedSections,destination,instruction,confirm_send:true})}));setSend(false);await loadHistory();
  }catch(e){setError(String(e))}finally{setBusy(false)}
 }
 async function reopen(id:string){
  setBusy(true);setError('');setApprove(false);
  try{setPlan(await api<Plan>(endpoint+'/'+id))}catch(e){setError(String(e))}finally{setBusy(false)}
 }
 async function apply(undo=false){
  if(!plan||!approve)return;setBusy(true);setError('');
  try{const result=await api<Plan>(endpoint+'/'+plan.id+(undo?'/undo':'/apply'),{method:'POST',body:JSON.stringify({digest:plan.digest,confirm:true})});setPlan(result);setApprove(false);await onApplied(result.result.flatMap(r=>r.note_id===undefined?r.affected_documents??[]:[r.note_id]));await loadHistory()}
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
   <p>Select up to twelve saved documents or eight non-overlapping section trees. Merge and split create new documents and retain originals; attachment files are not copied. Section moves include all descendants, archived documents and Trash. Deletion is not available.</p>
   <div className="ai-operation-input">
    <section><h3>Source documents ({selected.length}/12)</h3><input aria-label="Filter source documents" value={filter} onChange={e=>setFilter(e.target.value)} placeholder="Filter by title"/>
     <div className="ai-source-list">{visible.map(n=><label className="knowledge-check" key={n.id}><input type="checkbox" checked={selected.includes(n.id)} disabled={busy||!selected.includes(n.id)&&selected.length>=12} onChange={()=>toggle(n.id)}/>{n.title} · {notebooks.find(b=>b.id===n.notebook_id)?.name??'Unassigned'}</label>)}</div>
     <h3>Source sections ({selectedSections.length}/8)</h3><div className="ai-source-list">{sections.map(s=><label className="knowledge-check" key={s.id}><input type="checkbox" checked={selectedSections.includes(s.id)} disabled={busy||!selectedSections.includes(s.id)&&selectedSections.length>=8} onChange={()=>{setSelectedSections(prev=>prev.includes(s.id)?prev.filter(x=>x!==s.id):[...prev,s.id]);setSend(false)}}/>{notebooks.find(n=>n.id===s.notebook_id)?.name} / {sectionPath(sections,s.id).map(p=>p.name).join(' / ')}</label>)}</div>
    </section>
    <section><label>Destination for created or moved documents and sections<select aria-label="Operation destination" value={target} disabled={busy} onChange={e=>{setTarget(e.target.value);setSend(false)}}><option value="">No destination (rewrite or rename only)</option>{notebooks.map(n=><optgroup key={n.id} label={n.name}><option value={n.id+':'}>{n.name} / root</option>{sections.filter(s=>s.notebook_id===n.id).map(s=><option key={s.id} value={n.id+':'+s.id}>{n.name} / {sectionPath(sections,s.id).map(p=>p.name).join(' / ')}</option>)}</optgroup>)}</select></label>
    <label>Instructions<textarea aria-label="Operation instructions" rows={5} maxLength={4000} value={instruction} disabled={busy} onChange={e=>{setInstruction(e.target.value);setSend(false)}} placeholder="Describe the changes to propose…"/></label>
    <label className="knowledge-check"><input type="checkbox" checked={send} disabled={busy} onChange={e=>setSend(e.target.checked)}/>I approve sending the selected saved document bodies, selected section tree structure and document titles/status (including archived/Trash), destination and instructions to the configured AI.</label>
    <button className="primary" disabled={busy||!send||!instruction.trim()||(!selected.length&&!selectedSections.length&&!target)} onClick={()=>void generate()}>Generate operation plan</button></section>
   </div>
  </>}
  {plan&&<>
   <h3>Plan · {plan.status}</h3>
   <p>Expires {new Date(plan.expires_at).toLocaleString()} · <small>SHA-256 {plan.digest}</small></p>
   {plan.plan&&plan.status==='pending'&&<>
    <p>Proposed changes are not saved. Review every operation and the selected destination. Applying commits all changes in one database transaction.</p>
    <div className="ai-plan-list">{plan.plan.operations.map((op,i)=>{
      const before=op.note_id?plan.plan!.snapshot.sources[String(op.note_id)]:undefined;
      const tree=op.section_id?plan.plan!.snapshot.sections?.[String(op.section_id)]:undefined;
      const dest=op.action!=='update'&&op.action!=='section_update'||op.move?plan.plan!.snapshot.destination:before?.location??tree?.location??null;
      if(op.action.startsWith('section_'))return <article key={i} className="ai-plan-item"><h4>{i+1}. {op.action==='section_create'?'Create section':'Update section'} · {op.name??tree?.root.name}</h4>{tree&&<p>From: {path(tree.location)}</p>}<p>{op.move||!tree?'Destination parent: '+path(dest):'Rename in place'}</p>{tree&&<details open><summary>{tree.sections.length} sections · {tree.documents.length} affected documents</summary><ul>{tree.sections.map(s=><li key={s.id}>Section: {s.name} (#{s.id}, parent #{s.parent_id??'root'})</li>)}{tree.documents.map(n=><li key={'n'+n.id}>{n.title} (document #{n.id}, section #{n.section_id}){n.deleted_at?' · Trash':n.archived?' · Archived':''}</li>)}</ul></details>}</article>;
      
      return <article key={i} className="ai-plan-item"><h4>{i+1}. {op.action==='create'?'Create':op.action==='merge'?'Merge into new document':op.action==='split'?'Split into new document':'Update'} · {op.title??before?.title}</h4>
       {op.source_ids&&<p>Originals retained: {op.source_ids.map(id=>plan.plan!.snapshot.sources[String(id)].title).join(', ')}</p>}{before&&<p>From: {path(before.location)} / {before.title}</p>}<p>To: {path(dest)} / {op.title??before?.title}</p>
       {op.content!==undefined&&<div className="ai-content-compare">{before&&<div><strong>Original Markdown</strong><pre>{before.content}</pre></div>}<div><strong>Proposed Markdown</strong><pre>{op.content}</pre></div></div>}
       {op.action==='update'&&op.content===undefined&&<p>Body unchanged.</p>}
      </article>
    })}</div>
    <label className="knowledge-check"><input type="checkbox" checked={approve} disabled={busy} onChange={e=>setApprove(e.target.checked)}/>I reviewed all operations and approve applying this exact plan to the library.</label>
    <div className="actions"><button className="primary" disabled={busy||!approve} onClick={()=>void apply()}>Apply approved plan</button><button disabled={busy} onClick={()=>void discard()}>Discard plan</button><button disabled={busy} onClick={reset}>Back to planning</button></div>
   </>}
   {(plan.status==='applied'||plan.status==='undone')&&<section><h4>{plan.status==='undone'?'Undone changes':'Applied changes'}</h4><ul>{plan.result.map((r,i)=><li key={i}>{r.action.replace('_',' ')} · {r.title} · {r.note_id!==undefined?'document '+r.note_id:'section '+r.section_id}{r.revision_id?' · recovery revision '+r.revision_id:''}{r.undo_revision_id?' · undo recovery revision '+r.undo_revision_id:''}{r.before_location&&<div>Previous: {path(r.before_location)}</div>}{r.location&&<div>Result: {path(r.location)}</div>}{!!r.recovery?.length&&<details><summary>{r.recovery.length} document recovery revisions</summary>{r.recovery.map(d=><div key={d.note_id}>Document {d.note_id} · revision {d.revision_id}</div>)}</details>}</li>)}</ul>
    {plan.can_undo?<><p>Undo restores updated documents to their prior revision and moves newly created documents to Trash. It is blocked if any affected document or location has since changed.</p><label className="knowledge-check"><input type="checkbox" checked={approve} disabled={busy} onChange={e=>setApprove(e.target.checked)}/>I approve undoing this entire batch.</label><button disabled={busy||!approve} onClick={()=>void apply(true)}>Undo approved batch</button></>:plan.status==='applied'?<p>Use the recovery revisions and previous paths to reverse changes manually. Section batches and older plans do not support automatic undo.</p>:null}
    <button onClick={reset}>New plan</button></section>}
   {plan.status!=='pending'&&plan.status!=='applied'&&plan.status!=='undone'&&<button onClick={reset}>New plan</button>}
  </>}
  <details><summary>Recent operation plans ({history.length})</summary><div className="ai-plan-history">{history.map(p=><button key={p.id} disabled={busy} onClick={()=>void reopen(p.id)}>{p.status} · {new Date(p.created_at).toLocaleString()} · {p.id.slice(0,8)}</button>)}</div></details>
 </dialog>
}
