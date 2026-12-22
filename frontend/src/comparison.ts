/** Deterministic, bounded line comparison. Keep exact line endings and bytes. */
export type ComparisonChunk={kind:'equal'|'change';before:string;after:string;beforeLine:number;afterLine:number};
export type ComparisonDiff={chunks:ComparisonChunk[];coarse:boolean};
const MAX_CELLS=1_500_000;
const MAX_LINES=4000;
const MAX_CHARS=400000;
function lines(text:string):string[]{return text.match(/[^\r\n]*(?:\r\n|\r|\n)|[^\r\n]+$/g)??[]}
export function compareMarkdown(before:string,after:string):ComparisonDiff{
  if(before===after)return {chunks:before?[{kind:'equal',before,after,beforeLine:1,afterLine:1}]:[],coarse:false};
  // Protect the interactive thread from unbounded source text and LCS allocation.
  if(before.length+after.length>MAX_CHARS)return {chunks:[{kind:'change',before,after,beforeLine:1,afterLine:1}],coarse:true};
  const a=lines(before),b=lines(after),chunks:ComparisonChunk[]=[];
  let i=0,j=0;
  function add(kind:ComparisonChunk['kind'],old:string,newText:string,oldCount:number,newCount:number){
    const last=chunks[chunks.length-1];
    if(last?.kind===kind){last.before+=old;last.after+=newText}
    else chunks.push({kind,before:old,after:newText,beforeLine:i+1,afterLine:j+1});
    i+=oldCount;j+=newCount;
  }
  while(i<a.length&&j<b.length&&a[i]===b[j])add('equal',a[i],b[j],1,1);
  let aEnd=a.length,bEnd=b.length;
  while(aEnd>i&&bEnd>j&&a[aEnd-1]===b[bEnd-1]){aEnd--;bEnd--}
  const n=aEnd-i,m=bEnd-j;
  let coarse=false;
  if(n&&m&&(n>MAX_LINES||m>MAX_LINES||(n+1)*(m+1)>MAX_CELLS)){
    add('change',a.slice(i,aEnd).join(''),b.slice(j,bEnd).join(''),n,m);coarse=true;
  }else if(!n||!m){
    if(n||m)add('change',a.slice(i,aEnd).join(''),b.slice(j,bEnd).join(''),n,m);
  }else{
    const ai=i,bj=j,stride=m+1,dp=new Uint16Array((n+1)*stride);
    for(let x=n-1;x>=0;x--)for(let y=m-1;y>=0;y--)
      dp[x*stride+y]=a[ai+x]===b[bj+y]?dp[(x+1)*stride+y+1]+1:Math.max(dp[(x+1)*stride+y],dp[x*stride+y+1]);
    while(i<aEnd||j<bEnd){
      if(i<aEnd&&j<bEnd&&a[i]===b[j])add('equal',a[i],b[j],1,1);
      else if(i<aEnd&&(j===bEnd||dp[(i-ai+1)*stride+j-bj]>=dp[(i-ai)*stride+j-bj+1]))add('change',a[i],'',1,0);
      else add('change','',b[j],0,1);
    }
  }
  while(i<a.length&&j<b.length)add('equal',a[i],b[j],1,1);
  return {chunks,coarse};
}
export function selectedMarkdown(diff:ComparisonDiff,rejected:ReadonlySet<number>):string{
  return diff.chunks.map((c,i)=>c.kind==='change'&&rejected.has(i)?c.before:c.after).join('');
}

export type HeadingPosition={text:string;offset:number};
export type ScrollAnchor={left:number;right:number};
/** Match only unique, in-order headings. Reordered and repeated headings fall back to interpolation. */
export function headingAnchors(left:HeadingPosition[],right:HeadingPosition[],leftRange:number,rightRange:number):ScrollAnchor[]{
  if(leftRange<=0||rightRange<=0||left.length>200||right.length>200)return [];
  const key=(s:string)=>s.trim().replace(/\s+/g,' ').toLowerCase();
  const unique=(items:HeadingPosition[])=>{
    const map=new Map<string,number|null>();
    for(const item of items){const k=key(item.text);if(k)map.set(k,map.has(k)?null:item.offset)}
    return map;
  };
  const lm=unique(left),rm=unique(right),result:ScrollAnchor[]=[];
  let priorLeft=0,priorRight=0;
  for(const item of left){
    const k=key(item.text),a=lm.get(k),b=rm.get(k);
    if(typeof a!=='number'||typeof b!=='number'||!Number.isFinite(a)||!Number.isFinite(b)||a<=priorLeft||b<=priorRight||a>=leftRange||b>=rightRange)continue;
    result.push({left:a,right:b});priorLeft=a;priorRight=b;
  }
  return result;
}
export function alignedScroll(top:number,leftRange:number,rightRange:number,anchors:ScrollAnchor[],fromLeft:boolean):number{
  const sourceRange=fromLeft?leftRange:rightRange,targetRange=fromLeft?rightRange:leftRange;
  if(sourceRange<=0||targetRange<=0)return 0;
  const source=Math.min(Math.max(top,0),sourceRange);
  const points=[{left:0,right:0},...anchors,{left:leftRange,right:rightRange}];
  const x=fromLeft?'left':'right',y=fromLeft?'right':'left';
  for(let i=1;i<points.length;i++){
    const p=points[i-1],q=points[i];
    if(source<=q[x])return p[y]+(q[y]-p[y])*(source-p[x])/(q[x]-p[x]);
  }
  return targetRange;
}
