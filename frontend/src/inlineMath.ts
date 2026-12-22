// The server emits only text in explicitly marked inline equation spans.
// Keep the delimiters in the HTML so exports and v2 retain readable source.
export const inlineMathLimit=100;
export function inlineMathSource(source:string):string|null{
  if(source.length>10004||!source.startsWith('\\(')||!source.endsWith('\\)'))return null;
  const tex=source.slice(2,-2);
  if(!tex.trim()||/[\r\n]/.test(tex))return null;
  // Escaped backslashes are literal TeX. No nested inline delimiters.
  for(let i=0;i<tex.length;i++){
    if(tex[i]!=='\\')continue;
    i++;
    if(i===tex.length||tex[i]==='('||tex[i]===')')return null;
  }
  return tex;
}
