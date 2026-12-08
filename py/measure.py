"""Reads a drawing made to Shira Svei Design Studio's layer standard and finds every countable item.
Each finding: key, qty, unit, list of (x, y) model positions (for the proof plan). Model units: cm."""
import re, math
from collections import defaultdict
import ezdxf
from ezdxf.math import area as parea
from shapely.geometry import Polygon, Point, LineString

def pts(e):
    return [(p[0], p[1]) for p in e.get_points()]

def ctr(e):
    t = e.dxftype()
    if t in ('CIRCLE', 'ARC'): return (e.dxf.center.x, e.dxf.center.y)
    if t == 'TEXT': return (e.dxf.insert.x, e.dxf.insert.y)
    if t == 'LINE': return ((e.dxf.start.x + e.dxf.end.x) / 2, (e.dxf.start.y + e.dxf.end.y) / 2)
    if t == 'LWPOLYLINE':
        p = pts(e); return (sum(x for x, y in p) / len(p), sum(y for x, y in p) / len(p))
    if t == 'HATCH':
        vs = hatch_pts(e); return (sum(x for x, y in vs) / len(vs), sum(y for x, y in vs) / len(vs)) if vs else None

def hatch_pts(e):
    out = []
    for p in e.paths:
        if hasattr(p, 'vertices'): out += [(v[0], v[1]) for v in p.vertices]
        else:
            for ed in p.edges:
                if hasattr(ed, 'start'): out.append((ed.start[0], ed.start[1]))
                if hasattr(ed, 'center'): out.append((ed.center[0], ed.center[1]))
    return out

def hatch_area(e):
    t = 0
    for p in e.paths:
        if hasattr(p, 'vertices') and len(p.vertices) > 2: t += abs(parea([(v[0], v[1]) for v in p.vertices]))
    return t

def d(a, b): return math.hypot(a[0] - b[0], a[1] - b[1])

