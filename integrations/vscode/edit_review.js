'use strict';

// A proposal never owns filesystem access. Only the editor may apply a reviewed
// replacement, against the same open document and version captured before inference.
const TTL_MS = 10 * 60 * 1000;
function capture(document, range) {
  const original = document.getText(range);
  if (document.isClosed || document.uri.scheme !== 'file' || !original || original.length > 6000)
    throw Error('Select one non-empty local code region of at most 6000 characters.');
  return {document, uri: document.uri.toString(), version: document.version, range, original};
}
function verify(selection) {
  const d = selection.document;
  if (d.isClosed || d.uri.scheme !== 'file' || d.uri.toString() !== selection.uri ||
      d.version !== selection.version || d.getText(selection.range) !== selection.original)
    throw Error('The original document changed or closed. Generate a fresh proposal.');
}
function createProposal(selection, after, now=Date.now()) {
  verify(selection);
  if (typeof after !== 'string' || !after.trim() || after.length > 12000 ||
      /[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069\ufeff]/u.test(after))
    throw Error('Replacement is empty, oversized, or contains unsafe control characters.');
  if (after === selection.original) throw Error('Replacement is identical to the selection.');
  return {...selection, after, expires: now + TTL_MS, used:false};
}
function validate(proposal, trusted, now=Date.now()) {
  if (!trusted) throw Error('Workspace Trust required.');
  if (!proposal || proposal.used || now >= proposal.expires) throw Error('No unused, unexpired proposal. Generate a fresh preview.');
  verify(proposal);
}
function matchesDiff(input, a, b) {
  return !!(input?.original && input?.modified && input.original.toString() === a.toString() && input.modified.toString() === b.toString());
}
async function applyReviewed(proposal, {trusted, confirm, openEditor, now=Date.now}) {
  validate(proposal,trusted(),now());
  if (!await confirm()) return false;
  validate(proposal,trusted(),now());
  // One attempt after confirmation, even when the editor rejects the operation.
  proposal.used = true;
  const editor = await openEditor(proposal.document);
  if (!trusted()) throw Error('Workspace Trust required.');
  if (now() >= proposal.expires) throw Error('Proposal expired. Generate a fresh preview.');
  if (editor.document !== proposal.document) throw Error('The original editor is no longer available.');
  verify(proposal);
  const success = await editor.edit(builder=>builder.replace(proposal.range,proposal.after), {undoStopBefore:true,undoStopAfter:true});
  if (!success) throw Error('VS Code rejected the edit. Generate a fresh preview.');
  return true;
}
// Exact line insertion/deletion counts for small excerpts; bound the work for
// pathological many-line inputs. Counts describe the excerpt, not the whole file.
function lineSummary(before,after){
  const lines=s=>s.replace(/\r\n/g,'\n').split('\n');
  const a=lines(before),b=lines(after);
  if(a.length*b.length>250000)return {added:null,removed:null,originalLines:a.length,proposedLines:b.length};
  const row=new Uint32Array(b.length+1);
  for(const x of a){let diagonal=0;for(let j=1;j<=b.length;j++){const old=row[j];row[j]=x===b[j-1]?diagonal+1:Math.max(row[j],row[j-1]);diagonal=old;}}
  return {added:b.length-row[b.length],removed:a.length-row[b.length],originalLines:a.length,proposedLines:b.length};
}
module.exports={capture,createProposal,validate,matchesDiff,applyReviewed,lineSummary};
