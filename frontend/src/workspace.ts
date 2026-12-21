export type Note = {
  id: number; title: string; content: string; updated_at: string;
  notebook_id: number | null; notebook: string | null; tags: string[];
  deleted: boolean; archived: boolean; pinned: boolean; favourite: boolean;
  attachments: { id: number; name: string }[];
};
export type Summary = Omit<Note, 'content'> & { preview: string };
export type Notebook = { id: number; name: string };
export type Draft = {title: string; content: string; tags: string; notebook_id: number | null};
export type Proposal = {noteId: number; baseVersion: string; base: Draft; kind: string; value: string | string[]};

export function draftFor(note: Note): Draft {
  return {title: note.title, content: note.content, tags: note.tags.join(', '), notebook_id: note.notebook_id};
}
export function sameDraft(a: Draft, b: Draft): boolean {
  return a.title === b.title && a.content === b.content && a.tags === b.tags && a.notebook_id === b.notebook_id;
}
export function proposalMatches(proposal: Proposal, note: Note, draft: Draft): boolean {
  return proposal.noteId === note.id && proposal.baseVersion === note.updated_at && sameDraft(proposal.base, draft);
}
export function buildTable(rows: number, columns: number): string {
  if (!Number.isInteger(rows) || !Number.isInteger(columns) || rows < 1 || rows > 50 || columns < 1 || columns > 20) throw new Error('Choose 1–50 data rows and 1–20 columns.');
  const line = (cells: string[]) => '| ' + cells.join(' | ') + ' |';
  return [line(Array.from({length:columns}, (_,i)=>'Column '+(i+1))),line(Array(columns).fill('---')),...Array.from({length:rows},()=>line(Array(columns).fill(' ')))].join('\n');
}
export function url(path: string): string {
  return new URL(path.replace(/^\/+/, ''), document.baseURI).toString();
}
export async function api<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers);
  if (!(options.body instanceof FormData)) headers.set('Content-Type','application/json');
  const response = await fetch(url(path), {...options, headers});
  const data = await response.json().catch(()=>null);
  if (!response.ok) throw new Error(data?.error || 'Request failed (' + response.status + ')');
  return data as T;
}
