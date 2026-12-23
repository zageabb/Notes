/** Local raster selection; server independently checks dimensions and re-encodes. */
export const maxLogoBytes=1024*1024;
export function encodeLogo(bytes:Uint8Array):{base64:string;mime:string}{
  if(!bytes.length||bytes.length>maxLogoBytes)throw new Error('Logo must be a PNG or JPEG up to 1 MiB.');
  const png=[137,80,78,71,13,10,26,10].every((b,i)=>bytes[i]===b);
  const jpeg=[255,216,255].every((b,i)=>bytes[i]===b);
  if(!png&&!jpeg)throw new Error('Only PNG and JPEG logo files are supported.');
  let binary='';
  for(let i=0;i<bytes.length;i+=8192)binary+=String.fromCharCode(...bytes.subarray(i,i+8192));
  return {base64:btoa(binary),mime:png?'image/png':'image/jpeg'};
}


export type SavedLogo={base64:string;mime:string};
/** Strict canonical base64 + raster signature; the server still validates the actual image. */
export function validateSavedLogo(value:unknown):SavedLogo{
  const fail=():never=>{throw new Error('Invalid saved corporate logo.')};
  if(!value||typeof value!=='object'||Array.isArray(value))return fail();
  const obj=value as Record<string,unknown>;
  if(Object.keys(obj).length!==2||typeof obj.base64!=='string'||typeof obj.mime!=='string'||obj.base64.length>Math.ceil(maxLogoBytes/3)*4)return fail();
  try{
    const binary=atob(obj.base64);
    if(binary.length>maxLogoBytes)return fail();
    const logo=encodeLogo(Uint8Array.from(binary,c=>c.charCodeAt(0)));
    if(logo.base64!==obj.base64||logo.mime!==obj.mime)return fail();
    return logo;
  }catch{return fail()}
}
