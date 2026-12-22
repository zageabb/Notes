import React,{useEffect,useRef,useState} from 'react';
import {api} from './workspace';

export type KnowledgeRef={article_id:string;section_id:string;title:string;heading:string;version:string;citation:string};
type Capability={id:string;title:string;editor:string;preview:string;markdown_export:string;word_export:string;pdf_export:string;html_export:string;notes:string};
type KnowledgeDetail=KnowledgeRef&{content:string;capabilities:Capability[]};
type KnowledgeSearch={results:KnowledgeRef[];registry:{version:string;features:Capability[]}};
const key=(r:KnowledgeRef)=>r.article_id+'/'+r.section_id;

export function KnowledgeDialog({initial,onClose,onInsert,renderPreview}:{initial?:KnowledgeRef;onClose:()=>void;onInsert?:(text:string)=>void;renderPreview:(text:string)=>React.ReactNode}){
  const dialog=useRef<HTMLDialogElement>(null),[query,setQuery]=useState(''),[results,setResults]=useState<KnowledgeRef[]>([]);
  const [selected,setSelected]=useState<KnowledgeRef|null>(initial??null),[detail,setDetail]=useState<KnowledgeDetail|null>(null);
  const [error,setError]=useState(''),[copy,setCopy]=useState('Copy source'),[loading,setLoading]=useState(true);
  const [preview,setPreview]=useState(true);
  useEffect(()=>{dialog.current?.showModal()},[]);
  useEffect(()=>{
    const abort=new AbortController();setLoading(true);setError('');
    const timer=window.setTimeout(()=>api<KnowledgeSearch>('api/v3/knowledge?q='+encodeURIComponent(query),{signal:abort.signal}).then(data=>{
      if(abort.signal.aborted)return;setResults(data.results);setLoading(false);if(!initial&&!selected&&data.results.length)setSelected(data.results[0]);
    }).catch(e=>{if(!abort.signal.aborted){setResults([]);setError(String(e));setLoading(false)}}),150);
    return()=>{abort.abort();window.clearTimeout(timer)};
  },[query]);
  useEffect(()=>{
    setDetail(null);setCopy('Copy source');if(!selected)return;
    const abort=new AbortController();
    api<KnowledgeDetail>('api/v3/knowledge/'+encodeURIComponent(selected.article_id)+'/'+encodeURIComponent(selected.section_id),{signal:abort.signal}).then(value=>{
      if(abort.signal.aborted)return;
      if(value.version!==selected.version){setError('Reference version changed. Select the current source from the list.');return}
      setDetail(value);setError('');
    }).catch(e=>{if(!abort.signal.aborted)setError(String(e))});
    return()=>abort.abort();
  },[selected]);
  async function copySource(){if(!detail)return;try{await navigator.clipboard.writeText(detail.content);setCopy('Copied')}catch{setCopy('Copy unavailable')}}
  return <dialog ref={dialog} className="import-dialog knowledge-dialog" aria-label="Knowledge library" onCancel={e=>{e.preventDefault();onClose()}}>
    <div className="sidebar-head"><h2>Knowledge library</h2><button type="button" aria-label="Close knowledge library" onClick={onClose}>×</button></div>
    <div className="knowledge-layout">
      <aside className="knowledge-list"><label>Search built-in references<input value={query} maxLength={500} placeholder="Tables, Markdown, equations…" onChange={e=>setQuery(e.target.value)}/></label>
      {loading?<p>Searching…</p>:results.length?results.map(r=><button type="button" className={selected&&key(r)===key(selected)?'active':''} key={key(r)} onClick={()=>setSelected(r)}><strong>{r.heading}</strong><small>{r.title}</small></button>):<p>No matching references.</p>}</aside>
      <section className="knowledge-detail">
        {error&&<p role="alert" className="notice">{error}</p>}
        {detail?<><h3>{detail.heading}</h3><p className="import-hint">{detail.title} · {detail.version}</p>
          <div className="actions"><button type="button" onClick={()=>setPreview(p=>!p)}>{preview?'Show source':'Show preview'}</button><button type="button" onClick={()=>void copySource()}>{copy}</button>{onInsert&&<button type="button" onClick={()=>{try{onInsert(detail.content)}catch(e){setError(String(e))}}}>Append to document draft</button>}</div>
          <h4>Current capability status</h4><div className="knowledge-capabilities">{detail.capabilities.map(c=><div key={c.id}><strong>{c.title}</strong><small>Editor: {c.editor} · Preview: {c.preview} · Markdown: source retained · Word/PDF/HTML: planned</small><p>{c.notes}</p></div>)}</div>
          {preview?renderPreview(detail.content):<pre className="knowledge-source">{detail.content}</pre>}
        </>:<p>Select a reference to read its contents.</p>}
      </section>
    </div>
    <div className="actions"><button type="button" onClick={onClose}>Close</button></div>
  </dialog>
}
