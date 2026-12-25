import React,{useEffect,useRef,useState} from 'react';
import {api,url,type Note} from './workspace';
import {renderExportBlock,type ExportBlock} from './exportGraphics';
import {printSnapshotKey,previewPageInfo,previewMaxBytes} from './printPreview';
import {encodeLogo,maxLogoBytes} from './exportLogo';
import {decodeServerTemplates,type ServerTemplates} from './serverTemplates';
import {parseProfileReference,resolveProfileReference} from './templateExportProfile';
import {decodeLibrary,emptyProfiles,standardExportSettings,profileStorageKey,saveProfile,deleteProfile,setDefaultProfile,importProfiles,writeProfiles,profileBytes,profileAppearance,previewFonts,validColour,type ExportSettings,type ExportProfileLibrary} from './exportProfiles';

type Mermaid=typeof import('mermaid').default;
export function ExportDialog({note,identity,onClose,loadMermaid,printLayout=false}:{note:Note;identity:string|null;onClose:()=>void;loadMermaid:()=>Promise<Mermaid>;printLayout?:boolean}){
  const ref=useRef<HTMLDialogElement>(null);
  const [format,setFormat]=useState(printLayout?'pdf':'docx'),[paper,setPaper]=useState('a4'),[orientation,setOrientation]=useState('portrait'),[margin,setMargin]=useState(20);
  const [header,setHeader]=useState(false),[numbers,setNumbers]=useState(false),[graphics,setGraphics]=useState(true);
  const [profile,setProfile]=useState('standard'),[cover,setCover]=useState(false),[brand,setBrand]=useState(''),[footer,setFooter]=useState('');
  const [accent,setAccent]=useState(''),[tableTint,setTableTint]=useState(''),[font,setFont]=useState('default'),[bodySize,setBodySize]=useState(0),[coverAlignment,setCoverAlignment]=useState('left');
  const [logo,setLogo]=useState<{name:string;base64:string;mime:string}|null>(null),[logoBusy,setLogoBusy]=useState(false),[logoError,setLogoError]=useState('');
  const [headerLogo,setHeaderLogo]=useState(false),[headerDetails,setHeaderDetails]=useState(false),[headerAlignment,setHeaderAlignment]=useState("left"),[footerAlignment,setFooterAlignment]=useState("split"),[hideCoverChrome,setHideCoverChrome]=useState(false);
  const [coverStyle,setCoverStyle]=useState("classic"),[coverSubtitle,setCoverSubtitle]=useState("");
  const [saveLogo,setSaveLogo]=useState(false);
  const [logoRevision,setLogoRevision]=useState(0),[coverDetails,setCoverDetails]=useState(false);
  const [busy,setBusy]=useState(false),[status,setStatus]=useState(''),[error,setError]=useState('');
  const [showPrint,setShowPrint]=useState(printLayout);
  const [printPage,setPrintPage]=useState<{src:string;page:number;count:number;key:string}|null>(null);
  const prepared=useRef<{key:string;revision:string;assets:Record<string,string>;omitted:number}|null>(null);
  const [library,setLibrary]=useState<ExportProfileLibrary>(emptyProfiles),[selected,setSelected]=useState(''),[profileName,setProfileName]=useState('');
  const [profileStatus,setProfileStatus]=useState(''),[profileError,setProfileError]=useState('');
  const [server,setServer]=useState<ServerTemplates|null>(null),[serverSelected,setServerSelected]=useState(''),[serverName,setServerName]=useState('');
  const [serverBusy,setServerBusy]=useState(false),[serverMessage,setServerMessage]=useState(''),[serverError,setServerError]=useState('');
  const serverRun=useRef(0);

  const [loadedScope,setLoadedScope]=useState<string|null>(null);
  const rawLibrary=useRef<string|null>(null);
  const logoRead=useRef(0);
  const storageKey=profileStorageKey(new URL('.',document.baseURI).pathname,identity);
  const canSave=!!storageKey&&loadedScope===storageKey&&!busy&&!logoBusy;
  const linkedProfile=parseProfileReference(note.export_profile);
  const linkedSettings=resolveProfileReference(note.export_profile,loadedScope===storageKey?library:emptyProfiles(),server?.library??null);

  const settings:ExportSettings={format,paper,orientation,margin,header,numbers,graphics,profile,cover,brand,footer,accent,tableTint,font,bodySize,coverAlignment,coverDetails,coverStyle,coverSubtitle,headerLogo,headerDetails,headerAlignment,footerAlignment,hideCoverChrome,logo:saveLogo&&logo?{base64:logo.base64,mime:logo.mime}:null};
  const printKey=printSnapshotKey(note.id,note.updated_at,{...settings,logo:null})+JSON.stringify([logoRevision,coverDetails]);
  const currentPrint=printPage?.key===printKey?printPage:null;
  useEffect(()=>()=>{if(printPage)URL.revokeObjectURL(printPage.src)},[printPage]);
  const appearance=profileAppearance[profile]??profileAppearance.standard;
  const colourError=!validColour(accent,'FFFFFF')||!validColour(tableTint,'182536');
  const subtitleError=coverSubtitle.length>60||[...coverSubtitle].some(c=>c.charCodeAt(0)<32||c.charCodeAt(0)>126);
  function applySettings(s:ExportSettings){
    setFormat(printLayout?'pdf':s.format);setPaper(s.paper);setOrientation(s.orientation);setMargin(s.margin);
    setHeader(s.header);setNumbers(s.numbers);setGraphics(s.graphics);setProfile(s.profile);
    setCover(s.cover);setBrand(s.brand);setFooter(s.footer);
    setAccent(s.accent);setTableTint(s.tableTint);setFont(s.font);setBodySize(s.bodySize);setCoverAlignment(s.coverAlignment);setCoverDetails(s.coverDetails);setCoverStyle(s.coverStyle);setCoverSubtitle(s.coverSubtitle);setHeaderLogo(s.headerLogo);setHeaderDetails(s.headerDetails);setHeaderAlignment(s.headerAlignment);setFooterAlignment(s.footerAlignment);setHideCoverChrome(s.hideCoverChrome);
    setLogo(s.logo?{...s.logo,name:"Saved profile logo"}:null);setSaveLogo(!!s.logo);setLogoError("");setLogoRevision(v=>v+1);
  }
  useEffect(()=>{
    serverRun.current++;setServer(null);setServerSelected('');setServerName('');setServerBusy(false);setServerMessage('');setServerError('');
    setLoadedScope(null);setLibrary(emptyProfiles());setSelected('');setProfileName('');setProfileError('');setProfileStatus('');logoRead.current++;setLogoBusy(false);applySettings(standardExportSettings());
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
  function applyLinkedProfile(){
    if(!linkedProfile||!linkedSettings||busy||logoBusy||serverBusy)return;
    if(!window.confirm('Apply the current settings of '+linkedProfile.scope+' export profile '+linkedProfile.name+' to this export?'))return;
    applySettings(linkedSettings.settings);
    // Show the actual selection without setting a default or writing either library.
    if(linkedProfile.scope==='browser'){setSelected(linkedProfile.name);setProfileName(linkedProfile.name);setServerSelected('');setServerName('')}
    else{setServerSelected(linkedProfile.name);setServerName(linkedProfile.name);setSelected('');setProfileName('')}
    setStatus('Associated export profile applied.');
  }
  function selectProfile(name:string){
    setSelected(name);setProfileName(name);
    const saved=library.profiles.find(p=>p.name===name);
    if(saved)applySettings(saved.settings);
  }
  function saveCurrent(replace:boolean){
    const name=profileName.trim();
    if(settings.logo&&!window.confirm('Save this corporate logo with the profile in browser storage? Exported profile JSON will include the image.'))return;
    if(changeLibrary(()=>saveProfile(library,name,settings,replace?selected:null),'Export profile saved.')){
      setSelected(name);setProfileName(name);
    }
  }
  function downloadProfiles(){
    if(library.profiles.some(p=>p.settings.logo)&&!window.confirm('This JSON file includes saved corporate logo images. Continue?'))return;
    const blob=new Blob([JSON.stringify(library)],{type:'application/json'});
    const objectUrl=URL.createObjectURL(blob),link=document.createElement('a');
    link.href=objectUrl;link.download='notes-export-profiles.json';document.body.append(link);link.click();link.remove();
    setTimeout(()=>URL.revokeObjectURL(objectUrl),30000);
  }
  async function loadProfiles(file:File|undefined){
    if(!file||!canSave)return;
    if(file.size>profileBytes){setProfileError('Profile file exceeds 2 MiB.');return}
    const expected=rawLibrary.current;
    try{
      const incoming=decodeLibrary(await file.text());
      if(rawLibrary.current!==expected)throw new Error('Saved profiles changed while reading the file. Retry the import.');
      if(!window.confirm('Import '+incoming.profiles.length+' export profile(s)? Existing names are never overwritten.'+(incoming.profiles.some(p=>p.settings.logo)?' The file includes corporate logos.':'') ))return;
      changeLibrary(()=>importProfiles(library,incoming),'Export profiles imported. Defaults were not changed.');
    }catch(e){setProfileError(e instanceof Error?e.message:String(e))}
  }
  async function loadServerTemplates(){
    if(serverBusy||busy||logoBusy)return;
    const run=++serverRun.current;
    setServerBusy(true);setServerError('');setServerMessage('');
    try{
      const next=decodeServerTemplates(await api<unknown>('api/v3/export-templates'));
      if(run!==serverRun.current)return;
      setServer(next);setServerSelected('');setServerName('');setServerMessage('Server templates loaded.');
    }catch(e){if(run===serverRun.current){setServer(null);setServerSelected('');setServerName('');setServerError(e instanceof Error?e.message:String(e))}}
    finally{if(run===serverRun.current)setServerBusy(false)}
  }
  async function changeServerTemplates(change:()=>ExportProfileLibrary, message:string, name=''){
    if(!server||serverBusy||busy||logoBusy)return;
    const run=++serverRun.current;
    setServerBusy(true);setServerError('');setServerMessage('');
    try{
      const library=change();
      const result=decodeServerTemplates(await api<unknown>('api/v3/export-templates',{method:'PUT',body:JSON.stringify({expected_revision:server.revision,library})}));
      if(run!==serverRun.current)return;
      setServer(result);setServerSelected(name);setServerName(name);setServerMessage(message);
    }catch(e){if(run===serverRun.current)setServerError(e instanceof Error?e.message:String(e))}
    finally{if(run===serverRun.current)setServerBusy(false)}
  }
  function chooseServerTemplate(name:string){
    setServerSelected(name);setServerName(name);
    const item=server?.library.profiles.find(p=>p.name===name);
    if(item)applySettings(item.settings);
  }
  function saveServerTemplate(replace:boolean){
    const name=serverName.trim();
    if(!server||!window.confirm((replace?'Update selected':'Save new')+' server template?'+(settings.logo?' This will store the selected logo on the server.':'')))return;
    void changeServerTemplates(()=>saveProfile(server.library,name,settings,replace?serverSelected:null),'Server template saved.',name);
  }
  async function selectLogo(file:File|undefined){
    if(!file||logoBusy||busy)return;
    setLogo(null);setSaveLogo(false);setLogoError('');setLogoRevision(v=>v+1);
    if(file.size>maxLogoBytes){setLogoError('Logo exceeds 1 MiB.');return}
    const read=++logoRead.current;setLogoBusy(true);
    try{const selectedLogo=encodeLogo(new Uint8Array(await file.arrayBuffer()));if(read===logoRead.current)setLogo({name:file.name,...selectedLogo})}
    catch(e){if(read===logoRead.current)setLogoError(e instanceof Error?e.message:String(e))}
    finally{if(read===logoRead.current)setLogoBusy(false)}
  }
  const running=useRef(false);
  useEffect(()=>{ref.current?.showModal()},[]);
  async function build(page:number|null){
    if(running.current||colourError||subtitleError||logoBusy)return;
    const preview=page!==null;
    if(preview){setShowPrint(true);setPrintPage(null)}
    running.current=true;setBusy(true);setError('');setStatus('Preparing saved document…');
    try{
      let snapshot=prepared.current?.key===printKey?prepared.current:null;
      if(!snapshot||(!preview&&format!=='pdf')){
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
        snapshot={key:printKey,revision:manifest.revision,assets,omitted:manifest.omitted};
        if(preview)prepared.current=snapshot;
      }
      setStatus(preview?'Rendering print preview…':'Building '+format.toUpperCase()+'…');
      const response=await fetch(url('api/v3/export/'+note.id+'/'+(preview?'preview':format)),{method:'POST',headers:{'Content-Type':'application/json','X-Notes-Request':'1'},body:JSON.stringify({revision:snapshot.revision,assets:snapshot.assets,layout:{paper,orientation,margin_mm:margin,running_header:(preview||format!=='html')&&header,page_numbers:(preview||format!=='html')&&numbers,profile,cover,brand,footer,accent,table_tint:tableTint,font,body_size:bodySize,cover_alignment:coverAlignment,cover_details:coverDetails,cover_style:coverStyle,cover_subtitle:coverSubtitle,header_logo:(preview||format!=='html')&&headerLogo,header_details:(preview||format!=='html')&&headerDetails,header_alignment:headerAlignment,footer_alignment:footerAlignment,hide_cover_chrome:hideCoverChrome},...(preview?{page}:{}),...(logo?{logo:logo.base64}:{})})});
      if(!response.ok){const data=await response.json().catch(()=>null);if(preview||response.status===409){prepared.current=null;setPrintPage(null)}throw new Error(data?.error||'Export failed ('+response.status+')')}
      if(preview){
        const info=previewPageInfo(response.headers,page!);
        const blob=await response.blob();
        if(!blob.size||blob.size>previewMaxBytes)throw new Error('Invalid print preview image size.');
        setPrintPage({src:URL.createObjectURL(blob),key:printKey,...info});
        setStatus('Print preview ready. Page '+info.page+' of '+info.count+'.');return;
      }
      const blob=await response.blob();const objectUrl=URL.createObjectURL(blob);
      const link=document.createElement('a');link.href=objectUrl;link.download='note-'+note.id+'.'+format;document.body.append(link);link.click();link.remove();
      setTimeout(()=>URL.revokeObjectURL(objectUrl),30000);
      setStatus('Export ready. '+Object.keys(snapshot.assets).length+' rendered technical graphics.'+(snapshot.omitted?' '+snapshot.omitted+' additional graphic(s) retained as source or descriptions.':''));
    }catch(e){setError(e instanceof Error?e.message:String(e));setStatus('')}
    finally{running.current=false;setBusy(false)}
  }
  function submit(e:React.FormEvent){e.preventDefault();void build(null)}
  return <dialog ref={ref} className={'import-dialog'+(showPrint?' print-layout-dialog':'')} aria-label="Formatted export" onCancel={e=>{e.preventDefault();if(!busy)onClose()}}>
    <div className={showPrint?'print-layout-grid':undefined}><form onSubmit={submit}>
      <h2>{printLayout?'Print layout':'Formatted export'}</h2><p>{note.title}</p>
      {linkedProfile&&<section className="export-profile-library" aria-label="Associated document profile">
        <strong>Document export profile: {linkedProfile.name} ({linkedProfile.scope})</strong>
        <p className="import-hint">{linkedSettings?'Apply the current named settings to this export. This does not change the document or the saved profile.':linkedProfile.scope==='server'&&!server?'Load server templates to resolve this reference.':'The named profile is unavailable. Select another profile or use manual settings.'}</p>
        <div className="actions">
          {linkedProfile.scope==='server'&&!server&&<button type="button" disabled={!identity||serverBusy||busy||logoBusy} onClick={()=>void loadServerTemplates()}>Load associated server profile</button>}
          <button type="button" disabled={!linkedSettings||busy||logoBusy||serverBusy} onClick={applyLinkedProfile}>Apply associated profile</button>
        </div>
        {linkedProfile.scope==='server'&&serverError&&<p role="alert" className="notice">{serverError}</p>}
      </section>}
      <details className="export-profile-library" open={library.profiles.length>0||undefined}>
        <summary>Saved export profiles</summary>
        <p className="import-hint">Saved for this browser and Notes identity only. Profile files contain export settings, branding/footer text and any explicitly saved logo images, not documents.</p>
        <label>Saved profile<select aria-label="Saved export profile" value={selected} disabled={!canSave} onChange={e=>selectProfile(e.target.value)}>
          <option value="">Choose a saved profile</option>{library.profiles.map(p=><option key={p.name} value={p.name}>{p.name}{library.defaultName===p.name?' (default)':''}</option>)}</select></label>
        <label>Profile name<input aria-label="Export profile name" value={profileName} maxLength={60} disabled={!canSave} onChange={e=>setProfileName(e.target.value)}/></label>
        <div className="actions">
          <button type="button" disabled={!canSave||colourError||subtitleError||!profileName.trim()} onClick={()=>saveCurrent(false)}>Save new profile</button>
          <button type="button" disabled={!canSave||colourError||subtitleError||!selected||!profileName.trim()} onClick={()=>saveCurrent(true)}>Update selected</button>
          <button type="button" disabled={!canSave||!selected} onClick={()=>{if(window.confirm('Delete saved export profile '+selected+'?')&&changeLibrary(()=>deleteProfile(library,selected),'Profile deleted.')){setSelected('');setProfileName('')}}}>Delete profile</button>
          <button type="button" disabled={!canSave||!selected} onClick={()=>changeLibrary(()=>setDefaultProfile(library,selected),'Default profile set.')}>Set default</button>
          <button type="button" disabled={!canSave||!library.defaultName} onClick={()=>changeLibrary(()=>setDefaultProfile(library,null),'Default cleared.')}>Clear default</button>
          <button type="button" disabled={!canSave||!library.profiles.length} onClick={downloadProfiles}>Export profiles JSON</button>
        </div>
        <label>Import profiles JSON<input type="file" aria-label="Import export profiles JSON" accept=".json,application/json" disabled={!canSave} onChange={e=>{const file=e.currentTarget.files?.[0];e.currentTarget.value='';void loadProfiles(file)}}/></label>
        {!storageKey&&<p className="import-hint">Saved profiles unavailable until Notes identity is confirmed.</p>}
        {profileStatus&&<p role="status">{profileStatus}</p>}{profileError&&<p role="alert" className="notice">{profileError}</p>}
      </details>
      <details className="export-profile-library">
        <summary>Server templates</summary>
        <p className="import-hint">Private workspace templates are available across devices after loading. Browser profiles stay separate. Only a verified, provisioned owner can save or edit.</p>
        <div className="actions"><button type="button" disabled={!identity||serverBusy||busy||logoBusy} onClick={()=>void loadServerTemplates()}>{server?'Reload server templates':'Load server templates'}</button></div>
        {server&&<>
          <label>Server template<select aria-label="Server template" value={serverSelected} disabled={serverBusy||busy||logoBusy} onChange={e=>chooseServerTemplate(e.target.value)}><option value="">Choose a server template</option>{server.library.profiles.map(p=><option key={p.name} value={p.name}>{p.name}</option>)}</select></label>
          <label>Server template name<input aria-label="Server template name" maxLength={60} value={serverName} disabled={serverBusy||busy||logoBusy} onChange={e=>setServerName(e.target.value)}/></label>
          <div className="actions">
            <button type="button" disabled={serverBusy||busy||logoBusy||colourError||subtitleError||!serverName.trim()} onClick={()=>saveServerTemplate(false)}>Save new server template</button>
            <button type="button" disabled={serverBusy||busy||logoBusy||colourError||subtitleError||!serverName.trim()||!serverSelected} onClick={()=>saveServerTemplate(true)}>Update server template</button>
            <button type="button" disabled={serverBusy||busy||!serverSelected} onClick={()=>{if(window.confirm('Delete server template '+serverSelected+'?'))void changeServerTemplates(()=>deleteProfile(server.library,serverSelected),'Server template deleted.')}}>Delete server template</button>
            <button type="button" disabled={serverBusy||!canSave||!library.profiles.length} onClick={()=>{if(window.confirm('Copy browser profiles (including any saved logos) to the server? Existing names are never overwritten.'))void changeServerTemplates(()=>importProfiles(server.library,library),'Browser profiles copied to server.')}}>Copy browser profiles to server</button>
            <button type="button" disabled={serverBusy||!canSave||!server.library.profiles.length} onClick={()=>{if(window.confirm('Copy server templates (including saved logos) to this browser? Existing names are never overwritten.'))changeLibrary(()=>importProfiles(library,server.library),'Server templates copied to browser.')}}>Copy server templates to browser</button>
          </div>
        </>}
        {serverMessage&&<p role="status">{serverMessage}</p>}{serverError&&<p role="alert" className="notice">{serverError}</p>}
      </details>
      <label>Format<select aria-label="Export format" disabled={busy} value={format} onChange={e=>setFormat(e.target.value)}><option value="docx">Word (.docx)</option><option value="pdf">PDF</option><option value="html">HTML</option></select></label>
      <label>Template<select aria-label="Export template" disabled={busy} value={profile} onChange={e=>setProfile(e.target.value)}><option value="standard">Standard</option><option value="corporate">Corporate</option><option value="technical">Technical report</option></select></label>
      <details className="export-profile-library">
        <summary>Custom styling and preview</summary>
        <label>Heading colour<input type="color" aria-label="Export heading colour" disabled={busy} value={'#'+(accent||appearance.accent)} onChange={e=>setAccent(e.target.value.slice(1).toUpperCase())}/></label>
        <button type="button" disabled={busy||!accent} onClick={()=>setAccent('')}>Reset heading colour</button>
        <label>Table header colour<input type="color" aria-label="Export table header colour" disabled={busy} value={'#'+(tableTint||appearance.tint)} onChange={e=>setTableTint(e.target.value.slice(1).toUpperCase())}/></label>
        <button type="button" disabled={busy||!tableTint} onClick={()=>setTableTint('')}>Reset table colour</button>
        <label>Font<select aria-label="Export font" disabled={busy} value={font} onChange={e=>setFont(e.target.value)}><option value="default">Template default</option><option value="sans">Sans serif</option><option value="serif">Serif</option><option value="mono">Monospace</option></select></label>
        <label>Body text size<select aria-label="Export body size" disabled={busy} value={bodySize} onChange={e=>setBodySize(Number(e.target.value))}><option value={0}>Template default</option>{[9,10,11,12,13,14].map(n=><option key={n} value={n}>{n} pt</option>)}</select></label>
        <label>Cover alignment<select aria-label="Cover alignment" disabled={busy||!cover} value={coverAlignment} onChange={e=>setCoverAlignment(e.target.value)}><option value="left">Left</option><option value="center">Centre</option></select></label>
        {colourError&&<p role="alert" className="notice">Choose a darker heading colour or lighter table header colour for readable contrast.</p>}
        <div className="export-style-sample" aria-label="Export style sample" style={{fontFamily:previewFonts[font],fontSize:(bodySize||appearance.size)+'pt'}}>
          {(headerLogo||headerDetails||header)&&<div style={{textAlign:headerAlignment as React.CSSProperties['textAlign'],borderBottom:'1px solid #aebdca',paddingBottom:4,fontSize:'8pt'}}>{headerLogo&&logo&&<img className="export-logo-sample" style={{maxHeight:14,maxWidth:60}} src={'data:'+logo.mime+';base64,'+logo.base64} alt="Header logo sample"/>}{header&&<span>{note.title}</span>}{headerDetails&&<div>Ref · Rev · Status (from document)</div>}</div>}
          <div style={{textAlign:cover&&coverAlignment==='center'?'center':'left',paddingTop:cover?(coverStyle==='compact'?4:coverStyle==='report'?12:20):0}}>
            {logo&&<img className="export-logo-sample" src={'data:'+logo.mime+';base64,'+logo.base64} alt="Selected corporate logo"/>}
            {brand&&<div style={{color:'#'+(accent||appearance.accent),fontWeight:600}}>{brand}</div>}
            <h3 style={{color:'#'+(accent||appearance.accent),fontSize:cover&&coverStyle!=='classic'?(coverStyle==='compact'?'18pt':'30pt'):undefined,borderBottom:cover&&coverStyle==='report'?'2px solid #'+(accent||appearance.accent):undefined}}>{note.title}</h3>
            {cover&&coverSubtitle&&<p style={{color:'#'+(accent||appearance.accent),fontWeight:600}}>{coverSubtitle}</p>}
          </div>
          <p>Body text sample.</p>
          <table><thead><tr><th style={{backgroundColor:'#'+(tableTint||appearance.tint)}}>Property</th><th style={{backgroundColor:'#'+(tableTint||appearance.tint)}}>Value</th></tr></thead><tbody><tr><td>Status</td><td>Draft</td></tr></tbody></table>
          {(footer||numbers)&&<div style={{textAlign:footerAlignment==='split'?'left':footerAlignment as React.CSSProperties['textAlign'],fontSize:'8pt'}}>{footer}{numbers&&<span style={{float:footerAlignment==='split'?'right':'none'}}>{footer&&footerAlignment!=='split'?' | ':''}Page 1</span>}</div>}
        </div>
        <p className="import-hint">Style sample only. Use Generate print preview for actual PDF pages; the main Markdown preview is unchanged.</p>
      </details>
      <label className="workspace-confirm"><input type="checkbox" disabled={busy} checked={cover} onChange={e=>setCover(e.target.checked)}/>Separate cover page</label>
      <label>Cover layout<select aria-label="Cover layout" disabled={busy||!cover} value={coverStyle} onChange={e=>setCoverStyle(e.target.value)}><option value="classic">Classic</option><option value="compact">Compact</option><option value="report">Report</option></select></label>
      <label>Cover subtitle<input aria-label="Cover subtitle" disabled={busy||!cover} maxLength={60} pattern="[ -~]*" value={coverSubtitle} onChange={e=>setCoverSubtitle(e.target.value)} placeholder="Optional"/></label>
      {subtitleError&&<p role="alert" className="notice">Cover subtitle must contain up to 60 printable ASCII characters.</p>}
      <label className="workspace-confirm"><input type="checkbox" disabled={busy||!cover} checked={cover&&coverDetails} onChange={e=>setCoverDetails(e.target.checked)}/>Include metadata summary on cover</label>
      <label>Corporate logo (PNG/JPEG)<input type="file" aria-label="Corporate logo" accept="image/png,image/jpeg" disabled={busy||logoBusy} onChange={e=>{const file=e.currentTarget.files?.[0];e.currentTarget.value='';void selectLogo(file)}}/></label>
      {logo&&<div className="export-logo-selection"><img className="export-logo-sample" src={'data:'+logo.mime+';base64,'+logo.base64} alt="Selected logo file"/><span>{logo.name}</span><button type="button" disabled={busy||logoBusy} onClick={()=>{setLogo(null);setSaveLogo(false);setLogoRevision(v=>v+1);setLogoError('')}}>Remove logo</button></div>}
      {library.profiles.some(p=>p.settings.logo)&&<label>Reuse saved logo<select aria-label="Reuse saved logo" value="" disabled={!canSave} onChange={e=>{const saved=library.profiles.find(p=>p.name===e.target.value);if(saved?.settings.logo){setLogo({...saved.settings.logo,name:saved.name});setSaveLogo(false);setLogoRevision(v=>v+1);setLogoError('')}}}><option value="">Choose logo from profile</option>{library.profiles.filter(p=>p.settings.logo).map(p=><option key={p.name} value={p.name}>{p.name}</option>)}</select></label>}
      {logo&&<label className="workspace-confirm"><input type="checkbox" checked={saveLogo} disabled={busy||logoBusy||serverBusy||(!canSave&&!server)} onChange={e=>setSaveLogo(e.target.checked)}/>Include logo when saving profile</label>}
      {logoError&&<p role="alert" className="notice">{logoError}</p>}
      <p className="import-hint">Logo: up to 1 MiB and 1200 px per edge after validation. Cover summary is saved with the profile. Logo is temporary unless you explicitly include it when saving. Profile JSON can contain saved logos; the library is limited to 2 MiB.</p>
      <label>Organisation / branding<input aria-label="Organisation / branding" disabled={busy} maxLength={60} pattern="[ -~]*" value={brand} onChange={e=>setBrand(e.target.value)} placeholder="Optional"/></label>
      <label>Footer text<input aria-label="Footer text" disabled={busy} maxLength={60} pattern="[ -~]*" value={footer} onChange={e=>setFooter(e.target.value)} placeholder="Optional"/></label>
      <p className="import-hint">Branding and footer: up to 60 printable ASCII characters. HTML includes a static footer; Word and PDF repeat it on each page. These options apply to this export unless saved in a profile.</p>
      <label>Paper size<select aria-label="Paper size" disabled={busy} value={paper} onChange={e=>setPaper(e.target.value)}><option value="a4">A4</option><option value="letter">Letter</option></select></label>
      <label>Orientation<select aria-label="Page orientation" disabled={busy} value={orientation} onChange={e=>setOrientation(e.target.value)}><option value="portrait">Portrait</option><option value="landscape">Landscape</option></select></label>
      <label>Margins<select aria-label="Page margins" disabled={busy} value={margin} onChange={e=>setMargin(Number(e.target.value))}>{[15,20,25].map(n=><option key={n} value={n}>{n} mm</option>)}</select></label>
      <label className="workspace-confirm"><input type="checkbox" disabled={busy||format==='html'} checked={format!=='html'&&header} onChange={e=>setHeader(e.target.checked)}/>Document title in header</label>
      <label className="workspace-confirm"><input type="checkbox" disabled={busy||format==='html'} checked={headerLogo} onChange={e=>setHeaderLogo(e.target.checked)}/>Repeat corporate logo in header</label>
      {headerLogo&&!logo&&<p className="import-hint">Select or reuse a corporate logo to include it in the header.</p>}
      <label className="workspace-confirm"><input type="checkbox" disabled={busy||format==='html'} checked={headerDetails} onChange={e=>setHeaderDetails(e.target.checked)}/>Reference, revision and status in header</label>
      <label>Header alignment<select aria-label="Header alignment" disabled={busy||format==='html'} value={headerAlignment} onChange={e=>setHeaderAlignment(e.target.value)}><option value="left">Left</option><option value="center">Centre</option><option value="right">Right</option></select></label>
      <label>Footer layout<select aria-label="Footer layout" disabled={busy||format==='html'} value={footerAlignment} onChange={e=>setFooterAlignment(e.target.value)}><option value="split">Standard (split)</option><option value="center">Centred</option><option value="right">Right aligned</option></select></label>
      <label className="workspace-confirm"><input type="checkbox" disabled={busy||!cover||format==='html'} checked={hideCoverChrome} onChange={e=>setHideCoverChrome(e.target.checked)}/>Hide running header and footer on cover</label>
      <p className="import-hint">Running headers and footers apply to Word/PDF, including PDF print preview. Header details use the saved document's reference, version and status metadata; missing values are omitted.</p>
      <label className="workspace-confirm"><input type="checkbox" disabled={busy||format==='html'} checked={format!=='html'&&numbers} onChange={e=>setNumbers(e.target.checked)}/>Page numbers</label>
      <label className="workspace-confirm"><input type="checkbox" disabled={busy} checked={graphics} onChange={e=>setGraphics(e.target.checked)}/>Render Mermaid and equations (display and inline)</label>
      <p className="import-hint">PNG/JPEG images linked from this document’s attachments are embedded automatically, within 16 eligible graphics (blocks and attachments first) (4 MiB each, 12 MiB combined). Unsupported or unavailable blocks retain source or image descriptions. No external images are downloaded.</p>
      {status&&<p role="status">{status}</p>}{error&&<p role="alert" className="notice">{error}</p>}
      <div className="actions"><button type="button" disabled={busy||colourError||subtitleError||logoBusy} onClick={()=>void build(1)}>Generate print preview</button><button type="submit" className="primary" disabled={busy||colourError||subtitleError||logoBusy}>{busy?'Exporting…':'Download'}</button><button type="button" disabled={busy} onClick={onClose}>Close</button></div>
    </form>
    {showPrint&&<section className="print-layout-pane" aria-label="Print preview">
      <div className="print-layout-toolbar">
        <strong>PDF print preview</strong>
        <button type="button" disabled={busy||logoBusy||!currentPrint||currentPrint.page<=1} onClick={()=>void build(currentPrint!.page-1)}>Previous page</button>
        <span>{currentPrint?'Page '+currentPrint.page+' of '+currentPrint.count:'No current preview'}</span>
        <button type="button" disabled={busy||logoBusy||!currentPrint||currentPrint.page>=currentPrint.count} onClick={()=>void build(currentPrint!.page+1)}>Next page</button>
      </div>
      <p className="import-hint">Actual PDF renderer, saved document only. Word and HTML pagination may differ. Change options, then generate again.</p>
      <div className="print-layout-sheet" aria-busy={busy}>
        {currentPrint?<img src={currentPrint.src} alt={'Print preview page '+currentPrint.page+' of '+currentPrint.count}/>:<p>{busy?'Rendering page…':printPage?'Settings changed. Generate a new preview.':'Generate print preview to see the saved document.'}</p>}
      </div>
    </section>}</div>
  </dialog>
}

