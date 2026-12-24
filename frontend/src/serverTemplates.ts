import {validateLibrary,type ExportProfileLibrary} from './exportProfiles.ts';

export type ServerTemplates={revision:string|null;library:ExportProfileLibrary};
export function decodeServerTemplates(value:unknown):ServerTemplates{
  if(!value||typeof value!=='object'||Array.isArray(value))throw new Error('Invalid server template response.');
  const obj=value as Record<string,unknown>;
  if(Object.keys(obj).length!==2||!Object.hasOwn(obj,'revision')||!Object.hasOwn(obj,'library')||
     (obj.revision!==null&&(typeof obj.revision!=='string'||!/^[0-9a-f]{32}$/.test(obj.revision)||obj.revision.length!==32)))throw new Error('Invalid server template revision.');
  const library=validateLibrary(obj.library);
  if(obj.revision===null&&library.profiles.length)throw new Error('Invalid unversioned server templates.');
  return {revision:obj.revision as string|null,library};
}
