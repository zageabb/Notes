import {validateTemplateLibrary,type DocumentTemplateLibrary} from './documentTemplates.ts';

export type ServerDocumentTemplates={revision:string|null;library:DocumentTemplateLibrary};
export function decodeServerDocumentTemplates(value:unknown):ServerDocumentTemplates{
  if(!value||typeof value!=='object'||Array.isArray(value))throw new Error('Invalid server document template response.');
  const obj=value as Record<string,unknown>;
  if(Object.keys(obj).length!==2||!Object.hasOwn(obj,'revision')||!Object.hasOwn(obj,'library')||
    (obj.revision!==null&&(typeof obj.revision!=='string'||obj.revision.length!==32||!/^[0-9a-f]{32}$/.test(obj.revision))))throw new Error('Invalid server document template revision.');
  const library=validateTemplateLibrary(obj.library);
  if(obj.revision===null&&library.templates.length)throw new Error('Invalid unversioned server document templates.');
  return {revision:obj.revision as string|null,library};
}
