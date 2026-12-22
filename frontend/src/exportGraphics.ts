import {equationOptions} from './blocks';

export type ExportBlock={id:string;kind:'mermaid'|'math'|'inline-math';source:string};
type Mermaid=typeof import('mermaid').default;
let sequence=0;

async function raster(svg:string,width:number,height:number):Promise<string>{
  if(!Number.isFinite(width)||!Number.isFinite(height)||width<=0||height<=0||svg.length>1_000_000)throw new Error('Invalid graphic size.');
  // Supersample small graphics, but cap both dimensions and total pixels.
  const scale=Math.min(2,2400/width,2400/height,Math.sqrt(4_000_000/(width*height)));
  if(scale<0.25)throw new Error('Graphic too large to render legibly.');
  const canvas=document.createElement('canvas');canvas.width=Math.max(1,Math.floor(width*scale));canvas.height=Math.max(1,Math.floor(height*scale));
  const image=new Image();
  // A data URI SVG is loaded only as an image (no script execution or external
  // resources), never inserted into the application DOM.
  image.src='data:image/svg+xml;charset=utf-8,'+encodeURIComponent(svg);
  await image.decode();
  const ctx=canvas.getContext('2d',{willReadFrequently:true});if(!ctx)throw new Error('Canvas not available.');
  ctx.fillStyle='#fff';ctx.fillRect(0,0,canvas.width,canvas.height);
  ctx.drawImage(image,0,0,canvas.width,canvas.height);
  const pixels=ctx.getImageData(0,0,canvas.width,canvas.height).data;
  let ink=0;for(let i=0;i<pixels.length;i+=4){if(Math.min(pixels[i],pixels[i+1],pixels[i+2])<220)ink++;}
  if(ink<10)throw new Error('Renderer produced an empty graphic.');
  const result=canvas.toDataURL('image/png').split(',')[1];
  if(!result||result.length>5_592_408)throw new Error('Graphic exceeds 4 MiB.');
  return result;
}

export async function renderExportBlock(block:ExportBlock,loadMermaid:()=>Promise<Mermaid>):Promise<string>{
  const {default:purify}=await import('dompurify');
  if(block.kind==='mermaid'){
    if(block.source.length>50000||/%%\{|^\s*---\s*$/m.test(block.source))throw new Error('Diagram configuration directives are not supported in graphical exports.');
    const mermaid=await loadMermaid();
    mermaid.initialize({startOnLoad:false,securityLevel:'strict',htmlLabels:false,flowchart:{htmlLabels:false},maxTextSize:50000,theme:'default'});
    const {svg}=await mermaid.render('export-diagram-'+(++sequence),block.source);
    const cleaned=purify.sanitize(svg,{USE_PROFILES:{svg:true,svgFilters:true},FORBID_TAGS:['foreignObject','image','a','script']});
    const doc=new DOMParser().parseFromString(cleaned,'image/svg+xml');
    const node=doc.documentElement;
    if(node.localName!=='svg')throw new Error('Invalid diagram.');
    const view=(node.getAttribute('viewBox')||'').trim().split(/[ ,]+/).map(Number);
    if(view.length!==4||view.some(n=>!Number.isFinite(n)))throw new Error('Diagram has no valid viewport.');
    const [, , w,h]=view;
    node.setAttribute('width',String(w));node.setAttribute('height',String(h));node.removeAttribute('style');
    return raster(new XMLSerializer().serializeToString(node),w,h);
  }
  const {default:katex}=await import('katex');
  // Use the existing safe KaTeX parser, then native browser MathML for raster
  // rendering with no embedded fonts, CSS or external resources.
  const inline=block.kind==='inline-math';
  const padding=inline?4:12;
  const math=katex.renderToString(block.source,{...equationOptions(block.source,!inline),output:'mathml'});
  const clean=purify.sanitize(math,{USE_PROFILES:{mathMl:true},FORBID_TAGS:['annotation','annotation-xml']});
  const holder=document.createElement('div');
  holder.style.cssText='position:fixed;left:-10000px;top:0;display:inline-block;width:max-content;font-size:24px;font-family:serif;color:#111;background:#fff';
  holder.innerHTML=clean;document.body.appendChild(holder);
  try{
    const element=holder.querySelector('math');
    if(!element)throw new Error('No equation was rendered.');
    const bounds=element.getBoundingClientRect();
    const width=Math.ceil(bounds.width)+2*padding,height=Math.ceil(bounds.height)+2*padding;
    // Avoid unreadably small inline graphics; explicit source fallback is
    // preferable to squeezing a very large formula into a sentence.
    if(inline&&(width>420||height>96))throw new Error('Inline equation is too large for readable export. Use a fenced equation.');
    const native=element.cloneNode(true) as Element;
    native.setAttribute('xmlns','http://www.w3.org/1998/Math/MathML');
    const markup=new XMLSerializer().serializeToString(native);
    const svg='<svg xmlns="http://www.w3.org/2000/svg" width="'+width+'" height="'+height+'"><foreignObject width="'+width+'" height="'+height+'"><div xmlns="http://www.w3.org/1999/xhtml" style="padding:'+padding+'px;font-size:24px;font-family:serif;color:#111;background:#fff">'+markup+'</div></foreignObject></svg>';
    return await raster(svg,width,height);
  }finally{holder.remove();}
}

