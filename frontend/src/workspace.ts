export type Note = {
  id: number; title: string; content: string; updated_at: string; export_profile?:string;
  notebook_id: number | null; section_id?: number | null; notebook: string | null; tags: string[];
  deleted: boolean; archived: boolean; pinned: boolean; favourite: boolean;
  attachments: { id: number; name: string }[];
};
export type Summary = Omit<Note, 'content'> & { preview: string };
export type Notebook = { id: number; name: string };
export type Draft = {title: string; content: string; tags: string; notebook_id: number | null; section_id: number | null};
export type SteProfile = 'procedural'|'descriptive';
export type SteComparison = {profile:SteProfile;reference:{issue:string;version:number;digest:string}|null;before:{vocabulary:Record<string,number>;writing:Record<string,number>;words:number;source_digest:string};after:{vocabulary:Record<string,number>;writing:Record<string,number>;words:number;source_digest:string};warnings:string[];compliance_verified:false};
export type Proposal = {noteId: number; baseVersion: string; base: Draft; kind: string; value: string | string[]; steComparison?:SteComparison;incomplete?:boolean;historyRevision?:number;comparisonSource?:{id:number;title:string;version:string}};

export function draftFor(note: Note): Draft {
  return {title: note.title, content: note.content, tags: note.tags.join(', '), notebook_id: note.notebook_id, section_id: note.section_id??null};
}
export function sameDraft(a: Draft, b: Draft): boolean {
  return a.title === b.title && a.content === b.content && a.tags === b.tags && a.notebook_id === b.notebook_id && a.section_id === b.section_id;
}
export function proposalMatches(proposal: Proposal, note: Note, draft: Draft): boolean {
  return proposal.noteId === note.id && proposal.baseVersion === note.updated_at && sameDraft(proposal.base, draft);
}
// One opt-in, tab-local checkpoint. Never store the original body or STE evidence.
export const comparisonRecoveryLimit=200000;
export const comparisonRecoveryAge=24*60*60*1000;
type RecoveryRecord={format:1;identity:string;noteId:number;baseVersion:string;value:string;savedAt:number;incomplete?:boolean;historyRevision?:number};
export function comparisonCheckpoint(proposal:Proposal,note:Note,draft:Draft,identity:string,now:number):RecoveryRecord|null{
  if(!identity||note.deleted||!proposalMatches(proposal,note,draft)||proposal.kind!=='content'||proposal.steComparison||
    typeof proposal.value!=='string'||(proposal.incomplete&&!proposal.value.trim())||proposal.value===draft.content||proposal.value.length>comparisonRecoveryLimit)return null;
  return {format:1,identity,noteId:note.id,baseVersion:note.updated_at,value:proposal.value,savedAt:now,...(proposal.incomplete?{incomplete:true}:{}),...(proposal.historyRevision?{historyRevision:proposal.historyRevision}:{})};
}
export function restoreComparison(raw:string|null,note:Note,identity:string,now:number):Proposal|null{
  if(!raw||raw.length>comparisonRecoveryLimit*6+2000||!identity||note.deleted)return null;
  try{
    const r=JSON.parse(raw) as Partial<RecoveryRecord>;
    if(!r||r.format!==1||r.identity!==identity||r.noteId!==note.id||r.baseVersion!==note.updated_at||
      typeof r.savedAt!=='number'||!Number.isFinite(r.savedAt)||r.savedAt>now||now-r.savedAt>comparisonRecoveryAge||
      (r.incomplete!==undefined&&typeof r.incomplete!=='boolean')||(r.historyRevision!==undefined&&(!Number.isSafeInteger(r.historyRevision)||r.historyRevision<1))||typeof r.value!=='string'||r.value.length>comparisonRecoveryLimit||r.value===note.content)return null;
    return {noteId:note.id,baseVersion:note.updated_at,base:draftFor(note),kind:'content',value:r.value,...(r.incomplete?{incomplete:true}:{}),...(r.historyRevision?{historyRevision:r.historyRevision}:{})};
  }catch{return null}
}
export function buildTable(rows: number, columns: number): string {
  if (!Number.isInteger(rows) || !Number.isInteger(columns) || rows < 1 || rows > 50 || columns < 1 || columns > 20) throw new Error('Choose 1–50 data rows and 1–20 columns.');
  const line = (cells: string[]) => '| ' + cells.join(' | ') + ' |';
  return [line(Array.from({length:columns}, (_,i)=>'Column '+(i+1))),line(Array(columns).fill('---')),...Array.from({length:rows},()=>line(Array(columns).fill(' ')))].join('\n');
}
export function url(path: string): string {
  return new URL(path.replace(/^\/+/, ''), document.baseURI).toString();
}
export async function api<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers);
  headers.set('X-Notes-Request','1');
  if (!(options.body instanceof FormData)) headers.set('Content-Type','application/json');
  const response = await fetch(url(path), {...options, headers});
  const data = await response.json().catch(()=>null);
  if (!response.ok) throw new Error(data?.error || 'Request failed (' + response.status + ')');
  return data as T;
}

