const CH = {1:'General and site',2:'Demolition',3:'Construction',4:'Plumbing',5:'Electrical',6:'Smart home and security',7:'Air conditioning',8:'Gypsum ceilings',9:'Carpentry and kitchen',10:'Electric shutters'};
const UNITS = ['LS','unit','set','m','m²','point','circuit'];
const STARTER = [
  [1,'Protect floors, doors, windows and the building stairwell for the whole job','Whole apartment','LS',1,''],
  [1,'Debris removal to an approved dump, including bags or a container','Whole apartment','LS',1,''],
  [1,'Final cleaning before handover','Whole apartment','LS',1,''],
  [3,'Plaster repairs and paint, walls and ceilings','Whole apartment','LS',1,''],
  [7,'Outdoor AC unit','Location to check','unit',1,'Size by the AC contractor'],
];
const $ = (id) => document.getElementById(id);
const tbody = document.querySelector('#extras tbody');
const FIELDS = ['title','client','drawings','date','studio','wall_height','vat','lang'];
let dxf = null, dxfName = '', ready = false;

function addRow(r = [1,'','','unit',1,'']) {
  const tr = document.createElement('tr');
  const sel = (opts, v, lab) => `<select aria-label="${lab}">${opts.map(([k,t]) => `<option value="${k}"${String(k)===String(v)?' selected':''}>${t}</option>`).join('')}</select>`;
  const esc = (s) => String(s ?? '').replace(/&/g,'&amp;').replace(/"/g,'&quot;').replace(/</g,'&lt;');
  tr.innerHTML = `<td data-label="Chapter">${sel(Object.entries(CH).map(([k,t]) => [k, k+'. '+t]), r[0], 'Chapter')}</td>
    <td data-label="Description"><input aria-label="Description" value="${esc(r[1])}"></td><td data-label="Location"><input aria-label="Location" value="${esc(r[2])}"></td>
    <td data-label="Unit">${sel(UNITS.map(u => [u,u]), r[3], 'Unit')}</td><td data-label="Qty"><input aria-label="Quantity" type="number" step="any" min="0" value="${esc(r[4])}"></td>
    <td data-label="Notes"><input aria-label="Notes" value="${esc(r[5])}"></td><td><button type="button" class="x" aria-label="Remove this line" title="Remove">×</button></td>`;
  tr.querySelector('.x').onclick = () => { tr.remove(); save(); };
  tr.addEventListener('input', save); tr.addEventListener('change', save);
  tbody.appendChild(tr);
}
function rows() {
  return [...tbody.rows].map(tr => { const v = [...tr.querySelectorAll('input,select')].map(e => e.value);
    return {chapter: v[0], description: v[1], location: v[2], unit: v[3], qty: v[4], notes: v[5]}; });
}
function project() {
  const p = {}; FIELDS.forEach(f => p[f] = $(f).value.trim());
  p.wall_height = parseFloat(p.wall_height) || 2.63; p.vat = (parseFloat(p.vat) || 0) / 100;
  p.describe = [...($('dRoom').checked ? ['room'] : []), ...($('dTrade').checked ? ['trade'] : [])]; return p;
}
function save() {
  try { localStorage.setItem('boq', JSON.stringify({p: Object.fromEntries(FIELDS.map(f => [f, $(f).value])), x: rows()})); } catch (e) {}
}
function load() {
  let s = null; try { s = JSON.parse(localStorage.getItem('boq')); } catch (e) {}
  if (s && s.p) FIELDS.forEach(f => { if (s.p[f] != null && s.p[f] !== '') $(f).value = s.p[f]; });
  if (!$('date').value) $('date').value = new Date().toLocaleDateString('en-GB', {day:'numeric', month:'long', year:'numeric'});
  (s && s.x && s.x.length ? s.x.map(r => [r.chapter,r.description,r.location,r.unit,r.qty,r.notes]) : STARTER).forEach(addRow);
}
// CSV in and out (opens in Excel)
function csvParse(t) {
  const out = []; let row = [], f = '', q = false;
  for (let i = 0; i < t.length; i++) { const c = t[i];
    if (q) { if (c === '"' && t[i+1] === '"') { f += '"'; i++; } else if (c === '"') q = false; else f += c; }
    else if (c === '"') q = true; else if (c === ',') { row.push(f); f = ''; }
    else if (c === '\n' || c === '\r') { if (c === '\r' && t[i+1] === '\n') i++; row.push(f); out.push(row); row = []; f = ''; }
    else f += c; }
  if (f || row.length) { row.push(f); out.push(row); }
  return out.filter(r => r.some(x => x.trim()));
}
$('csvIn').onchange = async (e) => {
  const file = e.target.files[0]; if (!file) return;
  const data = csvParse((await file.text()).replace(/^﻿/, ''));
  const head = data[0].map(h => h.trim().toLowerCase()); const ix = (n) => head.indexOf(n);
  if (ix('description') < 0) { alert('This CSV has no "description" column.'); return; }
  tbody.innerHTML = '';
  data.slice(1).forEach(r => addRow([r[ix('chapter')], r[ix('description')], r[ix('location')] || '', r[ix('unit')] || 'unit', r[ix('qty')] || 1, r[ix('notes')] || '']));
  save(); e.target.value = '';
};
$('csvOut').onclick = () => {
  const q = (s) => /[",\n]/.test(s) ? '"' + String(s).replace(/"/g, '""') + '"' : String(s ?? '');
  const t = 'chapter,description,location,unit,qty,notes\n' + rows().map(r => [r.chapter,r.description,r.location,r.unit,r.qty,r.notes].map(q).join(',')).join('\n');
  const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob(['﻿' + t], {type: 'text/csv'}));
  a.download = 'added-lines.csv'; a.click();
};
$('addRow').onclick = () => { addRow(); save(); tbody.lastElementChild.querySelector('input').focus(); };
FIELDS.forEach(f => { $(f).addEventListener('input', save); $(f).addEventListener('change', save); });

// the drawing
let scanId = 0;
async function takeFile(file) {
  if (!file) return;
  const isPdf = /\.pdf$/i.test(file.name) || file.type === 'application/pdf';
  if (!isPdf && !/\.dxf$/i.test(file.name)) { $('fileHint').textContent = 'or drag it here. A DXF from any CAD program, or a PDF saved straight from it (not a scan).'; $('fileName').textContent = 'Please choose a .dxf or .pdf file'; return; }
  dxfName = file.name; $('pdfOpts').hidden = !isPdf;
  if (isPdf) {
    pdf = await file.arrayBuffer(); dxf = null;
    $('pageWrap').hidden = true; $('pdfPage').textContent = ''; $('pdfNote').textContent = '';
  } else { pdf = null; dxf = await file.arrayBuffer(); }
  $('fileName').textContent = file.name; $('fileHint').textContent = Math.round(file.size / 1024) + ' KB · click or drop to choose another';
  $('drop').classList.add('has'); markDone(1, true); updateBtn();
  $('match').hidden = true; $('scanStatus').textContent = 'Reading your symbols…';
  if (plan.url) { URL.revokeObjectURL(plan.url); plan.url = ''; }
  planMsg('wait');
  if (isPdf) readPdf(0, 0); else worker.postMessage({type: 'scan', dxf: dxf.slice(0), id: ++scanId});
}
// a PDF is turned into a drawing in the worker: one page at a time, at the scale written on the sheet unless you choose another
let pdf = null;
function readPdf(page, scale) {
  dxf = null; updateBtn(); $('match').hidden = true; planMsg('wait');
  $('scanStatus').textContent = 'Reading the PDF and finding its symbols. A full sheet takes up to a minute…';
  worker.postMessage({type: 'scan', pdf: pdf.slice(0), page, scale, id: ++scanId});
}
function pdfRead(info) {
  const ps = $('pdfPage');
  if (info.pages > 1 && ps.options.length !== info.pages) {
    ps.textContent = '';
    for (let i = 0; i < info.pages; i++) ps.add(new Option('Page ' + (i + 1) + ' of ' + info.pages, i));
  }
  $('pageWrap').hidden = info.pages < 2;
  const sc = $('pdfScale');
  if (![...sc.options].some(o => +o.value === info.scale)) sc.add(new Option('1:' + info.scale, info.scale));
  sc.value = info.scale;
  $('pdfNote').textContent = (info.scale_found ? 'The scale 1:' + info.scale + ' is written on the sheet. ' : 'No scale is written on this page, so 1:50 is assumed: please check it. ') +
    'Counts do not depend on the scale; lengths and areas do.' + (info.pages > 1 ? ' Pick the page with the plan you want counted.' : '') +
    (info.texts < 5 ? ' The writing in this PDF is saved as shapes, not text, so its key cannot be read: match the symbols by how they look.' : '');
}
$('pdfPage').onchange = () => readPdf(+$('pdfPage').value, +$('pdfScale').value);
$('pdfScale').onchange = () => readPdf(+$('pdfPage').value || 0, +$('pdfScale').value);

// matching the designer's own symbols and layers (kept in this browser, and as a file)
let scanned = null;
// one set of choices per designer: {current: name, list: {name: {units, blocks, layers, hidden}}}
const FIRST = 'My symbols';
function book() {
  let B; try { B = JSON.parse(localStorage.getItem('boq-designers')); } catch (e) {}
  if (!B || !B.list || !Object.keys(B.list).length) {   // first visit, or choices saved before designers existed
    let old = {}; try { old = JSON.parse(localStorage.getItem('boq-symbols')) || {}; } catch (e) {}
    B = {current: FIRST, list: {[FIRST]: old}};
  }
  if (!(B.current in B.list)) B.current = Object.keys(B.list)[0];
  return B;
}
function keepBook(B) { try { localStorage.setItem('boq-designers', JSON.stringify(B)); } catch (e) {} }
function savedMap() { return JSON.parse(JSON.stringify(book().list[book().current] || {})); }
function mapping() {
  const M = savedMap(); M.blocks = M.blocks || {}; M.layers = M.layers || {};
  if (!scanned) return M;
  M.units = $('units').value;
  M.hidden = [];
  document.querySelectorAll('#blocks select.what').forEach(s => {
    const gone = s.closest('tr').hidden; if (gone) M.hidden.push(s.dataset.name);
    M.blocks[s.dataset.name] = gone || s.value === '__write' ? '' : s.value;
  });
  document.querySelectorAll('#layers select').forEach(s => { M.layers[s.dataset.name] = s.value; });
  return M;
}
function keepMap() { const B = book(); B.list[B.current] = mapping(); keepBook(B); }
function fillDesigners() {
  const B = book(), sel = $('designer'); sel.innerHTML = '';
  Object.keys(B.list).sort((a, b) => a.localeCompare(b)).forEach(n => {
    const o = document.createElement('option'); o.value = n; o.textContent = n; sel.append(o);
  });
  sel.value = B.current; $('dDel').disabled = Object.keys(B.list).length < 2;
}
function useDesigner(name, note) {
  const B = book(); B.current = name; keepBook(B); fillDesigners();
  if (scanned) showScan(scanned);
  if (note) $('scanStatus').textContent = note;
}
$('designer').onchange = () => useDesigner($('designer').value, 'Now using the choices saved for ' + $('designer').value + '.');
let dMode = 'add';
function dOpen(mode) {
  dMode = mode; $('dForm').hidden = false; $('dOk').textContent = mode === 'add' ? 'Add' : 'Rename';
  $('dFormLabel').textContent = mode === 'add' ? 'New designer or studio' : 'New name for ' + book().current;
  $('dName').setCustomValidity(''); $('dName').value = mode === 'add' ? '' : book().current; $('dName').focus(); $('dName').select();
}
$('dAdd').onclick = () => dOpen('add'); $('dRename').onclick = () => dOpen('rename');
$('dName').oninput = () => $('dName').setCustomValidity('');
$('dCancel').onclick = () => { $('dForm').hidden = true; };
$('dForm').onsubmit = (e) => {
  e.preventDefault(); const n = $('dName').value.trim(); if (!n) return;
  const B = book();
  if (n in B.list && !(dMode === 'rename' && n === B.current)) { $('dName').setCustomValidity('There is already a designer with this name'); $('dName').reportValidity();  return; }
  if (dMode === 'add') B.list[n] = {};
  else { B.list[n] = B.list[B.current]; if (n !== B.current) delete B.list[B.current]; }
  B.current = n; keepBook(B); $('dForm').hidden = true;
  useDesigner(n, dMode === 'add' ? 'Added ' + n + '. Match their symbols below; your choices are saved under their name.' : 'Renamed to ' + n + '.');
};
$('dClear').onclick = () => {
  const B = book();
  if (!confirm('Clear all saved choices for ' + B.current + "? The symbols go back to the tool's own guesses.")) return;
  B.list[B.current] = {}; keepBook(B); useDesigner(B.current, 'The choices for ' + B.current + ' were cleared.');
};
$('dDel').onclick = () => {
  const B = book(), n = B.current;
  if (Object.keys(B.list).length < 2 || !confirm('Delete ' + n + ' and all their saved choices?')) return;
  delete B.list[n]; B.current = Object.keys(B.list)[0]; keepBook(B); useDesigner(B.current, n + ' was deleted. Now using the choices saved for ' + B.current + '.');
};
fillDesigners();
function showScan(r) {
  scanned = r; const M = savedMap(), B = M.blocks || {}, L = M.layers || {};
  $('units').value = r.units || M.units || 'cm';
  if (!['cm','mm','m'].includes($('units').value)) $('units').value = 'cm';
  const groups = {}; r.choices.forEach(c => (groups[c.group] = groups[c.group] || []).push(c));
  const esc = t => String(t).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/"/g,'&quot;');
  const opts = '<option value="">Not counted</option>' + Object.entries(groups).map(([g, cs]) =>
    `<optgroup label="${esc(g)}">${cs.map(c => `<option value="${c.key}">${esc(c.label)}</option>`).join('')}</optgroup>`).join('') +
    '<optgroup label="Not on this list"><option value="__write">Something else: write it in…</option></optgroup>';
  const trades = (r.chapters || []).map(([n, t]) => `<option value="${n}">${esc(t)}</option>`).join('');
  const hidden = new Set(M.hidden || []);
  const tb = $('blocks').tBodies[0]; tb.innerHTML = '';
  // grouped by layer (alphabetical), the most-used symbols first within each layer
  const byLayer = [...r.blocks].sort((a, b) => a.layer.localeCompare(b.layer, undefined, {numeric: true, sensitivity: 'base'}) || b.count - a.count);
  let lastLayer = null;
  for (const b of byLayer) {
    if (b.layer !== lastLayer) {
      lastLayer = b.layer; const n = byLayer.filter(x => x.layer === b.layer).length;
      const g = document.createElement('tr'); g.className = 'grp'; g.dataset.layer = b.layer;
      g.innerHTML = '<th colspan="4" scope="colgroup"><span class="gl">Layer</span> <span class="gn"></span> <span class="gc"></span></th>';
      g.querySelector('.gn').textContent = b.layer; g.querySelector('.gc').textContent = n + (n === 1 ? ' symbol' : ' symbols');
      tb.append(g);
    }
    const tr = document.createElement('tr'); tr.className = 'sym'; tr.dataset.layer = b.layer;
    tr.innerHTML = `<td>${b.svg}</td><td><span class="bname"></span></td><td>${b.count}</td><td><div class="pick"><select class="what"></select><button type="button" class="drop-sym" title="Remove from the list"><svg class="ic" aria-hidden="true"><use href="#i-x"/></svg></button></div>
      <div class="writein" hidden><label>What is it?<input type="text" maxlength="80" placeholder="e.g. Closet LED driver"></label><label>Trade<select class="trade">${trades}</select></label></div></td>`;
    tr.querySelector('.bname').textContent = b.name;
    const why = document.createElement('span'); why.className = 'why'; tr.cells[1].append(why);
    const show = document.createElement('button'); show.type = 'button'; show.className = 'show';
    show.innerHTML = '<svg class="ic" aria-hidden="true"><use href="#i-eye"/></svg>Show on plan';
    show.setAttribute('aria-label', 'Show ' + b.name + ' on the plan'); show.disabled = !plan.url; show.hidden = $('planState').classList.contains('failed');
    show.onclick = () => openPlan(b); tr.cells[1].append(show);
    const sel = tr.querySelector('select.what'); sel.innerHTML = opts; sel.dataset.name = b.name;
    sel.setAttribute('aria-label', 'What ' + b.name + ' is');
    const box = tr.querySelector('.writein'), txt = box.querySelector('input'), trade = box.querySelector('.trade');
    txt.setAttribute('aria-label', 'What ' + b.name + ' is, in your words'); trade.setAttribute('aria-label', 'Which trade ' + b.name + ' belongs to');
    trade.value = '5';
    // a written-in item is kept as its own option, "custom:<trade>:<words>", so it saves and reloads like any other choice
    const own = document.createElement('option'); own.hidden = true; sel.querySelector('optgroup:last-child').prepend(own);
    const setOwn = () => {
      const t = txt.value.trim().replace(/:/g, ' ');
      own.value = t ? 'custom:' + trade.value + ':' + t : '__write'; own.textContent = t ? 'Written in: ' + t : '';
      own.hidden = !t; sel.value = own.value; tr.classList.toggle('on', !!t);
    };
    const saved = b.name in B, v0 = saved ? B[b.name] : b.guess;
    if (/^custom:\d+:/.test(v0 || '')) { const [, c, ...w] = v0.split(':'); trade.value = c; txt.value = w.join(':'); setOwn(); box.hidden = false; }
    else sel.value = v0 || '';
    tr.classList.toggle('on', !!sel.value && sel.value !== '__write');
    const lab = (k) => (r.choices.find(c => c.key === k) || {}).label || k;
    if (saved) why.textContent = 'Your earlier choice';
    else if (b.guess) { why.textContent = 'Guessed ' + b.why + '. Check it'; tr.classList.add('guessed'); }
    else if (b.suggest) why.textContent = 'Looks like "' + lab(b.suggest) + '". Left uncounted: this drawing already uses the studio layers';
    else why.textContent = 'No guess. Pick what it is, or leave it uncounted';
    const touched = () => { tr.classList.remove('guessed'); why.textContent = 'Your choice'; keepMap(); };
    sel.onchange = () => {
      const w = sel.value === '__write' || sel.value.startsWith('custom:'); box.hidden = !w;
      if (sel.value === '__write') { if (txt.value.trim()) setOwn(); txt.focus(); }
      tr.classList.toggle('on', !!sel.value && sel.value !== '__write'); touched();
    };
    txt.oninput = () => { setOwn(); touched(); }; trade.onchange = () => { setOwn(); touched(); };
    const x = tr.querySelector('.drop-sym'); x.setAttribute('aria-label', 'Remove ' + b.name + ' from the list (not counted)');
    x.onclick = () => { tr.hidden = true; keepMap(); showRemoved(); };
    tr.hidden = hidden.has(b.name); tr.dataset.guess = b.guess || '';
    tb.append(tr);
  }
  showRemoved();
  if (!r.blocks.length) tb.innerHTML = '<tr><td colspan="4" class="hint">This drawing has no saved symbols (blocks). Symbols drawn the tool\'s way, on its layers, are still counted.</td></tr>';
  const lopts = '<option value="">Leave as it is</option>' + r.roles.map(o => `<option value="${o.key}">${o.label}</option>`).join('');
  const lb = $('layers').tBodies[0]; lb.innerHTML = '';
  for (const l of r.layers.filter(l => !l.standard)) {
    const tr = document.createElement('tr');
    tr.innerHTML = `<td class="bname"></td><td class="lkinds"></td><td><select></select></td>`;
    tr.cells[0].textContent = l.name;
    tr.cells[1].textContent = l.kinds.replace(/lwpolyline|polyline/g, 'polylines').replace(/insert/g, 'symbols').replace(/\b1 (\w+?)s\b/g, '1 $1');
    const sel = tr.querySelector('select'); sel.innerHTML = lopts; sel.dataset.name = l.name;
    sel.setAttribute('aria-label', 'What layer ' + l.name + ' holds');
    sel.value = l.name in L ? L[l.name] : l.guess; tr.classList.toggle('on', !!sel.value);
    sel.onchange = () => { tr.classList.toggle('on', !!sel.value); keepMap(); };
    lb.append(tr);
  }
  if (!lb.rows.length) lb.innerHTML = '<tr><td colspan="3" class="hint">All layers already use the tool\'s names.</td></tr>';
  const n = r.blocks.length, std = r.layers.filter(l => l.standard).length;
  const g = r.blocks.filter(b => !(b.name in B) && b.guess).length;
  $('scanStatus').textContent = `Found ${n} symbol${n === 1 ? '' : 's'} and ${r.layers.length} layer${r.layers.length === 1 ? '' : 's'}` + (std ? ` (${std} already named the tool's way)` : '') +
    (g ? `. ${g} symbol${g === 1 ? ' was' : 's were'} guessed from the drawing's key, or from ${g === 1 ? 'its' : 'their'} name or shape; please check ${g === 1 ? 'it' : 'them'} below.` : '.') +
    (r.key_samples ? ` The ${r.key_samples} sample symbol${r.key_samples === 1 ? '' : 's'} in the drawing's key ${r.key_samples === 1 ? 'is' : 'are'} not counted.` : '');
  $('match').hidden = false;
}
// what the "Show on plan" buttons are waiting for, said in words
let planT0 = 0, planTick = 0;
function planMsg(state, why) {
  const p = $('planState'); clearInterval(planTick); p.className = 'planstate ' + state;
  document.querySelectorAll('#blocks .show').forEach(b => { b.disabled = state !== 'ready'; b.hidden = state === 'failed'; });
  if (state === 'wait') {
    planT0 = Date.now();
    p.innerHTML = '<span>Drawing a picture of your plan, so you can see where each symbol is. You can match symbols in the meantime. Large drawings can take a minute or two.</span> <span class="secs" aria-hidden="true"></span>';
    planTick = setInterval(() => { const s = Math.round((Date.now() - planT0) / 1000); if (s > 3) p.querySelector('.secs').textContent = s + ' s'; }, 1000);
  } else if (state === 'ready') p.textContent = 'Plan picture ready. Click "Show on plan" under any symbol to see where it is.';
  else p.textContent = 'The plan picture could not be drawn for this drawing' + (why ? ' (' + why + ')' : '') + ', so "Show on plan" is off. Everything else works as usual.';
}
function showRemoved() {
  // a layer's heading goes away when all its symbols were removed
  document.querySelectorAll('#blocks tr.grp').forEach(g => { g.hidden = !document.querySelector(`#blocks tr.sym[data-layer="${CSS.escape(g.dataset.layer)}"]:not([hidden])`); });
  const gone = [...document.querySelectorAll('#blocks tbody tr.sym[hidden]')], n = gone.length, p = $('removed');
  p.hidden = !n; if (!n) return;
  p.querySelector('span').textContent = n + (n === 1 ? ' symbol' : ' symbols') + ' removed from the list and not counted.';
}
$('removedBack').onclick = () => {
  document.querySelectorAll('#blocks tbody tr.sym[hidden]').forEach(tr => {
    tr.hidden = false; const sel = tr.querySelector('select.what');
    if (!sel.value && tr.dataset.guess) { sel.value = tr.dataset.guess; tr.classList.add('on', 'guessed'); tr.querySelector('.why').textContent = 'Put back with its first guess. Check it'; }
  });
  keepMap(); showRemoved();
};
$('units').onchange = keepMap;
$('mapOut').onclick = () => {
  const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([JSON.stringify({designer: book().current, ...mapping()}, null, 1)], {type: 'application/json'}));
  a.download = book().current.replace(/[\\/:*?"<>|]/g, '') + ' - symbols.json'; a.click();
};
$('mapIn').onchange = async (e) => {
  const f = e.target.files[0]; if (!f) return;
  try { const M = JSON.parse(await f.text()); if (!M || typeof M !== 'object' || !M.blocks) throw 0;
    // the file becomes that designer's choices (named inside the file, or after the file)
    const n = (M.designer || f.name.replace(/\.json$/i, '').replace(/ - symbols$/, '')).trim() || 'Loaded designer';
    const B = book(), had = n in B.list; delete M.designer;
    B.list[n] = {units: M.units, blocks: M.blocks || {}, layers: M.layers || {}, hidden: M.hidden || []}; B.current = n; keepBook(B);
    useDesigner(n, (had ? 'Replaced the choices for ' : 'Loaded the choices for ') + n + ' from ' + f.name + '.');
  } catch (err) { alert('This file is not a saved matches file.'); }
  e.target.value = '';
};
$('file').onchange = (e) => takeFile(e.target.files[0]);
const drop = $('drop');
['dragenter','dragover'].forEach(ev => drop.addEventListener(ev, e => { e.preventDefault(); drop.classList.add('over'); }));
['dragleave','drop'].forEach(ev => drop.addEventListener(ev, e => { e.preventDefault(); drop.classList.remove('over'); }));
drop.addEventListener('drop', e => takeFile(e.dataTransfer.files[0]));

// printing: load the PDF in a hidden frame and open the print dialog; if the browser blocks that, open it in a new tab
let urls = [];
function printPdf(u) {
  const f = $('printer');
  f.onload = () => { try { f.contentWindow.focus(); f.contentWindow.print(); } catch (e) { window.open(u, '_blank'); } };
  if (f.src === u) f.onload(); else f.src = u;
}

// "Show on plan": the whole drawing as a picture, with every place of one symbol ringed; zooms to them
const plan = {url: '', ext: null}, pv = {s: 1, x: 0, y: 0, pts: [], i: -1, W: 0, H: 0};
function pvApply() {
  $('pvInner').style.transform = `translate(${pv.x}px,${pv.y}px) scale(${pv.s})`;
  const min = 15 / pv.s, w = 2.5 / pv.s;
  $('pvMarks').querySelectorAll('circle').forEach((c, k) => {
    const r = Math.max(min, (+c.dataset.r || 0) * 1.25 + 6 / pv.s); c.setAttribute('r', k % 2 ? r + 12 / pv.s : r); c.setAttribute('stroke-width', w);
  });
}
function pvFit(x0, y0, x1, y1, maxS) {
  const st = $('pvStage').getBoundingClientRect(), bw = Math.max(x1 - x0, 1), bh = Math.max(y1 - y0, 1);
  pv.s = Math.min(st.width / bw, st.height / bh, maxS || 8);
  pv.x = st.width / 2 - (x0 + bw / 2) * pv.s; pv.y = st.height / 2 - (y0 + bh / 2) * pv.s; pvApply();
}
function pvAll() {
  pv.i = -1; $('pvWhich').textContent = '';
  if (!pv.pts.length) return pvFit(0, 0, pv.W, pv.H);
  const xs = pv.pts.map(p => p[0]), ys = pv.pts.map(p => p[1]), pad = Math.max(pv.W, pv.H) * 0.04;
  pvFit(Math.min(...xs) - pad, Math.min(...ys) - pad, Math.max(...xs) + pad, Math.max(...ys) + pad, 6);
}
function pvGo(d) {
  if (!pv.pts.length) return;
  pv.i = (pv.i + d + pv.pts.length) % pv.pts.length; const [x, y, r] = pv.pts[pv.i], a = Math.max(Math.max(pv.W, pv.H) * 0.06, (r || 0) * 4);
  pvFit(x - a, y - a, x + a, y + a, 8); $('pvWhich').textContent = (pv.i + 1) + ' of ' + pv.pts.length;
}
function openPlan(b) {
  const img = $('pvImg'), [x0, y0, x1, y1] = plan.ext;
  const go = () => {
    pv.W = img.naturalWidth; pv.H = img.naturalHeight;
    pv.pts = b.pos.map(([x, y, r]) => [(x - x0) / (x1 - x0) * pv.W, (y1 - y) / (y1 - y0) * pv.H, (r || 0) / (x1 - x0) * pv.W]);
    const svg = $('pvMarks'); svg.setAttribute('viewBox', `0 0 ${pv.W} ${pv.H}`); svg.setAttribute('width', pv.W); svg.setAttribute('height', pv.H);
    svg.innerHTML = pv.pts.map(([x, y, r]) => `<circle cx="${x}" cy="${y}" data-r="${r}" class="ring"/><circle cx="${x}" cy="${y}" data-r="${r}" class="halo"/>`).join('');
    $('pvTitle').textContent = b.name;
    $('pvCount').textContent = b.count + (b.count === 1 ? ' place' : ' places') + (b.count > b.pos.length ? ' (first ' + b.pos.length + ' shown)' : '');
    $('pvPrev').hidden = $('pvNext').hidden = pv.pts.length < 2;
    pv.pts.length === 1 ? pvGo(1) : pvAll();
  };
  if (!$('planView').open) $('planView').showModal();
  if (img.src !== plan.url) { img.onload = go; img.src = plan.url; } else go();
}
$('pvClose').onclick = () => $('planView').close();
$('pvAll').onclick = pvAll; $('pvNext').onclick = () => pvGo(1); $('pvPrev').onclick = () => pvGo(-1);
function pvZoom(f, cx, cy) {
  const st = $('pvStage').getBoundingClientRect(); cx = cx ?? st.width / 2; cy = cy ?? st.height / 2;
  const ns = Math.min(Math.max(pv.s * f, 0.02), 12); pv.x = cx - (cx - pv.x) * ns / pv.s; pv.y = cy - (cy - pv.y) * ns / pv.s; pv.s = ns; pvApply();
}
$('pvIn').onclick = () => pvZoom(1.4); $('pvOut').onclick = () => pvZoom(1 / 1.4);
$('pvStage').addEventListener('wheel', e => { e.preventDefault(); const r = $('pvStage').getBoundingClientRect(); pvZoom(Math.exp(-e.deltaY * 0.0015), e.clientX - r.left, e.clientY - r.top); }, {passive: false});
{
  const ptrs = new Map(); let last = null, dist = 0;
  const st = $('pvStage');
  st.addEventListener('pointerdown', e => { st.setPointerCapture(e.pointerId); ptrs.set(e.pointerId, [e.clientX, e.clientY]); st.classList.add('drag'); });
  st.addEventListener('pointermove', e => {
    if (!ptrs.has(e.pointerId)) return;
    const prev = ptrs.get(e.pointerId); ptrs.set(e.pointerId, [e.clientX, e.clientY]);
    if (ptrs.size === 2) {
      const [a, b] = [...ptrs.values()], d = Math.hypot(a[0] - b[0], a[1] - b[1]), r = st.getBoundingClientRect();
      if (dist) pvZoom(d / dist, (a[0] + b[0]) / 2 - r.left, (a[1] + b[1]) / 2 - r.top); dist = d;
    } else { pv.x += e.clientX - prev[0]; pv.y += e.clientY - prev[1]; pvApply(); }
  });
  const end = e => { ptrs.delete(e.pointerId); dist = 0; if (!ptrs.size) st.classList.remove('drag'); };
  st.addEventListener('pointerup', end); st.addEventListener('pointercancel', end);
}
$('planView').addEventListener('click', e => { if (e.target === $('planView')) $('planView').close(); });

// step progress: a tick on each finished step, and the rail follows the scroll
function markDone(n, on) {
  document.querySelector('.step[data-step="' + n + '"]').classList.toggle('done', on);
  const li = document.querySelector('.rail li[data-for="' + n + '"]'); if (li) li.classList.toggle('done', on);
}
if ('IntersectionObserver' in window) {
  const io = new IntersectionObserver(es => es.forEach(e => {
    if (!e.isIntersecting) return;
    document.querySelectorAll('.rail li').forEach(li => li.classList.toggle('current', li.dataset.for === e.target.dataset.step));
  }), {rootMargin: '-40% 0px -55% 0px'});
  document.querySelectorAll('.step').forEach(s => io.observe(s));
}

// the worker
const worker = new Worker('worker.js?v=28');
function updateBtn() { $('make').disabled = !(ready && dxf); if (ready) $('status').textContent = dxf ? 'Ready.' : 'Ready. Choose your drawing in step 1.'; }
worker.onmessage = (ev) => {
  const m = ev.data;
  if (m.type === 'ready') { ready = true; document.body.classList.remove('busy'); updateBtn(); }
  else if ((m.type === 'plan' || m.type === 'scanned' || m.type === 'converted') && m.id !== scanId) { /* for a drawing that was replaced meanwhile */ }
  else if (m.type === 'converted') { dxf = m.dxf; pdfRead(m.info); updateBtn(); }
  else if (m.type === 'scanned') showScan(m.result);
  else if (m.type === 'plan') {
    if (plan.url) URL.revokeObjectURL(plan.url);
    plan.url = m.png ? URL.createObjectURL(new Blob([m.png], {type: 'image/png'})) : ''; plan.ext = m.ext;
    planMsg(plan.url ? 'ready' : 'failed', m.text);
  }
  else if (m.type === 'scan-error') $('scanStatus').textContent = 'Could not read the symbols: ' + m.text;
  else if (m.type === 'progress') $('status').textContent = m.text + '…';
  else if (m.type === 'error') { document.body.classList.remove('busy'); $('status').textContent = 'Something went wrong: ' + m.text; $('make').disabled = !dxf || !ready; }
  else if (m.type === 'done') {
    const base = (project().title || dxfName.replace(/\.(dxf|pdf)$/i, '')).replace(/[^\p{L}\p{N}\- ]+/gu, '').trim().replace(/\s+/g, '-') + '-bill-of-quantities';
    const XL = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', short = base.replace('-bill-of-quantities', '');
    const docs = [['Bill of quantities, with the marked plans', base, m.pdf, m.xlsx, 'i-plan']];
    if (m.desc.room) docs.push(['Room by room: every trade', short + '-room-by-room', m.desc.room.pdf, m.desc.room.xlsx, 'i-rooms']);
    if (m.desc.trade) docs.push(['Trade by trade: room by room', short + '-trade-by-trade', m.desc.trade.pdf, m.desc.trade.xlsx, 'i-sheet']);
    urls.forEach(u => URL.revokeObjectURL(u)); urls = [];
    const url = (buf, type) => { const u = URL.createObjectURL(new Blob([buf], {type})); urls.push(u); return u; };
    const list = $('docs'); list.textContent = '';
    for (const [label, name, pdf, xlsx, icon] of docs) {
      const li = document.createElement('li'), h = document.createElement('span'), row = document.createElement('div');
      h.className = 'doc-name'; h.innerHTML = '<span class="doc-ic"><svg class="ic" aria-hidden="true"><use href="#' + icon + '"/></svg></span>'; h.append(label); row.className = 'row';
      const pu = url(pdf, 'application/pdf');
      const link = (text, href, file) => { const x = document.createElement('a'); x.className = 'dl'; x.textContent = text; x.href = href; x.download = file; x.setAttribute('aria-label', text + ': ' + label); return x; };
      const pr = document.createElement('button'); pr.type = 'button'; pr.className = 'dl dl-print'; pr.textContent = 'Print';
      pr.setAttribute('aria-label', 'Print: ' + label); pr.onclick = () => printPdf(pu);
      row.append(link('Save as PDF', pu, name + '.pdf'), link('Save as Excel', url(xlsx, XL), name + '.xlsx'), pr);
      li.append(h, row); list.append(li);
    }
    $('summary').textContent = `${m.stats.drawing} lines counted from the drawing, ${m.stats.added} added by hand.`;
    $('unknown').textContent = m.stats.unknown.length ? 'Not recognised (see the Check sheet): ' + m.stats.unknown.join(', ') : 'Every symbol on the trade layers was recognised.';
    document.body.classList.remove('busy'); [2, 3, 4].forEach(n => markDone(n, true));
    $('results').hidden = false; $('status').textContent = 'Done. Your documents are ready.'; $('make').disabled = false; list.querySelector('a').focus();
  }
};
$('make').onclick = () => {
  if (!dxf) return;
  $('make').disabled = true; $('results').hidden = true; $('status').textContent = 'Preparing your documents…';
  document.body.classList.add('busy'); markDone(4, false);
  const P = project(); if (scanned) { keepMap(); P.mapping = mapping(); }
  worker.postMessage({dxf: dxf.slice(0), name: dxfName, extras: rows(), project: P});
};
load();