class Finder:
    def __init__(self, path, mapping=None):
        self.doc = ezdxf.readfile(path); self.m = self.doc.modelspace(); self.mapping = mapping
        self.found = defaultdict(lambda: {'qty': 0.0, 'pos': []})
        self.unmatched = []   # (layer, what, pos) things on trade layers the rules did not recognise

    def q(self, layer, types='*'):
        return [e for e in self.m.query('%s[layer=="%s"]' % (types, layer))]

    def texts(self, layer):
        return [(e.dxf.text.strip('‫‬ '), ctr(e)) for e in self.q(layer, 'TEXT')]

    def add(self, key, qty=1, pos=None, geom=None):
        f = self.found[key]; f['qty'] += qty
        if pos: f['pos'].append(pos)
        if geom: f.setdefault('geom', []).append(geom)

    # ---------- electrical
    def outlets(self):
        L = 'Elec - outlets'
        letters = self.texts(L)
        solids = [ctr(h) for h in self.q(L, 'HATCH')]
        circles = self.q(L, 'CIRCLE')
        boxes = [e for e in self.q(L, 'LWPOLYLINE') if e.closed and len(e) == 4]
        # every symbol a height label could belong to; a label goes to the nearest one
        cands = [('o', i, ctr(c)) for i, c in enumerate(circles)] + [('b', i, ctr(b)) for i, b in enumerate(boxes)]
        cands += [('x', 0, ctr(e)) for e in self.q('Elec - lights', 'ARC')] + [('x', 0, ctr(e)) for e in self.q('Elec - switches', 'HATCH')]
        hmap = {}
        for t, p in self.texts('Elec - text'):
            m = re.fullmatch(r'(?:[A-Z\u0590-\u05FF][A-Za-z\u0590-\u05FF ]*)?\+(\d+)', t)   # '+110', 'INDUCTION +60', Hebrew word +60
            if not m: continue
            k, i, cp = min(cands, key=lambda c: d(c[2], p))
            if k == 'o' and d(cp, p) < 45: hmap[i] = int(m.group(1))
        for i, c in enumerate(circles):
            p = ctr(c); r = c.dxf.radius
            own = any(s and d(s, p) < r for s in solids)
            near = sorted((d(tp, p), t) for t, tp in letters if t in ('U', 'W') and d(tp, p) < 16)
            kind = {'U': 'usb', 'W': 'wp'}[near[0][1]] if near else 'own' if own else 'std'
            if kind == 'std': self.add('outlet+%d' % hmap.get(i, 45), 1, p)
            else: self.add(kind, 1, p)
        for b in boxes:
            p = ctr(b)
            lab = sorted((d(tp, p), t) for t, tp in letters if d(tp, p) < 6)
            k = lab[0][1] if lab else '?'
            if k == 'R' and any('SHUTTERS' in t or 'התריסים' in t for t, tp in self.texts('Elec - text') if d(tp, p) < 25): k = 'R-all'
            self.add('box:' + k, 1, p)

    def switches(self):
        for h in self.q('Elec - switches', 'HATCH'): self.add('switch', 1, ctr(h))

    def lights(self):
        L = 'Elec - lights'
        circles = self.q(L, 'CIRCLE'); lines = self.q(L, 'LINE'); solids = [ctr(h) for h in self.q(L, 'HATCH')]
        labels = self.texts(L)
        used = set()
        for i, c in enumerate(circles):
            if i in used: continue
            p = ctr(c); r = c.dxf.radius
            twin = [j for j, o in enumerate(circles) if j != i and d(ctr(o), p) < 1 and j not in used]
            lab = [t for t, tp in labels if d(tp, p) < r + 2]
            if lab: self.add({'M': 'motion', 'F': 'fan'}.get(lab[0], 'light?' + lab[0]), 1, p); continue
            if twin: used.update(twin); self.add('spot_wp', 1, p); continue
            crossed = sum(1 for ln in lines if d(ctr(ln), p) < 2) >= 2
            filled = any(s and d(s, p) < r * 0.6 for s in solids)
            if crossed: self.add('ceiling_light', 1, p)
            elif r > 7: self.add('pendant' if filled else 'light?', 1, p)
            else: self.add('spot', 1, p)
        for a in self.q(L, 'ARC'): self.add('wall_light', 1, ctr(a))
        for pl in self.q(L, 'LWPOLYLINE'):
            if pl.closed: self.add('night_light', 1, ctr(pl))

    def led(self, gyp_polys):
        rings = [pg.exterior for pg in gyp_polys]
        for pl in self.q('Elec - LED', 'LWPOLYLINE'):
            ls = LineString(pts(pl)); L = ls.length / 100
            # a light-gap LED runs along the edge of a gypsum zone for most of its length
            gap = any(ls.intersection(r.buffer(10)).length >= 0.6 * ls.length for r in rings)
            self.add('led_gap' if gap else 'led_joinery', L, ctr(pl), pts(pl))
        for ln in self.q('Elec - LED', 'LINE'):
            a, b = tuple(ln.dxf.start)[:2], tuple(ln.dxf.end)[:2]; ls = LineString([a, b])
            gap = any(ls.intersection(r.buffer(10)).length >= 0.6 * ls.length for r in rings)
            self.add('led_gap' if gap else 'led_joinery', ls.length / 100, ctr(ln), [a, b])
        for ln in self.q('Elec - linear', 'LINE'):
            self.add('line_light', ln.dxf.start.distance(ln.dxf.end) / 100, ctr(ln), [tuple(ln.dxf.start)[:2], tuple(ln.dxf.end)[:2]])

    def hvac(self):
        for t, p in self.texts('Elec - HVAC'):
            if t == 'AC': self.add('ac_unit', 1, p)
            elif t == 'C': self.add('ac_controller', 1, p)
        for pl in self.q('Elec - HVAC', 'LWPOLYLINE'):
            if not pl.closed: continue
            xs = [x for x, y in pts(pl)]; ys = [y for x, y in pts(pl)]
            w, h = max(xs) - min(xs), max(ys) - min(ys)
            if max(w, h) <= 12: continue                      # controller box (C)
            if min(w, h) <= 12: self.add('ac_slot', 1, ctr(pl))  # supply slot or grille
        for pl in self.q('Ceiling - access', 'LWPOLYLINE'):
            xs = [x for x, y in pts(pl)]; ys = [y for x, y in pts(pl)]
            if abs(max(xs) - min(xs) - 60) < 4 and abs(max(ys) - min(ys) - 60) < 4: self.add('ac_return', 1, ctr(pl))

    def smart(self):
        for t, p in self.texts('Elec - smart'):
            if re.fullmatch(r'[A-Z]{1,3}', t): self.add('smart:' + t, 1, p)

    # ---------- plumbing
    def plumbing(self):
        for t, p in self.texts('Plumbing - tags'):
            if re.fullmatch(r'\d{1,2}', t): self.add('fixture_point', 1, p)
            m = re.search(r'(\d)[- ]?(?:WAY|דרך)', t)      # 4-WAY / סוללה 4 דרך
            if m: self.add('mixer_%sway' % m.group(1), 1, p)
        for t, p in self.texts('Plumbing - drain'):
            m = re.search(r'(?:CHANNEL(?: DRAIN)?|תעלת ניקוז(?: חוץ)?) (\d+)', t)   # English or Hebrew label
            if m: self.add('channel_%s' % m.group(1), 1, p)

    # ---------- ceilings
    def ceilings(self):
        tags = [(t, p) for t, p in self.texts('Ceiling - tags') if re.fullmatch(r'\+\d+', t)]
        polys = []
        for pl in self.q('Ceiling - gypsum', 'LWPOLYLINE'):
            pg = Polygon(pts(pl)); polys.append(pg)
            inside = [t for t, p in tags if pg.contains(Point(p))]
            if not inside and tags:
                inside = [min(tags, key=lambda tp: pg.distance(Point(tp[1])))[0]]
            if not inside: inside = ['']   # no height labels in the drawing
            c = pg.representative_point()
            self.add('ceiling' + inside[0], pg.area / 1e4, (c.x, c.y), list(pg.exterior.coords))
        return polys

    # ---------- building
    def building(self, height):
        for lay, th, key in (('New walls - exterior', 20, 'wall_ext'), ('New walls - interior', 10, 'wall_int')):
            hs = self.q(lay, 'HATCH')
            a = sum(hatch_area(h) for h in hs)
            for h in hs:
                c = ctr(h)
                if c: self.found[key]['pos'].append(c)
            self.found[key]['qty'] += a / th / 100 * height / 100   # m2 of wall face
            self.found[key + '_len'] = {'qty': a / th / 100, 'pos': []}
        for lay, key in (('Floor fill', 'floor_fill'), ('Balcony tiles', 'balcony_floor')):
            for h in self.q(lay, 'HATCH'): self.add(key, hatch_area(h) / 1e4, ctr(h))
        for t, p in self.texts('Old window labels'):
            if t.startswith('W '): self.add('window_removed', 1, p)
        for a in self.q('New doors', 'ARC'): self.add('door_new', 1, ctr(a))
        for t, p in self.texts('New window'): self.add('window_new', 1, p)

    def run(self, wall_height=263):
        if self.mapping:
            import symbols; symbols.apply(self, self.mapping)
        self.outlets(); self.switches(); self.lights(); self.hvac(); self.smart(); self.plumbing()
        polys = self.ceilings(); self.led(polys); self.building(wall_height)
        return self.found
