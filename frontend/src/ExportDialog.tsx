import React,{useEffect,useRef,useState} from 'react';
import {api,url,type Note} from './workspace';
import {renderExportBlock,type ExportBlock} from './exportGraphics';

type Mermaid=typeof import('mermaid').default;
export function ExportDialog({note,onClose,loadMermaid}:{note:Note;onClose:()=>void;loadMermaid:()=>Promise<Mermaid>}){
  const ref=useRef<HTMLDialogElement>(null);
  const [format,setFormat]=useState('docx'),[paper,setPaper]=useState('a4'),[orientation,setOrientation]=useState('portrait'),[margin,setMargin]=useState(20);
  const [header,setHeader]=useState(false),[numbers,setNumbers]=useState(false),[graphics,setGraphics]=useState(true);
  const [profile,setProfile]=useState('standard'),[cover,setCover]=useState(false),[brand,setBrand]=useState(''),[footer,setFooter]=useState('');
  const [busy,setBusy]=useState(false),[status,setStatus]=useState(''),[error,setError]=useState('');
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
      <label>Format<select aria-label="Export format" disabled={busy} value={format} onChange={e=>setFormat(e.target.value)}><option value="docx">Word (.docx)</option><option value="pdf">PDF</option><option value="html">HTML</option></select></label>
      <label>Template<select aria-label="Export template" disabled={busy} value={profile} onChange={e=>setProfile(e.target.value)}><option value="standard">Standard</option><option value="corporate">Corporate</option><option value="technical">Technical report</option></select></label>
      <label className="workspace-confirm"><input type="checkbox" disabled={busy} checked={cover} onChange={e=>setCover(e.target.checked)}/>Separate cover page</label>
      <label>Organisation / branding<input aria-label="Organisation / branding" disabled={busy} maxLength={60} pattern="[ -~]*" value={brand} onChange={e=>setBrand(e.target.value)} placeholder="Optional"/></label>
      <label>Footer text<input aria-label="Footer text" disabled={busy} maxLength={60} pattern="[ -~]*" value={footer} onChange={e=>setFooter(e.target.value)} placeholder="Optional"/></label>
      <p className="import-hint">Branding and footer: up to 60 printable ASCII characters. HTML includes a static footer; Word and PDF repeat it on each page. These options apply to this export only.</p>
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

