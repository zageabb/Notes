/** Versioned, bounded browser-local export settings. No document content/IDs. */
export type ExportSettings={
  format:string;paper:string;orientation:string;margin:number;
  header:boolean;numbers:boolean;graphics:boolean;profile:string;
  cover:boolean;brand:string;footer:string;
};
export type SavedExportProfile={name:string;settings:ExportSettings};
export type ExportProfileLibrary={version:1;profiles:SavedExportProfile[];defaultName:string|null};
export const profileLimit=30;
export const profileBytes=128*1024;
export const emptyProfiles=():ExportProfileLibrary=>({version:1,profiles:[],defaultName:null});
export const standardExportSettings=():ExportSettings=>({
  format:'docx',paper:'a4',orientation:'portrait',margin:20,header:false,numbers:false,graphics:true,
  profile:'standard',cover:false,brand:'',footer:''
});
const fail=():never=>{throw new Error('Invalid export profile configuration.')};
function record(value:unknown,keys:string[]):Record<string,unknown>{
  if(!value||typeof value!=='object'||Array.isArray(value))return fail();
  const obj=value as Record<string,unknown>;
  if(Object.keys(obj).length!==keys.length||keys.some(k=>!Object.hasOwn(obj,k)))return fail();
  return obj;
}
function label(value:unknown):value is string{
  return typeof value==='string'&&value.length<=60&&[...value].every(c=>c.charCodeAt(0)>=32&&c.charCodeAt(0)<=126);
}
export function profileName(value:unknown):string{
  if(!label(value)||!value.trim()||value!==value.trim())return fail();
  return value;
}
const sameName=(a:string,b:string)=>a.toLowerCase()===b.toLowerCase();
function option(value:unknown,options:string[]):string{
  if(typeof value!=='string'||!options.includes(value))return fail();
  return value;
}
function bool(value:unknown):boolean{
  if(typeof value!=='boolean')return fail();
  return value;
}
export function validateExportSettings(value:unknown):ExportSettings{
  const obj=record(value,Object.keys(standardExportSettings()));
  if(typeof obj.margin!=='number'||![15,20,25].includes(obj.margin)||!label(obj.brand)||!label(obj.footer))return fail();
  return {format:option(obj.format,['docx','pdf','html']),paper:option(obj.paper,['a4','letter']),
    orientation:option(obj.orientation,['portrait','landscape']),margin:obj.margin,
    header:bool(obj.header),numbers:bool(obj.numbers),graphics:bool(obj.graphics),
    profile:option(obj.profile,['standard','corporate','technical']),cover:bool(obj.cover),brand:obj.brand,footer:obj.footer};
}
export function validateLibrary(value:unknown):ExportProfileLibrary{
  const obj=record(value,['version','profiles','defaultName']);
  if(obj.version!==1||!Array.isArray(obj.profiles)||obj.profiles.length>profileLimit)return fail();
  const profiles:SavedExportProfile[]=[];
  for(const raw of obj.profiles){
    const item=record(raw,['name','settings']),name=profileName(item.name);
    if(profiles.some(p=>sameName(p.name,name)))return fail();
    profiles.push({name,settings:validateExportSettings(item.settings)});
  }
  if(obj.defaultName!==null&&(typeof obj.defaultName!=='string'||!profiles.some(p=>p.name===obj.defaultName)))return fail();
  return {version:1,profiles,defaultName:obj.defaultName as string|null};
}
export function decodeLibrary(raw:string):ExportProfileLibrary{
  if(new TextEncoder().encode(raw).length>profileBytes)return fail();
  return validateLibrary(JSON.parse(raw));
}
export function profileStorageKey(basePath:string,identity:string|null):string|null{
  if(!identity)return null;
  return 'notes-v3-export-profiles:'+JSON.stringify([basePath,identity]);
}
export function saveProfile(library:ExportProfileLibrary,name:string,settings:ExportSettings,replace:string|null=null):ExportProfileLibrary{
  name=profileName(name.trim());
  const previous=replace===null?-1:library.profiles.findIndex(p=>p.name===replace);
  if(replace!==null&&previous<0)throw new Error('Saved profile no longer exists.');
  if(library.profiles.some((p,i)=>i!==previous&&sameName(p.name,name)))throw new Error('A profile with that name already exists.');
  if(previous<0&&library.profiles.length>=profileLimit)throw new Error('The saved profile library is full.');
  const entry={name,settings:validateExportSettings(settings)},profiles=[...library.profiles];
  if(previous<0)profiles.push(entry);else profiles[previous]=entry;
  return validateLibrary({version:1,profiles,defaultName:replace!==null&&library.defaultName===replace?name:library.defaultName});
}
export function deleteProfile(library:ExportProfileLibrary,name:string):ExportProfileLibrary{
  return validateLibrary({version:1,profiles:library.profiles.filter(p=>p.name!==name),
    defaultName:library.defaultName===name?null:library.defaultName});
}
export function setDefaultProfile(library:ExportProfileLibrary,name:string|null):ExportProfileLibrary{
  return validateLibrary({...library,defaultName:name});
}
export function importProfiles(library:ExportProfileLibrary,incoming:ExportProfileLibrary):ExportProfileLibrary{
  const safe=validateLibrary(incoming);
  // Atomic, non-overwriting import; an incoming default is never activated.
  return validateLibrary({version:1,profiles:[...library.profiles,...safe.profiles],defaultName:library.defaultName});
}
export function writeProfiles(storage:Pick<Storage,'getItem'|'setItem'>,key:string,expected:string|null,library:ExportProfileLibrary):string{
  if(storage.getItem(key)!==expected)throw new Error('Saved profiles changed in another tab. Close and reopen this dialog.');
  const raw=JSON.stringify(validateLibrary(library));
  storage.setItem(key,raw);
  return raw;
}
