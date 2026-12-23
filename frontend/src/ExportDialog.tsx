import React,{useEffect,useRef,useState} from 'react';
import {api,url,type Note} from './workspace';
import {renderExportBlock,type ExportBlock} from './exportGraphics';
import {decodeLibrary,emptyProfiles,profileStorageKey,saveProfile,deleteProfile,setDefaultProfile,importProfiles,writeProfiles,profileBytes,type ExportSettings,type ExportProfileLibrary} from './exportProfiles';

type Mermaid=typeof import('mermaid').default;
export function ExportDialog({note,identity,onClose,loadMermaid}:{note:Note;identity:string|null;onClose:()=>void;loadMermaid:()=>Promise<Mermaid>}){
  const ref=useRef<HTMLDialogElement>(null);
  const [format,setFormat]=useState('docx'),[paper,setPaper]=useState('a4'),[orientation,setOrientation]=useState('portrait'),[margin,setMargin]=useState(20);
  const [header,setHeader]=useState(false),[numbers,setNumbers]=useState(false),[graphics,setGraphics]=useState(true);
  const [profile,setProfile]=useState('standard'),[cover,setCover]=useState(false),[brand,setBrand]=useState(''),[footer,setFooter]=useState('');
  const [busy,setBusy]=useState(false),[status,setStatus]=useState(''),[error,setError]=useState('');
  const [library,setLibrary]=useState<ExportProfileLibrary>(emptyProfiles),[selected,setSelected]=useState(''),[profileName,setProfileName]=useState('');
  const [profileStatus,setProfileStatus]=useState(''),[profileError,setProfileError]=useState('');
  const [loadedScope,setLoadedScope]=useState<string|null>(null);
  const rawLibrary=useRef<string|null>(null);
  const storageKey=profileStorageKey(new URL('.',document.baseURI).pathname,identity);
  const canSave=!!storageKey&&loadedScope===storageKey&&!busy;
  const settings:ExportSettings={format,paper,orientation,margin,header,numbers,graphics,profile,cover,brand,footer};
  function applySettings(s:ExportSettings){
    setFormat(s.format);setPaper(s.paper);setOrientation(s.orientation);setMargin(s.margin);
    setHeader(s.header);setNumbers(s.numbers);setGraphics(s.graphics);setProfile(s.profile);
    setCover(s.cover);setBrand(s.brand);setFooter(s.footer);
  }
  useEffect(()=>{
    setLoadedScope(null);setLibrary(emptyProfiles());setSelected('');setProfileName('');setProfileError('');setProfileStatus('');
    if(!storageKey)return;
    try{
      const raw=localStorage.getItem(storageKey),saved=raw===null?emptyProfiles():decodeLibrary(raw);
      rawLibrary.current=raw;setLibrary(saved);setLoadedScope(storageKey);
      const initial=saved.profiles.find(p=>p.name===saved.defaultName);
      if(initial){setSelected(initial.name);setProfileName(initial.name);applySettings(initial.settings)}
    }catch{setProfileError('Saved export profiles are unreadable or browser storage is unavailable. Existing data was not overwritten.')}
  },[storageKey]);
  function changeLibrary(change:()=>ExportProfileLibrary,message:string){
    setProfileError('');setProfileStatus('');
    if(!canSave||!storageKey)return false;
    try{
      const next=change();
      rawLibrary.current=writeProfiles(localStorage,storageKey,rawLibrary.current,next);
      setLibrary(next);setProfileStatus(message);return true;
    }catch(e){setProfileError(e instanceof Error?e.message:String(e));return false}
  }
  function selectProfile(name:string){
    setSelected(name);setProfileName(name);
    const saved=library.profiles.find(p=>p.name===name);
    if(saved)applySettings(saved.settings);
  }
  function saveCurrent(replace:boolean){
    const name=profileName.trim();
    if(changeLibrary(()=>saveProfile(library,name,settings,replace?selected:null),'Export profile saved.')){
      setSelected(name);setProfileName(name);
    }
  }
  function downloadProfiles(){
    const blob=new Blob([JSON.stringify(library,null,2)],{type:'application/json'});
    const objectUrl=URL.createObjectURL(blob),link=document.createElement('a');
    link.href=objectUrl;link.download='notes-export-profiles.json';document.body.append(link);link.click();link.remove();
    setTimeout(()=>URL.revokeObjectURL(objectUrl),30000);
  }
  async function loadProfiles(file:File|undefined){
    if(!file||!canSave)return;
    if(file.size>profileBytes){setProfileError('Profile file exceeds 128 KiB.');return}
    const expected=rawLibrary.current;
    try{
      const incoming=decodeLibrary(await file.text());
      if(rawLibrary.current!==expected)throw new Error('Saved profiles changed while reading the file. Retry the import.');
      if(!window.confirm('Import '+incoming.profiles.length+' export profile(s)? Existing names are never overwritten.'))return;
      changeLibrary(()=>importProfiles(library,incoming),'Export profiles imported. Defaults were not changed.');
    }catch(e){setProfileError(e instanceof Error?e.message:String(e))}
  }
  const running=useRef(false);
  useEffect(()=>{ref.current?.showModal()},[]);
  async function submit(e:React.FormEvent){
    e.preventDefault();if(running.current)return;running.current=true;setBusy(true);setError('');setStatus('Preparing saved document…');
    try{
      const manifest=await api<{revision:string;updated_at:string;blocks:ExportBlock[];omitted:number}>('api/v3/export/'+note.id+'/manifest');
      if(manifest.updated_at!==note.updated_at)throw new Error('Saved document changed. Reopen it before exporting.');
      const assets:Record<string,string>={};const failures:string[]=[];
      if(graphics){
        for(const [i,block] of manifest.blocks.entries()){
          setStatus('Rendering graphic '+(i+1)+' of '+manifest.blocks.length+'…');
          try{assets[block.id]=await renderExportBlock(block,loadMermaid)}
          catch{failures.push(block.kind+' '+(i+1))}
        }
      }
      if(failures.length&&!window.confirm('Could not render '+failures.join(', ')+'. Continue with source text for those graphics?')){setStatus('Export cancelled.');return}
      setStatus('Building '+format.toUpperCase()+'…');
      const response=await fetch(url('api/v3/export/'+note.id+'/'+format),{method:'POST',headers:{'Content-Type':'application/json','X-Notes-Request':'1'},body:JSON.stringify({revision:manifest.revision,assets,layout:{paper,orientation,margin_mm:margin,running_header:format!=='html'&&header,page_numbers:format!=='html'&&numbers,profile,cover,brand,footer}})});
      if(!response.ok){const data=await response.json().catch(()=>null);throw new Error(data?.error||'Export failed ('+response.status+')')}
      const blob=await response.blob();const objectUrl=URL.createObjectURL(blob);
      const link=document.createElement('a');link.href=objectUrl;link.download='note-'+note.id+'.'+format;document.body.append(link);link.click();link.remove();
      setTimeout(()=>URL.revokeObjectURL(objectUrl),30000);
      setStatus('Export ready. '+Object.keys(assets).length+' rendered technical graphics.'+(manifest.omitted?' '+manifest.omitted+' additional graphic(s) retained as source or descriptions.':''));
    }catch(e){setError(e instanceof Error?e.message:String(e));setStatus('')}
    finally{running.current=false;setBusy(false)}
  }
  return <dialog ref={ref} className="import-dialog" aria-label="Formatted export" onCancel={e=>{e.preventDefault();if(!busy)onClose()}}>
    <form onSubmit={submit}>
      <h2>Formatted export</h2><p>{note.title}</p>
      <details className="export-profile-library" open={library.profiles.length>0||undefined}>
        <summary>Saved export profiles</summary>
        <p className="import-hint">Saved for this browser and Notes identity only. Profile files contain export settings and your branding/footer text, not documents.</p>
        <label>Saved profile<select aria-label="Saved export profile" value={selected} disabled={!canSave} onChange={e=>selectProfile(e.target.value)}>
          <option value="">Choose a saved profile</option>{library.profiles.map(p=><option key={p.name} value={p.name}>{p.name}{library.defaultName===p.name?' (default)':''}</option>)}</select></label>
        <label>Profile name<input aria-label="Export profile name" value={profileName} maxLength={60} disabled={!canSave} onChange={e=>setProfileName(e.target.value)}/></label>
        <div className="actions">
          <button type="button" disabled={!canSave||!profileName.trim()} onClick={()=>saveCurrent(false)}>Save new profile</button>
          <button type="button" disabled={!canSave||!selected||!profileName.trim()} onClick={()=>saveCurrent(true)}>Update selected</button>
          <button type="button" disabled={!canSave||!selected} onClick={()=>{if(window.confirm('Delete saved export profile '+selected+'?')&&changeLibrary(()=>deleteProfile(library,selected),'Profile deleted.')){setSelected('');setProfileName('')}}}>Delete profile</button>
          <button type="button" disabled={!canSave||!selected} onClick={()=>changeLibrary(()=>setDefaultProfile(library,selected),'Default profile set.')}>Set default</button>
          <button type="button" disabled={!canSave||!library.defaultName} onClick={()=>changeLibrary(()=>setDefaultProfile(library,null),'Default cleared.')}>Clear default</button>
          <button type="button" disabled={!canSave||!library.profiles.length} onClick={downloadProfiles}>Export profiles JSON</button>
        </div>
        <label>Import profiles JSON<input type="file" aria-label="Import export profiles JSON" accept=".json,application/json" disabled={!canSave} onChange={e=>{const file=e.currentTarget.files?.[0];e.currentTarget.value='';void loadProfiles(file)}}/></label>
        {!storageKey&&<p className="import-hint">Saved profiles unavailable until Notes identity is confirmed.</p>}
        {profileStatus&&<p role="status">{profileStatus}</p>}{profileError&&<p role="alert" className="notice">{profileError}</p>}
      </details>
      <label>Format<select aria-label="Export format" disabled={busy} value={format} onChange={e=>setFormat(e.target.value)}><option value="docx">Word (.docx)</option><option value="pdf">PDF</option><option value="html">HTML</option></select></label>
      <label>Template<select aria-label="Export template" disabled={busy} value={profile} onChange={e=>setProfile(e.target.value)}><option value="standard">Standard</option><option value="corporate">Corporate</option><option value="technical">Technical report</option></select></label>
      <label className="workspace-confirm"><input type="checkbox" disabled={busy} checked={cover} onChange={e=>setCover(e.target.checked)}/>Separate cover page</label>
      <label>Organisation / branding<input aria-label="Organisation / branding" disabled={busy} maxLength={60} pattern="[ -~]*" value={brand} onChange={e=>setBrand(e.target.value)} placeholder="Optional"/></label>
      <label>Footer text<input aria-label="Footer text" disabled={busy} maxLength={60} pattern="[ -~]*" value={footer} onChange={e=>setFooter(e.target.value)} placeholder="Optional"/></label>
      <p className="import-hint">Branding and footer: up to 60 printable ASCII characters. HTML includes a static footer; Word and PDF repeat it on each page. These options apply to this export unless saved in a profile.</p>
      <label>Paper size<select aria-label="Paper size" disabled={busy} value={paper} onChange={e=>setPaper(e.target.value)}><option value="a4">A4</option><option value="letter">Letter</option></select></label>
      <label>Orientation<select aria-label="Page orientation" disabled={busy} value={orientation} onChange={e=>setOrientation(e.target.value)}><option value="portrait">Portrait</option><option value="landscape">Landscape</option></select></label>
      <label>Margins<select aria-label="Page margins" disabled={busy} value={margin} onChange={e=>setMargin(Number(e.target.value))}>{[15,20,25].map(n=><option key={n} value={n}>{n} mm</option>)}</select></label>
      <label className="workspace-confirm"><input type="checkbox" disabled={busy||format==='html'} checked={format!=='html'&&header} onChange={e=>setHeader(e.target.checked)}/>Document title in header</label>
      <label className="workspace-confirm"><input type="checkbox" disabled={busy||format==='html'} checked={format!=='html'&&numbers} onChange={e=>setNumbers(e.target.checked)}/>Page numbers</label>
      <label className="workspace-confirm"><input type="checkbox" disabled={busy} checked={graphics} onChange={e=>setGraphics(e.target.checked)}/>Render Mermaid and equations (display and inline)</label>
      <p className="import-hint">PNG/JPEG images linked from this document’s attachments are embedded automatically, within 16 eligible graphics (blocks and attachments first) (4 MiB each, 12 MiB combined). Unsupported or unavailable blocks retain source or image descriptions. No external images are downloaded.</p>
      {status&&<p role="status">{status}</p>}{error&&<p role="alert" className="notice">{error}</p>}
      <div className="actions"><button type="submit" className="primary" disabled={busy}>{busy?'Exporting…':'Download'}</button><button type="button" disabled={busy} onClick={onClose}>Close</button></div>
    </form>
  </dialog>
}

