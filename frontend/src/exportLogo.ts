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