export type NavigationNote = Pick<Note,'id'|'title'|'notebook_id'|'section_id'|'updated_at'>;
export type LayoutPreferences = {
  navigationWidth:number; assistantWidth:number; split:number; sync:boolean;
  left:boolean; right:boolean; dark:boolean; mode:'source'|'split'|'preview'|'compare';
  expanded:number[]; expandedSections:number[]; lastNote:number|null;
};
export const defaultLayout:LayoutPreferences={
  navigationWidth:250,assistantWidth:300,split:50,sync:false,left:true,right:true,
  dark:false,mode:'split',expanded:[],expandedSections:[],lastNote:null
};
export function clamp(n:number,min:number,max:number):number{return Math.min(max,Math.max(min,n));}
export function normaliseLayout(value:unknown):LayoutPreferences{
  const v=value&&typeof value==='object'?value as Partial<LayoutPreferences>:{};
  const num=(n:unknown,fallback:number,min:number,max:number)=>typeof n==='number'&&Number.isFinite(n)?clamp(n,min,max):fallback;
  const bool=(b:unknown,fallback:boolean)=>typeof b==='boolean'?b:fallback;
  const id=(n:unknown):n is number=>typeof n==='number'&&Number.isSafeInteger(n)&&n>0;
  return {
    navigationWidth:num(v.navigationWidth,250,160,460),assistantWidth:num(v.assistantWidth,300,220,500),
    split:num(v.split,50,20,80),sync:bool(v.sync,false),left:bool(v.left,true),
    right:bool(v.right,true),dark:bool(v.dark,false),
    mode:v.mode==='source'||v.mode==='preview'?v.mode:'split',
    expanded:Array.isArray(v.expanded)?[...new Set(v.expanded.filter(id))]:[],
    expandedSections:Array.isArray(v.expandedSections)?[...new Set(v.expandedSections.filter(id))]:[],
    lastNote:id(v.lastNote)?v.lastNote:null
  };
}
export function groupedNotes(notebooks:Notebook[],notes:NavigationNote[]){
  const groups=new Map<number|null,NavigationNote[]>(notebooks.map(n=>[n.id,[]]));
  groups.set(null,[]);
  for(const n of notes){
    const id=groups.has(n.notebook_id)?n.notebook_id:null;
    groups.get(id)!.push(n);
  }
  for(const group of groups.values())group.sort((a,b)=>a.title.localeCompare(b.title,undefined,{numeric:true,sensitivity:'base'})||a.id-b.id);
  return groups;
}
export function syncedScroll(top:number,sourceRange:number,targetRange:number):number{
  return sourceRange>0?clamp(top/sourceRange,0,1)*Math.max(targetRange,0):0;
}
export async function fetchNavigation(signal?:AbortSignal):Promise<NavigationNote[]>{
  const items:NavigationNote[]=[];
  let after=0;
  while(true){
    const page=await api<{items:NavigationNote[];next_after:number|null}>('api/v3/navigation?after='+after,{signal});
    items.push(...page.items);
    if(page.next_after===null)return items;
    if(!Number.isSafeInteger(page.next_after)||page.next_after<=after)throw new Error('Invalid navigation response');
    after=page.next_after;
  }
}

export const markdownImportLimits={files:25,fileBytes:2*1024*1024,batchBytes:10*1024*1024};
export function validateMarkdownSelection(files:readonly {name:string;size:number}[]):string|null{
  if(!files.length||files.length>markdownImportLimits.files)return 'Select 1–25 Markdown files.';
  let total=0;
  for(const file of files){
    if(!/\.(md|markdown)$/i.test(file.name))return 'Only .md or .markdown files are accepted.';
    if(file.size>markdownImportLimits.fileBytes)return 'Each Markdown file must be 2 MiB or smaller.';
    total+=file.size;
  }
  return total>markdownImportLimits.batchBytes?'Combined import must be 10 MiB or smaller.':null;
}
export type MarkdownImportResult={imported:{id:number;title:string;notebook_id:number}[];notebook:Notebook;section_id?:number|null};


export type Section={id:number;name:string;notebook_id:number;parent_id:number|null;position:number};
export type Destination={notebook_id:number;section_id:number|null};
export type MoveTarget={kind:'document'|'section';id:number;name:string;notebook_id:number;section_id:number|null;updated_at?:string};
export function sectionPath(sections:Section[],id:number|null|undefined):Section[]{
  const lookup=new Map(sections.map(s=>[s.id,s])),seen=new Set<number>(),path:Section[]=[];
  while(id!=null&&!seen.has(id)){seen.add(id);const s=lookup.get(id);if(!s)break;path.push(s);id=s.parent_id}
  return path.reverse();
}
export function sectionOptions(sections:Section[],notebook:number|null,exclude?:number){
  return sections.filter(s=>s.notebook_id===notebook&&(!exclude||!sectionPath(sections,s.id).some(p=>p.id===exclude))).map(s=>({id:s.id,label:sectionPath(sections,s.id).map(p=>p.name).join(' / ')})).sort((a,b)=>a.label.localeCompare(b.label)||a.id-b.id);
}
export function sectionChildren(sections:Section[],notebook:number,parent:number|null){
  return sections.filter(s=>s.notebook_id===notebook&&s.parent_id===parent).sort((a,b)=>a.position-b.position||a.id-b.id);
}
