// Writing buttons for blog posts and case studies in the admin. The form also works without them.
const form = document.getElementById('write');
let last = form.querySelector('textarea[data-at]') || form.querySelector('[name=work],[name=body]'), dirty = !!form.dataset.unsaved;
if (last.dataset.at) { last.setSelectionRange(last.dataset.at, last.dataset.at); last.focus(); }
const put = (t, from, to, text, a, b) => { t.focus(); t.setRangeText(text, from, to, 'end'); t.setSelectionRange(from + a, from + b); dirty = true; };
const jobs = {
  bold(t, s, e) { const w = t.value.slice(s, e) || 'bold words'; put(t, s, e, `**${w}**`, s === e ? 2 : w.length + 4, s === e ? 2 + w.length : w.length + 4); },
  link(t, s, e) { const w = t.value.slice(s, e) || 'words to click', u = 'https://'; put(t, s, e, `[${w}](${u})`, w.length + 3, w.length + 3 + u.length); },
  heading(t, s, e) { block(t, s, e, w => '## ' + (w.replace(/\n+/g, ' ') || 'Heading'), 3); },
  quote(t, s, e) { block(t, s, e, w => '> ' + (w.replace(/\n+/g, ' ') || 'One strong sentence, shown large'), 2); },
  list(t, s, e) { block(t, s, e, w => (w || 'first point').split('\n').filter(Boolean).map(x => '- ' + x).join('\n'), 2); }
};
// Headings and lists take whole lines and need an empty line around them.
function block(t, s, e, make, skip) {
  const v = t.value; s = v.lastIndexOf('\n', s - 1) + 1; e = v.indexOf('\n', e); if (e < 0) e = v.length;
  const before = v.slice(0, s), after = v.slice(e), text = make(v.slice(s, e));
  const pre = !before || before.endsWith('\n\n') ? '' : '\n', post = !after ? '\n\n' : after.startsWith('\n\n') ? '' : '\n';
  // The sample words are selected so typing replaces them. The owner's own words are kept and the cursor goes after them.
  put(t, s, e, pre + text + post, v.slice(s, e) ? pre.length + text.length : pre.length + skip, pre.length + text.length);
}
for (const box of form.querySelectorAll('.rich')) {
  const t = box.querySelector('textarea'), tools = box.querySelector('.tools');
  tools.hidden = false;
  t.addEventListener('focus', () => { last = t; const part = form.elements.part; if (part) part.value = t.name; });
  tools.addEventListener('click', e => { const b = e.target.closest('button'); if (b) jobs[b.dataset.do](t, t.selectionStart, t.selectionEnd); });
}
form.addEventListener('input', () => { dirty = true; });
form.addEventListener('submit', () => {
  // The server counts characters, not UTF-16 units.
  const same = !form.elements.part || form.elements.part.value === last.name;
  form.elements.at.value = same && last.selectionStart ? [...last.value.slice(0, last.selectionStart)].length : '';
  dirty = false;
});
addEventListener('beforeunload', e => { if (dirty) e.preventDefault(); });
