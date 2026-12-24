import React, {useEffect,useMemo,useRef,useState} from 'react';
import {createRoot} from 'react-dom/client';
import {api, draftFor,proposalMatches,sameDraft,comparisonCheckpoint,restoreComparison,url,clamp,normaliseLayout,defaultLayout,groupedNotes,syncedScroll,fetchNavigation,validateMarkdownSelection,sectionPath,sectionOptions,sectionChildren,type Section,type Destination,type MoveTarget,type MarkdownImportResult,type LayoutPreferences,type NavigationNote,type Note,type Summary,type Notebook,type Draft,type Proposal,type SteProfile,type SteComparison} from './workspace';
import './style.css';
import {streamRewrite} from './rewriteStream';
import {HistoryDialog} from './HistoryDialog';
import {DocumentComparisonDialog} from './DocumentComparisonDialog';
import {documentProposal} from './documentComparison';
import {ServerDraftDialog} from './ServerDraftDialog';
import {restoreServerDraft} from './serverDraft';
import {historicalProposal} from './history';
import {compareMarkdown,selectedMarkdown,headingAnchors,alignedScroll} from './comparison';
import {TableEditor} from './TableEditor';
import {BlockEditor} from './BlockEditor';
import {AiOperationsDialog} from './AiOperationsDialog';
import {SteDialog,type SteReceipt} from './SteDialog';
import {DictionaryDialog,type DictionaryRef} from './DictionaryDialog';
import {ExportDialog} from './ExportDialog';
import {DocumentTemplateDialog} from './DocumentTemplateDialog';
import {KnowledgeDialog,type KnowledgeRef} from './KnowledgeDialog';
import {blockDisplay,equationOptions,type BlockKind} from './blocks';
import {inlineMathSource,inlineMathLimit} from './inlineMath';
import {taskMarkerState} from './taskMarkers';
import {bindTocNavigation} from './tocNavigation';
import 'katex/dist/katex.min.css';
import 'highlight.js/styles/github.css';

