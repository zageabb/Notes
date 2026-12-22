/** Conservative Markdown pipe-table adapter. No document-wide reserialization. */
export type Alignment='left'|'center'|'right'|'none';
export type TableGrid={headers:string[]; rows:string[][]; align:Alignment[]};
export type TableBlock={start:number;end:number;line:number;source:string;newline:string;grid:TableGrid};
const maxRows=50,maxColumns=20;

function escaped(s:string,i:number){let n=0;while(i>0&&s[--i]==='\\')n++;return n%2===1}
function rowCells(line:string):string[]|null{
  // Restrict edits to explicit borders and top-level single-line rows.
  if(!line.startsWith('|')||!line.trimEnd().endsWith('|'))return null;
  const value=line.trimEnd();if(escaped(value,value.length-1))return null;
  const cells:string[]=[];let start=1;
  for(let i=1;i<value.length;i++){
    if(value[i]==='\x60'&&!escaped(value,i)){
      let end=i+1;while(value[end]==='\x60')end++;
      const size=end-i;let found=-1;
      for(let j=end;j<value.length;){
        if(value[j]!=='\x60'){j++;continue}
        let k=j+1;while(value[k]==='\x60')k++;
        if(k-j===size){found=k;break}j=k;
      }
      if(found<0)return null; // Do not guess unmatched code spans.
      i=found-1;continue;
    }
    if(value[i]==='|'&&!escaped(value,i)){cells.push(value.slice(start,i).trim());start=i+1}
  }
  return start===value.length&&cells.length>0?cells:null;
}
const separator=(v:string):Alignment|null=>/^:?-{3,}:?$/.test(v)?v.startsWith(':')?(v.endsWith(':')?'center':'left'):(v.endsWith(':')?'right':'none'):null;
const delimiters:Record<Alignment,string>={left:':---',center:':---:',right:'---:',none:'---'};

export function newTable(rows=3,columns=3):TableGrid{
  if(!Number.isInteger(rows)||rows<1||rows>maxRows||!Number.isInteger(columns)||columns<1||columns>maxColumns)throw new Error('Choose 1–50 data rows and 1–20 columns.');
  return {headers:Array.from({length:columns},(_,i)=>'Column '+(i+1)),rows:Array.from({length:rows},()=>Array(columns).fill('')),align:Array(columns).fill('none')};
}
export function tableMarkdown(grid:TableGrid,newline='\n'):string{
  const n=grid.headers.length;
  if(!n||n>maxColumns||grid.rows.length<1||grid.rows.length>maxRows||grid.align.length!==n||grid.rows.some(row=>row.length!==n)||grid.align.some(v=>!Object.hasOwn(delimiters,v)))throw new Error('Invalid table dimensions.');
  function line(cells:string[]){
    if(cells.some(cell=>/[\r\n]/.test(cell)))throw new Error('Table cells must be single-line Markdown.');
    const result='| '+cells.join(' | ')+' |';
    const parsed=rowCells(result);
    if(!parsed||parsed.length!==cells.length||parsed.some((cell,i)=>cell!==cells[i].trim()))throw new Error('Use \\| for a literal pipe outside code spans, and close all inline code spans.');
    return result;
  }
  return [line(grid.headers),line(grid.align.map(a=>delimiters[a])),...grid.rows.map(line)].join(newline);
}

export function findTables(source:string):TableBlock[]{
  const lines=source.split(/\r?\n/), offsets:number[]=[];let offset=0;
  for(const line of lines){offsets.push(offset);offset+=line.length+(source.slice(offset+line.length,offset+line.length+2)==='\r\n'?2:1)}
  const results:TableBlock[]=[];let fence:{char:string;size:number}|null=null;
  let frontMatter=lines[0]?.trim()==='---';
  // Raw HTML block structure varies by Markdown engine. Leave those documents
  // in source mode rather than offer a destructive guess about boundaries.
  // Fenced code is handled first so HTML inside code does not disable tables.
  let uncertainHtml=false;
  for(let i=0;i<lines.length;i++){
    const line=lines[i];
    if(frontMatter){if(i>0&&(line==='---'||line==='...'))frontMatter=false;continue}
    const match=/^ {0,3}(`{3,}|~{3,})(.*)$/.exec(line);
    if(fence){if(match&&match[1][0]===fence.char&&match[1].length>=fence.size&&!match[2].trim())fence=null;continue}
    if(match){fence={char:match[1][0],size:match[1].length};continue}
    if(/^ {0,3}</.test(line)){uncertainHtml=true;continue}
    if(i>0&&lines[i-1].trim()!=='')continue;
    const headers=rowCells(line), split=rowCells(lines[i+1]??'');
    if(!headers||!split||headers.length!==split.length||headers.length>maxColumns)continue;
    const align=split.map(separator);if(align.some(a=>a===null))continue;
    const rows:string[][]=[];let j=i+2,valid=true;
    while(j<lines.length&&lines[j].trim()){
      const row=rowCells(lines[j]);if(!row||row.length!==headers.length){valid=false;break}
      rows.push(row);j++;
      if(rows.length>maxRows){valid=false;break}
    }
    if(!valid||!rows.length)continue;
    const start=offsets[i],end=offsets[j-1]+lines[j-1].length;
    const newline=source.slice(offsets[i]+line.length, offsets[i+1]);
    // Reject mixed line endings within a table to avoid silently normalizing.
    if(lines.slice(i,j-1).some((l,k)=>source.slice(offsets[i+k]+l.length,offsets[i+k+1])!==newline))continue;
    results.push({start,end,line:i+1,source:source.slice(start,end),newline,grid:{headers,rows,align:align as Alignment[]}});
    i=j-1;
  }
  return uncertainHtml?[]:results;
}

export function replaceTable(source:string,block:TableBlock,grid:TableGrid):string{
  if(source.slice(block.start,block.end)!==block.source)throw new Error('The table changed. Reopen the editor.');
  if(JSON.stringify(grid)===JSON.stringify(block.grid))return source;
  return source.slice(0,block.start)+tableMarkdown(grid,block.newline)+source.slice(block.end);
}

export function insertTable(source:string,start:number,end:number,grid:TableGrid):string{
  if(!Number.isInteger(start)||!Number.isInteger(end)||start<0||end<start||end>source.length)throw new Error('Invalid insertion position.');
  // Insert into a blank-separated block at a line boundary. Do not overwrite
  // selected prose or split a line, code fence or other source.
  if(start!==end)throw new Error('Place the cursor without selecting text to insert a table.');
  if(start>0&&start<source.length&&source[start-1]!=='\n'&&source[start]!=='\n'&&source.slice(start,start+2)!=='\r\n')throw new Error('Place the cursor at the start or end of a line.');
  const nl=source.includes('\r\n')?'\r\n':'\n';
  const before=source.slice(0,start),after=source.slice(start);
  const prefix=before?(before.endsWith(nl+nl)?'':before.endsWith(nl)?nl:nl+nl):'';
  const suffix=after?(after.startsWith(nl+nl)?'':after.startsWith(nl)?nl:nl+nl):nl;
  const next=before+prefix+tableMarkdown(grid,nl)+suffix+after;
  // Confirm our inserted range is discoverable as a real supported block,
  // including when the cursor is within a fence, HTML or front matter.
  if(!findTables(next).some(b=>b.start===before.length+prefix.length))throw new Error('Choose a blank line outside code, HTML or front matter.');
  return next;
}
