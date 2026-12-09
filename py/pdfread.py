"""Reading a drawing PDF: every path with the PDF layer it sits on, and the text, in page points.
Uses pdfminer.six (pure Python, so it also runs in the browser engine)."""
import math, sys, types
import numpy as np
try:
    from cryptography.hazmat.primitives.ciphers import Cipher  # noqa: F401  (pdfminer wants it, only for password-locked PDFs)
except ImportError:      # in the browser it is a big download: stand in for it, and say so if a locked PDF comes
    def _locked(*a, **k): raise ValueError('This PDF is locked with a password. Save an unlocked copy and try again.')
    for _n in ('cryptography', 'cryptography.hazmat', 'cryptography.hazmat.backends', 'cryptography.hazmat.primitives', 'cryptography.hazmat.primitives.ciphers'):
        sys.modules[_n] = types.ModuleType(_n)
    sys.modules['cryptography.hazmat.backends'].default_backend = _locked
    _c = sys.modules['cryptography.hazmat.primitives.ciphers']
    _c.Cipher = _locked; _c.algorithms = types.SimpleNamespace(AES=_locked); _c.modes = types.SimpleNamespace(CBC=_locked, ECB=_locked)
from pdfminer.pdfparser import PDFParser
from pdfminer.pdfdocument import PDFDocument
from pdfminer.pdfpage import PDFPage
from pdfminer.pdfinterp import PDFResourceManager, PDFPageInterpreter
from pdfminer.converter import PDFPageAggregator
from pdfminer.layout import LAParams, LTTextLine, LTTextBox, LTFigure, LTChar
from pdfminer.pdftypes import resolve1
from pdfminer.psparser import PSLiteral

def _bez(p0, p1, p2, p3, n=6):
    out = []
    for i in range(1, n + 1):
        t = i / n; u = 1 - t
        out.append((u**3*p0[0] + 3*u*u*t*p1[0] + 3*u*t*t*p2[0] + t**3*p3[0], u**3*p0[1] + 3*u*u*t*p1[1] + 3*u*t*t*p2[1] + t**3*p3[1]))
    return out

class _Dev(PDFPageAggregator):
    def __init__(self, rsrc):
        super().__init__(rsrc, laparams=LAParams(line_margin=0.3, char_margin=1.0, all_texts=True))
        self.stack, self.paths, self.interp = [], [], None
    def _layer(self):
        for n in reversed(self.stack):
            if n: return n
        return '0'
    def begin_tag(self, tag, props=None):
        name = None
        try:
            if tag is not None and getattr(tag, 'name', '') == 'OC' and props is not None:
                p = props
                if isinstance(p, PSLiteral):
                    p = resolve1(resolve1(self.interp.resources.get('Properties', {})).get(p.name))
                p = resolve1(p)
                if isinstance(p, dict):
                    nm = resolve1(p.get('Name'))
                    if nm is not None: name = _name(nm)
        except Exception: pass
        self.stack.append(name)
    def end_tag(self):
        if self.stack: self.stack.pop()
    def paint_path(self, gstate, stroke, fill, evenodd, path):
        # path: list of tuples ('m', x, y) ('l', x, y) ('c', x1, y1, x2, y2, x3, y3) ('h',) ('re', x, y, w, h)
        m = self.ctm; T = lambda x, y: (m[0]*x + m[2]*y + m[4], m[1]*x + m[3]*y + m[5])
        subs, cur, start = [], [], None
        for seg in path:
            op = seg[0]
            if op == 'm':
                if len(cur) > 1: subs.append((cur, False))
                cur = [T(seg[1], seg[2])]; start = cur[0]
            elif op == 'l': cur.append(T(seg[1], seg[2]))
            elif op in ('c', 'v', 'y'):
                pts = [T(seg[i], seg[i+1]) for i in range(1, len(seg), 2)]
                if op == 'v': pts = [cur[-1]] + pts
                if op == 'y': pts = pts + [pts[-1]]
                if cur and len(pts) == 3: cur += _bez(cur[-1], *pts)
            elif op == 'h':
                if cur and start: cur.append(start); subs.append((cur, True)); cur = [start]
            elif op == 're':
                x, y, w, h = seg[1:5]; r = [T(x, y), T(x + w, y), T(x + w, y + h), T(x, y + h), T(x, y)]
                subs.append((r, True)); cur = []
        if len(cur) > 1: subs.append((cur, False))
        lay = self._layer()
        for pts, closed in subs: self.paths.append((lay, pts, closed, bool(fill)))
    def render_char(self, matrix, font, fontsize, scaling, rise, cid, ncs, graphicstate):
        w = super().render_char(matrix, font, fontsize, scaling, rise, cid, ncs, graphicstate)
        try: self.cur_item._objs[-1].layer = self._layer()
        except Exception: pass
        return w

