import type {ExportSettings} from './exportProfiles';
export const previewMaxBytes=4*1024*1024;
export const previewMaxPages=200;
export function printSnapshotKey(noteId:number,revision:string,settings:ExportSettings):string{
  return JSON.stringify([noteId,revision,settings]);
}
export function previewPageInfo(headers:Pick<Headers,'get'>,expected:number):{page:number;count:number}{
  const rawPage=headers.get('X-Notes-Page-Number'),rawCount=headers.get('X-Notes-Page-Count');
  if(!rawPage||!rawCount||!/^\d{1,3}$/.test(rawPage)||!/^\d{1,3}$/.test(rawCount))throw new Error('Invalid print preview response.');
  const page=Number(rawPage),count=Number(rawCount);
  if(page!==expected||page<1||count<page||count>previewMaxPages||headers.get('Content-Type')?.split(';')[0]!=='image/png')throw new Error('Invalid print preview response.');
  return {page,count};
}
