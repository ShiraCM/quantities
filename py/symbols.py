"""Matching a designer's own symbols and layers to the tool's items.

scan(path)  -> what the drawing holds: its symbols (blocks) with a small picture and a count, and its layers.
apply(F, M) -> before counting: scales the drawing to cm, renames matched layers to the standard names,
               and counts every matched symbol.
A matching (M) is a plain dict, saved by the web page or as a .json file next to a project:
  {"units": "cm" | "mm" | "m",
   "blocks": {"THEIR-BLOCK-NAME": "item key, e.g. outlet+45, switch, spot, smart:SD"},
   "layers": {"their layer": "standard layer, e.g. Ceiling - gypsum"}}
"""
import re, math
from collections import Counter, defaultdict
from standard import RULES, CHAPTERS

OUTLET_HEIGHTS = [30, 45, 60, 90, 110, 120, 140, 180, 220]

# the standard layers a designer can point their own layers at, with what the tool reads there
LAYER_ROLES = [
    ('walls', 'Walls and plan background', 'Shown in grey on the marked plans'),
    ('New walls - exterior', 'New walls 20 cm (hatched)', 'The hatch area gives the wall length'),
    ('New walls - interior', 'New walls 10 cm (hatched)', 'The hatch area gives the wall length'),
    ('Floor fill', 'Floor fill (hatched)', 'Area in m²'),
    ('Balcony tiles', 'Balcony floor (hatched)', 'Area in m²'),
    ('New doors', 'New doors (door swing arcs)', 'One door per arc'),
    ('Ceiling - gypsum', 'Gypsum ceilings (closed outlines)', 'Area in m² per outline'),
    ('Ceiling - tags', 'Ceiling height labels like +260', 'Gives each ceiling its height'),
    ('Elec - LED', 'LED strips (lines)', 'Measured in metres'),
    ('Elec - linear', 'Line lights (lines)', 'Measured in metres'),
    ('Elec - text', 'Outlet height labels like +110', 'Sets the height of the nearest outlet'),
    ('Rooms', 'Rooms (closed outlines with the room name inside)', 'For the room-by-room descriptions'),
]
ROLE_NAMES = {r[0] for r in LAYER_ROLES}

def choices():
    """The items a symbol can be matched to: counted items only (lengths and areas come from layers)."""
    out, seen = [], set()
    def put(key, chap, desc):
        if key not in seen: seen.add(key); out.append(dict(key=key, chapter=chap, group=CHAPTERS[chap][0], label=desc))
    for key, chap, desc, unit, note in RULES:
        if '@' in key or unit in ('m', 'm²'): continue
        if key == 'outlet+*':
            for h in OUTLET_HEIGHTS: put('outlet+%d' % h, chap, desc.format(h=h))
        elif key == 'channel_*':
            for w in (60, 80, 100, 120): put('channel_%d' % w, chap, desc.format(h=w))
        elif '*' not in key:
            put(key, chap, desc)
    return out

# a first guess from the block's name (English and Hebrew words designers often use)
GUESS = [
    (r'usb', 'usb'), (r'(water ?proof|ip44|\bwp\b|מוגן)', 'wp'),
    (r'(socket|outlet|recep|plug|power|שקע)', 'outlet+45'),
    (r'(switch|^sw\b|^sw\d|מפסק|מתג)', 'switch'),
    (r'(spot|downlight|^dl\b|^dl\d|ספוט)', 'spot'), (r'(pendant|תלוי)', 'pendant'),
    (r'(wall ?light|sconce|צמוד קיר|מנורת קיר)', 'wall_light'),
    (r'(ceiling ?light|light|lamp|^lt\b|ceil|נקודת מאור|גוף תאורה|תאורה)', 'ceiling_light'),
    (r'(motion|pir|גלאי תנועה)', 'motion'), (r'(fan|exhaust|מאוורר|וונטה)', 'fan'),
    (r'(smoke|עשן)', 'smart:SD'), (r'(camera|cctv|מצלמה)', 'smart:CAM'), (r'(access ?point|wifi|\bap\b)', 'smart:AP'),
    (r'(intercom|אינטרקום)', 'box:I'), (r'(shutter|תריס)', 'box:R'), (r'(hood|קולט)', 'box:H'),
    (r'(gas|גז)', 'box:G'), (r'(boiler|heater|דוד)', 'box:T'),
    (r'(thermostat|controller|ac.?ctrl|שלט מזגן)', 'ac_controller'), (r'(\bac\b|a/c|hvac|mazgan|מזגן|מיזוג)', 'ac_unit'),
    (r'(grille|diffuser|slot|תריס מיזוג|מפזר)', 'ac_slot'),
    (r'(door|דלת)', 'door_new'),
]
def guess(name):
    n = name.lower().replace('_', ' ').replace('-', ' ')
    for rx, key in GUESS:
        if re.search(rx, n): return key
    return ''

