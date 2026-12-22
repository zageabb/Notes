import React,{useEffect,useRef,useState} from 'react';
import {ScriptLibrary,type SavedRef} from './ScriptLibrary';
import {api,url,sectionPath,type NavigationNote,type Notebook,type Section} from './workspace';

type Location={notebook_id:number;section_id:number|null;path:{id:number;name:string}[]};
type Source={id:number;title:string;content:string;updated_at:string;location:Location};
type SectionSource={root:Section;location:Location;sections:Section[];documents:{id:number;title:string;section_id:number;archived:boolean;deleted_at:string|null}[]};
type Operation={action:'create'|'update'|'merge'|'split'|'section_create'|'section_update'|'attach';filename?:string;data_base64?:string;size_bytes?:number;sha256?:string;note_id?:number;output_index?:number;section_id?:number;source_ids?:number[];name?:string;title?:string;content?:string;move?:true};
type Origin={kind:"script";runtime:string;script_sha256:string;image?:string;script_id?:number;script_version?:number};
type Result={attachment_id?:number;filename?:string;size_bytes?:number;sha256?:string;origin?:Origin;action:Operation['action'];note_id?:number;section_id?:number;title:string;revision_id?:number;affected_documents?:number[];before_location?:Location;location?:Location;recovery?:{note_id:number;revision_id:number}[];undo_revision_id?:number};
type Plan={id:string;digest:string;status:string;created_at:string;expires_at:string;result:Result[];can_undo?:boolean;cleanup_pending?:boolean;plan?:{snapshot:{sources:Record<string,Source>;destination:Location|null;sections?:Record<string,SectionSource>};operations:Operation[];origin?:Origin}};
const endpoint='api/v3/ai/plans';
function fileBytes(encoded:string){return Uint8Array.from(atob(encoded),c=>c.charCodeAt(0))}
function downloadGenerated(op:Operation){
 if(!op.data_base64||!op.filename)return;
 const objectUrl=URL.createObjectURL(new Blob([fileBytes(op.data_base64)],{type:'application/octet-stream'}));
 const link=document.createElement('a');link.href=objectUrl;link.download=op.filename;link.click();setTimeout(()=>URL.revokeObjectURL(objectUrl),1000);
}
const path=(loc:Location|null)=>loc?.path.map(p=>p.name).join(' / ')??'No destination';

