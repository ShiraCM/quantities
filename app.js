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
async function takeFile(file) {
  if (!file) return;
  if (!/\.dxf$/i.test(file.name)) { $('fileHint').textContent = 'or drag it here. Export as DXF from AutoCAD, CADCraft, or any CAD application.'; $('fileName').textContent = 'Please choose a .dxf file (save as DXF from your CAD program)'; return; }
  dxf = await file.arrayBuffer(); dxfName = file.name;
  $('fileName').textContent = file.name; $('fileHint').textContent = Math.round(file.size / 1024) + ' KB · click or drop to choose another';
  $('drop').classList.add('has'); markDone(1, true); updateBtn();
  $('match').hidden = true; $('scanStatus').textContent = 'Reading your symbols…';
  worker.postMessage({type: 'scan', dxf: dxf.slice(0)});
}

// matching the designer's own symbols and layers (kept in this browser, and as a file)
let scanned = null;
function savedMap() { try { return JSON.parse(localStorage.getItem('boq-symbols')) || {}; } catch (e) { return {}; } }
function mapping() {
  const M = savedMap(); M.blocks = M.blocks || {}; M.layers = M.layers || {};
  if (!scanned) return M;
  M.units = $('units').value;
  document.querySelectorAll('#blocks select').forEach(s => { M.blocks[s.dataset.name] = s.value; });
  document.querySelectorAll('#layers select').forEach(s => { M.layers[s.dataset.name] = s.value; });
  return M;
}
function keepMap() { try { localStorage.setItem('boq-symbols', JSON.stringify(mapping())); } catch (e) {} }
function showScan(r) {
  scanned = r; const M = savedMap(), B = M.blocks || {}, L = M.layers || {};
  $('units').value = r.units || M.units || 'cm';
  if (!['cm','mm','m'].includes($('units').value)) $('units').value = 'cm';
  const groups = {}; r.choices.forEach(c => (groups[c.group] = groups[c.group] || []).push(c));
  const opts = '<option value="">Not counted</option>' + Object.entries(groups).map(([g, cs]) =>
    `<optgroup label="${g}">${cs.map(c => `<option value="${c.key}">${c.label.replace(/&/g,'&amp;').replace(/</g,'&lt;')}</option>`).join('')}</optgroup>`).join('');
  const tb = $('blocks').tBodies[0]; tb.innerHTML = '';
  for (const b of r.blocks) {
    const tr = document.createElement('tr');
    tr.innerHTML = `<td>${b.svg}</td><td><span class="bname"></span><span class="bmeta"></span></td><td>${b.count}</td><td><select></select></td>`;
    tr.querySelector('.bname').textContent = b.name; tr.querySelector('.bmeta').textContent = 'on layer ' + b.layer;
    const why = document.createElement('span'); why.className = 'why'; tr.cells[1].append(why);
    const sel = tr.querySelector('select'); sel.innerHTML = opts; sel.dataset.name = b.name;
    sel.setAttribute('aria-label', 'What ' + b.name + ' is');
    const saved = b.name in B;
    sel.value = saved ? B[b.name] : b.guess; tr.classList.toggle('on', !!sel.value);
    const lab = (k) => (r.choices.find(c => c.key === k) || {}).label || k;
    if (saved) why.textContent = 'Your earlier choice';
    else if (b.guess) { why.textContent = 'Guessed ' + b.why + '. Check it'; tr.classList.add('guessed'); }
    else if (b.suggest) why.textContent = 'Looks like "' + lab(b.suggest) + '". Left uncounted: this drawing already uses the studio layers';
    else why.textContent = 'No guess. Pick what it is, or leave it uncounted';
    sel.onchange = () => { tr.classList.toggle('on', !!sel.value); tr.classList.remove('guessed'); why.textContent = 'Your choice'; keepMap(); };
    tb.append(tr);
  }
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
    (g ? `. ${g} symbol${g === 1 ? ' was' : 's were'} guessed from ${g === 1 ? 'its' : 'their'} name or shape; please check ${g === 1 ? 'it' : 'them'} below.` : '.');
  $('match').hidden = false;
}
$('units').onchange = keepMap;
$('mapOut').onclick = () => {
  const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([JSON.stringify(mapping(), null, 1)], {type: 'application/json'}));
  a.download = 'my-symbols.json'; a.click();
};
$('mapIn').onchange = async (e) => {
  const f = e.target.files[0]; if (!f) return;
  try { const M = JSON.parse(await f.text()); const cur = savedMap();
    const merged = {units: M.units || cur.units, blocks: {...(cur.blocks || {}), ...(M.blocks || {})}, layers: {...(cur.layers || {}), ...(M.layers || {})}};
    localStorage.setItem('boq-symbols', JSON.stringify(merged)); if (scanned) showScan(scanned);
    $('scanStatus').textContent = 'Loaded your matches from ' + f.name + '.';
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
const worker = new Worker('worker.js?v=17');
function updateBtn() { $('make').disabled = !(ready && dxf); if (ready) $('status').textContent = dxf ? 'Ready.' : 'Ready. Choose your drawing in step 1.'; }
worker.onmessage = (ev) => {
  const m = ev.data;
  if (m.type === 'ready') { ready = true; document.body.classList.remove('busy'); updateBtn(); }
  else if (m.type === 'scanned') showScan(m.result);
  else if (m.type === 'scan-error') $('scanStatus').textContent = 'Could not read the symbols: ' + m.text;
  else if (m.type === 'progress') $('status').textContent = m.text + '…';
  else if (m.type === 'error') { document.body.classList.remove('busy'); $('status').textContent = 'Something went wrong: ' + m.text; $('make').disabled = !dxf || !ready; }
  else if (m.type === 'done') {
    const base = (project().title || dxfName.replace(/\.dxf$/i, '')).replace(/[^\p{L}\p{N}\- ]+/gu, '').trim().replace(/\s+/g, '-') + '-bill-of-quantities';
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