KNOWN = None
def known_layers():
    """Every layer name the tool already reads or shows, as it is."""
    global KNOWN
    if KNOWN is None:
        import os, re as _re
        from standard import PAGE_LAYERS, BASE_LAYERS
        src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'measure.py'), encoding='utf-8').read()
        KNOWN = set(_re.findall(r"'((?:Elec|Ceiling|Plumbing|New|Floor|Balcony|Old)[^']*)'", src)) | set(BASE_LAYERS) | ROLE_NAMES
        for v in PAGE_LAYERS.values(): KNOWN |= set(v)
    return KNOWN

def guess_layer(name):
    n = name.lower()
    if re.search(r'(dim|text|txt|note|hatch|access|tag|anno|מידות|טקסט)', n): return ''
    for rx, role in [(r'(ceiling|clng|clg|תקר|gyps|גבס)', 'Ceiling - gypsum'), (r'\bled\b|לד', 'Elec - LED'),
                     (r'(room|area|חדר|space)', 'Rooms'), (r'^(a-)?walls?$|^קירות$', 'walls')]:
        if re.search(rx, n): return role
    return ''

# ------------------------------------------------------------------ pictures of the symbols
def _paths(entities, depth=0):
    """Flatten a block's drawing to lists of points, plus its texts."""
    from ezdxf import path as P
    lines, texts = [], []
    for e in entities:
        t = e.dxftype()
        try:
            if t == 'INSERT' and depth < 3:
                l2, t2 = _paths(list(e.virtual_entities()), depth + 1); lines += l2; texts += t2
            elif t in ('TEXT', 'MTEXT', 'ATTDEF'):
                s = e.plain_text() if t == 'MTEXT' else e.dxf.get('text', '') if t == 'TEXT' else e.dxf.get('tag', '')
                ins = e.dxf.insert; h = e.dxf.get('char_height', 1) if t == 'MTEXT' else e.dxf.get('height', 1)
                texts.append((s.strip()[:6], ins.x, ins.y, h))
            elif t == 'HATCH':
                for p in P.from_hatch(e): lines.append([(v.x, v.y) for v in p.flattening(0.05)])
            elif t in ('LINE', 'CIRCLE', 'ARC', 'ELLIPSE', 'LWPOLYLINE', 'POLYLINE', 'SPLINE', 'SOLID'):
                pts = [(v.x, v.y) for v in P.make_path(e).flattening(0.05)]
                if len(pts) > 1: lines.append(pts)
        except Exception:
            continue
    return lines, texts

def svg(block, size=44):
    lines, texts = _paths(list(block))
    xs = [x for l in lines for x, y in l] + [x for s, x, y, h in texts]
    ys = [y for l in lines for x, y in l] + [y for s, x, y, h in texts]
    if not xs: return ''
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    w = max(x1 - x0, y1 - y0, 1e-6); s = (size - 6) / w
    ox = 3 + ((size - 6) - (x1 - x0) * s) / 2; oy = 3 + ((size - 6) - (y1 - y0) * s) / 2
    X = lambda x: ox + (x - x0) * s; Y = lambda y: size - (oy + (y - y0) * s)
    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="%d" height="%d" aria-hidden="true">' % (size, size, size, size)]
    for l in lines:
        out.append('<polyline fill="none" stroke="currentColor" stroke-width="1.3" points="%s"/>' % ' '.join('%.1f,%.1f' % (X(x), Y(y)) for x, y in l))
    for t, x, y, h in texts:
        if t: out.append('<text x="%.1f" y="%.1f" font-size="%.1f" fill="currentColor" font-family="sans-serif">%s</text>' % (
            X(x), Y(y), max(6, min(16, h * s)), t.replace('&', '&amp;').replace('<', '&lt;')))
    out.append('</svg>')
    return ''.join(out)