def page_count(path):
    with open(path, 'rb') as f:
        return sum(1 for _ in PDFPage.get_pages(f))

def read(path, page_no=0):
    """{'w','h','paths': [(layer, [(x,y)...], closed, filled)], 'texts': [(text, x, y, height, layer)], 'layers': bool}"""
    with open(path, 'rb') as f:
        parser = PDFParser(f); doc = PDFDocument(parser)
        has_layers = bool(doc.catalog.get('OCProperties'))
        rsrc = PDFResourceManager(); dev = _Dev(rsrc); interp = PDFPageInterpreter(rsrc, dev); dev.interp = interp
        for i, page in enumerate(PDFPage.create_pages(doc)):
            if i != page_no: continue
            interp.process_page(page); lay = dev.get_result()
            texts = []
            def walk(o):
                for x in o:
                    if isinstance(x, LTFigure): walk(x)
                    elif isinstance(x, LTTextBox): walk(x)
                    elif isinstance(x, LTTextLine):
                        t = x.get_text().strip()
                        if not t: continue
                        chars = [c for c in x if isinstance(c, LTChar)]
                        h = max((c.size for c in chars), default=x.height)
                        layer = next((getattr(c, 'layer', '0') for c in chars), '0')
                        texts.append((t, x.x0, x.y0, h, layer))
            walk(lay)
            x0, y0, x1, y1 = page.mediabox
            return dict(w=x1 - x0, h=y1 - y0, paths=dev.paths, texts=texts, layers=has_layers)
    raise ValueError('The PDF has no page %d' % (page_no + 1))


# ------------------------------------------------------------------ PDF page -> drawing
import re
from collections import Counter, defaultdict

PT_CM = 2.54 / 72          # one PDF point in cm on paper

def _name(s):
    """PDF layer names can be UTF-16 with a byte-order mark (Hebrew names often are)."""
    if isinstance(s, bytes):
        if s[:2] == b'\xfe\xff': return s[2:].decode('utf-16-be', 'replace')
        if s[:2] == b'\xff\xfe': return s[2:].decode('utf-16-le', 'replace')
        return s.decode('utf-8', 'replace')
    if isinstance(s, str) and s[:2] == '\xfe\xff':
        return s[2:].encode('latin-1', 'replace').decode('utf-16-be', 'replace')
    return str(s)

def find_scale(texts):
    """The drawing scale written on the sheet ('1:50', 'Scale 1:50', 'קנ"מ 1:50'); the most common one wins."""
    c = Counter()
    for t, *_ in texts:
        for m in re.finditer(r'(?<![\d.])1\s*:\s*(\d{1,4})(?![\d.])', t):
            n = int(m.group(1))
            if n in (1, 2, 5, 10, 20, 25, 50, 75, 100, 125, 200, 250, 500, 1000): c[n] += 1
        for m in re.finditer(r'(?<![\d.])(\d{1,4})\s*:\s*1(?![\d.])', t):     # right-to-left text can come out reversed
            n = int(m.group(1))
            if n in (20, 25, 50, 75, 100, 200): c[n] += 0.5
    return c.most_common(1)[0][0] if c else None

