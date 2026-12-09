// Runs the counting in the browser. Nothing is uploaded: the drawing stays on this computer.
importScripts('https://cdn.jsdelivr.net/pyodide/v0.27.2/full/pyodide.js');
let py = null, pdfReady = false;
async function boot() {
  postMessage({ type: 'progress', text: 'Loading the tool (first time takes about half a minute)' });
  py = await loadPyodide();
  await py.loadPackage(['micropip', 'numpy', 'shapely', 'matplotlib', 'pillow', 'fonttools', 'pyparsing', 'typing-extensions']);
  await py.runPythonAsync(`import micropip\nawait micropip.install(['ezdxf==1.4.5', 'fpdf2==2.8.2', 'defusedxml', 'openpyxl', 'python-bidi==0.4.2'])`);
  for (const f of ['measure.py', 'standard.py', 'boq_core.py', 'lang.py', 'describe.py', 'symbols.py', 'pdfread.py']) {
    const src = await (await fetch('py/' + f + '?v=28')).text();
    py.FS.writeFile('/home/pyodide/' + f, src);
  }
  await py.runPythonAsync('import sys; sys.path.insert(0, "/home/pyodide"); import boq_core');
  postMessage({ type: 'ready' });
}
const booting = boot().catch(e => postMessage({ type: 'error', text: 'The tool could not load: ' + e.message }));
onmessage = async (ev) => {
  await booting;
  if (ev.data.type === 'scan') {
    try {
      if (ev.data.pdf) {   // a PDF: turn the chosen page into a drawing first, then read it like any other
        postMessage({ type: 'progress', text: 'Reading the PDF' });
        if (!pdfReady) { await py.runPythonAsync("import micropip\nmicropip.add_mock_package('cryptography', '44.0.0')\nawait micropip.install('pdfminer.six')"); pdfReady = true; }
        py.FS.writeFile('/home/pyodide/scan.pdf', new Uint8Array(ev.data.pdf));
        py.globals.set('PAGE', ev.data.page || 0); py.globals.set('SCALE', ev.data.scale || 0);
        const r = await py.runPythonAsync(`
import pdfread, json
_n = pdfread.page_count('/home/pyodide/scan.pdf')
_i = pdfread.to_dxf('/home/pyodide/scan.pdf', '/home/pyodide/scan.dxf', min(PAGE, _n - 1), SCALE or None)
_i['pages'] = _n
json.dumps(_i)`);
        const d = py.FS.readFile('/home/pyodide/scan.dxf');
        postMessage({ type: 'converted', info: JSON.parse(r), dxf: d.buffer, id: ev.data.id }, [d.buffer]);
      } else py.FS.writeFile('/home/pyodide/scan.dxf', new Uint8Array(ev.data.dxf));
      const r = await py.runPythonAsync('import symbols, json; json.dumps(symbols.scan("/home/pyodide/scan.dxf"))');
      postMessage({ type: 'scanned', result: JSON.parse(r), id: ev.data.id });
      try {   // then a picture of the plan, for "Show on plan"
        const pr = await py.runPythonAsync('import symbols; _png, _ext = symbols.render_plan("/home/pyodide/scan.dxf"); (_png, _ext)');
        const [png, ext] = pr.toJs(); pr.destroy();
        postMessage({ type: 'plan', png: png.buffer, ext, id: ev.data.id }, [png.buffer]);
      } catch (e) { postMessage({ type: 'plan', id: ev.data.id, png: null, text: String(e.message || e).split('\n').filter(Boolean).slice(-1)[0].slice(0, 120) }); }
    } catch (e) { postMessage({ type: 'scan-error', text: String(e.message || e).split('\n').filter(Boolean).slice(-1)[0] }); }
    return;
  }
  const { dxf, name, extras, project } = ev.data;
  try {
    py.FS.writeFile('/home/pyodide/drawing.dxf', new Uint8Array(dxf));
    py.globals.set('EXTRAS', py.toPy(extras)); py.globals.set('PROJECT', py.toPy(project));
    py.globals.set('report', (t) => postMessage({ type: 'progress', text: t }));
    const res = await py.runPythonAsync(`
import boq_core
x, p, st, ds = boq_core.run('/home/pyodide/drawing.dxf', EXTRAS, PROJECT, progress=report)
(x, p, st, ds)`);
    const [x, p, st, ds] = res.toJs({ dict_converter: Object.fromEntries });
    res.destroy();
    const desc = {}; const bufs = [x.buffer, p.buffer];
    for (const k in ds) { desc[k] = { pdf: ds[k].pdf.buffer, xlsx: ds[k].xlsx.buffer }; bufs.push(desc[k].pdf, desc[k].xlsx); }
    postMessage({ type: 'done', xlsx: x.buffer, pdf: p.buffer, desc, stats: st, name }, bufs);
  } catch (e) {
    postMessage({ type: 'error', text: String(e.message || e).split('\n').filter(Boolean).slice(-2).join(' ') });
  }
};
