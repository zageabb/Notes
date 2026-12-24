/** Versioned, bounded browser-local export settings and explicitly saved branding. No document content/IDs. */
import {validateSavedLogo,type SavedLogo} from "./exportLogo.ts";
export type ExportSettings={
  format:string;paper:string;orientation:string;margin:number;
  header:boolean;numbers:boolean;graphics:boolean;profile:string;
  cover:boolean;brand:string;footer:string;
  accent:string;tableTint:string;font:string;bodySize:number;coverAlignment:string;coverDetails:boolean;logo:SavedLogo|null;coverStyle:string;coverSubtitle:string;headerLogo:boolean;headerDetails:boolean;headerAlignment:string;footerAlignment:string;hideCoverChrome:boolean;
};
export type SavedExportProfile={name:string;settings:ExportSettings};
export type ExportProfileLibrary={version:5;profiles:SavedExportProfile[];defaultName:string|null};
export const profileLimit=30;
export const profileBytes=2*1024*1024;
export const emptyProfiles=():ExportProfileLibrary=>({version:5,profiles:[],defaultName:null});
export const standardExportSettings=():ExportSettings=>({
  format:'docx',paper:'a4',orientation:'portrait',margin:20,header:false,numbers:false,graphics:true,
  profile:'standard',cover:false,brand:'',footer:'',accent:'',tableTint:'',font:'default',bodySize:0,coverAlignment:'left',coverDetails:false,logo:null,coverStyle:"classic",coverSubtitle:"",headerLogo:false,headerDetails:false,headerAlignment:"left",footerAlignment:"split",hideCoverChrome:false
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
const version4Keys=Object.keys(standardExportSettings()).filter(k=>!['headerLogo','headerDetails','headerAlignment','footerAlignment','hideCoverChrome'].includes(k));
const version3Keys=version4Keys.filter(k=>k!=='coverStyle'&&k!=='coverSubtitle');
const version2Keys=version3Keys.filter(k=>k!=='coverDetails'&&k!=='logo');
const legacyKeys=['format','paper','orientation','margin','header','numbers','graphics','profile','cover','brand','footer'];
export const profileAppearance:Record<string,{accent:string;tint:string;size:number}>={
  standard:{accent:'183C5A',tint:'E4EDF4',size:11},
  corporate:{accent:'174D55',tint:'DCEDEA',size:11},
  technical:{accent:'30343B',tint:'E8EAED',size:10}
};
export const previewFonts:Record<string,string>={default:'sans-serif',sans:'Arial, sans-serif',serif:'Times New Roman, serif',mono:'Courier New, monospace'};
export function validColour(value:unknown,against:string):value is string{
  if(typeof value!=='string')return false;
  if(value==='')return true;
  if(!/^[0-9a-fA-F]{6}$/.test(value)||value.length!==6)return false;
  const lum=(hex:string)=>[0,2,4].map(i=>parseInt(hex.slice(i,i+2),16)/255)
    .map(c=>c<=0.04045?c/12.92:((c+0.055)/1.055)**2.4)
    .reduce((sum,c,i)=>sum+c*[0.2126,0.7152,0.0722][i],0);
  const a=lum(value),b=lum(against);
  return (Math.max(a,b)+0.05)/(Math.min(a,b)+0.05)>=4.5;
}
export function validateExportSettings(value:unknown):ExportSettings{
  const obj=record(value,Object.keys(standardExportSettings()));
  if(typeof obj.margin!=='number'||![15,20,25].includes(obj.margin)||!label(obj.brand)||!label(obj.footer)||!label(obj.coverSubtitle)||!validColour(obj.accent,'FFFFFF')||!validColour(obj.tableTint,'182536')||typeof obj.bodySize!=='number'||![0,9,10,11,12,13,14].includes(obj.bodySize))return fail();
  return {format:option(obj.format,['docx','pdf','html']),paper:option(obj.paper,['a4','letter']),
    orientation:option(obj.orientation,['portrait','landscape']),margin:obj.margin,
    header:bool(obj.header),numbers:bool(obj.numbers),graphics:bool(obj.graphics),
    profile:option(obj.profile,['standard','corporate','technical']),cover:bool(obj.cover),brand:obj.brand,footer:obj.footer,accent:obj.accent.toUpperCase(),tableTint:obj.tableTint.toUpperCase(),
    font:option(obj.font,['default','sans','serif','mono']),bodySize:obj.bodySize,coverAlignment:option(obj.coverAlignment,['left','center']),coverDetails:bool(obj.coverDetails),logo:obj.logo===null?null:validateSavedLogo(obj.logo),coverStyle:option(obj.coverStyle,["classic","compact","report"]),coverSubtitle:obj.coverSubtitle,headerLogo:bool(obj.headerLogo),headerDetails:bool(obj.headerDetails),headerAlignment:option(obj.headerAlignment,["left","center","right"]),footerAlignment:option(obj.footerAlignment,["split","center","right"]),hideCoverChrome:bool(obj.hideCoverChrome)};
}
export function validateLibrary(value:unknown):ExportProfileLibrary{
  const obj=record(value,['version','profiles','defaultName']);
  if((obj.version!==1&&obj.version!==2&&obj.version!==3&&obj.version!==4&&obj.version!==5)||!Array.isArray(obj.profiles)||obj.profiles.length>profileLimit)return fail();
  const profiles:SavedExportProfile[]=[];
  for(const raw of obj.profiles){
    const item=record(raw,['name','settings']),name=profileName(item.name);
    if(profiles.some(p=>sameName(p.name,name)))return fail();
    const settings=obj.version===1?{...standardExportSettings(),...record(item.settings,legacyKeys)}:obj.version===2?{...standardExportSettings(),...record(item.settings,version2Keys)}:obj.version===3?{...standardExportSettings(),...record(item.settings,version3Keys)}:obj.version===4?{...standardExportSettings(),...record(item.settings,version4Keys)}:item.settings;
    profiles.push({name,settings:validateExportSettings(settings)});
  }
  if(obj.defaultName!==null&&(typeof obj.defaultName!=='string'||!profiles.some(p=>p.name===obj.defaultName)))return fail();
  const library:ExportProfileLibrary={version:5,profiles,defaultName:obj.defaultName as string|null};
  if(new TextEncoder().encode(JSON.stringify(library)).length>profileBytes)throw new Error("Saved export profiles exceed 2 MiB. Remove a logo or profile.");
  return library;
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
  return validateLibrary({version:5,profiles,defaultName:replace!==null&&library.defaultName===replace?name:library.defaultName});
}
export function deleteProfile(library:ExportProfileLibrary,name:string):ExportProfileLibrary{
  return validateLibrary({version:5,profiles:library.profiles.filter(p=>p.name!==name),
    defaultName:library.defaultName===name?null:library.defaultName});
}
export function setDefaultProfile(library:ExportProfileLibrary,name:string|null):ExportProfileLibrary{
  return validateLibrary({...library,defaultName:name});
}
export function importProfiles(library:ExportProfileLibrary,incoming:ExportProfileLibrary):ExportProfileLibrary{
  const safe=validateLibrary(incoming);
  // Atomic, non-overwriting import; an incoming default is never activated.
  return validateLibrary({version:5,profiles:[...library.profiles,...safe.profiles],defaultName:library.defaultName});
}
export function writeProfiles(storage:Pick<Storage,'getItem'|'setItem'>,key:string,expected:string|null,library:ExportProfileLibrary):string{
  if(storage.getItem(key)!==expected)throw new Error('Saved profiles changed in another tab. Close and reopen this dialog.');
  const raw=JSON.stringify(validateLibrary(library));
  storage.setItem(key,raw);
  return raw;
}