def _fit_circle(p):
    """(cx, cy, r) when the points lie on one circle, else None."""
    if len(p) < 6: return None
    a, b, c = p[0], p[len(p) // 3], p[2 * len(p) // 3]
    d = 2 * (a[0] * (b[1] - c[1]) + b[0] * (c[1] - a[1]) + c[0] * (a[1] - b[1]))
    if abs(d) < 1e-9: return None
    ux = ((a[0]**2 + a[1]**2) * (b[1] - c[1]) + (b[0]**2 + b[1]**2) * (c[1] - a[1]) + (c[0]**2 + c[1]**2) * (a[1] - b[1])) / d
    uy = ((a[0]**2 + a[1]**2) * (c[0] - b[0]) + (b[0]**2 + b[1]**2) * (a[0] - c[0]) + (c[0]**2 + c[1]**2) * (b[0] - a[0])) / d
    r = math.hypot(a[0] - ux, a[1] - uy)
    if r <= 0 or any(abs(math.hypot(x - ux, y - uy) - r) > max(0.04 * r, 0.05) for x, y in p): return None
    return ux, uy, r

def _bb(p):
    xs = [x for x, y in p]; ys = [y for x, y in p]
    return min(xs), min(ys), max(xs), max(ys)

SYMBOL_MAX = 42      # points (about 15 mm on paper): bigger shapes are walls, furniture outlines, frames

def to_dxf(path, out, page_no=0, scale=None):
    """Turns one PDF page into a DXF in cm that the rest of the tool reads like any drawing.
    Repeated small shapes on layers the tool does not already read become blocks ('Symbol 1', 'Symbol 2' ...),
    so they can be matched and counted like the symbols of a CAD drawing.
    Returns {'scale', 'scale_found', 'symbols', 'layers', 'pages'}."""
    import ezdxf
    R = read(path, page_no)
    if len(R['paths']) < 30:
        raise ValueError('This page has no drawn lines to read: it is probably a scanned picture. Ask for the PDF saved straight from the CAD program, or the DXF.')
    found = find_scale(R['texts'])
    S = scale or found or 50
    k = PT_CM * S                                    # points on the sheet -> cm in the building
    doc = ezdxf.new('R2010'); doc.header['$INSUNITS'] = 5; m = doc.modelspace()
    doc.header.custom_vars.append('boq_source', 'pdf')
    def lay(n):
        n = _name(n) or '0'
        n = re.sub(r'[<>/\\":;?*|=`]', '-', n)[:200] or '0'
        if n not in doc.layers: doc.layers.add(n)
        return n
    P = lambda p: (p[0] * k, p[1] * k)

    paths = [(lay(l), pts, closed, filled) for l, pts, closed, filled in R['paths'] if len(pts) > 1]
    texts = [(t, x, y, h, lay(l)) for t, x, y, h, l in R['texts']]
    # lengths and areas are measured from these layers, so their shapes stay loose
    skip = {l for l in doc.layers.__iter__() for l in [l.dxf.name] if re.search(r'LED|linear|gypsum|Floor fill|Balcony|walls|Wall ends|Sheet|border|title|text|txt|note|dim|טקסט|מידות', l, re.I)}

    # ---- symbols: small shapes touching each other form one cluster; identical clusters form one block
    bbs = {i: _bb(p[1]) for i, p in enumerate(paths)}
    small = [i for i, (l, pts, c, f) in enumerate(paths) if l not in skip and max(bbs[i][2] - bbs[i][0], bbs[i][3] - bbs[i][1]) <= SYMBOL_MAX]
    def root(i):
        while par[i] != i: par[i] = par[par[i]]; i = par[i]
        return i
    grid, tol = defaultdict(list), 0.6
    # areas packed with tiny shapes (a logo, letters drawn as outlines, a hatch) hold no symbols
    dense = Counter((int((bbs[i][0] + bbs[i][2]) / 2 // 10), int((bbs[i][1] + bbs[i][3]) / 2 // 10)) for i in small)
    small = [i for i in small if dense[(int((bbs[i][0] + bbs[i][2]) / 2 // 10), int((bbs[i][1] + bbs[i][3]) / 2 // 10))] <= 60]
    par = {i: i for i in small}
    for i in small:
        x0, y0, x1, y1 = bbs[i]
        for gx in range(int((x0 - tol) // 20), int((x1 + tol) // 20) + 1):
            for gy in range(int((y0 - tol) // 20), int((y1 + tol) // 20) + 1):
                for j in grid[(gx, gy)]:
                    if paths[j][0] != paths[i][0]: continue
                    a, b = bbs[j], bbs[i]
                    if a[0] - tol <= b[2] and b[0] - tol <= a[2] and a[1] - tol <= b[3] and b[1] - tol <= a[3]:
                        ri, rj = root(i), root(j)
                        if ri != rj: par[ri] = rj
                grid[(gx, gy)].append(i)
    clusters = defaultdict(list)
    for i in small: clusters[root(i)].append(i)
    groups, reps = defaultdict(list), defaultdict(list)
    tused = {}
    tgrid = defaultdict(list)
    for ti, (t, x, y, h, l) in enumerate(texts):
        if len(t) <= 3: tgrid[(int(x // 20), int(y // 20))].append(ti)
    cb = {}
    for r, mem in clusters.items():
        cb[r] = (min(bbs[i][0] for i in mem), min(bbs[i][1] for i in mem), max(bbs[i][2] for i in mem), max(bbs[i][3] for i in mem))
    lettered = _text_rows(cb)
    for r, mem in clusters.items():
        if r in lettered: continue
        x0, y0, x1, y1 = cb[r]
        if max(x1 - x0, y1 - y0) > SYMBOL_MAX: continue
        if len(mem) == 1:
            l, pts, c, f = paths[mem[0]]
            if not c and len(pts) <= 2: continue          # a lone straight line is not a symbol
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        # short letters inside the shape belong to it ('U', 'W', 'TV')
        inner = []
        for ti in tgrid.get((int(cx // 20), int(cy // 20)), []) + [t for dx in (-1, 0, 1) for dy in (-1, 0, 1) if dx or dy for t in tgrid.get((int(cx // 20) + dx, int(cy // 20) + dy), [])]:
            t, x, y, h, l = texts[ti]
            if x0 - 1 <= x <= x1 + 1 and y0 - 1 <= y <= y1 + 1 and ti not in tused: inner.append(ti)
        # the same symbol turned or mirrored is still the same symbol: try it in all 8 poses against the ones found so far
        tx = tuple(sorted(texts[ti][0] for ti in inner))
        bucket = (paths[mem[0]][0], tuple(sorted((paths[i][2], paths[i][3]) for i in mem)), tx)
        raw = np.array([p for i in mem for p in paths[i][1]], dtype=float) - (cx, cy)
        if len(raw) > 60: raw = raw[np.linspace(0, len(raw) - 1, 60).astype(int)]
        hit = None
        for rep in reps[bucket]:
            for mi in (1, -1):
                for kq in range(4):
                    q = _pose_np(raw, mi, kq)
                    D = np.sqrt(((q[:, None, :] - rep[0][None, :, :]) ** 2).sum(-1))
                    if max(D.min(1).max(), D.min(0).max()) < 1.2: hit = (rep, mi, kq); break
                if hit: break
            if hit: break
        if hit is None:
            hit = ([raw, len(groups)], 1, 0); reps[bucket].append(hit[0])
        groups[(bucket[0], hit[0][1])].append((mem, inner, cx, cy, hit[1], hit[2]))
    in_block, n_sym = set(), 0
    for sig, inst in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        if len(inst) < 2: continue
        n_sym += 1; name = 'Symbol %d' % n_sym
        mem, inner, cx, cy, mi, kq = inst[0]
        b = doc.blocks.new(name)
        for i in mem:
            l, pts, c, f = paths[i]
            _add(b, [tuple(v * k for v in _pose(x - cx, y - cy, mi, kq)) for x, y in pts], c, f, '0')
        for ti in inner:
            t, x, y, h, l = texts[ti]
            b.add_text(t, height=max(h * k * 0.8, 0.1), dxfattribs={'insert': tuple(v * k for v in _pose(x - cx, y - cy, mi, kq)), 'layer': '0'})
        for mem, inner, cx, cy, mi, kq in inst:
            m.add_blockref(name, (cx * k, cy * k), dxfattribs={'layer': sig[0], 'rotation': (-mi * kq * 90) % 360, 'xscale': mi})
            in_block.update(mem); tused.update((ti, 1) for ti in inner)

    # ---- everything else as loose lines, circles, arcs and fills
    # many PDF programs cut every filled shape into triangles (a logo can be 40,000 of them): join them back up
    bits = defaultdict(list)
    for i, (l, pts, c, f) in enumerate(paths):
        if i not in in_block and f and c and len(pts) <= 6: bits[l].append(i)
    joined = set()
    # where the pieces are packed tight they are letters or a logo: nothing to count, and slow to draw, so leave them out
    cell = lambda i: (int(bbs[i][0] // 8), int(bbs[i][1] // 8))
    pack = Counter(cell(i) for ids in bits.values() for i in ids)
    for l, ids in bits.items():
        keep = [i for i in ids if pack[cell(i)] <= 40]
        joined.update(i for i in ids if pack[cell(i)] > 40)
        if len(keep) < 50: continue
        ids = keep
        try:
            import shapely
            from shapely.ops import unary_union
            polys = shapely.buffer(shapely.polygons([shapely.linearrings(paths[i][1]) for i in ids]), 0.02, join_style='mitre')
            u = unary_union(polys)
        except Exception: continue
        for g in getattr(u, 'geoms', [u]):
            if g.is_empty or g.geom_type != 'Polygon': continue
            g = g.simplify(0.05)
            h = m.add_hatch(color=7, dxfattribs={'layer': l})
            h.paths.add_polyline_path([P(p) for p in list(g.exterior.coords)[:-1]], is_closed=True)
            for r in g.interiors: h.paths.add_polyline_path([P(p) for p in list(r.coords)[:-1]], is_closed=True)
        joined.update(ids)
    for i, (l, pts, c, f) in enumerate(paths):
        if i not in in_block and i not in joined: _add(m, [P(p) for p in pts], c, f, l)
    for ti, (t, x, y, h, l) in enumerate(texts):
        if ti in tused: continue
        m.add_text(t, height=max(h * k * 0.8, 0.1), dxfattribs={'insert': (x * k, y * k), 'layer': l})
    doc.saveas(out)
    return dict(scale=S, scale_found=bool(found), symbols=n_sym, layers=R['layers'], texts=len(R['texts']))

def _pose(x, y, mi, kq):
    """Mirror (mi = -1) and then turn kq quarter turns."""
    x = x * mi
    for _ in range(kq): x, y = -y, x
    return x, y

def _pose_np(a, mi, kq):
    x, y = a[:, 0] * mi, a[:, 1]
    for _ in range(kq): x, y = -y, x
    return np.stack([x, y], 1)

def _text_rows(cb):
    """Letters drawn as shapes (some programs save text that way) sit close together in a row of three or more
    pieces of about the same height. Those are words, not symbols."""
    grid = defaultdict(list)
    for r, (x0, y0, x1, y1) in cb.items():
        if y1 - y0 <= 16: grid[(int(x0 // 20), int(y0 // 20))].append(r)
    nb = defaultdict(set)
    for r, (x0, y0, x1, y1) in cb.items():
        h = y1 - y0
        if h > 16 or h < 0.5: continue
        for gx in range(int(x0 // 20) - 1, int(x1 // 20) + 2):
            for gy in range(int(y0 // 20) - 1, int(y0 // 20) + 2):
                for o in grid.get((gx, gy), []):
                    if o == r: continue
                    a0, b0, a1, b1 = cb[o]; ho = b1 - b0
                    if not (0.4 < ho / h < 2.5): continue
                    if abs((b0 + b1) / 2 - (y0 + y1) / 2) > 0.5 * max(h, ho) and abs(b0 - y0) > 0.25 * max(h, ho): continue
                    gap = max(a0 - x1, x0 - a1)
                    if gap < 0.7 * max(h, ho): nb[r].add(o)
    out, seen = set(), set()
    for r in list(nb):
        if r in seen: continue
        comp, st = [], [r]
        while st:
            c = st.pop()
            if c in seen: continue
            seen.add(c); comp.append(c); st += list(nb.get(c, ()))
        if len(comp) >= 3: out.update(comp)
    return out

def _add(space, p, closed, filled, layer):
    a = {'layer': layer}
    if not closed and len(p) > 6 and math.dist(p[0], p[-1]) < 1e-3 * max(1e-9, max(math.dist(p[0], q) for q in p)): closed = True
    if closed and p[0] != p[-1]: p = p + [p[0]]
    if filled and closed and len(p) > 3:
        h = space.add_hatch(color=7, dxfattribs=a); h.paths.add_polyline_path(p[:-1], is_closed=True)
        # a filled shape usually has no outline of its own; keep the fill only
        return
    if closed:
        cf = _fit_circle(p[:-1])
        if cf and len(p) > 8: space.add_circle((cf[0], cf[1]), cf[2], dxfattribs=a); return
        space.add_lwpolyline(p[:-1], close=True, dxfattribs=a); return
    if len(p) == 2: space.add_line(p[0], p[1], dxfattribs=a); return
    cf = _fit_circle(p)
    if cf and len(p) >= 6:
        cx, cy, r = cf
        s = math.degrees(math.atan2(p[0][1] - cy, p[0][0] - cx)); e = math.degrees(math.atan2(p[-1][1] - cy, p[-1][0] - cx))
        mid = math.degrees(math.atan2(p[len(p) // 2][1] - cy, p[len(p) // 2][0] - cx))
        ccw = ((mid - s) % 360) < ((e - s) % 360)
        if not ccw: s, e = e, s
        space.add_arc((cx, cy), r, s, e, dxfattribs=a); return
    space.add_lwpolyline(p, dxfattribs=a)
