/** Explicit, bounded Markdown templates; no executable interpolation or automatic note mutation. */
import {templateExportReference} from "./templateExportProfile.ts";
export type DocumentTemplate={name:string;source:string};
export type DocumentTemplateLibrary={version:1;templates:DocumentTemplate[]};
export const templateLimit=20, templateSourceBytes=40*1024, templateLibraryBytes=256*1024;
const bytes=(value:string)=>new TextEncoder().encode(value).length;
const token=/\{\{([a-z][a-z0-9_]{0,31})\}\}/g;
const metadataFields=new Set(['title','author','subject','description','keywords','date','version','status','reference']);
const lineSafe=(v:string)=>!/[\x00-\x1f\x7f\u0080-\u009f\u2028\u2029\ud800-\udfff]/u.test(v);
export const builtInTemplates:readonly DocumentTemplate[]=[
  {name:'Technical report',source:'---\ntitle: {{title}}\nreference: {{reference}}\nauthor: {{author}}\ndate: {{date}}\nversion: {{version}}\nstatus: {{status}}\n---\n\n## Purpose\n\n## Scope\n\n## Findings\n\n## Recommendations\n\n## References\n'},
  {name:'Work procedure',source:'---\ntitle: {{title}}\nreference: {{reference}}\nversion: {{version}}\n---\n\n## Purpose\n\n## Safety information\n\n## Tools and materials\n\n## Prerequisites\n\n## Procedure\n\n1. \n\n## Checks\n\n## Completion\n'},
  {name:'Meeting minutes',source:'---\ntitle: {{title}}\ndate: {{date}}\nauthor: {{author}}\n---\n\n## Attendees\n\n## Agenda\n\n## Discussion\n\n## Decisions\n\n## Actions\n\n| Action | Owner | Due date | Status |\n| --- | --- | --- | --- |\n| | | | |\n'},
  {name:'Project status',source:'---\ntitle: {{title}}\ndate: {{date}}\nstatus: {{status}}\n---\n\n## Summary\n\n## Progress\n\n## Risks and issues\n\n## Next steps\n'},
];
export const emptyTemplateLibrary=():DocumentTemplateLibrary=>({version:1,templates:[]});
export function templateFields(source:string):string[]{
  const fields=['title'];
  for(const m of source.matchAll(token))if(!fields.includes(m[1]))fields.push(m[1]);
  if(fields.length>16)throw new Error('A template can have up to 16 fields, including title.');
  return fields;
}
function templateName(value:unknown):string{
  if(typeof value!=='string'||!value||value!==value.trim()||value.length>80||!lineSafe(value))throw new Error('Enter a template name of 1–80 printable characters.');
  return value;
}
function validateSource(source:unknown):string{
  if(typeof source!=='string'||!source.trim()||bytes(source)>templateSourceBytes||source.includes('\0'))throw new Error('Enter non-empty Markdown (up to 40 KiB).');
  templateFields(source);
  return source;
}
export function validateTemplateLibrary(value:unknown):DocumentTemplateLibrary{
  if(!value||typeof value!=='object'||Array.isArray(value))throw new Error('Invalid document template library.');
  const obj=value as Record<string,unknown>;
  if(Object.keys(obj).length!==2||obj.version!==1||!Array.isArray(obj.templates)||obj.templates.length>templateLimit)throw new Error('Invalid document template library.');
  const seen=new Set(builtInTemplates.map(t=>t.name.toLowerCase())),templates:DocumentTemplate[]=[];
  for(const raw of obj.templates){
    if(!raw||typeof raw!=='object'||Array.isArray(raw)||Object.keys(raw).length!==2)throw new Error('Invalid document template.');
    const name=templateName(raw.name),key=name.toLowerCase();
    if(seen.has(key))throw new Error('A template with this name already exists.');
    seen.add(key);templates.push({name,source:validateSource(raw.source)});
  }
  const library:DocumentTemplateLibrary={version:1,templates};
  if(bytes(JSON.stringify(library))>templateLibraryBytes)throw new Error('The template library exceeds 256 KiB.');
  return library;
}
export function readTemplateLibrary(raw:string|null):DocumentTemplateLibrary{
  if(raw===null)return emptyTemplateLibrary();
  if(bytes(raw)>templateLibraryBytes)throw new Error('The template library exceeds 256 KiB.');
  return validateTemplateLibrary(JSON.parse(raw));
}
export function saveDocumentTemplate(library:DocumentTemplateLibrary,name:string,source:string,replace:string|null=null):DocumentTemplateLibrary{
  const templates=[...library.templates];
  const index=replace===null?-1:templates.findIndex(t=>t.name===replace);
  if(replace!==null&&index<0)throw new Error('This template is no longer in the library.');
  const entry={name:templateName(name.trim()),source:validateSource(source)};
  if(index<0)templates.push(entry);else templates[index]=entry;
  return validateTemplateLibrary({version:1,templates});
}
export function deleteDocumentTemplate(library:DocumentTemplateLibrary,name:string):DocumentTemplateLibrary{
  if(!library.templates.some(t=>t.name===name))throw new Error('This template is no longer in the library.');
  return validateTemplateLibrary({version:1,templates:library.templates.filter(t=>t.name!==name)});
}
export function documentTemplateKey(path:string,identity:string|null):string|null{
  return identity?'notes-v3-document-templates:'+JSON.stringify([path,identity]):null;
}
export function writeDocumentTemplates(storage:Pick<Storage,'getItem'|'setItem'>,key:string,expected:string|null,library:DocumentTemplateLibrary):string{
  if(storage.getItem(key)!==expected)throw new Error('Templates changed in another tab. Close and reopen this dialog.');
  const raw=JSON.stringify(validateTemplateLibrary(library));
  storage.setItem(key,raw);return raw;
}
function validDate(value:string):boolean{
  if(!/^\d{4}-\d{2}-\d{2}$/.test(value)||value.startsWith('0000'))return false;
  const date=new Date(value+'T00:00:00Z');
  return !isNaN(date.valueOf())&&date.toISOString().slice(0,10)===value;
}
export function instantiateTemplate(source:string,values:Record<string,string>):{title:string;content:string}{
  validateSource(source);
  for(const field of templateFields(source)){
    const value=Object.hasOwn(values,field)?values[field]:undefined;
    if(typeof value!=='string'||!value.trim()||value.length>200||!lineSafe(value))throw new Error('Enter a single-line value (up to 200 characters) for '+field+'.');
  }
  const replace=(text:string)=>text.replace(token,(_,key:string)=>values[key]);
  // Only exact placeholders as entire scalar values in initial front matter.
  // JSON string quoting preserves literal YAML metacharacters and escapes quotes.
  const front=source.match(/^---\r?\n([\s\S]*?)\r?\n---(?=\r?\n|$)/);
  let content:string;
  if(front){
    const header=front[0].replace(/(^[a-z]+:[ \t]+)\{\{([a-z][a-z0-9_]{0,31})\}\}(?=\r?$)/gm,(_,prefix:string,field:string)=>{
      const key=prefix.split(':')[0];
      if(!metadataFields.has(key))throw new Error('Unsupported front-matter field: '+key);
      const v=values[field];
      if(key==='date'&&!validDate(v))throw new Error('Enter dates in YYYY-MM-DD format.');
      return prefix+JSON.stringify(v);
    });
    // Check source, not substituted value: values may contain literal braces.
    const remaining=front[0].replace(/(^[a-z]+:[ \t]+)\{\{([a-z][a-z0-9_]{0,31})\}\}(?=\r?$)/gm,'');
    if([...remaining.matchAll(token)].length)throw new Error('Front-matter placeholders must be the entire field value.');
    content=header+replace(source.slice(front[0].length));
  }else content=replace(source);
  const reference=templateExportReference(source);
  if(reference&&templateExportReference(content,false)!==reference)throw new Error("Generated front matter cannot preserve the associated export profile. Reduce field lengths or correct the metadata.");
  if(bytes(content)>templateSourceBytes*2)throw new Error('Generated document exceeds 80 KiB.');
  return {title:values.title.trim(),content};
}
