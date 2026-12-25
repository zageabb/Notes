/** Source-controlled reference to a named export profile, not a settings or logo copy. */
import {profileName,type ExportProfileLibrary,type SavedExportProfile} from './exportProfiles.ts';

export type ProfileReference={scope:'browser'|'server';name:string};
const fields=new Set(['title','author','subject','description','keywords','date','version','status','reference','exportprofile']);
const unsafe=/[\x00-\x1f\x7f-\x9f\u2028\u2029\ud800-\udfff]/u;
export function parseProfileReference(value:unknown):ProfileReference|null{
  if(typeof value!=='string')return null;
  const match=/^(browser|server):(.+)$/.exec(value);
  if(!match||match[0]!==value||/[{}]/.test(match[2]))return null;
  try{return {scope:match[1] as ProfileReference['scope'],name:profileName(match[2])}}catch{return null}
}
export function resolveProfileReference(value:unknown,browser:ExportProfileLibrary,server:ExportProfileLibrary|null):SavedExportProfile|null{
  const ref=parseProfileReference(value);
  if(!ref)return null;
  return (ref.scope==='browser'?browser:server)?.profiles.find(p=>p.name===ref.name)??null;
}
// Read the restricted front matter. Template placeholders are permitted only as whole values.
function parseHeader(source:string,allowPlaceholders=true):{lines:string[];body:string;eol:string;reference:string}|null{
  if(!/^---\r?\n/.test(source))return null;
  const header=/^---\r?\n([\s\S]*?)\r?\n---(?=\r?\n|$)/.exec(source);
  if(!header||header[0].length>4096)throw new Error('Edit the unsupported front matter before linking an export profile.');
  const eol=source.startsWith('---\r\n')?'\r\n':'\n';
  const lines=header[1].split(/\r?\n/),seen=new Set<string>();
  let reference='';
  for(const line of lines){
    const m=/^([a-z]+):[ \t]+(.+)$/.exec(line);
    if(!m||!fields.has(m[1])||seen.has(m[1]))throw new Error('Edit the unsupported front matter before linking an export profile.');
    seen.add(m[1]);
    const raw=m[2].trim();
    if(allowPlaceholders&&m[1]!=='exportprofile'&&/^\{\{[a-z][a-z0-9_]{0,31}\}\}$/.test(raw))continue;
    let value:unknown=raw;
    if(raw.startsWith('"')){try{value=JSON.parse(raw)}catch{throw new Error('Invalid quoted front matter.')}} 
    else if(raw.startsWith("'")){if(!/^'(?:[^']|'')*'$/.test(raw))throw new Error('Invalid quoted front matter.');value=raw.slice(1,-1).replaceAll("''","'")}
    else if(/^(?:[\[\{&*!|>%@`#]|- |\? |: )/.test(raw)||raw.includes(' #')||raw.includes(': ')||raw.endsWith(':'))throw new Error('Unsupported front matter value.');
    if(typeof value!=='string'||!value.trim()||[...value].length>255||unsafe.test(value))throw new Error('Invalid front matter value.');
    if(m[1]==='date'){
      const date=new Date(value+'T00:00:00Z');
      if(!/^\d{4}-\d{2}-\d{2}$/.test(value)||value.startsWith('0000')||isNaN(+date)||date.toISOString().slice(0,10)!==value)throw new Error('Invalid front matter date.');
    }
    if(m[1]==='exportprofile'){
      if(!parseProfileReference(value))throw new Error('Invalid export profile reference.');
      reference=value;
    }
  }
  return {lines,body:source.slice(header[0].length),eol,reference};
}
export function templateExportReference(source:string,allowPlaceholders=true):string{
  try{return parseHeader(source,allowPlaceholders)?.reference??''}catch{return ''}
}
export function setTemplateExportReference(source:string,reference:string):string{
  if(reference&&!parseProfileReference(reference))throw new Error('Invalid export profile reference; braces are not supported in profile names.');
  const header=parseHeader(source);
  if(!header)return reference?'---\nexportprofile: '+JSON.stringify(reference)+'\n---\n'+source:source;
  const lines=header.lines.filter(line=>!line.startsWith('exportprofile:'));
  if(reference)lines.push('exportprofile: '+JSON.stringify(reference));
  if(!lines.length)return header.body.replace(/^\r?\n/,'');
  const result='---'+header.eol+lines.join(header.eol)+header.eol+'---'+header.body;
  if(result.length-header.body.length>4096)throw new Error('Front matter exceeds 4096 characters.');
  return result;
}