# ------------------------------------------------------------------ scan
UNIT_NAMES = {1: 'in', 2: 'ft', 4: 'mm', 5: 'cm', 6: 'm'}

def scan(path):
    import ezdxf
    doc = ezdxf.readfile(path); m = doc.modelspace()
    counts, layers_of = Counter(), defaultdict(Counter)
    lay = defaultdict(Counter)
    for e in m:
        lay[e.dxf.layer][e.dxftype()] += 1
        if e.dxftype() == 'INSERT':
            counts[e.dxf.name] += 1; layers_of[e.dxf.name][e.dxf.layer] += 1
    blocks = []
    for name, n in counts.most_common():
        b = doc.blocks.get(name)
        if b is None or name.startswith('*') or b.block.is_xref: continue
        blocks.append(dict(name=name, count=n, layer=layers_of[name].most_common(1)[0][0], svg=svg(b), guess=guess(name)))
    known = known_layers(); have = set(lay)
    layers = []
    for k, v in sorted(lay.items(), key=lambda kv: kv[0].lower()):
        g = guess_layer(k) if k not in known else ''
        if g in have: g = ''          # the drawing already has that layer under the tool's name
        layers.append(dict(name=k, count=sum(v.values()), kinds=', '.join('%d %s' % (c, t.lower()) for t, c in v.most_common(3)),
                           standard=k in known, guess=g))
    # units: the file's own setting is often wrong, so judge by the size of the text first
    hs = sorted(e.dxf.height for e in m.query('TEXT') if e.dxf.height > 0)
    if hs:
        h = hs[len(hs) // 2]; units = 'm' if h < 1 else 'cm' if h < 60 else 'mm'
    else:
        units = UNIT_NAMES.get(doc.header.get('$INSUNITS', 0), '')
    return dict(blocks=blocks, layers=layers, units=units, choices=choices(),
                roles=[dict(key=k, label=l, hint=h) for k, l, h in LAYER_ROLES])

# ------------------------------------------------------------------ apply
SCALE = {'mm': 0.1, 'cm': 1.0, 'm': 100.0, 'in': 2.54, 'ft': 30.48}

def apply(F, M):
    """Run before counting. Returns nothing; counts the matched symbols into F.found."""
    if not M: return
    from ezdxf.math import Matrix44
    s = SCALE.get(M.get('units') or 'cm', 1.0)
    if abs(s - 1) > 1e-9:
        T = Matrix44.scale(s, s, s)
        for e in list(F.m):
            try: e.transform(T)
            except Exception: pass
    lm = {k: v for k, v in (M.get('layers') or {}).items() if v}
    for target in set(lm.values()):
        if target not in F.doc.layers: F.doc.layers.add(target)
    if lm:
        for e in F.m:
            t = lm.get(e.dxf.layer)
            if t: e.dxf.layer = t
    bm = {k: v for k, v in (M.get('blocks') or {}).items() if v}
    hts = []   # '+110' labels: on the outlet-height layer, or written into the symbol itself
    for t, p in F.texts('Elec - text'):
        mm = re.search(r'\+(\d{2,3})$', t)
        if mm: hts.append((int(mm.group(1)), p))
    for e in F.m.query('INSERT'):
        key = bm.get(e.dxf.name)
        if not key: continue
        p = (e.dxf.insert.x, e.dxf.insert.y)
        if key == 'outlet+45':
            own = [int(mm.group(1)) for a in e.attribs for mm in [re.search(r'\+?(\d{2,3})$', a.dxf.text.strip())] if mm]
            near = sorted((math.hypot(q[0] - p[0], q[1] - p[1]), h) for h, q in hts)
            if own: key = 'outlet+%d' % own[0]
            elif near and near[0][0] < 45: key = 'outlet+%d' % near[0][1]
        F.add(key, 1, p)
