import React,{useEffect,useRef,useState} from 'react';
import {api,type Note} from './workspace';

export type Reference={issue:string;source:string;digest:string;version:number;entry_count:number;verified:false};
export type SteReceipt={reference:Reference|null;counts:Record<string,number>;source_digest:string};
type Row={text:string;start:number;end:number;line:number;column:number;word_count:number;status:string;reference_match_count:number;reference_matches:{word:string;part_of_speech:string;meaning:string;status:string;alternatives:string[]}[];custom_matches:{term:string;approved:boolean;scope:string;id:number;version:number}[]};
type Report={rows:Row[];counts:Record<string,number>;word_count:number;excluded:Record<string,number>;reference:Reference|null};
const names:Record<string,string>={listed_allowed:'Listed — review usage',listed_not_allowed:'Listed as not allowed',review:'Conflicting reference senses',custom_approved:'Approved custom term',custom_draft:'Draft custom term',not_in_reference:'Not in imported reference',reference_missing:'No reference loaded',number_or_identifier:'Number or identifier'};
const endpoint='api/v3/ste';

export function SteDialog({note,source,onClose,onLocate}:{note:Note|null;source:string;onClose:()=>void;onLocate:(row:Row)=>void}){
 const dialog=useRef<HTMLDialogElement>(null);
 const [reference,setReference]=useState<Reference|null>(null),[ready,setReady]=useState(false),[busy,setBusy]=useState(false);
 const [report,setReport]=useState<Report|null>(null),[error,setError]=useState(''),[filter,setFilter]=useState('all'),[page,setPage]=useState(0);
 const [file,setFile]=useState<File|null>(null),[authorized,setAuthorized]=useState(false);
 useEffect(()=>{dialog.current?.showModal();api<{reference:Reference|null}>(endpoint).then(r=>{setReference(r.reference);setReady(true)}).catch(e=>setError(String(e)))},[]);
 async function importReference(){
  if(!file||!authorized||!ready)return;
  setBusy(true);setError('');
  try{
   if(file.size>5*1024*1024)throw new Error('Reference file exceeds 5 MiB.');
   const pack:unknown=JSON.parse(await file.text());
   const result=await api<{reference:Reference}>(endpoint+'/reference',{method:'POST',body:JSON.stringify({pack,expected_version:reference?.version??0,authorized:true})});
   setReference(result.reference);setFile(null);setAuthorized(false);setReport(null);
  }catch(e){setError(String(e))}finally{setBusy(false)}
 }
 async function check(){
  if(!note)return;
  setBusy(true);setError('');setReport(null);
  try{const result=await api<Report>(endpoint+'/check',{method:'POST',body:JSON.stringify({note_id:note.id,content:source})});setReport(result);setReference(result.reference);setFilter('all');setPage(0)}
  catch(e){setError(String(e))}finally{setBusy(false)}
 }
 const rows=report?.rows.filter(r=>filter==='all'||r.status===filter)??[];
 return <dialog ref={dialog} aria-label="STE vocabulary review" className="import-dialog ste-dialog" onCancel={e=>{e.preventDefault();if(!busy)onClose()}}>
  <div className="sidebar-head"><h2>STE vocabulary review</h2><button disabled={busy} onClick={onClose}>Close</button></div>
  <p>Lexical evidence only. The imported reference is not authenticated by Notes; grammatical use, meaning and full ASD-STE100 compliance require separate review.</p>
  <section className="ste-reference">
   <strong>{!ready?'Loading reference…':reference?reference.issue:'No reference loaded'}</strong>
   {reference&&<p>{reference.source} · {reference.entry_count} entries · revision {reference.version}<br/><small>SHA-256: {reference.digest}</small></p>}
   <details><summary>{reference?'Replace reference':'Import an authorized reference'}</summary>
    <p>Use the Notes reference JSON format. No official vocabulary is bundled. The private library backup will include imported entries.</p>
    <pre>{JSON.stringify({format:'notes-ste-reference-v1',issue:'Example only',source:'Synthetic test data',entries:[{word:'sample',part_of_speech:'noun',status:'allowed',meaning:'Example meaning',forms:['samples'],alternatives:[]}]},null,2)}</pre>
    <label>Reference JSON<input type="file" accept=".json,application/json" disabled={busy} onChange={e=>{setFile(e.target.files?.[0]??null);setAuthorized(false)}}/></label>
    <label className="knowledge-check"><input type="checkbox" checked={authorized} disabled={busy} onChange={e=>setAuthorized(e.target.checked)}/>I am authorized to store and use this reference{reference?' and replace the current version':''}.</label>
    <button disabled={!ready||!file||!authorized||busy} onClick={()=>void importReference()}>Import reference</button>
   </details>
  </section>
  <div className="actions"><button className="primary" disabled={!note||busy||!ready} onClick={()=>void check()}>Check current document</button><span>{note?note.title:'Select a document to check'}</span></div>
  {error&&<p role="alert">{error}</p>}{busy&&<p role="status">Working…</p>}
  {report&&<>
   <h3>{report.word_count} word occurrences checked</h3>
   <p>Excluded syntax: {Object.entries(report.excluded).map(([k,v])=>k.replaceAll('_',' ')+': '+v).join(', ')||'none detected'}. Markdown exclusions are conservative; inspect unusual markup manually.</p>
   <div className="ste-counts">{Object.entries(report.counts).map(([k,v])=><button key={k} className={filter===k?'active':''} onClick={()=>{setFilter(k);setPage(0)}}>{names[k]}: {v}</button>)}</div>
   <label>Filter results<select value={filter} onChange={e=>{setFilter(e.target.value);setPage(0)}}><option value="all">All words</option>{Object.keys(report.counts).map(k=><option value={k} key={k}>{names[k]}</option>)}</select></label>
   <div className="ste-results"><table><thead><tr><th>Word / phrase</th><th>Finding</th><th>Reference and custom evidence</th><th>Position</th></tr></thead><tbody>{rows.slice(page*50,page*50+50).map(row=><tr key={row.start}><td><strong>{row.text}</strong>{row.word_count>1&&<small> ({row.word_count} words)</small>}</td><td>{names[row.status]}</td><td>{row.reference_matches.map((m,i)=><div key={i}>{m.word} · {m.part_of_speech} · {m.status}{m.meaning?' — '+m.meaning:''}{m.alternatives.length>0&&<div>Alternatives: {m.alternatives.join(', ')}</div>}</div>)}{row.reference_match_count>5&&<small>Additional senses exist; consult reference.</small>}{row.custom_matches.map(m=><div key={m.id}>{m.term} · {m.approved?'Approved':'Draft'} · {m.scope}</div>)}</td><td><button onClick={()=>onLocate(row)}>Line {row.line}:{row.column}</button></td></tr>)}</tbody></table></div>
   <div className="actions"><button disabled={page===0} onClick={()=>setPage(p=>p-1)}>Previous</button><span>{rows.length? page*50+1:0}–{Math.min(rows.length,(page+1)*50)} of {rows.length} findings</span><button disabled={(page+1)*50>=rows.length} onClick={()=>setPage(p=>p+1)}>Next</button></div>
  </>}
 </dialog>
}
