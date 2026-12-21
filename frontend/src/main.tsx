import React, {useEffect,useRef,useState} from 'react';
import {createRoot} from 'react-dom/client';
import {api, buildTable,draftFor,proposalMatches,sameDraft,url,type Note,type Summary,type Notebook,type Draft,type Proposal} from './workspace';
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
function Workspace(){
  const [notes,setNotes]=useState<Summary[]>([]),[notebooks,setNotebooks]=useState<Notebook[]>([]),[note,setNote]=useState<Note|null>(null);
  const [draft,setDraft]=useState<Draft>(empty),[query,setQuery]=useState(''),[view,setView]=useState('all'),[folder,setFolder]=useState<number|null>(null);
  const [mode,setMode]=useState<'source'|'split'|'preview'>('split'),[status,setStatus]=useState('Ready'),[busy,setBusy]=useState(false),[aiBusy,setAiBusy]=useState(false);
  const [dark,setDark]=useState(false),[left,setLeft]=useState(true),[right,setRight]=useState(true),[ribbon,setRibbon]=useState('Home');
  const [skills,setSkills]=useState<Skill[]>([]),[question,setQuestion]=useState(''),[scope,setScope]=useState('current'),[chat,setChat]=useState<{role:string;text:string}[]>([]);
  const [proposal,setProposal]=useState<Proposal|null>(null),[forceRevision,setForceRevision]=useState(false),[tableOpen,setTableOpen]=useState(false),[rows,setRows]=useState(3),[columns,setColumns]=useState(3);
  const editor=useRef<HTMLTextAreaElement>(null), loadSequence=useRef(0);
  const dirty=!!note&&!sameDraft(draft,draftFor(note));
  const editable=!!note&&!note.deleted&&!busy;
  const update=(patch:Partial<Draft>)=>setDraft(d=>({...d,...patch}));
  function error(e:unknown){setStatus(e instanceof Error?e.message:String(e));}
  const refresh=async()=>{const params=new URLSearchParams({q:query,view});if(folder)params.set('notebook',String(folder));setNotes(await api<Summary[]>('api/search?'+params));};
  useEffect(()=>{let active=true;const params=new URLSearchParams({q:query,view});if(folder)params.set('notebook',String(folder));const timeout=setTimeout(()=>api<Summary[]>('api/search?'+params).then(data=>{if(active)setNotes(data)}).catch(e=>{if(active)error(e)}),150);return()=>{active=false;clearTimeout(timeout)}},[query,view,folder]);
  useEffect(()=>{api<Notebook[]>('api/notebooks').then(setNotebooks).catch(error);api<Skill[]>('api/ai/skills').then(setSkills).catch(error)},[]);
  useEffect(()=>{document.documentElement.dataset.theme=dark?'dark':'light'},[dark]);
  useEffect(()=>{const guard=(e:BeforeUnloadEvent)=>{if(dirty){e.preventDefault();e.returnValue=''}};window.addEventListener('beforeunload',guard);return()=>window.removeEventListener('beforeunload',guard)},[dirty]);
  const allowLeave=()=>!dirty||window.confirm('Discard unsaved changes to this document?');
  function populate(n:Note){setNote(n);setDraft(draftFor(n));setProposal(null);setForceRevision(false);setStatus('Opened '+n.title)}
  async function open(id:number){
    if(busy||!allowLeave())return; const seq=++loadSequence.current;setBusy(true);
    try{const n=await api<Note>('api/notes/'+id);if(seq===loadSequence.current)populate(n)}catch(e){error(e)}finally{if(seq===loadSequence.current)setBusy(false)}
  }
  async function create(){
    if(busy||!allowLeave())return;setBusy(true);
    try{populate(await api<Note>('api/notes',{method:'POST',body:JSON.stringify({title:'Untitled',content:'',notebook_id:folder})}));await refresh()}catch(e){error(e)}finally{setBusy(false)}
  }
  async function save(){
    if(!note||!dirty||busy||note.deleted)return;setBusy(true);setStatus('Saving…');
    try{const n=await api<Note>('api/notes/'+note.id,{method:'PATCH',body:JSON.stringify({...draft,tags:draft.tags.split(',').map(s=>s.trim()).filter(Boolean),expected_updated_at:note.updated_at,force_revision:forceRevision})});
      populate(n);setStatus('Saved');await refresh();
    }catch(e){error(e)}finally{setBusy(false)}
  }
  async function newFolder(){const name=window.prompt('Notebook name');if(!name?.trim())return;try{await api('api/notebooks',{method:'POST',body:JSON.stringify({name})});setNotebooks(await api('api/notebooks'));setStatus('Notebook created')}catch(e){error(e)}}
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
  const toggle=(v:string)=>{setView(v);setFolder(null)};
  return <div className="workspace">
    <header className="top"><div className="brand"><span className="logo">N</span><strong>Notes</strong><small>3.0 preview</small></div><input className="search" aria-label="Search workspace" placeholder="Search workspace…" value={query} onChange={e=>setQuery(e.target.value)}/><div className="topActions"><button onClick={()=>setLeft(x=>!x)} aria-label="Toggle navigation">Navigation</button><button onClick={()=>setRight(x=>!x)} aria-label="Toggle assistant">Assistant</button><button onClick={()=>setDark(x=>!x)}>{dark?'Light':'Dark'}</button><a href={url('')} className="button" onClick={e=>{if(!allowLeave())e.preventDefault()}}>Notes v2</a></div></header>
    <nav className="tabs" aria-label="Editor tools">{['Home','Insert','Review','Export'].map(x=><button className={ribbon===x?'active':''} onClick={()=>setRibbon(x)} key={x}>{x}</button>)}</nav>
    <div className="ribbon">
      {ribbon==='Home'&&<><button onClick={create} disabled={busy} className="primary">+ New document</button><button onClick={save} disabled={!dirty||busy||!!note?.deleted}>Save</button><button onClick={()=>insert('**','**')} disabled={!editable}>Bold</button><button onClick={()=>insert('*','*')} disabled={!editable}>Italic</button><button onClick={()=>insert('\n## ')} disabled={!editable}>Heading</button><button onClick={()=>insert('\n- ')} disabled={!editable}>List</button></>}
      {ribbon==='Insert'&&<><button disabled={!editable} onClick={()=>setTableOpen(true)}>Table</button><button disabled={!editable} onClick={()=>insert('\n```python\n# Code\n```\n')}>Code block</button><button disabled={!editable} onClick={()=>insert('\n```mermaid\nflowchart LR\n A[Start] --> B[Finish]\n```\n')}>Mermaid</button><label className={'button '+(!editable?'disabled':'')}>Attach file<input type="file" disabled={!editable} hidden onChange={e=>{const f=e.target.files?.[0];if(f)void attach(f);e.target.value=''}}/></label></>}
      {ribbon==='Review'&&<><button onClick={()=>setRight(true)}>AI review</button><span>STE checks and shared review will be added in later phases.</span></>}
      {ribbon==='Export'&&<><a className={'button '+(!note||dirty?'disabled':'')} href={note&&!dirty?url('export/note/'+note.id+'.md'):undefined}>Export Markdown</a><a className="button" href={url('export/backup.zip')}>Backup ZIP</a><span>Word/PDF export is planned.</span></>}
      <div className="mode" aria-label="Editor mode">{(['source','split','preview'] as const).map(x=><button key={x} className={mode===x?'active':''} onClick={()=>setMode(x)}>{x}</button>)}</div>
    </div>
    <div className="workarea">
    {left&&<aside className="navigation"><h2>Workspace</h2>{[['all','My documents'],['favourites','Favourites'],['pinned','Pinned'],['archive','Archive'],['trash','Trash']].map(([v,label])=><button key={v} className={'navitem '+(view===v&&!folder?'selected':'')} onClick={()=>toggle(v)}>{label}</button>)}<div className="sidebar-head"><h2>Notebooks</h2><button onClick={newFolder} aria-label="Create notebook">+</button></div>{notebooks.map(n=><button className={'navitem '+(folder===n.id?'selected':'')} key={n.id} onClick={()=>{setFolder(n.id);setView('all')}}>{n.name}</button>)}<h2>Documents <span>{notes.length}</span></h2><div className="notelist">{notes.map(n=><button key={n.id} disabled={busy} onClick={()=>open(n.id)} className={'noteitem '+(note?.id===n.id?'selected':'')}><strong>{n.title}</strong><small>{n.notebook||'Inbox'}</small><span>{n.preview}</span></button>)}</div></aside>}
    <main className="document">
      {note?<><div className="document-header"><span>{note.notebook||'Inbox'} / Document {note.id}</span><span>{note.deleted?'In Trash':dirty?'Unsaved changes':'Saved'}</span></div><input className="title" aria-label="Document title" value={draft.title} disabled={!editable} onChange={e=>update({title:e.target.value})}/><div className="metadata"><label>Notebook <select value={draft.notebook_id??''} disabled={!editable} onChange={e=>update({notebook_id:Number(e.target.value)})}>{notebooks.map(n=><option key={n.id} value={n.id}>{n.name}</option>)}</select></label><label>Tags <input value={draft.tags} disabled={!editable} onChange={e=>update({tags:e.target.value})} placeholder="Comma-separated"/></label></div>
      <div className={'editor-grid '+mode}>{mode!=='preview'&&<textarea ref={editor} aria-label="Markdown source" className="source" disabled={!editable} value={draft.content} onChange={e=>update({content:e.target.value})} spellCheck={false}/>}
      {mode!=='source'&&<section aria-label="Document preview" className="preview"><Preview key={note.id} content={draft.content}/></section>}</div>
      {!!note.attachments?.length&&<div className="attachments">Attachments: {note.attachments.map(a=><a key={a.id} href={url('attachments/'+a.id)} target="_blank" rel="noopener noreferrer">{a.name}</a>)}</div>}</>:<div className="empty"><h1>Your workspace</h1><p>Select a document or create a new one.</p><button className="primary" onClick={create} disabled={busy}>New document</button><p>Use Notes v2 for existing advanced settings and history operations during this preview.</p></div>}
    </main>
    {right&&<aside className="assistant"><div className="sidebar-head"><h2>AI Assistant</h2><button onClick={()=>setRight(false)} aria-label="Close assistant">×</button></div><label>Context<select value={scope} onChange={e=>setScope(e.target.value)}><option value="current">Current document</option><option value="all">All notes</option></select></label><h3>Skills</h3><div className="skills">{skills.map(s=><button key={s.id} disabled={!note||dirty||aiBusy||note.deleted} onClick={()=>skill(s.id)}>{s.label}</button>)}</div>
    {proposal&&<section className="proposal"><h3>Proposed {proposal.kind} change</h3><p>Document {proposal.noteId}. Review before applying.</p><pre>{Array.isArray(proposal.value)?proposal.value.join(', '):proposal.value}</pre><div className="actions"><button className="primary" disabled={!note||!proposalMatches(proposal,note,draft)||busy} onClick={apply}>Apply to draft</button><button onClick={()=>setProposal(null)}>Reject</button></div></section>}
    <div className="chat" aria-live="polite">{chat.map((c,i)=><section key={i}><strong>{c.role}</strong><p>{c.text}</p></section>)}{aiBusy&&<p>Working…</p>}</div><form onSubmit={e=>{e.preventDefault();void ask()}}><textarea aria-label="Ask AI" placeholder="Ask about your documents…" value={question} onChange={e=>setQuestion(e.target.value)}/><button className="primary" type="submit" disabled={aiBusy||!question.trim()}>Send</button></form></aside>}
    </div>
    <footer role="status"><span>{status}</span><span>{note?draft.content.trim().split(/\s+/).filter(Boolean).length+' words':'No document selected'} · Single-user preview</span></footer>
    {tableOpen&&<div className="modal"><section role="dialog" aria-modal="true" aria-label="Insert table"><h2>Insert Markdown table</h2><label>Data rows<input type="number" min="1" max="50" value={rows} onChange={e=>setRows(Number(e.target.value))}/></label><label>Columns<input type="number" min="1" max="20" value={columns} onChange={e=>setColumns(Number(e.target.value))}/></label><div className="actions"><button className="primary" onClick={()=>{try{insert('\n'+buildTable(rows,columns)+'\n');setTableOpen(false)}catch(e){error(e)}}}>Insert</button><button onClick={()=>setTableOpen(false)}>Cancel</button></div></section></div>}
  </div>
}
createRoot(document.getElementById('notes-workspace')!).render(<Workspace/>);