const empty: Draft={title:'',content:'',tags:'',notebook_id:null,section_id:null};
type Skill={id:string;label:string;mode:string};
let diagramSequence=0;
// Ship the pinned package's prebuilt browser bundle as a local Vite asset.
// Avoid re-parsing the entire Mermaid dependency graph in memory-limited CI.
type Mermaid = typeof import('mermaid').default;
let mermaidPromise: Promise<Mermaid>|undefined;
function loadMermaid(): Promise<Mermaid> {
  if(!mermaidPromise){
    mermaidPromise=new Promise<Mermaid>((resolve,reject)=>{
      const script=document.createElement('script');
      script.src=new URL('../node_modules/mermaid/dist/mermaid.min.js',import.meta.url).href;
      const fail=()=>{script.remove();reject(new Error('Local Mermaid renderer failed to load'));};
      script.onerror=fail;
      script.onload=()=>{
        const renderer=(window as Window & {mermaid?:Mermaid}).mermaid;
        if(!renderer||typeof renderer.render!=='function'){fail();return;}
        resolve(renderer);
      };
      document.head.appendChild(script);
    }).catch(error=>{mermaidPromise=undefined;throw error;});
  }
  return mermaidPromise;
}
function Preview({content}:{content:string}) {
  const host=useRef<HTMLDivElement>(null);
  const [error,setError]=useState('');
  useEffect(()=>{
    let cancelled=false;
    const controller=new AbortController();
    const render=async()=>{
      try {
        const {html}=await api<{html:string}>('api/markdown/render',{method:'POST',body:JSON.stringify({content}),signal:controller.signal});
        if(cancelled||!host.current)return;
        // The Flask endpoint sanitises HTML. Do not interpolate raw Markdown.
        host.current.innerHTML=html;
        setError('');
        bindTocNavigation(host.current);
        // The Markdown parser emits literal state markers. Upgrade only
        // text-only markers in list items to disabled checkboxes; neither
        // normal preview nor Compare can change the document through them.
        for(const marker of host.current.querySelectorAll<HTMLElement>('span.notes-task-marker')){
          if(marker.childElementCount||!marker.closest('li')||marker.closest('pre,code'))continue;
          const state=taskMarkerState(marker.textContent||'');
          if(state===null)continue;
          const checkbox=document.createElement('input');
          checkbox.type='checkbox';checkbox.checked=state;checkbox.disabled=true;
          checkbox.className='notes-task-checkbox';
          checkbox.setAttribute('aria-label',state?'Completed task (read only)':'Incomplete task (read only)');
          marker.replaceChildren(checkbox);
        }

        const hl=(await import('highlight.js')).default;
        if(cancelled||!host.current)return;
        // Render inline TeX only in server-marked, text-only spans. Use a
        // detached element so an error cannot destroy the source fallback.
        const equations=Array.from(host.current.querySelectorAll<HTMLElement>('span.notes-inline-equation'));
        if(equations.length){
          try{
            const {default:katex}=await import('katex');
            if(cancelled||!host.current)return;
            for(let i=0;i<equations.length;i++){
              const element=equations[i];
              if(cancelled||!element.isConnected)break;
              if(element.childElementCount||element.closest('pre,code'))continue;
              const raw=element.textContent||'',tex=inlineMathSource(raw);
              if(!tex||i>=inlineMathLimit){element.title='Inline equation source retained (invalid or preview limit).';continue}
              try{
                const rendered=document.createElement('span');
                katex.render(tex,rendered,equationOptions(tex,false));
                element.replaceChildren(...Array.from(rendered.childNodes));
              }catch{element.title='Inline equation could not render. Source retained.';}
            }
          }catch{/* The literal source remains available if the renderer fails. */}
        }
        const codes=Array.from(host.current.querySelectorAll<HTMLElement>('pre > code'));
        for(const code of codes){
          if(cancelled||!code.isConnected)break;
          const pre=code.parentElement;if(!pre)continue;
          const language=Array.from(code.classList).find(c=>c.startsWith('language-'))?.slice(9)||'';
          const type=blockDisplay(language),raw=code.textContent||'';
          // The toolbar contains no interpolated HTML. Source is retained for
          // copy even when a local renderer replaces its preview.
          const frame=document.createElement('div');frame.className='technical-preview';
          const bar=document.createElement('div');bar.className='technical-toolbar';
          const label=document.createElement('span');label.textContent=language||'Plain text';
          const copy=document.createElement('button');copy.type='button';copy.textContent='Copy source';
          copy.setAttribute('aria-label','Copy '+(language||'plain text')+' source');
          copy.onclick=async()=>{try{await navigator.clipboard.writeText(raw);copy.textContent='Copied'}catch{copy.textContent='Copy unavailable'}};
          bar.append(label,copy);pre.replaceWith(frame);frame.append(bar,pre);
          function failure(message:string){const notice=document.createElement('p');notice.className='notice';notice.textContent=message;bar.after(notice)}
          if(type==='mermaid'){
            try{
              const [mermaid,{default:purify}]=await Promise.all([loadMermaid(),import('dompurify')]);
              if(cancelled||!pre.isConnected)return;
              mermaid.initialize({startOnLoad:false,securityLevel:'strict',htmlLabels:false,flowchart:{htmlLabels:false},maxTextSize:50000});
              const result=await mermaid.render('diagram-'+String(++diagramSequence),raw);
              if(cancelled||!pre.isConnected)return;
              const block=document.createElement('div');block.className='diagram';
              block.innerHTML=purify.sanitize(result.svg,{USE_PROFILES:{svg:true,svgFilters:true}});
              pre.replaceWith(block);
            }catch{if(!cancelled)failure('Mermaid could not render. Source retained.')}
          }else if(type==='math'){
            try{
              const options=equationOptions(raw);
              // KaTeX is already pinned in the existing Mermaid dependency tree.
              const {default:katex}=await import('katex');
              if(cancelled||!pre.isConnected)return;
              const block=document.createElement('div');block.className='equation';
              katex.render(raw,block,options);
              pre.replaceWith(block);
            }catch{if(!cancelled)failure('Equation could not render. Source retained.')}
          }else{
            if(type==='graphviz')failure('Graphviz rendering is not available yet; DOT source retained.');
            if(language&&hl.getLanguage(language))hl.highlightElement(code);
          }
        }
      }catch(e){if(!cancelled)setError(String(e));}
    };
    const timer=window.setTimeout(render,250);
    return()=>{cancelled=true;controller.abort();window.clearTimeout(timer);};
  },[content]);
  return <>{error&&<p role="alert" className="notice">{error}</p>}<div className="rendered" ref={host}/></>;
}
const preferenceKey='notes-v3-layout:'+new URL('.',document.baseURI).pathname;
const recoveryKey='notes-v3-comparison:'+new URL('.',document.baseURI).pathname;
function readLayout(){
  try{return normaliseLayout(JSON.parse(localStorage.getItem(preferenceKey)||'null'))}
  catch{return defaultLayout}
}
function useMedia(query:string){
  const [matches,setMatches]=useState(()=>window.matchMedia(query).matches);
  useEffect(()=>{const media=window.matchMedia(query);const change=()=>setMatches(media.matches);change();media.addEventListener('change',change);return()=>media.removeEventListener('change',change)},[query]);
  return matches;
}
function ResizeGrip({label,value,min,max,step=12,orientation='vertical',scale=1,change}:{label:string;value:number;min:number;max:number;step?:number;orientation?:'vertical'|'horizontal';scale?:number;change:(n:number)=>void}){
  const drag=useRef<{start:number;value:number;scale:number}|null>(null);
  const [active,setActive]=useState(false);
  const coordinate=(e:React.PointerEvent)=>orientation==='vertical'?e.clientX:e.clientY;
  const set=(n:number)=>change(clamp(n,min,max));
  return <div className={'resize-grip '+orientation+(active?' dragging':'')} role="separator" tabIndex={0} aria-label={label} aria-orientation={orientation} aria-valuemin={min} aria-valuemax={max} aria-valuenow={Math.round(value)}
    onPointerDown={e=>{if(e.button!==0)return;e.preventDefault();e.currentTarget.focus();e.currentTarget.setPointerCapture(e.pointerId);drag.current={start:coordinate(e),value,scale};setActive(true)}}
    onPointerMove={e=>{if(drag.current)set(drag.current.value+(coordinate(e)-drag.current.start)*drag.current.scale)}}
    onPointerUp={e=>{if(e.currentTarget.hasPointerCapture(e.pointerId))e.currentTarget.releasePointerCapture(e.pointerId)}}
    onLostPointerCapture={()=>{drag.current=null;setActive(false)}}
    onKeyDown={e=>{const forward=orientation==='vertical'?'ArrowRight':'ArrowDown',back=orientation==='vertical'?'ArrowLeft':'ArrowUp';if(e.key===forward||e.key===back){e.preventDefault();set(value+(e.key===forward?1:-1)*Math.sign(scale)*step)}else if(e.key==='Home'||e.key==='End'){e.preventDefault();set(e.key==='Home'?min:max)}}}
  />;
}
function MarkdownImportDialog({notebooks,sections,initialNotebook,initialSection,onClose,onImported}:{notebooks:Notebook[];sections:Section[];initialNotebook:number|null;initialSection:number|null;onClose:()=>void;onImported:(result:MarkdownImportResult)=>void}){
  const dialog=useRef<HTMLDialogElement>(null),submitting=useRef(false);
  const [files,setFiles]=useState<File[]>([]),[destination,setDestination]=useState(initialNotebook!==null&&notebooks.some(n=>n.id===initialNotebook)?String(initialNotebook):'');
  const [section,setSection]=useState(initialSection??null);
  const [busy,setBusy]=useState(false),[error,setError]=useState('');
  const validation=files.length?validateMarkdownSelection(files):null;
  const total=files.reduce((sum,f)=>sum+f.size,0);
  useEffect(()=>{
    const el=dialog.current;if(!el)return;
    el.showModal();
    return()=>{if(el.open)el.close()};
  },[]);
  const close=()=>{if(!submitting.current)onClose()};
  async function submit(e:React.FormEvent){
    e.preventDefault();
    if(submitting.current||validateMarkdownSelection(files))return;
    submitting.current=true;setBusy(true);setError('');
    try{
      const form=new FormData();
      form.set('notebook_id',destination);form.set('section_id',section===null?'':String(section));
      files.forEach(f=>form.append('files',f,f.name));
      const result=await api<MarkdownImportResult>('api/v3/import/markdown',{method:'POST',body:form});
      onImported(result);
    }catch(e){
      setError((e instanceof Error?e.message:String(e))+' If the connection was interrupted, check the notebook before retrying.');
    }finally{submitting.current=false;setBusy(false)}
  }
  return <dialog className="import-dialog" ref={dialog} aria-labelledby="import-heading" onCancel={e=>{e.preventDefault();close()}}>
    <form onSubmit={submit}>
      <div className="sidebar-head"><h2 id="import-heading">Import Markdown documents</h2><button type="button" disabled={busy} onClick={close} aria-label="Close Markdown import">×</button></div>
      <p>Files become editable documents. Existing documents are never overwritten.</p>
      <label>Destination notebook<select aria-label="Import destination notebook" value={destination} disabled={busy} onChange={e=>{setDestination(e.target.value);setSection(null)}}><option value="">Inbox (default)</option>{notebooks.map(n=><option key={n.id} value={n.id}>{n.name}</option>)}</select></label>
      <label>Destination section<select aria-label="Import destination section" value={section??''} disabled={busy} onChange={e=>setSection(e.target.value?Number(e.target.value):null)}><option value="">Notebook root</option>{sectionOptions(sections,Number(destination)||notebooks.find(n=>n.name.toLowerCase()==='inbox')?.id||null).map(s=><option key={s.id} value={s.id}>{s.label}</option>)}</select></label><label className="import-picker">Markdown files<input aria-label="Markdown files" type="file" multiple accept=".md,.markdown" disabled={busy} onChange={e=>{setFiles(Array.from(e.target.files||[]));setError('')}}/></label>
      <small>UTF-8 · Up to 25 files · 2 MiB each · 10 MiB total</small>
      {!!files.length&&<><p className="import-summary">{files.length} selected · {Math.ceil(total/1024)} KiB</p><ul className="import-file-list">{files.map((f,i)=><li key={i}><span>{f.name}</span><small>{Math.ceil(f.size/1024)} KiB</small></li>)}</ul></>}
      {(validation||error)&&<p role="alert" className="notice">{validation||error}</p>}
      <p className="import-hint">Titles come from filenames. Markdown, including links and front matter, remains in the document source. Referenced assets are not imported.</p>
      <div className="actions"><button className="primary" type="submit" disabled={busy||!files.length||!!validation}>{busy?'Importing…':files.length?'Import '+files.length+' document'+(files.length===1?'':'s'):'Import documents'}</button><button type="button" disabled={busy} onClick={close}>Cancel</button></div>
    </form>
  </dialog>;
}
function MoveDialog({target,initial,notebooks,sections,onClose,onMove}:{target:MoveTarget;initial:Destination;notebooks:Notebook[];sections:Section[];onClose:()=>void;onMove:(dest:Destination)=>Promise<void>}){
  const dialog=useRef<HTMLDialogElement>(null),[dest,setDest]=useState(initial),[busy,setBusy]=useState(false),[error,setError]=useState('');
  useEffect(()=>{dialog.current?.showModal()},[]);
  const options=sectionOptions(sections,dest.notebook_id,target.kind==='section'?target.id:undefined);
  const valid=dest.section_id===null||options.some(s=>s.id===dest.section_id);
  return <dialog ref={dialog} className="import-dialog" aria-label="Move to" onCancel={e=>{e.preventDefault();if(!busy)onClose()}}><form onSubmit={async e=>{e.preventDefault();if(!valid||busy)return;setBusy(true);try{await onMove(dest);onClose()}catch(e){setError(String(e));setBusy(false)}}}>
    <h2>Move {target.kind}</h2><p>{target.name}</p><label>Destination notebook<select value={dest.notebook_id} onChange={e=>setDest({notebook_id:Number(e.target.value),section_id:null})} disabled={busy}>{notebooks.map(n=><option key={n.id} value={n.id}>{n.name}</option>)}</select></label>
    <label>Destination section<select value={dest.section_id??''} onChange={e=>setDest(d=>({...d,section_id:e.target.value?Number(e.target.value):null}))} disabled={busy}><option value="">Notebook root</option>{options.map(s=><option key={s.id} value={s.id}>{s.label}</option>)}</select></label>
    {target.kind==='section'&&<p className="import-hint">All documents and subsections will move together.</p>}{!valid&&<p role="alert">Choose a valid destination outside this section.</p>}{error&&<p role="alert" className="notice">{error}</p>}
    <div className="actions"><button type="submit" className="primary" disabled={!valid||busy}>Move</button><button type="button" onClick={onClose} disabled={busy}>Cancel</button></div>
  </form></dialog>
}
type PrivateWorkspaceState={available:boolean;provisioned:boolean;multiuser:false;workspace?:{id:number;name:string;role:'owner'}};
type PlannedRole='admin'|'editor'|'reviewer'|'viewer';
type AccessEvent={id:number;principal:string;previous_role:PlannedRole|null;role:PlannedRole|null;actor_id:number;created_at:string};
type AccessPlan={active_access:false;entries:AccessEvent[];recent_audit:AccessEvent[]};
function AccessPlanPanel({busy,onBusy}:{busy:boolean;onBusy:(value:boolean)=>void}){
  const [plan,setPlan]=useState<AccessPlan|null>(null),[email,setEmail]=useState(''),[selected,setSelected]=useState<AccessEvent|null>(null);
  const [role,setRole]=useState<PlannedRole|''>('viewer'),[confirmed,setConfirmed]=useState(false),[error,setError]=useState('');
  const [loading,setLoading]=useState(true);
  async function reload(){setLoading(true);setError('');setConfirmed(false);setSelected(null);setEmail('');try{setPlan(await api<AccessPlan>('api/v3/workspace/access-plan'))}catch(e){setPlan(null);setError(String(e))}finally{setLoading(false)}}
  useEffect(()=>{void reload()},[]);
  function pick(entry:AccessEvent|null){setSelected(entry);setEmail(entry?.principal??'');setRole(entry?.role??'viewer');setConfirmed(false)}
  async function save(){
    if(!confirmed||busy||!plan||!email.trim())return;
    onBusy(true);setError('');
    try{setPlan(await api<AccessPlan>('api/v3/workspace/access-plan',{method:'POST',body:JSON.stringify({principal:email.trim(),role:role||null,expected_event_id:selected?.id??0,confirm:true})}));pick(null)}
    catch(e){setError(e instanceof Error?e.message:String(e));setConfirmed(false)}finally{onBusy(false)}
  }
  return <section className="access-plan">
    <h3>Planned access</h3><p>Prepare future members and roles. No invitations are sent and no access is granted. Only you can currently sign in.</p>
    <div className="actions"><button type="button" disabled={busy||loading} onClick={()=>void reload()}>Refresh</button><button type="button" disabled={busy||loading||!plan} onClick={()=>pick(null)}>New entry</button></div>
    {loading&&<p role="status">Loading access plan…</p>}
    {plan&&<><div className="access-plan-list">{plan.entries.length?plan.entries.map(entry=><button type="button" key={entry.id} disabled={busy} className={selected?.id===entry.id?'active':''} onClick={()=>pick(entry)}><span>{entry.principal}</span><small>{entry.role??'Withdrawn'}</small></button>):<p>No planned members.</p>}</div>
      <label>Email address<input type="email" value={email} readOnly={!!selected} maxLength={254} disabled={busy} onChange={e=>{setEmail(e.target.value);setConfirmed(false)}}/></label>
      <label>Planned role<select value={role} disabled={busy} onChange={e=>{setRole(e.target.value as PlannedRole|'');setConfirmed(false)}}>{selected&&<option value="">Withdraw access plan</option>}<option value="viewer">Viewer</option><option value="reviewer">Reviewer</option><option value="editor">Editor</option><option value="admin">Administrator</option></select></label>
      <label className="workspace-confirm"><input type="checkbox" checked={confirmed} disabled={busy} onChange={e=>setConfirmed(e.target.checked)}/>Confirm this change to the future access plan.</label>
      <button type="button" className="primary" disabled={busy||!confirmed||!email.trim()} onClick={()=>void save()}>Save planned change</button>
      <details><summary>Recent audit history ({plan.recent_audit.length})</summary><ul className="access-plan-audit">{plan.recent_audit.map(event=><li key={event.id}><span>{event.principal}: {event.previous_role??'None'} → {event.role??'Withdrawn'}</span><small>{new Date(event.created_at).toLocaleString()}</small></li>)}</ul></details>
    </>}
    {error&&<p role="alert" className="notice">{error}</p>}
  </section>
}
function PrivateWorkspaceDialog({state,onChange,onClose}:{state:PrivateWorkspaceState;onChange:(state:PrivateWorkspaceState)=>void;onClose:()=>void}){
  const dialog=useRef<HTMLDialogElement>(null),[backup,setBackup]=useState(false),[busy,setBusy]=useState(false),[error,setError]=useState('');
  useEffect(()=>{dialog.current?.showModal()},[]);
  async function provision(e:React.FormEvent){e.preventDefault();if(state.provisioned||!backup||busy)return;setBusy(true);setError('');try{const result=await api<PrivateWorkspaceState>('api/v3/workspace/bootstrap',{method:'POST',body:JSON.stringify({confirm:true})});onChange(result)}catch(e){setError(e instanceof Error?e.message:String(e))}finally{setBusy(false)}}
  return <dialog ref={dialog} className="import-dialog" aria-label="Private workspace" onCancel={e=>{e.preventDefault();if(!busy)onClose()}}><form onSubmit={provision}>
    <h2>Private workspace</h2>{state.provisioned?<><p>{state.workspace?.name} · Owner</p><p>All current notebooks belong to your private workspace. Sharing is not available yet.</p><AccessPlanPanel busy={busy} onBusy={setBusy}/></>:<><p>Assign your existing notebooks, sections, notes, attachments and history to your verified UDA owner account. No other users will be admitted.</p><p>This establishes the ownership boundary. After provisioning, the service cannot return to unauthenticated legacy access. Keep a verified backup and follow the deployment recovery procedure.</p><label className="workspace-confirm"><input type="checkbox" checked={backup} onChange={e=>setBackup(e.target.checked)} disabled={busy}/>I have verified a current backup and want to establish private ownership.</label></>}
    {error&&<p role="alert" className="notice">{error}</p>}<div className="actions">{!state.provisioned&&<button className="primary" type="submit" disabled={!backup||busy}>{busy?'Provisioning…':'Provision private workspace'}</button>}<button type="button" onClick={onClose} disabled={busy}>Close</button></div>
  </form></dialog>
}
function ChangeReview({before,after,readOnly,onUse,onClose}:{before:string;after:string;readOnly:boolean;onUse:(value:string)=>void;onClose:()=>void}){
  const diff=useMemo(()=>compareMarkdown(before,after),[before,after]);
  const [selection,setSelection]=useState<{before:string;after:string;rejected:Set<number>}>({before,after,rejected:new Set()});
  const rejected=selection.before===before&&selection.after===after?selection.rejected:new Set<number>();
  const changes=diff.chunks.map((chunk,index)=>({chunk,index})).filter(x=>x.chunk.kind==='change');
  const count=changes.length-rejected.size;
  const select=(next:Set<number>)=>setSelection({before,after,rejected:next});
  return <section className="change-review" aria-label="Comparison changes">
    <div className="compare-toolbar"><strong>{changes.length} change{changes.length===1?'':'s'}</strong><span>{count} selected · only the proposed draft changes</span><button disabled={readOnly||!changes.length} onClick={()=>select(new Set())}>Select all</button><button disabled={readOnly||!changes.length} onClick={()=>select(new Set(changes.map(x=>x.index)))}>Reject all</button><button className="primary" disabled={readOnly||!changes.length} onClick={()=>onUse(selectedMarkdown(diff,rejected))}>Use selected changes</button><button onClick={onClose}>Back to comparison</button></div>
    {diff.coarse&&<p className="notice">Large change range grouped to keep comparison responsive.</p>}
    {readOnly&&<p className="notice">Selection is read-only while the proposal is busy, stale or has STE review evidence.</p>}
    {!changes.length?<p>No differences.</p>:<p className="compare-change-hint">Review the final Markdown and preview. Related changes in tables, diagrams or code blocks may need to stay together.</p>}
    <div className="change-list">{changes.map(({chunk:c,index},number)=><article key={index} className={'change-item'+(rejected.has(index)?' rejected':'')}>
      <div className="change-head"><label><input type="checkbox" disabled={readOnly} checked={!rejected.has(index)} aria-label={'Keep change '+(number+1)} onChange={e=>{const next=new Set(rejected);if(e.target.checked)next.delete(index);else next.add(index);select(next)}}/>Keep change {number+1}</label><span>{!c.before?'Addition':!c.after?'Deletion':'Modification'}</span></div>
      <div className="change-pair"><div><strong>Original · line {c.beforeLine}</strong><pre className="change-before">{c.before||'(no original text)'}</pre></div><div><strong>Proposed · line {c.afterLine}</strong><pre className="change-after">{c.after||'(removed)'}</pre></div></div>
    </article>)}</div>
  </section>
}
function Comparison({proposal,onEdit,onApply,onCopy,onDiscard,canApply,canCopy,canEdit,busy,sync,onSync,split,onSplit,stacked,recovery,recoveryAvailable,onRecovery,streaming,onStop,onAcceptPartial}:{proposal:Proposal;onEdit:(value:string)=>void;onApply:()=>void;onCopy:()=>void;onDiscard:()=>void;canApply:boolean;canCopy:boolean;canEdit:boolean;busy:boolean;sync:boolean;onSync:()=>void;split:number;onSplit:(n:number)=>void;stacked:boolean;recovery:boolean;recoveryAvailable:boolean;onRecovery:(enabled:boolean)=>void;streaming:boolean;onStop:()=>void;onAcceptPartial:()=>void}){
  const [originalMode,setOriginalMode]=useState<'source'|'preview'>('preview'),[draftMode,setDraftMode]=useState<'source'|'preview'>('preview'),[full,setFull]=useState(false),[showChanges,setShowChanges]=useState(false);
  const first=useRef<HTMLElement|null>(null),second=useRef<HTMLElement|null>(null),grid=useRef<HTMLDivElement>(null);
  const ignore=useRef<{el:HTMLElement;top:number}|null>(null),[size,setSize]=useState(600);
  useEffect(()=>{const el=grid.current;if(!el)return;const measure=()=>setSize(stacked?el.clientHeight:el.clientWidth);measure();const observer=new ResizeObserver(measure);observer.observe(el);return()=>observer.disconnect()},[stacked,full,showChanges]);
  useEffect(()=>{ignore.current=null},[sync,originalMode,draftMode,streaming]);
  useEffect(()=>{if(streaming)setShowChanges(false)},[streaming]);
  useEffect(()=>{if(!full)return;const listener=(e:KeyboardEvent)=>{if(e.key==='Escape')setFull(false)};window.addEventListener('keydown',listener);return()=>window.removeEventListener('keydown',listener)},[full]);
  function scroll(source:HTMLElement,target:HTMLElement|null){
    if(!sync||!target)return;
    if(ignore.current?.el===source&&Math.abs(ignore.current.top-source.scrollTop)<2){ignore.current=null;return}
    ignore.current=null;
    let top=syncedScroll(source.scrollTop,source.scrollHeight-source.clientHeight,target.scrollHeight-target.clientHeight);
    if(!streaming&&originalMode==='preview'&&draftMode==='preview'&&first.current&&second.current){
      const left=first.current,right=second.current,leftRange=left.scrollHeight-left.clientHeight,rightRange=right.scrollHeight-right.clientHeight;
      const headings=(el:HTMLElement)=>{const origin=el.getBoundingClientRect().top;return Array.from(el.querySelectorAll<HTMLElement>('.rendered h1,.rendered h2,.rendered h3,.rendered h4,.rendered h5,.rendered h6')).slice(0,201).map(h=>({text:h.textContent??'',offset:h.getBoundingClientRect().top-origin+el.scrollTop}))};
      const anchors=headingAnchors(headings(left),headings(right),leftRange,rightRange);
      if(anchors.length)top=alignedScroll(source.scrollTop,leftRange,rightRange,anchors,source===left);
    }
    if(Math.abs(top-target.scrollTop)>1){ignore.current={el:target,top};target.scrollTop=top}
  }
  function pane(original:boolean){
    const mode=original?originalMode:streaming?'source':draftMode,setMode=original?setOriginalMode:setDraftMode;
    const ref=original?first:second,label=original?'Original':'Proposed draft',content=original?proposal.base.content:String(proposal.value);
    const onScroll=(e:React.UIEvent<HTMLElement>)=>scroll(e.currentTarget,original?second.current:first.current);
    return <section className="compare-pane" aria-label={label}><div className="compare-head"><strong>{label}</strong><div className="mode" aria-label={label+' display'}>{(['source','preview'] as const).map(m=><button key={m} aria-pressed={mode===m} disabled={!original&&streaming} onClick={()=>setMode(m)}>{m}</button>)}</div></div>
    {mode==='source'?<textarea ref={e=>{ref.current=e}} aria-label={label+' Markdown'} className="source" value={content} readOnly={original||busy||!canEdit||!!proposal.steComparison} onChange={e=>onEdit(e.target.value)} onScroll={onScroll} spellCheck={false}/>:<section ref={e=>{ref.current=e}} aria-label={label+' preview'} className="preview" tabIndex={0} onScroll={onScroll}><Preview content={content}/></section>}</section>
  }
  return <section className={'comparison-workspace'+(full?' compare-full':'')} aria-label="Document comparison"><div className="compare-toolbar"><button aria-pressed={sync} onClick={onSync}>Sync scroll</button><button aria-pressed={showChanges&&!streaming} disabled={streaming} onClick={()=>setShowChanges(x=>!x)}>Changes</button><button aria-pressed={full} onClick={()=>setFull(f=>!f)}>{full?'Exit full screen':'Full screen'}</button><span role="status">{streaming?'Generating… '+String(proposal.value).length.toLocaleString()+' characters received':busy?'Working…':proposal.incomplete?'Incomplete AI draft — review before accepting':proposal.steComparison?'STE proposal — review evidence before applying':proposal.historyRevision?'Draft from saved revision #'+proposal.historyRevision+' — current document unchanged':proposal.comparisonSource?'Draft from document #'+proposal.comparisonSource.id+' · '+proposal.comparisonSource.title+' — source unchanged':'Changes remain in the proposal until approved.'}</span><div className="actions">{streaming&&<button onClick={onStop}>Stop generation</button>}{proposal.incomplete&&!streaming&&<button disabled={busy} onClick={onAcceptPartial}>Use partial draft</button>}<button className="primary" disabled={!canApply||busy||showChanges} onClick={onApply}>Apply to draft</button><button disabled={!canCopy||busy||showChanges} onClick={onCopy}>Save as new</button><button disabled={busy} onClick={onDiscard}>Discard comparison</button></div></div><label className="compare-recovery"><input type="checkbox" checked={recovery} disabled={!recoveryAvailable||busy} onChange={e=>onRecovery(e.target.checked)}/>Keep a recovery copy in this browser tab for up to 24 hours (not for shared devices).</label>{showChanges&&!streaming?<ChangeReview before={proposal.base.content} after={String(proposal.value)} readOnly={!canEdit||busy||!!proposal.steComparison} onUse={value=>{onEdit(value);setShowChanges(false)}} onClose={()=>setShowChanges(false)}/>:<div ref={grid} className="editor-grid split compare-grid" style={{'--split-first':split+'fr','--split-second':(100-split)+'fr'} as React.CSSProperties}>{pane(true)}<ResizeGrip label="Resize comparison panels" value={split} min={20} max={80} step={5} scale={100/Math.max(size-8,1)} orientation={stacked?'horizontal':'vertical'} change={onSplit}/>{pane(false)}</div>}</section>
}
function Workspace(){
  const [notes,setNotes]=useState<Summary[]>([]),[notebooks,setNotebooks]=useState<Notebook[]>([]),[note,setNote]=useState<Note|null>(null);
  const [draft,setDraft]=useState<Draft>(empty),[query,setQuery]=useState(''),[view,setView]=useState('all'),[folder,setFolder]=useState<number|null>(null);
  const [layout,setLayout]=useState<LayoutPreferences>(readLayout),[status,setStatus]=useState('Ready'),[busy,setBusy]=useState(false),[aiBusy,setAiBusy]=useState(false);
  const {mode,dark}=layout;
  const patchLayout=(patch:Partial<LayoutPreferences>)=>setLayout(l=>({...l,...patch}));
  const setMode=(m:LayoutPreferences['mode'])=>patchLayout({mode:m});
  const [templateOpen,setTemplateOpen]=useState(false);
  const [importOpen,setImportOpen]=useState(false),[exportOpen,setExportOpen]=useState(false),[printOpen,setPrintOpen]=useState(false),[historyOpen,setHistoryOpen]=useState(false),[serverDraftOpen,setServerDraftOpen]=useState(false),[documentCompareOpen,setDocumentCompareOpen]=useState(false);
  const [workspaceState,setWorkspaceState]=useState<PrivateWorkspaceState|null>(null),[workspaceOpen,setWorkspaceOpen]=useState(false);
  const [sections,setSections]=useState<Section[]>([]),[selectedSection,setSelectedSection]=useState<number|null>(null),[searchScope,setSearchScope]=useState('all');
  useEffect(()=>{if(folder===null&&searchScope!=='all')setSearchScope('all');else if(selectedSection===null&&searchScope==='section')setSearchScope('all')},[folder,selectedSection,searchScope]);
  const [move,setMove]=useState<{target:MoveTarget;dest:Destination}|null>(null),[sectionMenu,setSectionMenu]=useState<Section|null>(null),[notebookMenu,setNotebookMenu]=useState<Notebook|null>(null),[documentMenu,setDocumentMenu]=useState<NavigationNote|null>(null);
  const dragTarget=useRef<MoveTarget|null>(null);
  const [ribbon,setRibbon]=useState('Home'),[mobilePanel,setMobilePanel]=useState<'navigation'|'assistant'|null>(null);
  const mobile=useMedia('(max-width: 760px)'),stacked=useMedia('(max-width: 1100px)');
  const left=mobile?mobilePanel==='navigation':layout.left,right=mobile?mobilePanel==='assistant':layout.right;
  const setLeft=(show:boolean)=>mobile?setMobilePanel(show?'navigation':null):patchLayout({left:show});
  const setRight=(show:boolean)=>mobile?setMobilePanel(show?'assistant':null):patchLayout({right:show});
  const [navigation,setNavigation]=useState<NavigationNote[]>([]),[listRevision,setListRevision]=useState(0),[navState,setNavState]=useState<'loading'|'ready'|'error'>('loading');
  const groups=useMemo(()=>groupedNotes(notebooks,navigation),[notebooks,navigation]);
  const [unassignedOpen,setUnassignedOpen]=useState(false);
  const [splitSize,setSplitSize]=useState(600);
  const editorGrid=useRef<HTMLDivElement>(null), preview=useRef<HTMLElement>(null);
  const ignoredScroll=useRef<{element:HTMLElement;top:number}|null>(null);
  const [searchState,setSearchState]=useState<'loading'|'ready'|'error'>('loading');
  const [skills,setSkills]=useState<Skill[]>([]),[question,setQuestion]=useState(''),[scope,setScope]=useState('current'),[chat,setChat]=useState<{role:string;text:string;references?:KnowledgeRef[];dictionary_references?:DictionaryRef[];ste_evidence?:SteReceipt|null}[]>([]);
  const [operationsOpen,setOperationsOpen]=useState<false|"ai"|"script">(false);
  const [steReviewed,setSteReviewed]=useState(false);
  const [includeSte,setIncludeSte]=useState(false),[steOpen,setSteOpen]=useState(false);
  const [includeDictionary,setIncludeDictionary]=useState(false),[dictionaryOpen,setDictionaryOpen]=useState(false);
  const [includeKnowledge,setIncludeKnowledge]=useState(true),[knowledgeOpen,setKnowledgeOpen]=useState<{initial?:KnowledgeRef;noteId?:number;source:string}|null>(null);
  const openKnowledge=(initial?:KnowledgeRef)=>setKnowledgeOpen({initial,noteId:note?.id,source:draft.content});
  const [proposal,setProposal]=useState<Proposal|null>(null),[forceRevision,setForceRevision]=useState(false),[tableEdit,setTableEdit]=useState<{noteId:number;source:string;start:number;end:number}|null>(null);
  const [recovery,setRecovery]=useState(false),[identity,setIdentity]=useState<string|null>(null);
  const recoveryChecked=useRef(false);
  const [blockEdit,setBlockEdit]=useState<{noteId:number;source:string;start:number;end:number;kind:BlockKind}|null>(null);
  const editor=useRef<HTMLTextAreaElement>(null), loadSequence=useRef(0),skillSequence=useRef(0);
  const streamController=useRef<AbortController|null>(null),[streaming,setStreaming]=useState(false);
  useEffect(()=>()=>{streamController.current?.abort()},[]);
  const dirty=!!note&&!sameDraft(draft,draftFor(note));
  const editable=!!note&&!note.deleted&&!busy&&mode!=='compare';
  const checkpoint=note&&proposal&&identity?comparisonCheckpoint(proposal,note,draft,identity,Date.now()):null;
  const recoveryAvailable=!!identity&&!!note&&!!proposal&&proposal.kind==='content'&&!proposal.steComparison&&proposalMatches(proposal,note,draft)&&typeof proposal.value==='string'&&proposal.value.length<=200000;
  function clearCheckpoint(){try{sessionStorage.removeItem(recoveryKey)}catch{/* Storage unavailable */}setRecovery(false)}
  function changeRecovery(enabled:boolean){if(!enabled){clearCheckpoint();return}if(!recoveryAvailable)return;setRecovery(true);setStatus('Tab-local recovery enabled; document text remains in this browser tab.')}
  useEffect(()=>{api<{mode:string;principal:string|null}>('api/v3/identity').then(i=>{if(i.mode==='legacy'||(i.mode==='uda-owner'&&typeof i.principal==='string'&&i.principal))setIdentity(JSON.stringify([i.mode,i.principal]))}).catch(()=>{/* Recovery unavailable without identity */})},[]);
  useEffect(()=>{if(!note||!identity||recoveryChecked.current)return;recoveryChecked.current=true;try{const raw=sessionStorage.getItem(recoveryKey);if(!raw)return;const restored=restoreComparison(raw,note,identity,Date.now());if(!restored){clearCheckpoint();setStatus('Expired or stale comparison recovery copy removed.');return}setProposal(restored);setRecovery(true);setMode('compare');setStatus('Recovered comparison draft. Review before applying.')}catch{setStatus('Comparison recovery storage is unavailable.')}},[note,identity]);
  useEffect(()=>{if(!recovery||!recoveryChecked.current||!proposal)return;if(!recoveryAvailable){clearCheckpoint();return}try{if(checkpoint)sessionStorage.setItem(recoveryKey,JSON.stringify(checkpoint));else if(!streaming)sessionStorage.removeItem(recoveryKey)}catch{clearCheckpoint();setStatus('Could not keep a recovery copy; keep this tab open.')}},[recovery,proposal,note,identity,draft,streaming]);
  const update=(patch:Partial<Draft>)=>setDraft(d=>({...d,...patch}));
  function error(e:unknown){setStatus(e instanceof Error?e.message:String(e));}
  const refresh=()=>setListRevision(n=>n+1);
  useEffect(()=>{try{localStorage.setItem(preferenceKey,JSON.stringify({...layout,mode:layout.mode==='compare'?'split':layout.mode}))}catch{/* Storage may be disabled. */}},[layout]);
  useEffect(()=>{
    const controller=new AbortController();
    setNavState('loading');
    Promise.all([fetchNavigation(controller.signal),api<Section[]>('api/v3/sections',{signal:controller.signal})]).then(([data,tree])=>{if(!controller.signal.aborted){setNavigation(data);setSections(tree);setNavState('ready')}}).catch(e=>{if(!controller.signal.aborted){setNavState('error');error(e)}});
    return()=>controller.abort();
  },[listRevision]);
  const hasSearch=query.trim().length>0;
  const showResults=hasSearch||view!=='all';
  useEffect(()=>{
    if(!hasSearch&&(view==='all'||view==='recent'))return;
    const controller=new AbortController();
    setSearchState('loading');setNotes([]);
    const params=new URLSearchParams({q:query,view:view==='recent'?'all':view});
    if(hasSearch&&searchScope!=='all'&&folder!==null)params.set('notebook',String(folder));
    if(hasSearch&&searchScope==='section'&&selectedSection!==null)params.set('section',String(selectedSection));
    const timer=setTimeout(()=>api<Summary[]>('api/search?'+params,{signal:controller.signal}).then(data=>{if(!controller.signal.aborted){setNotes(data);setSearchState('ready')}}).catch(e=>{if(!controller.signal.aborted){setSearchState('error');error(e)}}),150);
    return()=>{controller.abort();clearTimeout(timer)};
  },[query,view,listRevision,hasSearch,searchScope,folder,selectedSection]);
  const results=useMemo(()=>{
    if(view!=='recent')return notes;
    const list=hasSearch?notes:navigation;
    return [...list].sort((a,b)=>b.updated_at.localeCompare(a.updated_at)||b.id-a.id);
  },[view,notes,navigation,hasSearch]);
  useEffect(()=>{
    const grid=editorGrid.current;if(!grid)return;
    const measure=()=>setSplitSize(stacked?grid.clientHeight:grid.clientWidth);
    measure();const observer=new ResizeObserver(measure);observer.observe(grid);
    return()=>observer.disconnect();
  },[note?.id,mode,stacked]);
  function syncFrom(source:HTMLElement){
    if(!layout.sync||mode!=='split')return;
    if(ignoredScroll.current?.element===source&&Math.abs(ignoredScroll.current.top-source.scrollTop)<2){ignoredScroll.current=null;return}
    ignoredScroll.current=null;
    const target=source===editor.current?preview.current:editor.current;
    if(!target)return;
    const next=syncedScroll(source.scrollTop,source.scrollHeight-source.clientHeight,target.scrollHeight-target.clientHeight);
    if(Math.abs(next-target.scrollTop)>1){ignoredScroll.current={element:target,top:next};target.scrollTop=next}
  }
  useEffect(()=>{ignoredScroll.current=null;if(layout.sync&&editor.current)syncFrom(editor.current)},[layout.sync,mode,note?.id]);
  useEffect(()=>{api<Notebook[]>('api/notebooks').then(setNotebooks).catch(error);api<Skill[]>('api/ai/skills').then(setSkills).catch(error);api<PrivateWorkspaceState>('api/v3/workspace').then(setWorkspaceState).catch(error)},[]);
  useEffect(()=>{document.documentElement.dataset.theme=dark?'dark':'light'},[dark]);
  useEffect(()=>{const guard=(e:BeforeUnloadEvent)=>{if(dirty||proposal&&!recovery){e.preventDefault();e.returnValue=''}};window.addEventListener('beforeunload',guard);return()=>window.removeEventListener('beforeunload',guard)},[dirty,proposal,recovery]);
  const allowLeave=()=>{if(aiBusy)return false;if(!dirty&&!proposal)return true;if(!window.confirm('Discard unsaved changes and any comparison proposal for this document?'))return false;clearCheckpoint();return true};
  function populate(n:Note,reveal=true){setHistoryOpen(false);setServerDraftOpen(false);setDocumentCompareOpen(false);if(recoveryChecked.current)clearCheckpoint();skillSequence.current++;if(streamController.current){streamController.current.abort();streamController.current=null;setStreaming(false);setAiBusy(false)}setNote(n);setDraft(draftFor(n));setProposal(null);setForceRevision(false);setStatus('Opened '+n.title);setFolder(n.notebook_id);setSelectedSection(n.section_id??null);setLayout(l=>({...l,mode:l.mode==='compare'?'split':l.mode,lastNote:n.id,expandedSections:reveal?[...new Set([...l.expandedSections,...sectionPath(sections,n.section_id).map(p=>p.id)])]:l.expandedSections,expanded:reveal&&n.notebook_id!==null?[...new Set([...l.expanded,n.notebook_id])]:l.expanded}));if(reveal&&n.notebook_id===null)setUnassignedOpen(true)}
  useEffect(()=>{
    const id=layout.lastNote;
    if(id===null)return;
    const controller=new AbortController();
    const seq=++loadSequence.current;setBusy(true);
    api<Note>('api/notes/'+id,{signal:controller.signal}).then(n=>{if(!controller.signal.aborted&&seq===loadSequence.current)populate(n,false)}).catch(()=>{if(!controller.signal.aborted){patchLayout({lastNote:null});setStatus('Previous document is unavailable.')}}).finally(()=>{if(!controller.signal.aborted&&seq===loadSequence.current)setBusy(false)});
    return()=>controller.abort();
  },[]);
  async function open(id:number){
    if(busy||!allowLeave())return; const seq=++loadSequence.current;setBusy(true);
    try{const n=await api<Note>('api/notes/'+id);if(seq===loadSequence.current){populate(n);if(mobile)setMobilePanel(null)}}catch(e){error(e)}finally{if(seq===loadSequence.current)setBusy(false)}
  }
  async function create(){
    if(busy||!allowLeave())return;setBusy(true);
    try{populate(await api<Note>('api/notes',{method:'POST',body:JSON.stringify({title:'Untitled',content:'',notebook_id:folder,section_id:selectedSection})}));setView('all');setQuery('');if(mobile)setMobilePanel(null);refresh()}catch(e){error(e)}finally{setBusy(false)}
  }
  async function createFromTemplate(title:string,content:string):Promise<boolean>{
    if(busy||!allowLeave())return false;
    setBusy(true);
    try{
      populate(await api<Note>('api/notes',{method:'POST',body:JSON.stringify({title,content,notebook_id:folder,section_id:selectedSection})}));
      setView('all');setQuery('');if(mobile)setMobilePanel(null);refresh();return true;
    }catch(e){error(e);throw e}finally{setBusy(false)}
  }
  async function save(){
    if(!note||!dirty||busy||note.deleted)return;setBusy(true);setStatus('Saving…');
    try{const n=await api<Note>('api/notes/'+note.id,{method:'PATCH',body:JSON.stringify({...draft,tags:draft.tags.split(',').map(s=>s.trim()).filter(Boolean),expected_updated_at:note.updated_at,force_revision:forceRevision})});
      populate(n);setStatus('Saved');await refresh();
    }catch(e){error(e)}finally{setBusy(false)}
  }
  async function newFolder(){const name=window.prompt('Notebook name');if(!name?.trim())return;try{const created=await api<Notebook>('api/notebooks',{method:'POST',body:JSON.stringify({name})});setNotebooks(await api('api/notebooks'));setFolder(created.id);setSelectedSection(null);setView('all');setQuery('');setLayout(l=>({...l,expanded:[...new Set([...l.expanded,created.id])]}));setStatus('Notebook ready')}catch(e){error(e)}}
  function openTechnicalEditor(kind?:BlockKind){
    if(!note||!editable)return;
    const el=editor.current, source=draft.content;
    // Textareas normalize CRLF to LF; map DOM positions back to exact source.
    const originalOffset=(offset:number)=>{let i=0,j=0;while(i<source.length&&j<offset){i+=source.slice(i,i+2)==='\r\n'?2:1;j++}return i};
    const start=el?originalOffset(el.selectionStart):source.length,end=el?originalOffset(el.selectionEnd):source.length;
    if(kind)setBlockEdit({noteId:note.id,source,start,end,kind});else setTableEdit({noteId:note.id,source,start,end});
  }
  function insert(text:string,wrap?:string){if(!editable)return;const el=editor.current;const a=el?.selectionStart??draft.content.length,b=el?.selectionEnd??a;const value=wrap?text+draft.content.slice(a,b)+wrap:text;update({content:draft.content.slice(0,a)+value+draft.content.slice(b)});if(mode==='preview')setMode('source');requestAnimationFrame(()=>{editor.current?.focus();editor.current?.setSelectionRange(a+value.length,a+value.length)})}
  async function ask(rewrite=false){const message=question.trim();if(!message||aiBusy)return;if(rewrite||(scope==='current'&&/^(?:please\s+)?rewrite\b/i.test(message))){if(!note||dirty||note.deleted||scope!=='current'){setStatus('Select a saved current document before rewriting.');return}setQuestion('');setChat(c=>[...c,{role:'You',text:message}]);await skill('rewrite',undefined,message,true);return;}if(dirty&&scope!=='knowledge'){setStatus('Save document changes before sending its context to AI.');return}setQuestion('');setAiBusy(true);setChat(c=>[...c,{role:'You',text:message}]);try{const result=await api<{answer:string;references?:KnowledgeRef[];dictionary_references?:DictionaryRef[];ste_evidence?:SteReceipt|null}>('api/ai/chat',{method:'POST',body:JSON.stringify({message,note_id:scope==='knowledge'?undefined:note?.id,scope,section_id:scope==='knowledge'?undefined:selectedSection,include_knowledge:includeKnowledge,include_dictionary:scope!=='knowledge'&&includeDictionary,include_ste:scope==='current'&&includeSte})});setChat(c=>[...c,{role:'Assistant',text:result.answer,references:result.references,dictionary_references:result.dictionary_references,ste_evidence:result.ste_evidence}])}catch(e){setChat(c=>[...c,{role:'Error',text:String(e)}])}finally{setAiBusy(false)}}
  async function skill(id:string,steMode?:SteProfile,instruction='',refine=false){
    if(!note||aiBusy||dirty||note.deleted){setStatus('Select and save a document before running an AI skill.');return}
    const base={...draft};const noteId=note.id,baseVersion=note.updated_at;
    const compare=id==='rewrite'||id==='ste_rewrite';
    const previous=proposal&&proposalMatches(proposal,note,draft)&&proposal.kind==='content'?proposal:null;
    if(proposal&&(compare||id==='title'||id==='tags')&&(!refine||!previous||previous.steComparison)&&!window.confirm('Replace the existing proposal?'))return;
    const refined=refine&&previous&&!previous.steComparison&&typeof previous.value==='string'?previous.value:undefined;
    const sequence=++skillSequence.current;setAiBusy(true);setSteReviewed(false);
    if(compare){setMode('compare');setProposal(previous??{noteId,baseVersion,base,kind:'content',value:base.content});if(mobile)setMobilePanel(null)}

    const payload={note_id:noteId,skill:id,instruction,...(id==='rewrite'?{expected_updated_at:baseVersion,...(refined!==undefined?{draft_content:refined}:{})}:{}),include_knowledge:includeKnowledge,include_dictionary:scope!=='knowledge'&&includeDictionary,include_ste:scope==='current'&&includeSte,...(steMode?{ste_mode:steMode,ste_confirm:true,expected_updated_at:baseVersion}:{})};
    if(id==='rewrite'){
      const controller=new AbortController();streamController.current=controller;setStreaming(true);
      let partial='';
      const makeProposal=(value:string,incomplete:boolean):Proposal=>({noteId,baseVersion,base,kind:'content',value,...(incomplete?{incomplete:true}:{})});
      setProposal(makeProposal('',true));
      try{
        const result=await streamRewrite(payload,value=>{
          if(sequence!==skillSequence.current||controller.signal.aborted)return;
          partial=value;setProposal(makeProposal(value,true));
        },controller.signal);
        if(sequence!==skillSequence.current||controller.signal.aborted)throw new Error('Generation stopped.');
        setProposal(makeProposal(result.value,false));setChat(c=>[...c,{role:'Assistant',text:'The proposed document is ready in Compare.'}]);
        const references=result.references as KnowledgeRef[]|undefined,dictionary_references=result.dictionary_references as DictionaryRef[]|undefined,ste_evidence=result.ste_evidence as SteReceipt|null|undefined;
        if(references?.length||dictionary_references?.length||ste_evidence)setChat(c=>[...c,{role:'Reference material for proposal',text:'Review the proposed change before applying.',references,dictionary_references,ste_evidence}]);
      }catch(e){
        if(sequence===skillSequence.current){
          setProposal(partial.trim()?makeProposal(partial,true):previous);
          setStatus((controller.signal.aborted?'Generation stopped.':'Generation failed.')+(partial.trim()?' Partial draft retained for review.':' No text received; previous proposal retained.'));
        }
      }finally{
        if(sequence===skillSequence.current){streamController.current=null;setStreaming(false);setAiBusy(false)}
      }
      return;
    }
    try{const result=await api<{kind:string;value:string|string[];references?:KnowledgeRef[];dictionary_references?:DictionaryRef[];ste_evidence?:SteReceipt|null;ste_comparison?:SteComparison}>('api/ai/skill',{method:'POST',body:JSON.stringify(payload)});
      if(sequence!==skillSequence.current)return;
      if(result.kind==='answer')setChat(c=>[...c,{role:'Assistant',text:String(result.value),references:result.references,dictionary_references:result.dictionary_references,ste_evidence:result.ste_evidence}]);else {setProposal({noteId,baseVersion,base,kind:result.kind,value:result.value,steComparison:result.ste_comparison});if(result.kind==='content'){setMode('compare');setChat(c=>[...c,{role:'Assistant',text:'The proposed document is ready in Compare.'}])}if(result.references?.length||result.dictionary_references?.length||result.ste_evidence)setChat(c=>[...c,{role:'Reference material for proposal',text:'Review the proposed change before applying.',references:result.references,dictionary_references:result.dictionary_references,ste_evidence:result.ste_evidence}])}
    }catch(e){error(e);if(compare&&sequence===skillSequence.current)setProposal(previous)}finally{setAiBusy(false)}
  }
  function apply(){if(aiBusy||busy||!note||!proposal||!proposalMatches(proposal,note,draft)){setStatus('Proposal is stale or is for another document. Run the skill again.');return}
    if(proposal.incomplete){setStatus('Review and accept the incomplete draft first.');return}
    if(proposal.steComparison&&!steReviewed){setStatus('Review the original and proposed STE text first.');return}
    if(proposal.kind==='content'&&typeof proposal.value==='string')update({content:proposal.value});
    else if(proposal.kind==='title'&&typeof proposal.value==='string')update({title:proposal.value});
    else if(proposal.kind==='tags'&&Array.isArray(proposal.value))update({tags:proposal.value.join(', ')});
    else {setStatus('Unsupported proposal.');return}
    setForceRevision(true);setProposal(null);if(mode==='compare')setMode('split');setStatus('Proposal applied to draft. Save to commit the revision.');
  }
  async function saveComparisonCopy(){
    if(!note||note.deleted||!proposal||busy||aiBusy||proposal.kind!=='content'||typeof proposal.value!=='string'||!proposalMatches(proposal,note,draft)||proposal.incomplete||proposal.steComparison&&!steReviewed)return;
    const title=window.prompt('Name the new document. The original stays unchanged. Attachments are not copied; existing attachment links refer to the original document.',(note.title+' — revised').slice(0,200));
    if(!title?.trim()||title.trim().length>200)return;
    setBusy(true);
    try{const created=await api<Note>('api/v3/notes/'+note.id+'/comparison-copy',{method:'POST',body:JSON.stringify({title:title.trim(),content:proposal.value,expected_updated_at:note.updated_at,confirm:true})});clearCheckpoint();populate(created);setView('all');setQuery('');refresh();setStatus('Saved as new document. Original unchanged; attachments remain with original.')}
    catch(e){error(e)}finally{setBusy(false)}
  }
  async function attach(file:File){if(!note||busy||dirty){setStatus('Save the document before attaching a file.');return}setBusy(true);const form=new FormData();form.append('file',file);try{await api('api/notes/'+note.id+'/attachments',{method:'POST',body:form});populate(await api('api/notes/'+note.id));await refresh()}catch(e){error(e)}finally{setBusy(false)}}
  function imported(result:MarkdownImportResult){
    setImportOpen(false);setFolder(result.notebook.id);setSelectedSection(result.section_id??null);setView('all');setQuery('');
    setLayout(l=>({...l,expanded:[...new Set([...l.expanded,result.notebook.id])],expandedSections:[...new Set([...l.expandedSections,...sectionPath(sections,result.section_id).map(s=>s.id)])]}));
    setLeft(true);refresh();setStatus('Imported '+result.imported.length+' document'+(result.imported.length===1?'':'s')+' into '+result.notebook.name);
  }
  const toggle=(v:string)=>{setView(v);setFolder(null);setSelectedSection(null);setSearchScope('all');setQuery('')};
  const selectNotebook=(id:number)=>{setFolder(id);setSelectedSection(null);setSearchScope('all');setView('all');setQuery('');setLayout(l=>({...l,expanded:l.expanded.includes(id)?l.expanded.filter(x=>x!==id):[...l.expanded,id]}))};
  const reveal=(dest:Destination)=>{setFolder(dest.notebook_id);setSelectedSection(dest.section_id);setView('all');setQuery('');setLayout(l=>({...l,expanded:[...new Set([...l.expanded,dest.notebook_id])],expandedSections:[...new Set([...l.expandedSections,...sectionPath(sections,dest.section_id).map(s=>s.id)])]}))};
  async function newSection(notebookId=folder,parentId=selectedSection){
    if(notebookId===null){setStatus('Select a notebook first.');return}
    const name=window.prompt('Section name');if(!name?.trim())return;
    try{const s=await api<Section>('api/v3/sections',{method:'POST',body:JSON.stringify({name,notebook_id:notebookId,parent_id:parentId})});setSections(old=>[...old,s]);reveal({notebook_id:notebookId,section_id:parentId});setSelectedSection(s.id);setLayout(l=>({...l,expandedSections:[...new Set([...l.expandedSections,s.id])]}));refresh()}catch(e){error(e)}
  }
  const sectionTarget=(s:Section):MoveTarget=>({kind:'section',id:s.id,name:s.name,notebook_id:s.notebook_id,section_id:s.parent_id});
  const documentTarget=(n:NavigationNote):MoveTarget=>({kind:'document',id:n.id,name:n.title,notebook_id:n.notebook_id??notebooks.find(b=>b.name.toLowerCase()==='inbox')?.id??0,section_id:n.section_id??null,updated_at:n.updated_at});
  function startMove(target:MoveTarget,dest:Destination={notebook_id:target.notebook_id,section_id:target.section_id}){
    if(dirty||busy){setStatus('Save the open document before moving items.');return}
    if(target.kind==='section'&&sectionPath(sections,dest.section_id).some(s=>s.id===target.id)){setStatus('Cannot move a section into itself or its descendant.');return}
    setSectionMenu(null);setDocumentMenu(null);setMove({target,dest});
  }
  async function performMove(target:MoveTarget,dest:Destination){
    if(dirty||busy)throw new Error('Save the open document before moving items.');
    setBusy(true);
    try{
      const payload=target.kind==='section'?{notebook_id:dest.notebook_id,parent_id:dest.section_id}:{...dest,expected_updated_at:target.updated_at};
      await api(target.kind==='section'?'api/v3/sections/'+target.id:'api/notes/'+target.id,{method:'PATCH',body:JSON.stringify(payload)});
      if(note&&(target.kind==='document'?note.id===target.id:sectionPath(sections,note.section_id).some(s=>s.id===target.id)))populate(await api<Note>('api/notes/'+note.id),false);
      reveal(dest);if(target.kind==='section')setLayout(l=>({...l,expandedSections:[...new Set([...l.expandedSections,target.id])]}));
      refresh();setStatus('Moved '+target.name);
    }finally{setBusy(false)}
  }
  function dragStart(e:React.DragEvent,target:MoveTarget){if(dirty||busy){e.preventDefault();setStatus('Save the open document before moving items.');return}dragTarget.current=target;e.dataTransfer.effectAllowed='move';e.dataTransfer.setData('text/plain','Notes item')}
  function dropProps(dest:Destination){return {onDragOver:(e:React.DragEvent)=>{if(dragTarget.current){e.preventDefault();e.dataTransfer.dropEffect='move'}},onDrop:(e:React.DragEvent)=>{if(dragTarget.current){e.preventDefault();e.stopPropagation();const target=dragTarget.current;dragTarget.current=null;startMove(target,dest)}}}}
  async function sectionAction(s:Section,action:'rename'|'delete'|'up'|'down'){
    setSectionMenu(null);
    try{if(action==='delete'){if(!window.confirm('Delete empty section '+s.name+'?'))return;await api('api/v3/sections/'+s.id,{method:'DELETE'});if(selectedSection===s.id)setSelectedSection(s.parent_id)}
    else{const name=action==='rename'?window.prompt('Section name',s.name):null;if(action==='rename'&&!name?.trim())return;await api('api/v3/sections/'+s.id,{method:'PATCH',body:JSON.stringify(action==='rename'?{name}:{delta:action==='up'?-1:1})})}refresh()}catch(e){error(e)}
  }
  async function renameNotebook(n:Notebook){
    const name=window.prompt('Notebook name',n.name);if(!name?.trim())return;
    try{await api('api/notebooks/'+n.id,{method:'PATCH',body:JSON.stringify({name})});setNotebooks(await api('api/notebooks'));refresh();setStatus('Notebook renamed')}catch(e){error(e)}
  }
  async function renameDocument(n:NavigationNote){
    if(busy||dirty){setStatus('Save the open document before renaming items.');return}
    const title=window.prompt('Document name',n.title);if(!title?.trim())return;
    setBusy(true);try{const updated=await api<Note>('api/notes/'+n.id,{method:'PATCH',body:JSON.stringify({title,expected_updated_at:n.updated_at})});if(note?.id===n.id)populate(updated,false);refresh();setStatus('Document renamed')}catch(e){error(e)}finally{setBusy(false)}
  }
  const docButton=(n:NavigationNote,showNotebook=false)=><div key={n.id} className="tree-row"><button draggable={!busy&&!dirty} onDragStart={e=>dragStart(e,documentTarget(n))} onDragEnd={()=>{dragTarget.current=null}} disabled={busy} onContextMenu={e=>{e.preventDefault();setDocumentMenu(n)}} onClick={()=>open(n.id)} className={'tree-document '+(note?.id===n.id?'selected':'')} aria-current={note?.id===n.id?'page':undefined}><span aria-hidden="true" className="document-icon"/> <span className="tree-title">{n.title||'Untitled'}{showNotebook&&<small>{[notebooks.find(b=>b.id===n.notebook_id)?.name||'Unassigned',...sectionPath(sections,n.section_id).map(s=>s.name)].join(' / ')}</small>}</span></button><button className="tree-action" aria-label={'Document actions '+n.title} onClick={()=>setDocumentMenu(n)}>⋯</button></div>;
  function renderSections(notebookId:number,parent:number|null,seen=new Set<number>()):React.ReactNode{
    return sectionChildren(sections,notebookId,parent).filter(s=>!seen.has(s.id)).map(s=>{
      const expanded=layout.expandedSections.includes(s.id),children=(groups.get(notebookId)||[]).filter(n=>n.section_id===s.id);
      return <div key={s.id} className="section-group"><div className="tree-row" {...dropProps({notebook_id:notebookId,section_id:s.id})}><button draggable={!busy&&!dirty} onDragStart={e=>dragStart(e,sectionTarget(s))} onDragEnd={()=>{dragTarget.current=null}} className={'notebook-row section-row '+(selectedSection===s.id?'selected':'')} aria-expanded={expanded} onContextMenu={e=>{e.preventDefault();setSectionMenu(s)}} onClick={()=>{setFolder(notebookId);setSelectedSection(s.id);setView('all');setQuery('');setLayout(l=>({...l,expandedSections:expanded?l.expandedSections.filter(id=>id!==s.id):[...l.expandedSections,s.id]}))}}><span className="chevron" aria-hidden="true">{expanded?'▾':'▸'}</span><span className="folder-icon" aria-hidden="true"/><span className="tree-title">{s.name}</span><span className="tree-count">{children.length}</span></button><button className="tree-action" aria-label={'Section actions '+s.name} onClick={()=>setSectionMenu(s)}>⋯</button></div>{expanded&&<div className="notebook-children">{renderSections(notebookId,s.id,new Set([...seen,s.id]))}{children.map(n=>docButton(n))}</div>}</div>
    })
  }
  const layoutStyle={'--navigation-width':layout.navigationWidth+'px','--assistant-width':layout.assistantWidth+'px','--split-first':layout.split+'fr','--split-second':(100-layout.split)+'fr'} as React.CSSProperties;
  return <div className="workspace" style={layoutStyle}>
    <header className="top"><div className="brand"><span className="logo">N</span><strong>Notes</strong><small>3.0 · Phase 7</small></div><input className="search" aria-label="Search workspace" placeholder="Search workspace…" value={query} onChange={e=>setQuery(e.target.value)}/><select className="search-scope" aria-label="Search scope" value={searchScope} onChange={e=>setSearchScope(e.target.value)}><option value="all">All notebooks</option><option value="notebook" disabled={folder===null}>Selected notebook</option><option value="section" disabled={selectedSection===null}>Selected section</option></select><div className="topActions"><button onClick={()=>openKnowledge()}>Knowledge</button>{workspaceState?.available&&<button onClick={()=>setWorkspaceOpen(true)} disabled={busy||dirty}>{workspaceState.provisioned?'Private workspace':'Set up workspace'}</button>}<button onClick={()=>setLeft(!left)} aria-label="Toggle navigation" aria-expanded={left}>Navigation</button><button onClick={()=>setRight(!right)} aria-label="Toggle assistant" aria-expanded={right}>Assistant</button><button onClick={()=>patchLayout({dark:!dark})}>{dark?'Light':'Dark'}</button><a href={url('')} className="button" onClick={e=>{if(!allowLeave())e.preventDefault()}}>Notes v2</a></div></header>
    <nav className="tabs" aria-label="Editor tools">{['Home','Insert','Review','Export'].map(x=><button className={ribbon===x?'active':''} onClick={()=>setRibbon(x)} key={x}>{x}</button>)}</nav>
    <div className="ribbon">
      {ribbon==='Home'&&<><button onClick={create} disabled={busy} className="primary">+ New document</button><button onClick={()=>setTemplateOpen(true)} disabled={busy||aiBusy}>New from template</button><button onClick={()=>setImportOpen(true)} disabled={busy}>Import Markdown</button><button onClick={save} disabled={!dirty||busy||!!note?.deleted}>Save</button><button onClick={()=>insert('**','**')} disabled={!editable}>Bold</button><button onClick={()=>insert('*','*')} disabled={!editable}>Italic</button><button onClick={()=>insert('\n## ')} disabled={!editable}>Heading</button><button onClick={()=>insert('\n- ')} disabled={!editable}>List</button></>}
      {ribbon==='Insert'&&<><button disabled={!editable} onClick={()=>openTechnicalEditor()}>Table</button><button disabled={!editable} onClick={()=>openTechnicalEditor('code')}>Code block</button><button disabled={!editable} onClick={()=>openTechnicalEditor('mermaid')}>Mermaid</button><button disabled={!editable} onClick={()=>openTechnicalEditor('math')}>Equation</button><button disabled={!editable} onClick={()=>openTechnicalEditor('graphviz')}>Graphviz source</button><label className={'button '+(!editable?'disabled':'')}>Attach file<input type="file" disabled={!editable} hidden onChange={e=>{const f=e.target.files?.[0];if(f)void attach(f);e.target.value=''}}/></label></>}
      {ribbon==='Review'&&<><button onClick={()=>setRight(true)}>AI review</button><button disabled={busy||dirty||aiBusy} onClick={()=>setOperationsOpen("ai")}>AI document operations</button><button disabled={busy||dirty||aiBusy} onClick={()=>setOperationsOpen("script")}>Python Script Studio</button><button onClick={()=>setDictionaryOpen(true)}>Custom dictionary</button><button onClick={()=>setSteOpen(true)}>STE vocabulary check</button></>}
      {ribbon==='Export'&&<>{[['md','Markdown'],['html','HTML'],['docx','Word'],['pdf','PDF']].map(([ext,label])=><a key={ext} className={'button '+(!note||dirty||busy?'disabled':'')} aria-disabled={!note||dirty||busy} href={note&&!dirty&&!busy?url('export/note/'+note.id+'.'+ext):undefined}>Export {label}</a>)}<button className="primary" disabled={!note||dirty||busy} onClick={()=>setExportOpen(true)}>Formatted export…</button><a className="button" href={url('export/backup.zip')}>Backup ZIP</a><span>{dirty?'Save before exporting.':'Use Formatted export for graphics and page layout.'}</span></>}
      <button disabled={!note||dirty||busy||aiBusy||note.deleted} onClick={()=>setHistoryOpen(true)}>Document history</button><button disabled={!note||dirty||busy||aiBusy||note.deleted} onClick={()=>setDocumentCompareOpen(true)}>Compare documents</button>{identity?.startsWith('["uda-owner",')&&<button disabled={!note||dirty||busy||aiBusy||note.deleted} onClick={()=>setServerDraftOpen(true)}>Server draft recovery</button>}<div className="mode" aria-label="Editor mode">{(['source','split','preview','compare'] as const).map(x=><button key={x} className={mode===x?'active':''} aria-pressed={mode===x} disabled={x==='compare'&&(!note||dirty||note.deleted)||aiBusy} onClick={()=>{if(x==='compare'&&proposal?.kind!=='content'){if(proposal&&!window.confirm('Replace the existing proposal?'))return;if(!note)return;setProposal({noteId:note.id,baseVersion:note.updated_at,base:{...draft},kind:'content',value:draft.content})}setMode(x)}}>{x}</button>)}</div><button disabled={!note||dirty||busy||aiBusy||note.deleted} onClick={()=>{setPrintOpen(true);setExportOpen(true)}}>Print layout</button>{mode==='split'&&<button className={layout.sync?'active sync-toggle':'sync-toggle'} aria-pressed={layout.sync} onClick={()=>patchLayout({sync:!layout.sync})}>Sync scroll</button>}
    </div>
    <div className="workarea">
    {left&&<><aside className="navigation" aria-label="Document navigation">
      <h2>Workspace</h2>{[['all','My documents'],['favourites','Favourites'],['pinned','Pinned'],['recent','Recent documents'],['archive','Archive'],['trash','Trash']].map(([v,label])=><button key={v} className={'navitem '+(view===v&&!folder&&!hasSearch?'selected':'')} onClick={()=>toggle(v)}>{label}</button>)}
      {showResults&&<section className="filtered-results" aria-label="Filtered documents">
        <h2>{hasSearch?'Search results':view==='recent'?'Recent documents':view.charAt(0).toUpperCase()+view.slice(1)} <span>{results.length}</span></h2>
        {(view==='recent'&&!hasSearch?navState:searchState)==='loading'?<p className="tree-hint">Loading…</p>:(view==='recent'&&!hasSearch?navState:searchState)==='error'?<button onClick={refresh}>Retry</button>:results.length?results.map(n=>docButton(n,true)):<p className="tree-hint">No matching documents.</p>}
        {hasSearch&&results.length>=200&&<p className="tree-hint">First 200 matches. Refine your search.</p>}
      </section>}
      <div className="sidebar-head"><h2>Notebooks</h2><button onClick={newFolder} aria-label="Create notebook">+</button><button onClick={()=>newSection()} disabled={folder===null} aria-label="Create section">+ Section</button></div>
      {navState==='loading'&&<p className="tree-hint">Loading documents…</p>}{navState==='error'&&<button onClick={refresh}>Retry notebook list</button>}
      {notebooks.map(n=>{const children=groups.get(n.id)||[],expanded=layout.expanded.includes(n.id);return <div key={n.id} className="notebook-group"><div className="tree-row"><button {...dropProps({notebook_id:n.id,section_id:null})} onContextMenu={e=>{e.preventDefault();setNotebookMenu(n)}} className={'notebook-row '+(folder===n.id&&selectedSection===null?'selected':'')} aria-expanded={expanded} aria-controls={'notebook-'+n.id} onClick={()=>selectNotebook(n.id)}><span aria-hidden="true" className="chevron">{expanded?'▾':'▸'}</span><span className="folder-icon" aria-hidden="true"/><span className="tree-title">{n.name}</span><span className="tree-count">{children.length}</span></button><button className="tree-action" aria-label={'Notebook actions '+n.name} onClick={()=>setNotebookMenu(n)}>⋯</button></div><div id={'notebook-'+n.id} hidden={!expanded} className="notebook-children">{expanded&&renderSections(n.id,null)}{expanded&&children.filter(n=>!n.section_id||!sections.some(s=>s.id===n.section_id&&s.notebook_id===n.notebook_id)).map(n=>docButton(n))}{expanded&&!children.length&&!sections.some(s=>s.notebook_id===n.id)&&navState==='ready'&&<p className="tree-hint">No documents</p>}</div></div>})}
      {!!groups.get(null)?.length&&<div className="notebook-group"><button className="notebook-row" aria-expanded={unassignedOpen} onClick={()=>{setUnassignedOpen(x=>!x);setFolder(null);setSelectedSection(null);setSearchScope('all');setView('all');setQuery('')}}><span aria-hidden="true" className="chevron">{unassignedOpen?'▾':'▸'}</span><span className="folder-icon" aria-hidden="true"/><span className="tree-title">Unassigned</span><span className="tree-count">{groups.get(null)?.length}</span></button>{unassignedOpen&&<div className="notebook-children">{groups.get(null)?.map(n=>docButton(n))}</div>}</div>}
    </aside>{!mobile&&<ResizeGrip label="Resize navigation" value={layout.navigationWidth} min={160} max={460} change={n=>patchLayout({navigationWidth:n})}/>}</>}
    <main className="document">
      {note?<><div className="document-header"><span>{[notebooks.find(n=>n.id===draft.notebook_id)?.name||'Inbox',...sectionPath(sections,draft.section_id).map(s=>s.name),note.title].join(' / ')}</span><span>{note.deleted?'In Trash':dirty?'Unsaved changes':'Saved'}</span></div><input className="title" aria-label="Document title" value={draft.title} disabled={!editable} onChange={e=>update({title:e.target.value})}/><div className="metadata"><label>Notebook <select value={draft.notebook_id??''} disabled={!editable} onChange={e=>update({notebook_id:Number(e.target.value),section_id:null})}>{draft.notebook_id===null&&<option value="" disabled>Unassigned</option>}{notebooks.map(n=><option key={n.id} value={n.id}>{n.name}</option>)}</select></label><label>Section <select aria-label="Document section" value={draft.section_id??''} disabled={!editable} onChange={e=>update({section_id:e.target.value?Number(e.target.value):null})}><option value="">Notebook root</option>{sectionOptions(sections,draft.notebook_id).map(s=><option key={s.id} value={s.id}>{s.label}</option>)}</select></label><label>Tags <input value={draft.tags} disabled={!editable} onChange={e=>update({tags:e.target.value})} placeholder="Comma-separated"/></label></div>
      {mode==='compare'?proposal?.kind==='content'?<Comparison proposal={proposal} onEdit={value=>{if(!aiBusy&&proposalMatches(proposal,note,draft)&&!proposal.steComparison)setProposal(p=>p&&({...p,value}))}} onApply={apply} onDiscard={()=>{clearCheckpoint();setProposal(null);setMode('split')}} onCopy={()=>void saveComparisonCopy()} streaming={streaming} onStop={()=>streamController.current?.abort()} onAcceptPartial={()=>{if(!aiBusy&&proposal.incomplete&&window.confirm("This generation did not complete. Review the entire draft for missing content before using it. Accept the partial draft for further editing?"))setProposal(p=>p&&({...p,incomplete:false}))}} canCopy={!proposal.incomplete&&proposalMatches(proposal,note,draft)&&!busy&&!note.deleted&&(!proposal.steComparison||steReviewed)&&typeof proposal.value==='string'&&proposal.value.length<=200000} canEdit={proposalMatches(proposal,note,draft)&&!busy&&!note.deleted} recovery={recovery} recoveryAvailable={recoveryAvailable} onRecovery={changeRecovery} canApply={!proposal.incomplete&&proposalMatches(proposal,note,draft)&&!busy&&!note.deleted&&(!proposal.steComparison||steReviewed)&&proposal.value!==proposal.base.content} busy={aiBusy||busy} sync={layout.sync} onSync={()=>patchLayout({sync:!layout.sync})} split={layout.split} onSplit={n=>patchLayout({split:n})} stacked={stacked}/>:<p>No comparison proposal. Select another view or run a rewrite.</p>:<div className={'editor-grid '+mode} ref={editorGrid}>{mode!=='preview'&&<textarea ref={editor} onScroll={e=>syncFrom(e.currentTarget)} aria-label="Markdown source" className="source" disabled={!editable} value={draft.content} onChange={e=>update({content:e.target.value})} spellCheck={false}/>}
      {mode==='split'&&<ResizeGrip label="Resize source and preview" value={layout.split} min={20} max={80} step={5} scale={100/Math.max(splitSize-8,1)} orientation={stacked?'horizontal':'vertical'} change={n=>patchLayout({split:n})}/>}
      {mode!=='source'&&<section ref={preview} onScroll={e=>syncFrom(e.currentTarget)} aria-label="Document preview" className="preview" tabIndex={0}><Preview key={note.id} content={draft.content}/></section>}</div>}
      {!!note.attachments?.length&&<div className="attachments">Attachments: {note.attachments.map(a=><React.Fragment key={a.id}><a href={url('attachments/'+a.id)} target="_blank" rel="noopener noreferrer">{a.name}</a>{/\.(png|jpe?g)$/i.test(a.name)&&<button disabled={!editable} aria-label={'Insert image '+a.name} onClick={()=>insert('\n\n!['+a.name.replace(/[\[\]\\]/g,'')+'](attachments/'+a.id+')\n\n')}>Insert image</button>}</React.Fragment>)}</div>}</>:<div className="empty"><h1>Your workspace</h1><p>Select a document or create a new one.</p><button className="primary" onClick={create} disabled={busy}>New document</button><p>Use Notes v2 for existing advanced settings and history operations during this preview.</p></div>}
    </main>
    {right&&<>{!mobile&&<ResizeGrip label="Resize assistant" value={layout.assistantWidth} min={220} max={500} scale={-1} change={n=>patchLayout({assistantWidth:n})}/>}<aside className="assistant" aria-label="AI Assistant"><div className="sidebar-head"><h2>AI Assistant</h2><button onClick={()=>setRight(false)} aria-label="Close assistant">×</button></div><div className="assistant-scroll"><label>Context<select value={scope} onChange={e=>setScope(e.target.value)}><option value="current">Current document</option><option value="all">All notes</option><option value="knowledge">Built-in knowledge only</option><option value="section" disabled={selectedSection===null}>Selected section and subsections</option></select></label><label className="knowledge-check"><input type="checkbox" checked={scope==='knowledge'||includeKnowledge} disabled={scope==='knowledge'} onChange={e=>setIncludeKnowledge(e.target.checked)}/>Include built-in reference material</label><label className="knowledge-check"><input type="checkbox" checked={scope!=='knowledge'&&includeDictionary} disabled={scope==='knowledge'} onChange={e=>setIncludeDictionary(e.target.checked)}/>Include matching approved custom terminology</label><label className="knowledge-check"><input type="checkbox" checked={scope==='current'&&includeSte} disabled={scope!=='current'||!note} onChange={e=>setIncludeSte(e.target.checked)}/>Include current document vocabulary findings in AI request</label><h3>Skills</h3><div className="skills">{skills.map(s=><button key={s.id} disabled={scope==='knowledge'||!note||dirty||aiBusy||note.deleted} onClick={()=>skill(s.id)}>{s.label}</button>)}</div>
    {proposal&&<section className="proposal"><h3>Proposed {proposal.kind} change</h3><p>Document {proposal.noteId}. Review before applying.</p>{proposal.steComparison&&<section className="ste-comparison"><h4>STE rewrite evidence</h4><p>{proposal.steComparison.profile} · {proposal.steComparison.reference?.issue??'No imported reference'} · approximate findings, not compliance</p><table><thead><tr><th>Finding</th><th>Before</th><th>After</th></tr></thead><tbody>{(['vocabulary','writing'] as const).flatMap(group=>Array.from(new Set([...Object.keys(proposal.steComparison!.before[group]),...Object.keys(proposal.steComparison!.after[group])])).map(key=><tr key={group+key}><td>{key.replaceAll('_',' ')}</td><td>{proposal.steComparison!.before[group][key]??0}</td><td>{proposal.steComparison!.after[group][key]??0}</td></tr>))}</tbody></table>{proposal.steComparison.warnings.map(w=><p role="alert" key={w}>{w}</p>)}</section>}{proposal.kind==='content'?<button onClick={()=>setMode('compare')}>Open comparison</button>:<pre>{Array.isArray(proposal.value)?proposal.value.join(', '):proposal.value}</pre>}{proposal.steComparison&&<label className="knowledge-check"><input type="checkbox" checked={steReviewed} onChange={e=>setSteReviewed(e.target.checked)}/>I reviewed the original and proposal, including technical meaning, facts and warnings.</label>}{proposal.kind!=='content'&&<div className="actions"><button className="primary" disabled={!note||!proposalMatches(proposal,note,draft)||busy||aiBusy} onClick={apply}>Apply to draft</button><button onClick={()=>setProposal(null)}>Reject</button></div>}</section>}
    <div className="chat" aria-live="polite">{chat.map((c,i)=><section key={i}><strong>{c.role}</strong><p>{c.text}</p>{!!c.references?.length&&<div className="knowledge-references"><small>References supplied</small>{c.references.map(ref=><button key={ref.citation} onClick={()=>openKnowledge(ref)}>{ref.heading} · {ref.version}</button>)}</div>}{!!c.dictionary_references?.length&&<div className="knowledge-references"><small>Custom terms supplied (not STE approval)</small>{c.dictionary_references.map(ref=><span key={ref.id}>{ref.term} · v{ref.version} · {ref.scope}</span>)}</div>}{c.ste_evidence&&<div className="knowledge-references"><small>Vocabulary evidence supplied (not compliance)</small><span>{c.ste_evidence.reference?.issue??'No imported reference'} · {Object.values(c.ste_evidence.counts).reduce((a,b)=>a+b,0)} word occurrences</span></div>}</section>)}{aiBusy&&<p>Working…</p>}</div></div><form onSubmit={e=>{e.preventDefault();void ask()}}><textarea aria-label="Ask AI" placeholder="Ask about your documents…" value={question} onChange={e=>setQuestion(e.target.value)}/><button className="primary" type="submit" disabled={aiBusy||!question.trim()||(scope==='section'&&selectedSection===null)}>Send</button><button type="button" disabled={aiBusy||!question.trim()||!note||dirty||note.deleted||scope!=='current'} onClick={()=>void ask(true)}>{proposal?.kind==='content'?'Refine comparison':'Rewrite in Compare'}</button></form></aside></>}
    </div>
    <footer role="status"><span>{status}</span><span>{note?draft.content.trim().split(/\s+/).filter(Boolean).length+' words · '+(dirty?'Unsaved changes':'Saved'):'No document selected'} · Single-user preview</span></footer>
    {operationsOpen&&<AiOperationsDialog scriptMode={operationsOpen==="script"} documents={navigation} notebooks={notebooks} sections={sections} currentId={note?.id??null} onClose={()=>setOperationsOpen(false)} onApplied={async ids=>{refresh();if(note&&ids.includes(note.id)){try{populate(await api<Note>('api/notes/'+note.id))}catch(e){setStatus('Plan applied; reopen the document to refresh.');return}}setStatus('Approved document operations applied.')}}/>}
    {steOpen&&<SteDialog note={note} source={draft.content} canRewrite={!!note&&!note.deleted&&!dirty&&!aiBusy&&!!draft.content.trim()&&draft.content.length<=18000} onRewrite={profile=>{setSteOpen(false);setRight(true);void skill('ste_rewrite',profile)}} onClose={()=>setSteOpen(false)} onLocate={row=>{setSteOpen(false);setMode('source');const a=draft.content.slice(0,row.start).replace(/\r\n/g,'\n').length,b=draft.content.slice(0,row.end).replace(/\r\n/g,'\n').length;requestAnimationFrame(()=>{editor.current?.focus();editor.current?.setSelectionRange(a,b)})}}/>}
    {dictionaryOpen&&<DictionaryDialog note={note} onClose={()=>setDictionaryOpen(false)}/>}
    {exportOpen&&note&&<ExportDialog note={note} identity={identity} printLayout={printOpen} onClose={()=>{setPrintOpen(false);setExportOpen(false)}} loadMermaid={loadMermaid}/>}
    {knowledgeOpen&&<KnowledgeDialog initial={knowledgeOpen.initial} onClose={()=>setKnowledgeOpen(null)} renderPreview={text=><Preview content={text}/>} onInsert={editable&&note?.id===knowledgeOpen.noteId?text=>{if(!editable||note?.id!==knowledgeOpen.noteId||draft.content!==knowledgeOpen.source)throw new Error('Document changed. Reopen Knowledge first.');update({content:draft.content+(draft.content?'\n\n':'')+text+'\n'});setKnowledgeOpen(null);if(mode==='preview')setMode('split')}:undefined}/>}
    {blockEdit&&<BlockEditor source={blockEdit.source} start={blockEdit.start} end={blockEdit.end} kind={blockEdit.kind} onClose={()=>setBlockEdit(null)} onApply={content=>{if(!editable||note?.id!==blockEdit.noteId||draft.content!==blockEdit.source)throw new Error('Document changed. Reopen the block editor.');update({content});setBlockEdit(null);if(mode==='preview')setMode('split')}}/>}
    {tableEdit&&<TableEditor source={tableEdit.source} start={tableEdit.start} end={tableEdit.end} onClose={()=>setTableEdit(null)} onApply={content=>{if(!editable||note?.id!==tableEdit.noteId||draft.content!==tableEdit.source)throw new Error('Document changed. Reopen the table editor.');update({content});setTableEdit(null);if(mode==='preview')setMode('split')}}/>}
    {notebookMenu&&<div className="modal"><section role="dialog" aria-label="Notebook actions"><h2>{notebookMenu.name}</h2><div className="section-actions"><button onClick={()=>{setNotebookMenu(null);void newSection(notebookMenu.id,null)}}>New section</button><button disabled={notebookMenu.name.toLowerCase()==='inbox'} onClick={()=>{setNotebookMenu(null);void renameNotebook(notebookMenu)}}>Rename</button><button onClick={()=>setNotebookMenu(null)}>Close</button></div></section></div>}
    {documentMenu&&<div className="modal"><section role="dialog" aria-label="Document actions"><h2>{documentMenu.title}</h2><div className="section-actions"><button onClick={()=>{setDocumentMenu(null);void renameDocument(documentMenu)}}>Rename</button><button onClick={()=>startMove(documentTarget(documentMenu))}>Move to…</button><button onClick={()=>setDocumentMenu(null)}>Close</button></div></section></div>}
    {sectionMenu&&<div className="modal"><section role="dialog" aria-label="Section actions"><h2>{sectionMenu.name}</h2><div className="section-actions"><button onClick={()=>{setSectionMenu(null);void newSection(sectionMenu.notebook_id,sectionMenu.id)}}>New subsection</button><button onClick={()=>startMove(sectionTarget(sectionMenu))}>Move to…</button><button onClick={()=>sectionAction(sectionMenu,'rename')}>Rename</button><button onClick={()=>sectionAction(sectionMenu,'up')}>Move up</button><button onClick={()=>sectionAction(sectionMenu,'down')}>Move down</button><button onClick={()=>sectionAction(sectionMenu,'delete')}>Delete empty section</button><button onClick={()=>setSectionMenu(null)}>Close</button></div></section></div>}
    {move&&<MoveDialog target={move.target} initial={move.dest} notebooks={notebooks} sections={sections} onClose={()=>setMove(null)} onMove={dest=>performMove(move.target,dest)}/>}
    {workspaceOpen&&workspaceState&&<PrivateWorkspaceDialog state={workspaceState} onChange={setWorkspaceState} onClose={()=>setWorkspaceOpen(false)}/>}
    {serverDraftOpen&&note&&<ServerDraftDialog note={note} draft={draft} proposal={proposal} onClose={()=>setServerDraftOpen(false)} onRecover={state=>{
      if(busy||aiBusy)throw new Error('Wait for the current operation to finish.');
      const next=restoreServerDraft(note,draft,state);
      if(proposal&&!window.confirm('Replace the open comparison with the saved server recovery draft?'))return;
      clearCheckpoint();setProposal(next);setSteReviewed(false);setMode('compare');setServerDraftOpen(false);
      if(mobile)setMobilePanel(null);
      setStatus('Server draft recovered. Review and approve before applying or saving.');
    }}/>}
    {documentCompareOpen&&note&&<DocumentComparisonDialog note={note} notebooks={notebooks} sections={sections} onClose={()=>setDocumentCompareOpen(false)} onCompare={(detail,selected)=>{
      if(busy||aiBusy)throw new Error('Wait for the current operation to finish.');
      const next=documentProposal(note,draft,detail,selected);
      if(proposal&&!window.confirm('Replace the open comparison with this document snapshot?'))return;
      clearCheckpoint();setProposal(next);setSteReviewed(false);setMode('compare');setDocumentCompareOpen(false);
      if(mobile)setMobilePanel(null);
      setStatus('Comparing with document #'+selected.id+'. Review selected changes and save only the destination.');
    }}/>}
    {historyOpen&&note&&<HistoryDialog note={note} onClose={()=>setHistoryOpen(false)} onCompare={(detail,id)=>{
      if(busy||aiBusy)throw new Error('Wait for the current operation to finish.');
      const next=historicalProposal(note,draft,detail,id);
      if(proposal&&!window.confirm('Replace the existing comparison proposal with this saved revision?'))return;
      clearCheckpoint();setProposal(next);setSteReviewed(false);setMode('compare');setHistoryOpen(false);
      if(mobile)setMobilePanel(null);
      setStatus('Comparing the current document with saved revision #'+id+'. Review and approve before saving.');
    }}/>}
    {templateOpen&&<DocumentTemplateDialog identity={identity} currentSource={note&&!note.deleted?draft.content:null} destination={(notebooks.find(n=>n.id===folder)?.name??'Inbox')+(selectedSection!==null?' / '+sectionPath(sections,selectedSection).map(p=>p.name).join(' / '):'')} onClose={()=>setTemplateOpen(false)} onCreate={createFromTemplate}/>}
    {importOpen&&<MarkdownImportDialog notebooks={notebooks} sections={sections} initialNotebook={folder} initialSection={selectedSection} onClose={()=>setImportOpen(false)} onImported={imported}/>}
  </div>
}
createRoot(document.getElementById('notes-workspace')!).render(<Workspace/>);
