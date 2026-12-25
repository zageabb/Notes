import React,{useEffect,useRef,useState} from 'react';
import {api} from './workspace';
import {decodeLibrary,emptyProfiles,profileStorageKey,type ExportProfileLibrary} from './exportProfiles';
import {decodeServerTemplates} from './serverTemplates';
import {parseProfileReference,setTemplateExportReference,templateExportReference} from './templateExportProfile';
import {decodeServerDocumentTemplates,type ServerDocumentTemplates} from './serverDocumentTemplates';
import {builtInTemplates,documentTemplateKey,emptyTemplateLibrary,readTemplateLibrary,saveDocumentTemplate,deleteDocumentTemplate,writeDocumentTemplates,templateFields,instantiateTemplate,type DocumentTemplateLibrary} from './documentTemplates';

export function DocumentTemplateDialog({identity,currentSource,destination,onClose,onCreate}:{identity:string|null;currentSource:string|null;destination:string;onClose:()=>void;onCreate:(title:string,content:string)=>Promise<boolean>}){
  const ref=useRef<HTMLDialogElement>(null),raw=useRef<string|null>(null);
  const [library,setLibrary]=useState<DocumentTemplateLibrary>(emptyTemplateLibrary),[scope,setScope]=useState<string|null>(null);
  const [selected,setSelected]=useState('builtin:0'),[name,setName]=useState(''),[source,setSource]=useState(builtInTemplates[0].source);
  const [values,setValues]=useState<Record<string,string>>({}),[busy,setBusy]=useState(false),[message,setMessage]=useState(''),[error,setError]=useState('');
  const key=documentTemplateKey(new URL('.',document.baseURI).pathname,identity);
  const canWrite=!!key&&scope===key&&!busy;
  const owner=identity?.startsWith('["uda-owner",')===true;
  const [server,setServer]=useState<ServerDocumentTemplates|null>(null);
  const canWriteServer=owner&&server!==null&&!busy;
  const [browserProfiles,setBrowserProfiles]=useState<ExportProfileLibrary>(emptyProfiles);
  const [serverProfiles,setServerProfiles]=useState<ExportProfileLibrary|null>(null);
  const [layoutError,setLayoutError]=useState('');
  const linkedProfile=templateExportReference(source);
  const profileOptions=[...browserProfiles.profiles.map(p=>({value:'browser:'+p.name,label:'Browser: '+p.name})),
    ...(serverProfiles?.profiles??[]).map(p=>({value:'server:'+p.name,label:'Server: '+p.name}))].filter(p=>parseProfileReference(p.value));

  const scopeRef=useRef(identity);scopeRef.current=identity;
  useEffect(()=>{ref.current?.showModal()},[]);
  useEffect(()=>{
    setServerProfiles(null);setBrowserProfiles(emptyProfiles());setLayoutError('');
    const profileKey=profileStorageKey(new URL('.',document.baseURI).pathname,identity);
    if(profileKey)try{const data=localStorage.getItem(profileKey);if(data!==null)setBrowserProfiles(decodeLibrary(data))}
    catch{setLayoutError('Browser export profiles are unavailable. Existing template source was not changed.')}
    setServer(null);setLibrary(emptyTemplateLibrary());setScope(null);raw.current=null;
    setSelected('builtin:0');setName('');setSource(builtInTemplates[0].source);setValues({});setMessage('');setError('');
    if(!key)return;
    try{raw.current=localStorage.getItem(key);setLibrary(readTemplateLibrary(raw.current));setScope(key)}
    catch{setError('Saved templates are unreadable or browser storage is unavailable. Existing data was not overwritten.')}
  },[key]);
  let fields:string[]=[],generated:{title:string;content:string}|null=null,validation='';
  try{fields=templateFields(source);generated=instantiateTemplate(source,values)}catch(e){validation=e instanceof Error?e.message:String(e)}
  function choose(value:string){
    const item=value.startsWith('builtin:')?builtInTemplates[Number(value.slice(8))]:value.startsWith('server:')?server?.library.templates.find(t=>'server:'+t.name===value):library.templates.find(t=>'custom:'+t.name===value);
    if(!item)return;
    setSelected(value);setSource(item.source);setName(value.startsWith('custom:')||value.startsWith('server:')?item.name:'');setValues({});setError('');setMessage('');
  }
  function persist(change:()=>DocumentTemplateLibrary,next:string,message:string){
    if(!canWrite||!key)return;
    try{const output=change();raw.current=writeDocumentTemplates(localStorage,key,raw.current,output);setLibrary(output);setSelected(next);setMessage(message);setError('')}
    catch(e){setError(e instanceof Error?e.message:String(e))}
  }
  async function loadLayoutProfiles(){
    if(!owner||busy)return;
    const started=identity;setBusy(true);setLayoutError('');
    try{const result=decodeServerTemplates(await api<unknown>('api/v3/export-templates'));if(scopeRef.current===started)setServerProfiles(result.library)}
    catch(e){if(scopeRef.current===started){setServerProfiles(null);setLayoutError(e instanceof Error?e.message:String(e))}}
    finally{setBusy(false)}
  }
  function associateProfile(value:string){
    try{setSource(setTemplateExportReference(source,value));setLayoutError('')}
    catch(e){setLayoutError(e instanceof Error?e.message:String(e))}
  }
  async function loadServer(){
    if(!owner||busy)return;
    const started=identity;setBusy(true);setError('');setMessage('');
    try{
      const next=decodeServerDocumentTemplates(await api<unknown>('api/v3/document-templates'));
      if(scopeRef.current!==started)return;
      setServer(next);
      // Preserve editor text but require explicit reselection before updating a refreshed server record.
      if(selected.startsWith('server:'))setSelected('');
      setMessage('Server document templates loaded.');
    }catch(e){if(scopeRef.current===started){setServer(null);if(selected.startsWith('server:'))setSelected('');setError(e instanceof Error?e.message:String(e))}}
    finally{setBusy(false)}
  }
  async function persistServer(change:()=>DocumentTemplateLibrary,next:string,message:string){
    if(!canWriteServer||!server)return;
    let output:DocumentTemplateLibrary;
    try{output=change()}catch(e){setError(e instanceof Error?e.message:String(e));return}
    const started=identity;setBusy(true);setError('');setMessage('');
    try{
      const saved=decodeServerDocumentTemplates(await api<unknown>('api/v3/document-templates',{method:'PUT',body:JSON.stringify({expected_revision:server.revision,library:output})}));
      if(scopeRef.current!==started)return;
      setServer(saved);setSelected(next);setMessage(message);
    }catch(e){
      if(scopeRef.current===started){setError((e instanceof Error?e.message:String(e))+' Reload server templates before another write.');setServer(null);if(selected.startsWith('server:'))setSelected('')}
    }finally{setBusy(false)}
  }
  async function create(){
    if(!generated||busy||!window.confirm('Create a new document in '+destination+' from the generated Markdown?'))return;
    setBusy(true);setError('');
    try{if(await onCreate(generated.title,generated.content))onClose()}
    catch(e){setError(e instanceof Error?e.message:String(e))}
    finally{setBusy(false)}
  }
  return <dialog ref={ref} className="import-dialog document-template-dialog" aria-label="Document templates" onCancel={e=>{e.preventDefault();if(!busy)onClose()}}>
    <div className="sidebar-head"><h2>Document templates</h2><button type="button" disabled={busy} onClick={onClose} aria-label="Close document templates">×</button></div>
    <p className="import-hint">Create a new document from a reusable Markdown structure. Existing documents are not changed.</p>
    <label>Template<select aria-label="Document template" value={selected} disabled={busy} onChange={e=>choose(e.target.value)}>
      <optgroup label="Built-in">{builtInTemplates.map((item,i)=><option key={i} value={'builtin:'+i}>{item.name}</option>)}</optgroup>
      <optgroup label="Browser templates">{library.templates.map(item=><option key={item.name} value={'custom:'+item.name}>{item.name}</option>)}</optgroup>
      {server&&<optgroup label="Server content templates">{server.library.templates.map(item=><option key={item.name} value={'server:'+item.name}>{item.name}</option>)}</optgroup>}
      {selected===''&&<option value="">New unsaved template</option>}
    </select></label>
    <div className="document-template-grid">
      <section><h3>Template source</h3>
        <div className="actions"><button type="button" disabled={busy} onClick={()=>{setSelected('');setName('');setSource('');setValues({})}}>Blank template</button>
        {currentSource!==null&&<button type="button" disabled={busy} onClick={()=>{if(window.confirm('Copy current editor text into this temporary template? Attachments will not be copied. Review links and confidential information before saving.')){setSelected('');setName('');setSource(currentSource);setValues({})}}}>Copy current editor text</button>}</div>
        <label>Markdown template<textarea aria-label="Template Markdown" rows={14} spellCheck={false} disabled={busy} value={source} onChange={e=>setSource(e.target.value)}/></label>
        <p className="import-hint">Use {'{{field_name}}'} for a required text field. In YAML front matter, place a placeholder as the entire value. No scripts or automatic substitutions run.</p>
        <div className="export-profile-library">
          <label>Associated export profile<select aria-label="Associated export profile" value={linkedProfile} disabled={busy} onChange={e=>associateProfile(e.target.value)}>
            <option value="">No associated profile</option>
            {linkedProfile&&!profileOptions.some(p=>p.value===linkedProfile)&&<option value={linkedProfile}>{linkedProfile} (not loaded or unavailable)</option>}
            {profileOptions.map(p=><option key={p.value} value={p.value}>{p.label}</option>)}
          </select></label>
          {owner&&<button type="button" disabled={busy} onClick={()=>void loadLayoutProfiles()}>{serverProfiles?'Reload server export profiles':'Load server export profiles'}</button>}
          <p className="import-hint">Saves a named reference in Markdown, not a copy of the formatting. Apply it in Formatted export or Print layout. Server references can be reused across devices; browser references need the same saved profile on that device.</p>
          {layoutError&&<p role="alert" className="notice">{layoutError}</p>}
        </div>
        <label>Template name<input aria-label="Document template name" disabled={busy||(!canWrite&&!canWriteServer)} maxLength={80} value={name} onChange={e=>setName(e.target.value)}/></label>
        <div className="actions"><button type="button" disabled={!canWrite||!name.trim()} onClick={()=>{if(window.confirm('Save this Markdown structure in browser storage?'))persist(()=>saveDocumentTemplate(library,name,source),'custom:'+name.trim(),'Document template saved.')}}>Save new template</button>
        <button type="button" disabled={!canWrite||!selected.startsWith('custom:')||!name.trim()} onClick={()=>{if(window.confirm('Update the selected browser template?'))persist(()=>saveDocumentTemplate(library,name,source,selected.slice(7)),'custom:'+name.trim(),'Document template updated.')}}>Update template</button>
        <button type="button" disabled={!canWrite||!selected.startsWith('custom:')} onClick={()=>{if(window.confirm('Delete the selected browser template?'))persist(()=>deleteDocumentTemplate(library,selected.slice(7)),'','Document template deleted.')}}>Delete template</button></div>
        <p className="import-hint">Custom structures are saved in this browser and Notes identity only. Do not store confidential document content. Attachment reuse is not enabled.</p>
        {owner&&<section className="server-document-template-controls">
          <h3>Private server templates</h3>
          <p className="import-hint">Load the owner library from the provisioned workspace. Save or copy the current source explicitly; there is no automatic sync or sharing. Reload after a conflict.</p>
          <div className="actions">
            <button type="button" disabled={busy} onClick={()=>void loadServer()}>{server?'Reload server document templates':'Load server document templates'}</button>
            <button type="button" disabled={!canWriteServer||!name.trim()} onClick={()=>{if(server&&window.confirm('Save this Markdown structure in the private server workspace?'))void persistServer(()=>saveDocumentTemplate(server.library,name,source),'server:'+name.trim(),'Server document template saved.')}}>Save new server template</button>
            <button type="button" disabled={!canWriteServer||!selected.startsWith('server:')||!name.trim()} onClick={()=>{if(server&&window.confirm('Update the selected server document template?'))void persistServer(()=>saveDocumentTemplate(server.library,name,source,selected.slice(7)),'server:'+name.trim(),'Server document template updated.')}}>Update server template</button>
            <button type="button" disabled={!canWriteServer||!selected.startsWith('server:')} onClick={()=>{if(server&&window.confirm('Delete the selected server document template?'))void persistServer(()=>deleteDocumentTemplate(server.library,selected.slice(7)),'','Server document template deleted.')}}>Delete server template</button>
          </div>
          <p className="import-hint">To copy a server template into this browser, select it and use Save new template. To copy a browser template to the server, select it and use Save new server template. Existing names are never replaced by a copy.</p>
        </section>}
      </section>
      <section><h3>New document</h3><p>Destination: {destination}</p>
        {fields.map(field=><label key={field}>{field==='title'?'Document title':field.replaceAll('_',' ')}<input aria-label={'Template field '+field} maxLength={200} disabled={busy} value={Object.hasOwn(values,field)?values[field]:''} onChange={e=>setValues(v=>({...v,[field]:e.target.value}))}/></label>)}
        <label>Generated Markdown<textarea aria-label="Generated Markdown" rows={12} readOnly value={generated?.content??''}/></label>
        {validation&&<p className="import-hint">{validation}</p>}
        <div className="actions"><button type="button" className="primary" disabled={busy||!generated} onClick={()=>void create()}>{busy?'Creating…':'Create from template'}</button></div>
      </section>
    </div>
    {message&&<p role="status">{message}</p>}{error&&<p role="alert" className="notice">{error}</p>}
  </dialog>
}
