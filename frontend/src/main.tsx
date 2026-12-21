import React, {useEffect,useMemo,useRef,useState} from 'react';
import {createRoot} from 'react-dom/client';
import {api, buildTable,draftFor,proposalMatches,sameDraft,url,clamp,normaliseLayout,defaultLayout,groupedNotes,syncedScroll,fetchNavigation,validateMarkdownSelection,type MarkdownImportResult,type LayoutPreferences,type NavigationNote,type Note,type Summary,type Notebook,type Draft,type Proposal} from './workspace';
import './style.css';
import 'highlight.js/styles/github.css';

const empty: Draft={title:'',content:'',tags:'',notebook_id:null};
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
        const hl=(await import('highlight.js')).default;
        if(cancelled||!host.current)return;
        const codes=Array.from(host.current.querySelectorAll<HTMLElement>('pre > code'));
        for(const code of codes){
          if(code.classList.contains('language-mermaid')){
            try{
              const [mermaid,{default:purify}]=await Promise.all([loadMermaid(),import('dompurify')]);
              if(cancelled||!code.isConnected)return;
              mermaid.initialize({startOnLoad:false,securityLevel:'strict',htmlLabels:false,flowchart:{htmlLabels:false},maxTextSize:50000});
              const result=await mermaid.render('diagram-'+String(++diagramSequence),code.textContent||'');
              if(cancelled||!code.isConnected)return;
              const block=document.createElement('div'); block.className='diagram';
              block.innerHTML=purify.sanitize(result.svg,{USE_PROFILES:{svg:true,svgFilters:true}});
              code.parentElement?.replaceWith(block);
            }catch{if(!cancelled){setError('A Mermaid diagram could not render. Its source is retained.');}}
          }else if(code.className&&hl.getLanguage(code.className.replace('language-',''))){hl.highlightElement(code);}
        }
      }catch(e){if(!cancelled)setError(String(e));}
    };
    const timer=window.setTimeout(render,250);
    return()=>{cancelled=true;controller.abort();window.clearTimeout(timer);};
  },[content]);
  return <>{error&&<p role="alert" className="notice">{error}</p>}<div className="rendered" ref={host}/></>;
}
const preferenceKey='notes-v3-layout:'+new URL('.',document.baseURI).pathname;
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
function MarkdownImportDialog({notebooks,initialNotebook,onClose,onImported}:{notebooks:Notebook[];initialNotebook:number|null;onClose:()=>void;onImported:(result:MarkdownImportResult)=>void}){
  const dialog=useRef<HTMLDialogElement>(null),submitting=useRef(false);
  const [files,setFiles]=useState<File[]>([]),[destination,setDestination]=useState(initialNotebook!==null&&notebooks.some(n=>n.id===initialNotebook)?String(initialNotebook):'');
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
      form.set('notebook_id',destination);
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
      <label>Destination notebook<select aria-label="Import destination notebook" value={destination} disabled={busy} onChange={e=>setDestination(e.target.value)}><option value="">Inbox (default)</option>{notebooks.map(n=><option key={n.id} value={n.id}>{n.name}</option>)}</select></label>
      <label className="import-picker">Markdown files<input aria-label="Markdown files" type="file" multiple accept=".md,.markdown" disabled={busy} onChange={e=>{setFiles(Array.from(e.target.files||[]));setError('')}}/></label>
      <small>UTF-8 · Up to 25 files · 2 MiB each · 10 MiB total</small>
      {!!files.length&&<><p className="import-summary">{files.length} selected · {Math.ceil(total/1024)} KiB</p><ul className="import-file-list">{files.map((f,i)=><li key={i}><span>{f.name}</span><small>{Math.ceil(f.size/1024)} KiB</small></li>)}</ul></>}
      {(validation||error)&&<p role="alert" className="notice">{validation||error}</p>}
      <p className="import-hint">Titles come from filenames. Markdown, including links and front matter, remains in the document source. Referenced assets are not imported.</p>
      <div className="actions"><button className="primary" type="submit" disabled={busy||!files.length||!!validation}>{busy?'Importing…':files.length?'Import '+files.length+' document'+(files.length===1?'':'s'):'Import documents'}</button><button type="button" disabled={busy} onClick={close}>Cancel</button></div>
    </form>
  </dialog>;
}
function Workspace(){
  const [notes,setNotes]=useState<Summary[]>([]),[notebooks,setNotebooks]=useState<Notebook[]>([]),[note,setNote]=useState<Note|null>(null);
  const [draft,setDraft]=useState<Draft>(empty),[query,setQuery]=useState(''),[view,setView]=useState('all'),[folder,setFolder]=useState<number|null>(null);
  const [layout,setLayout]=useState<LayoutPreferences>(readLayout),[status,setStatus]=useState('Ready'),[busy,setBusy]=useState(false),[aiBusy,setAiBusy]=useState(false);
  const {mode,dark}=layout;
  const patchLayout=(patch:Partial<LayoutPreferences>)=>setLayout(l=>({...l,...patch}));
  const setMode=(m:LayoutPreferences['mode'])=>patchLayout({mode:m});
  const [importOpen,setImportOpen]=useState(false);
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
  const [skills,setSkills]=useState<Skill[]>([]),[question,setQuestion]=useState(''),[scope,setScope]=useState('current'),[chat,setChat]=useState<{role:string;text:string}[]>([]);
  const [proposal,setProposal]=useState<Proposal|null>(null),[forceRevision,setForceRevision]=useState(false),[tableOpen,setTableOpen]=useState(false),[rows,setRows]=useState(3),[columns,setColumns]=useState(3);
  const editor=useRef<HTMLTextAreaElement>(null), loadSequence=useRef(0);
  const dirty=!!note&&!sameDraft(draft,draftFor(note));
  const editable=!!note&&!note.deleted&&!busy;
  const update=(patch:Partial<Draft>)=>setDraft(d=>({...d,...patch}));
  function error(e:unknown){setStatus(e instanceof Error?e.message:String(e));}
  const refresh=()=>setListRevision(n=>n+1);
  useEffect(()=>{try{localStorage.setItem(preferenceKey,JSON.stringify(layout))}catch{/* Storage may be disabled. */}},[layout]);
  useEffect(()=>{
    const controller=new AbortController();
    setNavState('loading');
    fetchNavigation(controller.signal).then(data=>{if(!controller.signal.aborted){setNavigation(data);setNavState('ready')}}).catch(e=>{if(!controller.signal.aborted){setNavState('error');error(e)}});
    return()=>controller.abort();
  },[listRevision]);
  const hasSearch=query.trim().length>0;
  const showResults=hasSearch||view!=='all';
  useEffect(()=>{
    if(!hasSearch&&(view==='all'||view==='recent'))return;
    const controller=new AbortController();
    setSearchState('loading');setNotes([]);
    const params=new URLSearchParams({q:query,view:view==='recent'?'all':view});
    const timer=setTimeout(()=>api<Summary[]>('api/search?'+params,{signal:controller.signal}).then(data=>{if(!controller.signal.aborted){setNotes(data);setSearchState('ready')}}).catch(e=>{if(!controller.signal.aborted){setSearchState('error');error(e)}}),150);
    return()=>{controller.abort();clearTimeout(timer)};
  },[query,view,listRevision,hasSearch]);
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
  useEffect(()=>{api<Notebook[]>('api/notebooks').then(setNotebooks).catch(error);api<Skill[]>('api/ai/skills').then(setSkills).catch(error)},[]);
  useEffect(()=>{document.documentElement.dataset.theme=dark?'dark':'light'},[dark]);
  useEffect(()=>{const guard=(e:BeforeUnloadEvent)=>{if(dirty){e.preventDefault();e.returnValue=''}};window.addEventListener('beforeunload',guard);return()=>window.removeEventListener('beforeunload',guard)},[dirty]);
  const allowLeave=()=>!dirty||window.confirm('Discard unsaved changes to this document?');
  function populate(n:Note,reveal=true){setNote(n);setDraft(draftFor(n));setProposal(null);setForceRevision(false);setStatus('Opened '+n.title);setFolder(n.notebook_id);setLayout(l=>({...l,lastNote:n.id,expanded:reveal&&n.notebook_id!==null?[...new Set([...l.expanded,n.notebook_id])]:l.expanded}));if(reveal&&n.notebook_id===null)setUnassignedOpen(true)}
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
    try{populate(await api<Note>('api/notes',{method:'POST',body:JSON.stringify({title:'Untitled',content:'',notebook_id:folder})}));setView('all');setQuery('');if(mobile)setMobilePanel(null);refresh()}catch(e){error(e)}finally{setBusy(false)}
  }
  async function save(){
    if(!note||!dirty||busy||note.deleted)return;setBusy(true);setStatus('Saving…');
    try{const n=await api<Note>('api/notes/'+note.id,{method:'PATCH',body:JSON.stringify({...draft,tags:draft.tags.split(',').map(s=>s.trim()).filter(Boolean),expected_updated_at:note.updated_at,force_revision:forceRevision})});
      populate(n);setStatus('Saved');await refresh();
    }catch(e){error(e)}finally{setBusy(false)}
  }
  async function newFolder(){const name=window.prompt('Notebook name');if(!name?.trim())return;try{const created=await api<Notebook>('api/notebooks',{method:'POST',body:JSON.stringify({name})});setNotebooks(await api('api/notebooks'));setFolder(created.id);setView('all');setQuery('');setLayout(l=>({...l,expanded:[...new Set([...l.expanded,created.id])]}));setStatus('Notebook ready')}catch(e){error(e)}}
  function insert(text:string,wrap?:string){if(!editable)return;const el=editor.current;const a=el?.selectionStart??draft.content.length,b=el?.selectionEnd??a;const value=wrap?text+draft.content.slice(a,b)+wrap:text;update({content:draft.content.slice(0,a)+value+draft.content.slice(b)});if(mode==='preview')setMode('source');requestAnimationFrame(()=>{editor.current?.focus();editor.current?.setSelectionRange(a+value.length,a+value.length)})}
  async function ask(){const message=question.trim();if(!message||aiBusy)return;if(dirty){setStatus('Save document changes before sending its context to AI.');return}setQuestion('');setAiBusy(true);setChat(c=>[...c,{role:'You',text:message}]);try{const result=await api<{answer:string}>('api/ai/chat',{method:'POST',body:JSON.stringify({message,note_id:note?.id,scope})});setChat(c=>[...c,{role:'Assistant',text:result.answer}])}catch(e){setChat(c=>[...c,{role:'Error',text:String(e)}])}finally{setAiBusy(false)}}
  async function skill(id:string){
    if(!note||aiBusy||dirty||note.deleted){setStatus('Select and save a document before running an AI skill.');return}
    const base={...draft};const noteId=note.id,baseVersion=note.updated_at;setAiBusy(true);setProposal(null);
    try{const result=await api<{kind:string;value:string|string[]}>('api/ai/skill',{method:'POST',body:JSON.stringify({note_id:noteId,skill:id})});
      if(result.kind==='answer')setChat(c=>[...c,{role:'Assistant',text:String(result.value)}]);else setProposal({noteId,baseVersion,base,kind:result.kind,value:result.value});
    }catch(e){error(e)}finally{setAiBusy(false)}
  }
  function apply(){if(!note||!proposal||!proposalMatches(proposal,note,draft)){setStatus('Proposal is stale or is for another document. Run the skill again.');return}
    if(proposal.kind==='content'&&typeof proposal.value==='string')update({content:proposal.value});
    else if(proposal.kind==='title'&&typeof proposal.value==='string')update({title:proposal.value});
    else if(proposal.kind==='tags'&&Array.isArray(proposal.value))update({tags:proposal.value.join(', ')});
    else {setStatus('Unsupported proposal.');return}
    setForceRevision(true);setProposal(null);setStatus('Proposal applied to draft. Save to commit the revision.');
  }
  async function attach(file:File){if(!note||busy||dirty){setStatus('Save the document before attaching a file.');return}setBusy(true);const form=new FormData();form.append('file',file);try{await api('api/notes/'+note.id+'/attachments',{method:'POST',body:form});populate(await api('api/notes/'+note.id));await refresh()}catch(e){error(e)}finally{setBusy(false)}}
  function imported(result:MarkdownImportResult){
    setImportOpen(false);setFolder(result.notebook.id);setView('all');setQuery('');
    setLayout(l=>({...l,expanded:[...new Set([...l.expanded,result.notebook.id])]}));
    setLeft(true);refresh();setStatus('Imported '+result.imported.length+' document'+(result.imported.length===1?'':'s')+' into '+result.notebook.name);
  }
  const toggle=(v:string)=>{setView(v);setFolder(null);setQuery('')};
  const selectNotebook=(id:number)=>{setFolder(id);setView('all');setQuery('');setLayout(l=>({...l,expanded:l.expanded.includes(id)?l.expanded.filter(x=>x!==id):[...l.expanded,id]}))};
  const docButton=(n:NavigationNote,showNotebook=false)=><button key={n.id} disabled={busy} onClick={()=>open(n.id)} className={'tree-document '+(note?.id===n.id?'selected':'')} aria-current={note?.id===n.id?'page':undefined}><span aria-hidden="true" className="document-icon"/> <span className="tree-title">{n.title||'Untitled'}{showNotebook&&<small>{notebooks.find(b=>b.id===n.notebook_id)?.name||'Unassigned'}</small>}</span></button>;
  const layoutStyle={'--navigation-width':layout.navigationWidth+'px','--assistant-width':layout.assistantWidth+'px','--split-first':layout.split+'fr','--split-second':(100-layout.split)+'fr'} as React.CSSProperties;
  return <div className="workspace" style={layoutStyle}>
    <header className="top"><div className="brand"><span className="logo">N</span><strong>Notes</strong><small>3.0 · Phase 1.2</small></div><input className="search" aria-label="Search workspace" placeholder="Search workspace…" value={query} onChange={e=>setQuery(e.target.value)}/><div className="topActions"><button onClick={()=>setLeft(!left)} aria-label="Toggle navigation" aria-expanded={left}>Navigation</button><button onClick={()=>setRight(!right)} aria-label="Toggle assistant" aria-expanded={right}>Assistant</button><button onClick={()=>patchLayout({dark:!dark})}>{dark?'Light':'Dark'}</button><a href={url('')} className="button" onClick={e=>{if(!allowLeave())e.preventDefault()}}>Notes v2</a></div></header>
    <nav className="tabs" aria-label="Editor tools">{['Home','Insert','Review','Export'].map(x=><button className={ribbon===x?'active':''} onClick={()=>setRibbon(x)} key={x}>{x}</button>)}</nav>
    <div className="ribbon">
      {ribbon==='Home'&&<><button onClick={create} disabled={busy} className="primary">+ New document</button><button onClick={()=>setImportOpen(true)} disabled={busy}>Import Markdown</button><button onClick={save} disabled={!dirty||busy||!!note?.deleted}>Save</button><button onClick={()=>insert('**','**')} disabled={!editable}>Bold</button><button onClick={()=>insert('*','*')} disabled={!editable}>Italic</button><button onClick={()=>insert('\n## ')} disabled={!editable}>Heading</button><button onClick={()=>insert('\n- ')} disabled={!editable}>List</button></>}
      {ribbon==='Insert'&&<><button disabled={!editable} onClick={()=>setTableOpen(true)}>Table</button><button disabled={!editable} onClick={()=>insert('\n```python\n# Code\n```\n')}>Code block</button><button disabled={!editable} onClick={()=>insert('\n```mermaid\nflowchart LR\n A[Start] --> B[Finish]\n```\n')}>Mermaid</button><label className={'button '+(!editable?'disabled':'')}>Attach file<input type="file" disabled={!editable} hidden onChange={e=>{const f=e.target.files?.[0];if(f)void attach(f);e.target.value=''}}/></label></>}
      {ribbon==='Review'&&<><button onClick={()=>setRight(true)}>AI review</button><span>STE checks and shared review will be added in later phases.</span></>}
      {ribbon==='Export'&&<><a className={'button '+(!note||dirty?'disabled':'')} href={note&&!dirty?url('export/note/'+note.id+'.md'):undefined}>Export Markdown</a><a className="button" href={url('export/backup.zip')}>Backup ZIP</a><span>Word/PDF export is planned.</span></>}
      <div className="mode" aria-label="Editor mode">{(['source','split','preview'] as const).map(x=><button key={x} className={mode===x?'active':''} aria-pressed={mode===x} onClick={()=>setMode(x)}>{x}</button>)}</div>{mode==='split'&&<button className={layout.sync?'active sync-toggle':'sync-toggle'} aria-pressed={layout.sync} onClick={()=>patchLayout({sync:!layout.sync})}>Sync scroll</button>}
    </div>
    <div className="workarea">
    {left&&<><aside className="navigation" aria-label="Document navigation">
      <h2>Workspace</h2>{[['all','My documents'],['favourites','Favourites'],['pinned','Pinned'],['recent','Recent documents'],['archive','Archive'],['trash','Trash']].map(([v,label])=><button key={v} className={'navitem '+(view===v&&!folder&&!hasSearch?'selected':'')} onClick={()=>toggle(v)}>{label}</button>)}
      {showResults&&<section className="filtered-results" aria-label="Filtered documents">
        <h2>{hasSearch?'Search results':view==='recent'?'Recent documents':view.charAt(0).toUpperCase()+view.slice(1)} <span>{results.length}</span></h2>
        {(view==='recent'&&!hasSearch?navState:searchState)==='loading'?<p className="tree-hint">Loading…</p>:(view==='recent'&&!hasSearch?navState:searchState)==='error'?<button onClick={refresh}>Retry</button>:results.length?results.map(n=>docButton(n,true)):<p className="tree-hint">No matching documents.</p>}
        {hasSearch&&results.length>=200&&<p className="tree-hint">First 200 matches. Refine your search.</p>}
      </section>}
      <div className="sidebar-head"><h2>Notebooks</h2><button onClick={newFolder} aria-label="Create notebook">+</button></div>
      {navState==='loading'&&<p className="tree-hint">Loading documents…</p>}{navState==='error'&&<button onClick={refresh}>Retry notebook list</button>}
      {notebooks.map(n=>{const children=groups.get(n.id)||[],expanded=layout.expanded.includes(n.id);return <div key={n.id} className="notebook-group"><button className={'notebook-row '+(folder===n.id?'selected':'')} aria-expanded={expanded} aria-controls={'notebook-'+n.id} onClick={()=>selectNotebook(n.id)}><span aria-hidden="true" className="chevron">{expanded?'▾':'▸'}</span><span className="folder-icon" aria-hidden="true"/><span className="tree-title">{n.name}</span><span className="tree-count">{children.length}</span></button><div id={'notebook-'+n.id} hidden={!expanded} className="notebook-children">{expanded&&children.map(n=>docButton(n))}{expanded&&!children.length&&navState==='ready'&&<p className="tree-hint">No documents</p>}</div></div>})}
      {!!groups.get(null)?.length&&<div className="notebook-group"><button className="notebook-row" aria-expanded={unassignedOpen} onClick={()=>{setUnassignedOpen(x=>!x);setFolder(null);setView('all');setQuery('')}}><span aria-hidden="true" className="chevron">{unassignedOpen?'▾':'▸'}</span><span className="folder-icon" aria-hidden="true"/><span className="tree-title">Unassigned</span><span className="tree-count">{groups.get(null)?.length}</span></button>{unassignedOpen&&<div className="notebook-children">{groups.get(null)?.map(n=>docButton(n))}</div>}</div>}
    </aside>{!mobile&&<ResizeGrip label="Resize navigation" value={layout.navigationWidth} min={160} max={460} change={n=>patchLayout({navigationWidth:n})}/>}</>}
    <main className="document">
      {note?<><div className="document-header"><span>{note.notebook||'Inbox'} / Document {note.id}</span><span>{note.deleted?'In Trash':dirty?'Unsaved changes':'Saved'}</span></div><input className="title" aria-label="Document title" value={draft.title} disabled={!editable} onChange={e=>update({title:e.target.value})}/><div className="metadata"><label>Notebook <select value={draft.notebook_id??''} disabled={!editable} onChange={e=>update({notebook_id:Number(e.target.value)})}>{draft.notebook_id===null&&<option value="" disabled>Unassigned</option>}{notebooks.map(n=><option key={n.id} value={n.id}>{n.name}</option>)}</select></label><label>Tags <input value={draft.tags} disabled={!editable} onChange={e=>update({tags:e.target.value})} placeholder="Comma-separated"/></label></div>
      <div className={'editor-grid '+mode} ref={editorGrid}>{mode!=='preview'&&<textarea ref={editor} onScroll={e=>syncFrom(e.currentTarget)} aria-label="Markdown source" className="source" disabled={!editable} value={draft.content} onChange={e=>update({content:e.target.value})} spellCheck={false}/>}
      {mode==='split'&&<ResizeGrip label="Resize source and preview" value={layout.split} min={20} max={80} step={5} scale={100/Math.max(splitSize-8,1)} orientation={stacked?'horizontal':'vertical'} change={n=>patchLayout({split:n})}/>}
      {mode!=='source'&&<section ref={preview} onScroll={e=>syncFrom(e.currentTarget)} aria-label="Document preview" className="preview" tabIndex={0}><Preview key={note.id} content={draft.content}/></section>}</div>
      {!!note.attachments?.length&&<div className="attachments">Attachments: {note.attachments.map(a=><a key={a.id} href={url('attachments/'+a.id)} target="_blank" rel="noopener noreferrer">{a.name}</a>)}</div>}</>:<div className="empty"><h1>Your workspace</h1><p>Select a document or create a new one.</p><button className="primary" onClick={create} disabled={busy}>New document</button><p>Use Notes v2 for existing advanced settings and history operations during this preview.</p></div>}
    </main>
    {right&&<>{!mobile&&<ResizeGrip label="Resize assistant" value={layout.assistantWidth} min={220} max={500} scale={-1} change={n=>patchLayout({assistantWidth:n})}/>}<aside className="assistant" aria-label="AI Assistant"><div className="sidebar-head"><h2>AI Assistant</h2><button onClick={()=>setRight(false)} aria-label="Close assistant">×</button></div><div className="assistant-scroll"><label>Context<select value={scope} onChange={e=>setScope(e.target.value)}><option value="current">Current document</option><option value="all">All notes</option></select></label><h3>Skills</h3><div className="skills">{skills.map(s=><button key={s.id} disabled={!note||dirty||aiBusy||note.deleted} onClick={()=>skill(s.id)}>{s.label}</button>)}</div>
    {proposal&&<section className="proposal"><h3>Proposed {proposal.kind} change</h3><p>Document {proposal.noteId}. Review before applying.</p><pre>{Array.isArray(proposal.value)?proposal.value.join(', '):proposal.value}</pre><div className="actions"><button className="primary" disabled={!note||!proposalMatches(proposal,note,draft)||busy} onClick={apply}>Apply to draft</button><button onClick={()=>setProposal(null)}>Reject</button></div></section>}
    <div className="chat" aria-live="polite">{chat.map((c,i)=><section key={i}><strong>{c.role}</strong><p>{c.text}</p></section>)}{aiBusy&&<p>Working…</p>}</div></div><form onSubmit={e=>{e.preventDefault();void ask()}}><textarea aria-label="Ask AI" placeholder="Ask about your documents…" value={question} onChange={e=>setQuestion(e.target.value)}/><button className="primary" type="submit" disabled={aiBusy||!question.trim()}>Send</button></form></aside></>}
    </div>
    <footer role="status"><span>{status}</span><span>{note?draft.content.trim().split(/\s+/).filter(Boolean).length+' words · '+(dirty?'Unsaved changes':'Saved'):'No document selected'} · Single-user preview</span></footer>
    {tableOpen&&<div className="modal"><section role="dialog" aria-modal="true" aria-label="Insert table"><h2>Insert Markdown table</h2><label>Data rows<input type="number" min="1" max="50" value={rows} onChange={e=>setRows(Number(e.target.value))}/></label><label>Columns<input type="number" min="1" max="20" value={columns} onChange={e=>setColumns(Number(e.target.value))}/></label><div className="actions"><button className="primary" onClick={()=>{try{insert('\n'+buildTable(rows,columns)+'\n');setTableOpen(false)}catch(e){error(e)}}}>Insert</button><button onClick={()=>setTableOpen(false)}>Cancel</button></div></section></div>}
    {importOpen&&<MarkdownImportDialog notebooks={notebooks} initialNotebook={folder} onClose={()=>setImportOpen(false)} onImported={imported}/>}
  </div>
}
createRoot(document.getElementById('notes-workspace')!).render(<Workspace/>);
