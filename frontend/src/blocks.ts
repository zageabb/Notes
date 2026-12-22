/** Source-preserving adapter for simple, top-level Markdown fenced blocks. */
export type FenceBlock={start:number;end:number;line:number;source:string;language:string;body:string;marker:string;newline:string};
export const blockTemplates={
  code:{language:'python',body:'# Code\nprint("Hello")'},
  mermaid:{language:'mermaid',body:'flowchart LR\n  A[Start] --> B[Finish]'},
  math:{language:'math',body:'P = V I'},
  graphviz:{language:'dot',body:'digraph G {\n  Start -> Finish;\n}'},
};
export type BlockKind=keyof typeof blockTemplates;
const maxSource=100000;
const validLanguage=/^[A-Za-z0-9_+.#-]{0,40}$/;

export function findBlocks(source:string):FenceBlock[]{
  const lines=source.split(/\r?\n/),offsets:number[]=[];
  let offset=0;
  for(const line of lines){offsets.push(offset);offset+=line.length+(source.slice(offset+line.length,offset+line.length+2)==='\r\n'?2:1)}
  let front=lines[0]?.trim()==='---',uncertainHtml=false;
  let opening:{index:number;marker:string;language:string|null}|null=null;
  const blocks:FenceBlock[]=[];
  for(let i=0;i<lines.length;i++){
    const line=lines[i];
    if(front){if(i>0&&(line==='---'||line==='...'))front=false;continue}
    if(opening){
      // Python Markdown fenced_code uses an exact closing fence.
      if(line.trimEnd()===opening.marker){
        const {index,marker,language}=opening;
        if(language!==null&&i>index+1){
          const start=offsets[index],end=offsets[i]+line.length;
          const newline=source.slice(offsets[index]+lines[index].length,offsets[index+1]);
          const bodyEnd=offsets[i-1]+lines[i-1].length;
          const body=source.slice(offsets[index+1],bodyEnd);
          if(body.length<=maxSource&&lines.slice(index,i).every((l,k)=>source.slice(offsets[index+k]+l.length,offsets[index+k+1])===newline))
            blocks.push({start,end,line:index+1,source:source.slice(start,end),language,body,marker,newline});
        }
        opening=null;
      }
      continue;
    }
    // Track unsupported fences too so their contents cannot become edit targets.
    const match=/^(`{3,}|~{3,})(.*)$/.exec(line);
    if(match){
      const raw=match[2].trim();
      opening={index:i,marker:match[1],language:validLanguage.test(raw)&&(i===0||!lines[i-1].trim())?raw:null};
      continue;
    }
    // Unsupported indented fences and block HTML have ambiguous source context.
    if(/^ {0,3}</.test(line)||/^ {1,3}(?:`{3,}|~{3,})/.test(line))uncertainHtml=true;
  }
  return uncertainHtml?[]:blocks;
}

export function fencedMarkdown(language:string,body:string,newline='\n',existingMarker='```'):string{
  if(!validLanguage.test(language))throw new Error('Enter a simple language identifier (up to 40 characters).');
  if(body.length>maxSource)throw new Error('Block exceeds 100,000 characters.');
  if(!/^(?:`{3,}|~{3,})$/.test(existingMarker))throw new Error('Invalid fence marker.');
  if(newline!=='\n'&&newline!=='\r\n')throw new Error('Unsupported line ending.');
  const normalized=body.replace(/\r\n|\r/g,'\n');
  const char=existingMarker[0];let size=existingMarker.length;
  for(const line of normalized.split('\n')){
    const match=/^(`+|~+)[ \t]*$/.exec(line);
    if(match&&match[1][0]===char)size=Math.max(size,match[1].length+1);
  }
  const marker=char.repeat(size);
  return marker+language+newline+normalized.replaceAll('\n',newline)+newline+marker;
}

export function replaceBlock(source:string,block:FenceBlock,language:string,body:string):string{
  if(source.slice(block.start,block.end)!==block.source)throw new Error('Block changed. Reopen the editor.');
  if(language===block.language&&body.replace(/\r\n/g,'\n')===block.body.replace(/\r\n/g,'\n'))return source;
  return source.slice(0,block.start)+fencedMarkdown(language,body,block.newline,block.marker)+source.slice(block.end);
}

export function insertBlock(source:string,start:number,end:number,language:string,body:string):string{
  if(!Number.isInteger(start)||!Number.isInteger(end)||start<0||end!==start||end>source.length)throw new Error('Place the cursor without selecting text.');
  if(start>0&&start<source.length&&source[start-1]!=='\n'&&source[start]!=='\n'&&source.slice(start,start+2)!=='\r\n')throw new Error('Place the cursor at the start or end of a line.');
  // Do not split an existing technical block, even if our inserted fences
  // would alter how the parser interprets later source.
  if(findBlocks(source).some(b=>start>b.start&&start<b.end))throw new Error('Edit the existing block instead of inserting inside it.');
  const nl=source.includes('\r\n')?'\r\n':'\n',before=source.slice(0,start),after=source.slice(start);
  const prefix=before?(before.endsWith(nl+nl)?'':before.endsWith(nl)?nl:nl+nl):'';
  const suffix=after?(after.startsWith(nl+nl)?'':after.startsWith(nl)?nl:nl+nl):nl;
  const fragment=fencedMarkdown(language,body,nl);
  const next=before+prefix+fragment+suffix+after;
  if(!findBlocks(next).some(b=>b.start===before.length+prefix.length&&b.source===fragment))throw new Error('Choose a line outside existing fences, front matter or HTML.');
  return next;
}

export function blockDisplay(language:string):'mermaid'|'math'|'graphviz'|'code'{
  switch(language.toLowerCase()){
    case 'mermaid':return 'mermaid';
    case 'math':return 'math';
    case 'dot':case 'graphviz':return 'graphviz';
    default:return 'code';
  }
}

/** New options per equation: macro state must not leak between documents. */
export function equationOptions(source:string,displayMode=true){
  if(source.length>10000)throw new Error('Equation exceeds preview limit.');
  return {displayMode,trust:false,throwOnError:true,strict:'error' as const,maxExpand:1000,maxSize:20,macros:{}};
}
