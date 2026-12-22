import React,{useEffect,useState} from 'react';
import {api} from './workspace';

type Runtime='bounded'|'isolated';
type Metadata={id:number;version:number;current_version:number;name:string;category:string;description:string;runtime:Runtime;assistant_visible:boolean;archived:boolean;digest:string;created_at:string};
type Detail={script:Metadata&{source:string};versions:Metadata[]};
export type SavedRef={id:number;version:number};
const endpoint='api/v3/scripts/library';

export function ScriptLibrary({source,runtime,busy,setBusy,onLoad}:{source:string;runtime:Runtime;busy:boolean;setBusy:(v:boolean)=>void;onLoad:(source:string,runtime:Runtime,ref:SavedRef)=>void}){
 const [items,setItems]=useState<Metadata[]>([]),[detail,setDetail]=useState<Detail|null>(null);
 const [name,setName]=useState(''),[category,setCategory]=useState(''),[description,setDescription]=useState(''),[ai,setAi]=useState(false),[archived,setArchived]=useState(false);
 const [filter,setFilter]=useState(''),[showArchived,setShowArchived]=useState(false),[error,setError]=useState(''),[task,setTask]=useState(''),[recommendation,setRecommendation]=useState<Metadata|null>(null),[asked,setAsked]=useState(false);
 async function refresh(){setItems((await api<{scripts:Metadata[]}>(endpoint)).scripts)}
 useEffect(()=>{void refresh().catch(e=>setError(String(e)))},[]);
 function accept(value:Detail){setDetail(value);const s=value.script;setName(s.name);setCategory(s.category);setDescription(s.description);setAi(s.assistant_visible);setArchived(s.archived);onLoad(s.source,s.runtime,{id:s.id,version:s.version})}
 async function load(id:number,version?:number){setBusy(true);setError('');try{accept(await api<Detail>(endpoint+'/'+id+(version?'/versions/'+version:'')))}catch(e){setError(String(e))}finally{setBusy(false)}}
 async function save(asNew:boolean){setBusy(true);setError('');try{
  const data={name,category,description,runtime,source,assistant_visible:ai,archived};
  const value=await api<Detail>(endpoint+(!asNew&&detail?'/'+detail.script.id:''),{method:'POST',body:JSON.stringify(!asNew&&detail?{...data,expected_version:detail.script.current_version}:data)});
  accept(value);await refresh();
 }catch(e){setError(String(e))}finally{setBusy(false)}}
 async function recommend(){setBusy(true);setError('');setAsked(false);setRecommendation(null);try{const value=await api<{recommendation:Metadata|null}>(endpoint+'/recommend',{method:'POST',body:JSON.stringify({instruction:task,confirm_send:true})});setRecommendation(value.recommendation);setAsked(true)}catch(e){setError(String(e))}finally{setBusy(false)}}
 const filtered=items.filter(s=>(showArchived||!s.archived)&&[s.name,s.category,s.description].join(' ').toLowerCase().includes(filter.toLowerCase()));
 return <details className="script-library"><summary>Saved script library ({items.length})</summary>
  {error&&<p role="alert">{error}</p>}
  <input aria-label="Filter saved scripts" placeholder="Search name, category or description" value={filter} onChange={e=>setFilter(e.target.value)}/>
  <label className="knowledge-check"><input type="checkbox" checked={showArchived} onChange={e=>setShowArchived(e.target.checked)}/>Show archived scripts</label>
  <div className="ai-source-list">{filtered.map(s=><div key={s.id}><button disabled={busy} onClick={()=>void load(s.id)}>{s.category&&s.category+' / '}{s.name} · v{s.version}{s.archived?' (archived)':''}</button></div>)}{!filtered.length&&<p>No matching scripts.</p>}</div>
  {detail&&<p>Loaded: {detail.script.name} · v{detail.script.version}, latest v{detail.script.current_version}. Editor changes are saved only with the buttons below.</p>}
  {detail&&<label>Version history<select aria-label="Script version history" value={detail.script.version} disabled={busy} onChange={e=>void load(detail.script.id,Number(e.target.value))}>{detail.versions.map(v=><option key={v.version} value={v.version}>v{v.version} · {v.name} · {v.created_at}{v.archived?' · archived':''}</option>)}</select></label>}
  <label>Script name<input aria-label="Script name" maxLength={120} value={name} disabled={busy} onChange={e=>setName(e.target.value)}/></label>
  <label>Category<input aria-label="Script category" maxLength={80} value={category} disabled={busy} onChange={e=>setCategory(e.target.value)}/></label>
  <label>Description<textarea aria-label="Script description" maxLength={1000} rows={2} value={description} disabled={busy} onChange={e=>setDescription(e.target.value)}/></label>
  <label className="knowledge-check"><input type="checkbox" checked={ai} disabled={busy} onChange={e=>setAi(e.target.checked)}/>Allow AI recommendations using this version's metadata only</label>
  <label className="knowledge-check"><input type="checkbox" checked={archived} disabled={busy} onChange={e=>setArchived(e.target.checked)}/>Archive this version (excluded from recommendations and saved-script previews)</label>
  <div className="actions"><button disabled={busy||!name.trim()||!source.trim()} onClick={()=>void save(true)}>Save new script</button><button disabled={busy||!detail||!name.trim()||!source.trim()} onClick={()=>void save(false)}>Save new version</button></div>
  <details><summary>Find a script with AI</summary><label>Describe the task<textarea aria-label="Script recommendation task" rows={3} maxLength={4000} value={task} disabled={busy} onChange={e=>{setTask(e.target.value);setAsked(false);setRecommendation(null)}}/></label><button disabled={busy||!task.trim()} onClick={()=>void recommend()}>Send task and opted-in metadata to AI</button>
  {asked&&(recommendation?<p>Recommended: {recommendation.name} · v{recommendation.version} <button disabled={busy} onClick={()=>void load(recommendation.id,recommendation.version)}>Load recommended script</button></p>:<p>No suitable script recommended.</p>)}
  <p>No script source or document data is sent. Loading does not execute the script.</p></details>
 </details>
}
