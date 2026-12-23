// Exact, server-marked task state. This is read-only display, not a write API.
export function taskMarkerState(raw:string):boolean|null {
  if(raw==='[ ]')return false;
  if(raw==='[x]'||raw==='[X]')return true;
  return null;
}
