import React,{useEffect,useRef,useState} from 'react';
import {api,url,type Note} from './workspace';

type Values={term:string;kind:'term'|'abbreviation';part_of_speech:string;meaning:string;forms:string[];source:string;approved:boolean};
type Entry=Values&{id:number;note_id:number|null;version:number};
export type DictionaryRef={id:number;version:number;term:string;scope:'library'|'document'};
const blank=():Values=>({term:'',kind:'term',part_of_speech:'unspecified',meaning:'',forms:[],source:'',approved:false});
const parts=['unspecified','noun','verb','adjective','adverb','other'];
type Page={entries:Entry[];next_after:number|null};

export function DictionaryDialog({note,onClose}:{note:Note|null;onClose:()=>void}){
 const dialog=useRef<HTMLDialogElement>(null);
 const [scope,setScope]=useState<'library'|'document'>('library'),[search,setSearch]=useState(''),[query,setQuery]=useState('');
 const [results,setResults]=useState<Entry[]>([]),[after,setAfter]=useState<number|null>(null),[selected,setSelected]=useState<Entry|null>(null);
 const [values,setValues]=useState<Values>(blank),[forms,setForms]=useState(''),[busy,setBusy]=useState(false),[loading,setLoading]=useState(false),[message,setMessage]=useState(''),[error,setError]=useState('');
 const file=useRef<HTMLInputElement>(null),lock=useRef(false);
 const nid=scope==='document'?note?.id??null:null;
 const suffix=nid===null?'':'note_id='+nid;
 const endpoint='api/v3/dictionary';
 const requestPage=(cursor:number|null)=>endpoint+'?'+new URLSearchParams({...(nid===null?{}:{note_id:String(nid)}),q:query,...(cursor===null?{}:{after:String(cursor)})});
 const readOnly=scope==='document'&&!!note?.deleted;
 useEffect(()=>{dialog.current?.showModal()},[]);
 const generation=useRef(0);
 async function load(cursor:number|null=null){
   const seq=++generation.current;setLoading(true);setError('');
   try{const result=await api<Page>(requestPage(cursor));if(seq!==generation.current)return;setResults(prev=>cursor===null?result.entries:[...prev,...result.entries]);setAfter(result.next_after)}
   catch(e){if(seq===generation.current)setError(e instanceof Error?e.message:String(e))}
   finally{if(seq===generation.current)setLoading(false)}
 }
 useEffect(()=>{setResults([]);setAfter(null);void load();return()=>{generation.current++}},[scope,query]);
 function pick(e:Entry|null){
   setSelected(e);setValues(e?{term:e.term,kind:e.kind,part_of_speech:e.part_of_speech,meaning:e.meaning,forms:e.forms,source:e.source,approved:e.approved}:blank());
   setForms(e?.forms.join('\n')||'');setMessage('');setError('');
 }
 function change(partial:Partial<Values>){setValues(v=>({...v,...partial,approved:partial.approved??false}))}
 async function action(fn:()=>Promise<void>){
   if(lock.current||readOnly)return;lock.current=true;setBusy(true);setError('');setMessage('');
   try{await fn()}catch(e){setError(e instanceof Error?e.message:String(e))}finally{lock.current=false;setBusy(false)}
 }
 async function save(e:React.FormEvent){
   e.preventDefault();if(!values.term.trim()||!values.meaning.trim())return;
   await action(async()=>{
     const entry={...values,forms:forms.split(/\r?\n/).map(s=>s.trim()).filter(Boolean)};
     const result=selected?await api<Entry>(endpoint+'/'+selected.id,{method:'PATCH',body:JSON.stringify({...entry,expected_version:selected.version})}):
       await api<Entry>(endpoint,{method:'POST',body:JSON.stringify({note_id:nid,entry})});
     pick(result);setMessage(result.approved?'Approved custom terminology saved.':'Draft terminology saved.');await load();
   })
 }
 async function remove(){
   if(!selected||!window.confirm('Delete "'+selected.term+'" from this dictionary?'))return;
   await action(async()=>{await api(endpoint+'/'+selected.id,{method:'DELETE',body:JSON.stringify({expected_version:selected.version,confirm:true})});pick(null);setMessage('Entry deleted.');await load()})
 }
 async function importFile(chosen:File){
   await action(async()=>{
     if(chosen.size>2*1024*1024)throw new Error('Select a dictionary file smaller than 2 MiB.');
     const parsed=JSON.parse(await chosen.text());
     if(parsed?.format!=='notes-custom-dictionary-v1'||!Array.isArray(parsed.entries))throw new Error('Select a Notes custom dictionary JSON file.');
     if(!window.confirm('Import '+parsed.entries.length+' entries into this dictionary as drafts? Existing terms will not be overwritten.'))return;
     const result=await api<{entries:Entry[]}>(endpoint+'/import',{method:'POST',body:JSON.stringify({note_id:nid,dictionary:parsed})});
     pick(null);setMessage(result.entries.length+' draft entries imported.');await load();
   })
 }
 return <dialog className="import-dialog dictionary-dialog" ref={dialog} aria-label="Custom dictionary" onCancel={e=>{e.preventDefault();if(!busy)onClose()}}>
   <h2>Custom dictionary</h2>
   <p className="import-hint">Manage local terminology and abbreviations. Approved entries can be supplied to the AI assistant; they are not official ASD-STE100 approvals.</p>
   <div className="dictionary-toolbar"><label>Dictionary scope<select aria-label="Dictionary scope" value={scope} disabled={busy} onChange={e=>{pick(null);setScope(e.target.value as 'library'|'document')}}><option value="library">Library / workspace</option><option value="document" disabled={!note}>Current document{note?' — '+note.title:''}</option></select></label>
     <div className="actions"><button type="button" disabled={busy||readOnly} onClick={()=>pick(null)}>New entry</button><button type="button" disabled={busy||readOnly} onClick={()=>file.current?.click()}>Import JSON</button><input ref={file} type="file" hidden accept=".json,application/json" onChange={e=>{const f=e.target.files?.[0];if(f)void importFile(f);e.target.value=''}}/><a className="button" href={url(endpoint+'/export'+(suffix?'?'+suffix:''))}>Export JSON</a></div>
   </div>
   <form className="dictionary-search" onSubmit={e=>{e.preventDefault();setQuery(search.trim());if(query===search.trim())void load()}}><input aria-label="Search dictionary" placeholder="Search term or meaning" maxLength={120} value={search} onChange={e=>setSearch(e.target.value)}/><button type="submit" disabled={busy||loading}>Search</button></form>
   <div className="dictionary-body">
    <section className="dictionary-list" aria-label="Dictionary entries">{loading&&!results.length?<p>Loading…</p>:!results.length?<p>No terms in this scope.</p>:results.map(entry=><button className={selected?.id===entry.id?'active':''} key={entry.id} type="button" disabled={busy} onClick={()=>pick(entry)}><strong>{entry.term}</strong><small>{entry.kind} · {entry.approved?'Approved':'Draft'}</small></button>)}{after!==null&&<button type="button" disabled={busy||loading} onClick={()=>void load(after)}>Load more</button>}</section>
    <form className="dictionary-fields" onSubmit={save}>
      <h3>{selected?'Edit entry':'New entry'}</h3>
      <fieldset disabled={busy||readOnly}>
      <label>Type<select aria-label="Terminology type" value={values.kind} onChange={e=>change({kind:e.target.value as Values['kind']})}><option value="term">Technical term</option><option value="abbreviation">Abbreviation</option></select></label>
      <label>Term or abbreviation<input aria-label="Term or abbreviation" required maxLength={120} value={values.term} onChange={e=>change({term:e.target.value})}/></label>
      <label>Part of speech<select aria-label="Part of speech" value={values.part_of_speech} onChange={e=>change({part_of_speech:e.target.value})}>{parts.map(p=><option key={p}>{p}</option>)}</select></label>
      <label>Meaning or expansion<textarea aria-label="Meaning or expansion" maxLength={1000} required rows={3} value={values.meaning} onChange={e=>change({meaning:e.target.value})}/></label>
      <label>Alternative forms (one per line)<textarea aria-label="Alternative forms" maxLength={2420} rows={3} value={forms} onChange={e=>{setForms(e.target.value);change({})}}/></label>
      <label>Source or reference<input aria-label="Source or reference" maxLength={500} value={values.source} onChange={e=>change({source:e.target.value})}/></label>
      <label className="workspace-confirm"><input type="checkbox" checked={values.approved} onChange={e=>change({approved:e.target.checked})}/>I approve this custom terminology for use in my documents and AI references.</label>
      <div className="actions"><button type="submit" className="primary" disabled={!values.term.trim()||!values.meaning.trim()}>Save entry</button>{selected&&<button type="button" onClick={remove}>Delete entry</button>}</div>
      </fieldset>
    </form>
   </div>
   {readOnly&&<p className="notice">Restore this document from Trash before changing its dictionary.</p>}
   {error&&<p role="alert" className="notice">{error}</p>}{message&&<p role="status">{message}</p>}
   <div className="actions"><button type="button" disabled={busy} onClick={onClose}>Close</button></div>
 </dialog>
}