export function AiOperationsDialog({scriptMode=false,documents,notebooks,sections,currentId,onClose,onApplied}:{scriptMode?:boolean;documents:NavigationNote[];notebooks:Notebook[];sections:Section[];currentId:number|null;onClose:()=>void;onApplied:(ids:number[])=>Promise<void>}){
 const dialog=useRef<HTMLDialogElement>(null),fileInput=useRef<HTMLInputElement>(null);
 const heading=scriptMode?'Python Script Studio':'AI document operations';
 const [script,setScript]=useState('for doc in documents:\n    body = doc["content"].replace("OLD", "NEW")\n    if body != doc["content"]:\n        update(doc["id"], content=body)\n');
 const [draftInstruction,setDraftInstruction]=useState('');
 const [savedRef,setSavedRef]=useState<SavedRef|null>(null);
 const [runner,setRunner]=useState<{configured:boolean;image:string|null;runtime:string}|null>(null),[runtime,setRuntime]=useState<'bounded'|'isolated'>('bounded');
 function changeScript(value:string){setScript(value);setSavedRef(null);setSend(false)}
 async function loadScript(file:File|undefined){
  if(!file)return;
  try{if(!file.name.toLowerCase().endsWith('.py')||file.size>48000)throw Error('Choose a .py file up to 48 KB.');const source=new TextDecoder('utf-8',{fatal:true}).decode(await file.arrayBuffer());if(source.length>12000)throw Error('Script exceeds 12,000 characters.');changeScript(source);setError('')}
  catch(e){setError(String(e))}finally{if(fileInput.current)fileInput.current.value=''}
 }
 function downloadScript(){const url=URL.createObjectURL(new Blob([script],{type:'text/x-python;charset=utf-8'}));const link=document.createElement('a');link.href=url;link.download='notes-script.py';link.click();setTimeout(()=>URL.revokeObjectURL(url),1000)}
 async function draftScript(){
  setBusy(true);setError('');setSend(false);
  try{const value=await api<{script:string}>('api/v3/scripts/draft',{method:'POST',body:JSON.stringify({instruction:draftInstruction,confirm_send:true})});changeScript(value.script)}
  catch(e){setError(String(e))}finally{setBusy(false)}
 }

 const [selected,setSelected]=useState<number[]>(currentId!==null&&documents.some(n=>n.id===currentId)?[currentId]:[]);
 const [selectedSections,setSelectedSections]=useState<number[]>([]);
 const [filter,setFilter]=useState(''),[target,setTarget]=useState(''),[instruction,setInstruction]=useState('');
 const [send,setSend]=useState(false),[approve,setApprove]=useState(false),[busy,setBusy]=useState(false),[error,setError]=useState('');
 const [plan,setPlan]=useState<Plan|null>(null),[history,setHistory]=useState<Plan[]>([]);
 async function loadHistory(){try{setHistory((await api<{plans:Plan[]}>(endpoint)).plans)}catch(e){setError(String(e))}}
 useEffect(()=>{dialog.current?.showModal();void loadHistory();if(scriptMode)void api<{configured:boolean;image:string|null;runtime:string}>('api/v3/scripts/isolated/status').then(setRunner).catch(()=>setRunner(null))},[]);
 function toggle(id:number){setSelected(prev=>prev.includes(id)?prev.filter(x=>x!==id):prev.length<12?[...prev,id]:prev);setSend(false)}
 function reset(){setPlan(null);setApprove(false);setSend(false);setError('')}
 async function generate(){
  if(!send)return;setBusy(true);setError('');setApprove(false);
  try{
   let destination:null|{notebook_id:number;section_id:number|null}=null;
   if(target){const [n,s]=target.split(':');destination={notebook_id:Number(n),section_id:s?Number(s):null}}
   setPlan(await api<Plan>(scriptMode?(runtime==='isolated'?'api/v3/scripts/isolated/preview':'api/v3/scripts/preview'):endpoint,{method:'POST',body:JSON.stringify(scriptMode?{note_ids:selected,destination,script,confirm_preview:true,...(savedRef?{saved_script:savedRef}:{})}:{note_ids:selected,section_ids:selectedSections,destination,instruction,confirm_send:true})}));setSend(false);await loadHistory();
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
 return <dialog ref={dialog} className="import-dialog ai-operations-dialog" aria-label={heading} onCancel={e=>{e.preventDefault();if(!busy)onClose()}}>
  <div className="sidebar-head"><h2>{heading}</h2><button onClick={onClose} disabled={busy}>Close</button></div>
  {error&&<p role="alert">{error}</p>}{busy&&<p role="status">Working…</p>}
  {!plan&&<>
   {scriptMode?<p>Transform selected saved Markdown using the document SDK. Preview is local; no document changes are saved until you approve the exact plan.</p>:<p>Select up to twelve saved documents or eight non-overlapping section trees. Merge and split create new documents and retain originals; attachment files are not copied. Section moves include all descendants, archived documents and Trash. Deletion is not available.</p>}
   <div className="ai-operation-input">
    <section><h3>Source documents ({selected.length}/12)</h3><input aria-label="Filter source documents" value={filter} onChange={e=>setFilter(e.target.value)} placeholder="Filter by title"/>
     <div className="ai-source-list">{visible.map(n=><label className="knowledge-check" key={n.id}><input type="checkbox" checked={selected.includes(n.id)} disabled={busy||!selected.includes(n.id)&&selected.length>=12} onChange={()=>toggle(n.id)}/>{n.title} · {notebooks.find(b=>b.id===n.notebook_id)?.name??'Unassigned'}</label>)}</div>
     {!scriptMode&&<><h3>Source sections ({selectedSections.length}/8)</h3><div className="ai-source-list">{sections.map(s=><label className="knowledge-check" key={s.id}><input type="checkbox" checked={selectedSections.includes(s.id)} disabled={busy||!selectedSections.includes(s.id)&&selectedSections.length>=8} onChange={()=>{setSelectedSections(prev=>prev.includes(s.id)?prev.filter(x=>x!==s.id):[...prev,s.id]);setSend(false)}}/>{notebooks.find(n=>n.id===s.notebook_id)?.name} / {sectionPath(sections,s.id).map(p=>p.name).join(' / ')}</label>)}</div></>}
    </section>
    <section><label>Destination for created or moved documents and sections<select aria-label="Operation destination" value={target} disabled={busy} onChange={e=>{setTarget(e.target.value);setSend(false)}}><option value="">No destination (rewrite or rename only)</option>{notebooks.map(n=><optgroup key={n.id} label={n.name}><option value={n.id+':'}>{n.name} / root</option>{sections.filter(s=>s.notebook_id===n.id).map(s=><option key={s.id} value={n.id+':'+s.id}>{n.name} / {sectionPath(sections,s.id).map(p=>p.name).join(' / ')}</option>)}</optgroup>)}</select></label>
    {scriptMode?<><label>Execution runtime<select aria-label="Execution runtime" value={runtime} disabled={busy} onChange={e=>{setRuntime(e.target.value as 'bounded'|'isolated');setSavedRef(null);setSend(false)}}><option value="bounded">Bounded Python (default)</option><option value="isolated" disabled={!runner?.configured}>Isolated Python — {runner?.configured?'configured':'not enabled'}</option></select></label>
    {runtime==='isolated'?<p>General-purpose Python runs in the selected local container image, with imports available from that image, no network, and temporary scratch files only. Runtime checks must pass on every preview. Image: <small>{runner?.image}</small></p>:<p>Bounded Python requires no container. Imports, files and networking are unavailable. {!runner?.configured&&'Isolated execution requires administrator setup.'}</p>}
    <div className="actions"><button disabled={busy} onClick={()=>fileInput.current?.click()}>Open .py</button><input ref={fileInput} type="file" accept=".py" hidden onChange={e=>void loadScript(e.target.files?.[0])}/><button disabled={busy||!script} onClick={downloadScript}>Save .py</button><button disabled={busy} onClick={()=>changeScript('create("New document", "# Heading\n\nContent")'.replace(/\n/g,'\\n'))}>Create example</button></div>
    <ScriptLibrary source={script} runtime={runtime} busy={busy} setBusy={setBusy} onLoad={(source,mode,ref)=>{setScript(source);setRuntime(mode);setSavedRef(ref);setSend(false)}}/>
    {savedRef&&<p>Saved script #{savedRef.id} · version {savedRef.version}. Editing detaches the saved version until saved again.</p>}
    <label>Python script<textarea className="script-source" spellCheck={false} aria-label="Python script" rows={12} maxLength={12000} value={script} disabled={busy} onChange={e=>changeScript(e.target.value)}/></label>
    <details><summary>Document SDK</summary><p><code>documents</code> contains only selected documents with <code>id</code>, <code>title</code>, <code>content</code>. Use <code>create(title, content)</code> or <code>update(id, title=..., content=..., move=True)</code>. Select a destination for creation or movement. One update per document, maximum 20 operations.</p>{runtime==='isolated'?<p>General Python plus <code>merge(source_ids, title, content)</code> and <code>split(source_id, title, content)</code> for non-destructive outputs. Each split requires at least two outputs. Use <code>attach(note_id, filename, data)</code> for selected documents, or <code>output = create(title, content)</code> followed by <code>attach(output, filename, data)</code> for a new document. Merge and split also return output references. Up to four files, 128 KiB each and 256 KiB total. Review files before applying. Temporary files not explicitly returned are discarded.</p>:<p>Supports assignments, for loops, if, simple f-strings, slicing, len, str, and text replace, strip, split, splitlines, join, case conversion, startswith and endswith. No imports, arbitrary Python execution or external packages.</p>}</details>
    <details><summary>Draft script with AI (optional)</summary><label>Script instructions<textarea rows={3} maxLength={4000} value={draftInstruction} disabled={busy} onChange={e=>setDraftInstruction(e.target.value)}/></label><button disabled={busy||!draftInstruction.trim()} onClick={()=>void draftScript()}>Send instructions to AI and replace script</button><p>AI drafting currently targets the bounded SDK (also compatible with isolated Python). Only the instructions and SDK description are sent. Review the draft before previewing.</p></details>
    <label className="knowledge-check"><input type="checkbox" checked={send} disabled={busy} onChange={e=>setSend(e.target.checked)}/>{runtime==='isolated'?'I approve executing this general-purpose Python script in the configured isolated container using the selected saved documents to generate a preview.':'I approve running this script locally against the selected saved documents to generate a preview.'}</label>
    <button className="primary" disabled={busy||!send||!script.trim()||(runtime==='isolated'&&!runner?.configured)||(!selected.length&&!target)} onClick={()=>void generate()}>Run script preview</button></>:<>
    <label>Instructions<textarea aria-label="Operation instructions" rows={5} maxLength={4000} value={instruction} disabled={busy} onChange={e=>{setInstruction(e.target.value);setSend(false)}} placeholder="Describe the changes to propose…"/></label>
    <label className="knowledge-check"><input type="checkbox" checked={send} disabled={busy} onChange={e=>setSend(e.target.checked)}/>I approve sending the selected saved document bodies, selected section tree structure and document titles/status (including archived/Trash), destination and instructions to the configured AI.</label>
    <button className="primary" disabled={busy||!send||!instruction.trim()||(!selected.length&&!selectedSections.length&&!target)} onClick={()=>void generate()}>Generate operation plan</button></>}</section>
   </div>
  </>}
  {plan&&<>
   <h3>Plan · {plan.status}</h3>{(plan.plan?.origin??plan.result[0]?.origin)&&<p>Script provenance · <small>{(plan.plan?.origin??plan.result[0]?.origin)?.runtime} · SHA-256 {(plan.plan?.origin??plan.result[0]?.origin)?.script_sha256}{(plan.plan?.origin??plan.result[0]?.origin)?.script_id&&<> · saved script #{(plan.plan?.origin??plan.result[0]?.origin)?.script_id} v{(plan.plan?.origin??plan.result[0]?.origin)?.script_version}</>}{(plan.plan?.origin??plan.result[0]?.origin)?.image&&<> · image {(plan.plan?.origin??plan.result[0]?.origin)?.image}</>}</small></p>}
   <p>Expires {new Date(plan.expires_at).toLocaleString()} · <small>SHA-256 {plan.digest}</small></p>
   {plan.plan&&plan.status==='pending'&&<>
    <p>Proposed changes are not saved. Review every operation and the selected destination. Applying commits all document and attachment records in one database transaction.</p>
    <div className="ai-plan-list">{plan.plan.operations.map((op,i)=>{
      const before=op.note_id?plan.plan!.snapshot.sources[String(op.note_id)]:undefined;
      const tree=op.section_id?plan.plan!.snapshot.sections?.[String(op.section_id)]:undefined;
      const dest=op.action!=='update'&&op.action!=='section_update'||op.move?plan.plan!.snapshot.destination:before?.location??tree?.location??null;
      if(op.action==='attach'){const output=op.output_index!==undefined?plan.plan!.operations[op.output_index]:undefined;const update=plan.plan!.operations.find(o=>o.action==='update'&&o.note_id===op.note_id);return <article key={i} className="ai-plan-item">
       <h4>{i+1}. Attach file · {op.filename}</h4><p>To: {path(output||update?.move?plan.plan!.snapshot.destination:before?.location??null)} / {output?.title??update?.title??before?.title} · {output?'New document (operation '+(op.output_index!+1)+')':'document #'+op.note_id}</p>
       <p>{op.size_bytes} bytes · SHA-256 <small>{op.sha256}</small></p>
       {/\.(txt|md|csv|json|log)$/i.test(op.filename??'')&&op.data_base64&&<details><summary>Review file text</summary><pre>{new TextDecoder().decode(fileBytes(op.data_base64))}</pre></details>}
       <button disabled={busy} onClick={()=>downloadGenerated(op)}>Download file for review</button>
       <p>Generated files are untrusted. Check the contents before opening or attaching them.</p>
      </article>;}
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
   {(plan.status==='applied'||plan.status==='undone')&&<section><h4>{plan.status==='undone'?'Undone changes':'Applied changes'}</h4><ul>{plan.result.map((r,i)=><li key={i}>{r.action.replace('_',' ')} · {r.title} · {r.note_id!==undefined?'document '+r.note_id:'section '+r.section_id}{r.attachment_id&&<div>{plan.status==='applied'?<a href={url(endpoint+'/'+plan.id+'/files/'+i)} download={r.filename}>{r.filename}</a>:<span>{r.filename} (detached)</span>} · {r.size_bytes} bytes · attachment #{r.attachment_id} · SHA-256 <small>{r.sha256}</small></div>}{r.revision_id?' · recovery revision '+r.revision_id:''}{r.undo_revision_id?' · undo recovery revision '+r.undo_revision_id:''}{r.before_location&&<div>Previous: {path(r.before_location)}</div>}{r.location&&<div>Result: {path(r.location)}</div>}{!!r.recovery?.length&&<details><summary>{r.recovery.length} document recovery revisions</summary>{r.recovery.map(d=><div key={d.note_id}>Document {d.note_id} · revision {d.revision_id}</div>)}</details>}</li>)}</ul>
    {plan.can_undo?<><p>{plan.result.every(r=>r.action==='attach')?'Undo removes only the exact generated attachments in this receipt. Document edits and other attachments are retained. If any generated file has changed or is missing, undo is blocked.':plan.result.some(r=>r.action==='attach')?'Undo restores updated documents, moves newly created documents to Trash, and removes the exact generated attachments. If a modified document, location or generated file has changed, the entire undo is blocked.':'Undo restores updated documents to their prior revision and moves newly created documents to Trash. It is blocked if any affected document or location has since changed.'}</p><label className="knowledge-check"><input type="checkbox" checked={approve} disabled={busy} onChange={e=>setApprove(e.target.checked)}/>I approve undoing this entire batch.</label><button disabled={busy||!approve} onClick={()=>void apply(true)}>Undo approved batch</button></>:plan.status==='applied'?<p>{plan.result.some(r=>r.action==='attach')?'This file receipt cannot be undone automatically. Review the attachment IDs and use Notes v2 if manual recovery is required.':'Use the recovery revisions and previous paths to reverse changes manually. Section batches and older plans do not support automatic undo.'}</p>:null}
    {plan.status==='undone'&&plan.cleanup_pending&&<><p role="alert">Attachments are detached. Some private files could not be removed from storage. Retry cleanup or contact the administrator.</p><label className="knowledge-check"><input type="checkbox" checked={approve} disabled={busy} onChange={e=>setApprove(e.target.checked)}/>I approve retrying removal of the exact detached files.</label><button disabled={busy||!approve} onClick={()=>void apply(true)}>Retry file cleanup</button></>}
    <button onClick={reset}>New plan</button></section>}
   {plan.status!=='pending'&&plan.status!=='applied'&&plan.status!=='undone'&&<button onClick={reset}>New plan</button>}
  </>}
  <details><summary>Recent operation plans ({history.length})</summary><div className="ai-plan-history">{history.map(p=><button key={p.id} disabled={busy} onClick={()=>void reopen(p.id)}>{p.status} · {new Date(p.created_at).toLocaleString()} · {p.id.slice(0,8)}</button>)}</div></details>
 </dialog>
}
