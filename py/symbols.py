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
    (r'(socket|outlet|recep|plug|power|sheka|shka|שקע)', 'outlet+45'),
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
    (r'(door(?!\s*(bell|phone|entry|station))|דלת)', 'door_new'),
]
def guess(name):
    n = name.lower().replace('_', ' ').replace('-', ' ')
    for rx, key in GUESS:
        if re.search(rx, n): return key
    return ''

# ------------------------------------------------------------------ reading the drawing's own key (legend)
KEY_TITLE = re.compile(r'^\W*((electrical|electric|elec\.?|lighting|power|symbol)\s+)?(legend|key|symbols?|symbol legend)\W*$|מקרא|סימונים', re.I)

def _text_at(e):
    """(text, x, y of the middle of the line, height) for TEXT and MTEXT."""
    if e.dxftype() == 'MTEXT':
        h = e.dxf.get('char_height', 2.5) or 2.5; p = e.dxf.insert
        return e.plain_text().strip(), p.x, p.y - h / 2, h
    h = e.dxf.get('height', 2.5) or 2.5
    p = e.dxf.align_point if (e.dxf.get('halign', 0) or e.dxf.get('valign', 0)) and e.dxf.hasattr('align_point') else e.dxf.insert
    return (e.dxf.text or '').strip(), p.x, p.y + h / 2, h

def find_key(doc):
    """The drawing's key: {block name: label} from every "Legend" / "Key" / "מקרא" on the plan or on a sheet,
    pairing each symbol under the title with the text on its row (either side, so Hebrew keys work too).
    Also returns the handles of the key's sample symbols on the plan, which must not be counted."""
    labels, skip = {}, set()
    spaces = [doc.modelspace()] + [l for l in doc.layouts if not l.is_modelspace]
    for sp in spaces:
        texts = []
        for e in sp.query('TEXT MTEXT'):
            try: texts.append(_text_at(e))
            except Exception: pass
        titles = [t for t in texts if t[0] and KEY_TITLE.search(t[0])]
        if not titles: continue
        inserts = [e for e in sp.query('INSERT') if not e.dxf.name.startswith('*') and doc.blocks.get(e.dxf.name) is not None]
        rows = [t for t in texts if t[0] and not KEY_TITLE.search(t[0])]
        found = []
        for _, tx, ty, th in titles:
            # a key is a list running down from its title: stop at the first big empty gap
            last = ty
            for e in sorted(inserts, key=lambda e: -e.dxf.insert.y):
                x, y = e.dxf.insert.x, e.dxf.insert.y
                if not (ty - 80 * th < y < ty + th and abs(x - tx) < 40 * th): continue
                if last - y > 6 * th: break
                best = None
                for t, lx, ly, lh in rows:
                    if abs(ly - y) > max(lh, th) * 0.9: continue
                    w = len(t) * lh * 0.6               # about how wide the label is
                    gap = lx - x if lx >= x else (x - lx if abs(lx - x) < w else x - (lx + w))
                    if lx < x and abs(lx - x) >= w: gap = x - (lx + w)
                    if 0 <= gap < 25 * th and (best is None or gap < best[0]): best = (gap, t)
                if best and not re.search(r'[A-Za-z\u0590-\u05FF]{3,}', best[1]): best = None   # '+110' or 'k' is a note on the plan, not a key entry
                if best:
                    last = y; found.append((e, best[1], x, th))
        # the samples of a key stand in a column; a symbol off that column is on the plan, near a note
        cols = Counter(round(x / (2 * th)) for e, t, x, th in found)
        top = max(cols.values()) if cols else 0
        for e, t, x, th in found:
            c = round(x / (2 * th))
            n = cols[c] + cols.get(c - 1, 0) + cols.get(c + 1, 0)
            if n < max(2, top * 0.5) and top >= 3: continue
            labels.setdefault(e.dxf.name, t)
            if sp.is_modelspace: skip.add(e.dxf.handle)
    return labels, skip

def guess_label(label, chapter=5):
    """What a key's label means: one of the list's items, or else the label itself as a written-in item."""
    g = guess(label)
    if g.startswith('outlet'):
        mm = re.search(r'\+\s*(\d{2,3})', label)
        if mm and int(mm.group(1)) in OUTLET_HEIGHTS: g = 'outlet+%d' % int(mm.group(1))
    return g or 'custom:%d:%s' % (chapter, label.replace(':', ' ').strip()[:80])

# ------------------------------------------------------------------ guessing from the shape
TEXT_CODES = {
    'SD': 'smart:SD', 'SMK': 'smart:SD', 'HD': 'smart:HD', 'LS': 'smart:LS', 'GD': 'smart:GD', 'AP': 'smart:AP', 'WAP': 'smart:AP',
    'WIFI': 'smart:AP', 'CAM': 'smart:CAM', 'CCTV': 'smart:CAM', 'SL': 'smart:SL', 'DC': 'smart:DC', 'K': 'smart:K',
    'AC': 'ac_unit', 'M': 'motion', 'PIR': 'motion', 'F': 'fan', 'EF': 'fan', 'USB': 'usb', 'U': 'usb', 'WP': 'wp', 'W': 'wp',
    'GFI': 'wp', 'GFCI': 'wp', 'G': 'box:G', 'H': 'box:H', 'I': 'box:I', 'IC': 'box:I', 'T': 'box:T', 'R': 'box:R',
    'S': 'switch', 'SW': 'switch', '$': 'switch', 'S1': 'switch', 'S2': 'switch', 'S3': 'switch',
}

def _area(p):
    return sum(p[i][0] * p[i - 1][1] - p[i - 1][0] * p[i][1] for i in range(len(p))) / 2

def _parts(entities, depth=0):
    """Break a symbol into simple pieces: circles, arcs, lines, closed boxes, fills and short texts."""
    P = dict(circles=[], arcs=[], lines=[], boxes=[], fills=[], texts=[], area=0.0)
    for e in entities:
        t = e.dxftype()
        try:
            if t == 'INSERT' and depth < 3:
                sub = _parts(list(e.virtual_entities()), depth + 1)
                for k in P: P[k] += sub[k]
            elif t == 'CIRCLE': P['circles'].append(((e.dxf.center.x, e.dxf.center.y), e.dxf.radius))
            elif t == 'ARC':
                span = (e.dxf.end_angle - e.dxf.start_angle) % 360 or 360
                P['arcs'].append(((e.dxf.center.x, e.dxf.center.y), e.dxf.radius, span))
            elif t == 'LINE': P['lines'].append(((e.dxf.start.x, e.dxf.start.y), (e.dxf.end.x, e.dxf.end.y)))
            elif t in ('LWPOLYLINE', 'POLYLINE'):
                pts = [(p[0], p[1]) for p in (e.get_points() if t == 'LWPOLYLINE' else [v.dxf.location for v in e.vertices])]
                closed = e.closed or (len(pts) > 2 and math.hypot(pts[0][0] - pts[-1][0], pts[0][1] - pts[-1][1]) < 1e-6)
                if closed and len(pts) >= 3:
                    xs, ys = [x for x, y in pts], [y for x, y in pts]; P['boxes'].append((min(xs), min(ys), max(xs), max(ys)))
                else:
                    P['lines'] += list(zip(pts, pts[1:]))
            elif t in ('HATCH', 'SOLID'):
                from ezdxf import bbox
                b = bbox.extents([e]); P['fills'].append((b.extmin.x, b.extmin.y, b.extmax.x, b.extmax.y))
                if t == 'HATCH':     # how much of its box it really fills (holes taken off)
                    ar = sorted((abs(_area([(v[0], v[1]) for v in p.vertices])) for p in e.paths if hasattr(p, 'vertices') and len(p.vertices) > 2), reverse=True)
                    P['area'] += (ar[0] - sum(ar[1:])) if ar else (b.size.x * b.size.y)
                else: P['area'] += b.size.x * b.size.y
            elif t in ('TEXT', 'MTEXT'):
                txt = e.plain_text() if t == 'MTEXT' else e.dxf.text
                P['texts'].append(re.sub(r'[\s.\-]', '', txt).upper())
        except Exception:
            continue
    return P

def guess_shape(block, cm=1.0):
    """(item, reason) from what the symbol looks like; cm = size of one drawing unit in cm."""
    P = _parts(list(block))
    for t in P['texts']:
        if re.fullmatch(r'\+?\d+', t): continue          # a height like +110 is not a code
        if t in TEXT_CODES:
            k = TEXT_CODES[t]
            return k, 'the letters "%s" in it' % t
    C, A, L = P['circles'], P['arcs'], P['lines']
    if C:
        (c0, r0) = max(C, key=lambda c: c[1]); dia = 2 * r0 * cm
        rings = [c for c in C if math.hypot(c[0][0] - c0[0], c[0][1] - c0[1]) < r0 * 0.15]
        if len(rings) >= 3: return 'spot_wp', 'three rings'
        if len(rings) == 2: return 'spot', 'two rings'
        def through(l):
            (a, b) = l; dx, dy = b[0] - a[0], b[1] - a[1]; n = math.hypot(dx, dy) or 1
            dist = abs(dy * (c0[0] - a[0]) - dx * (c0[1] - a[1])) / n      # distance of the centre from the line
            return dist < r0 * 0.35 and n > r0 * 0.8
        cross = [l for l in L if through(l)]
        dirs = {round(math.degrees(math.atan2(l[1][1] - l[0][1], l[1][0] - l[0][0])) % 180 / 15) for l in cross}
        if len(cross) >= 2 and len(dirs) >= 2: return 'ceiling_light', 'a circle with a cross'
        filled = [f for f in P['fills'] if abs((f[0] + f[2]) / 2 - c0[0]) < r0 and abs((f[1] + f[3]) / 2 - c0[1]) < r0]
        if filled:
            fa = sum((f[2] - f[0]) * (f[3] - f[1]) for f in filled) / (4 * r0 * r0)
            if fa < 0.7: return 'outlet+45', 'a half-filled circle'
            return ('pendant', 'a large filled circle') if dia > 20 else ('own', 'a small filled circle')
        if cross or [l for l in L if math.hypot(l[0][0] - c0[0], l[0][1] - c0[1]) < r0 * 1.6]:
            return 'outlet+45', 'a circle with lines'
        return ('spot', 'a small plain circle') if dia <= 15 else ('ceiling_light', 'a plain circle')
    if A:
        c, r, span = max(A, key=lambda a: a[1])
        if r * cm >= 50: return 'door_new', 'a door swing'
        return 'wall_light', 'a half circle'
    if P['fills'] and not P['boxes']:
        F = P['fills']; x0, y0 = min(f[0] for f in F), min(f[1] for f in F); x1, y1 = max(f[2] for f in F), max(f[3] for f in F)
        w, h = (x1 - x0) * cm, (y1 - y0) * cm
        solid = P['area'] * cm * cm >= 0.6 * w * h and 0.6 <= (w / h if h else 9) <= 1.67   # a letter drawn as a shape fills its box only in part
        if max(w, h) <= 20 and solid: return 'switch', 'a small filled square'
    for b in P['boxes']:
        w, h = (b[2] - b[0]) * cm, (b[3] - b[1]) * cm
        lo, hi = sorted((w, h))
        if lo > 0 and hi / lo >= 4 and 30 <= hi <= 250: return 'ac_slot', 'a long thin box'
        if P['fills'] and hi <= 20: return 'switch', 'a filled square'
    return '', ''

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
            elif t in ('TEXT', 'MTEXT'):
                s = e.plain_text() if t == 'MTEXT' else e.dxf.get('text', '') if t == 'TEXT' else e.dxf.get('tag', '')
                ins = e.dxf.insert; h = e.dxf.get('char_height', 1) if t == 'MTEXT' else e.dxf.get('height', 1)
                texts.append((s.strip()[:6], ins.x, ins.y, h))
            elif t == 'HATCH':
                for p in P.from_hatch(e): lines.append(('fill', [(v.x, v.y) for v in p.flattening(0.05)]))
            elif t in ('LINE', 'CIRCLE', 'ARC', 'ELLIPSE', 'LWPOLYLINE', 'POLYLINE', 'SPLINE', 'SOLID'):
                pts = [(v.x, v.y) for v in P.make_path(e).flattening(0.05)]
                if len(pts) > 1: lines.append(pts)
        except Exception:
            continue
    return lines, texts

def svg(block, size=44):
    lines, texts = _paths(list(block))
    fills = [l[1] for l in lines if l and l[0] == 'fill']; lines = [l for l in lines if not (l and l[0] == 'fill')]
    xs = [x for l in lines + fills for x, y in l] + [x for s, x, y, h in texts]
    ys = [y for l in lines + fills for x, y in l] + [y for s, x, y, h in texts]
    if not xs: return ''
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    w = max(x1 - x0, y1 - y0, 1e-6); s = (size - 6) / w
    ox = 3 + ((size - 6) - (x1 - x0) * s) / 2; oy = 3 + ((size - 6) - (y1 - y0) * s) / 2
    X = lambda x: ox + (x - x0) * s; Y = lambda y: size - (oy + (y - y0) * s)
    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="%d" height="%d" aria-hidden="true">' % (size, size, size, size)]
    for l in fills:
        out.append('<polygon fill="currentColor" stroke="none" points="%s"/>' % ' '.join('%.1f,%.1f' % (X(x), Y(y)) for x, y in l))
    for l in lines:
        out.append('<polyline fill="none" stroke="currentColor" stroke-width="1.3" points="%s"/>' % ' '.join('%.1f,%.1f' % (X(x), Y(y)) for x, y in l))
    for t, x, y, h in texts:
        if t: out.append('<text x="%.1f" y="%.1f" font-size="%.1f" fill="currentColor" font-family="sans-serif">%s</text>' % (
            X(x), Y(y), max(6, min(16, h * s)), t.replace('&', '&amp;').replace('<', '&lt;')))
    out.append('</svg>')
    return ''.join(out)

# ------------------------------------------------------------------ scan
UNIT_NAMES = {1: 'in', 2: 'ft', 4: 'mm', 5: 'cm', 6: 'm'}

def _place(e):
    """[x, y, r]: the middle of what one placed symbol draws and half its size, so "Show on plan" can ring all of it
    (a symbol's own reference point is often a corner, or even off to one side)."""
    from ezdxf import bbox
    try:
        b = bbox.extents([e], fast=True)
        if b.has_data:
            c = b.center; return [round(c.x, 2), round(c.y, 2), round(max(b.size.x, b.size.y) / 2, 2)]
    except Exception: pass
    return [round(e.dxf.insert.x, 2), round(e.dxf.insert.y, 2), 0]

def scan(path):
    import ezdxf
    doc = ezdxf.readfile(path); m = doc.modelspace()
    counts, layers_of, pos_of = Counter(), defaultdict(Counter), defaultdict(list)
    lay = defaultdict(Counter)
    try: key, in_key = find_key(doc)
    except Exception: key, in_key = {}, set()
    for e in m:
        lay[e.dxf.layer][e.dxftype()] += 1
        if e.dxftype() == 'INSERT' and e.dxf.handle not in in_key:
            counts[e.dxf.name] += 1; layers_of[e.dxf.name][e.dxf.layer] += 1
            if len(pos_of[e.dxf.name]) < 500: pos_of[e.dxf.name].append(_place(e))
    # units: the file's own setting is often wrong, so judge by the size of the text first
    hs = sorted(e.dxf.height for e in m.query('TEXT') if e.dxf.height > 0)
    if hs:
        h = hs[len(hs) // 2]; units = 'm' if h < 1 else 'cm' if h < 60 else 'mm'
    else:
        units = UNIT_NAMES.get(doc.header.get('$INSUNITS', 0), '')
    cm = SCALE.get(units or 'cm', 1.0)
    # a drawing already drawn the studio way: suggest, but don't pre-select, or items would be counted twice
    studio = any(n for k, c in lay.items() if k.startswith(('Elec - ', 'Plumbing - ')) for n in c.values())
    if doc.header.custom_vars.has_tag('boq_source'): studio = False   # read from a PDF: its symbols are blocks now, nothing counted twice
    blocks = []
    for name, n in counts.most_common():
        b = doc.blocks.get(name)
        if b is None or name.startswith('*') or b.block.is_xref: continue
        g, why = guess(name), ''
        if name in key: g, why = guess_label(key[name]), 'from the drawing\'s key: "%s"' % key[name]
        elif g: why = 'from its name'
        else:
            g, w = guess_shape(b, cm)
            if g: why = 'from its shape: ' + w
            lg = guess(layers_of[name].most_common(1)[0][0])
            if lg.startswith('outlet') and (not g or g == 'wall_light'):
                g, why = lg, 'from its layer' + (' and shape: ' + w if w else '')   # a half circle on an outlet layer is a socket
        suggest = ''
        if studio and g: suggest, g = g, ''
        blocks.append(dict(name=name, count=n, layer=layers_of[name].most_common(1)[0][0], svg=svg(b), guess=g, why=why, suggest=suggest,
                           pos=pos_of[name][:500], key=key.get(name, '')))
    known = known_layers(); have = set(lay)
    layers = []
    for k, v in sorted(lay.items(), key=lambda kv: kv[0].lower()):
        g = guess_layer(k) if k not in known else ''
        if g in have: g = ''          # the drawing already has that layer under the tool's name
        layers.append(dict(name=k, count=sum(v.values()), kinds=', '.join('%d %s' % (c, t.lower()) for t, c in v.most_common(3)),
                           standard=k in known, guess=g))
    return dict(blocks=blocks, layers=layers, units=units, studio=studio, choices=choices(),
                key_samples=len(in_key),
                chapters=[[n, c[0]] for n, c in CHAPTERS.items()],
                roles=[dict(key=k, label=l, hint=h) for k, l, h in LAYER_ROLES])

# ------------------------------------------------------------------ apply
SCALE = {'mm': 0.1, 'cm': 1.0, 'm': 100.0, 'in': 2.54, 'ft': 30.48}

def apply(F, M):
    """Run before counting. Returns nothing; counts the matched symbols into F.found."""
    if not M: return
    try: in_key = find_key(F.doc)[1]
    except Exception: in_key = set()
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
    if F.doc.header.custom_vars.has_tag('boq_source'):     # read from a PDF: a '+110' next to a socket may be on any layer
        for e in F.m.query('TEXT'):
            mm = re.fullmatch(r'\+\s?(\d{2,3})', e.dxf.text.strip())
            if mm and 'Ceiling' not in e.dxf.layer and int(mm.group(1)) in OUTLET_HEIGHTS: hts.append((int(mm.group(1)), (e.dxf.insert.x, e.dxf.insert.y)))
    for e in F.m.query('INSERT'):
        if e.dxf.handle in in_key: continue          # a sample in the drawing's key, not a real one
        key = bm.get(e.dxf.name)
        if not key: continue
        p = (e.dxf.insert.x, e.dxf.insert.y)
        if key == 'outlet+45':
            own = [int(mm.group(1)) for a in e.attribs for mm in [re.search(r'\+?(\d{2,3})$', a.dxf.text.strip())] if mm]
            near = sorted((math.hypot(q[0] - p[0], q[1] - p[1]), h) for h, q in hts)
            if own: key = 'outlet+%d' % own[0]
            elif near and near[0][0] < 45: key = 'outlet+%d' % near[0][1]
        F.add(key, 1, p)

# ------------------------------------------------------------------ a picture of the whole plan, for "Show on plan"
def render_plan(path, max_px=3200):
    """PNG of the model space in grey, and the drawing area it covers (x0, y0, x1, y1), so the page can mark symbols on it.
    Lines and shapes only (no text or hatch patterns): about ten times faster than a full rendering, so big drawings work too."""
    import io, ezdxf
    import numpy as np
    from ezdxf import disassemble
    import matplotlib; matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.collections import LineCollection
    SKIP = {'TEXT', 'MTEXT', 'ATTRIB', 'ATTDEF', 'IMAGE', 'WIPEOUT', 'POINT', 'MLEADER', 'MULTILEADER'}
    doc = ezdxf.readfile(path); m = m_ = doc.modelspace()
    segs = []
    ents = (e for e in disassemble.recursive_decompose(m) if e.dxftype() not in SKIP)
    for p in disassemble.to_primitives(ents, max_flattening_distance=1):
        try:
            if p.is_empty: continue
            v = [(q.x, q.y) for q in p.vertices()]
        except Exception: continue
        if len(v) > 1: segs.append(v)
    if not segs: return b'', [0, 0, 1, 1]
    pts = np.concatenate([np.asarray(v, dtype=float) for v in segs])
    pts = pts[np.isfinite(pts).all(axis=1)]
    # frame the picture on where the drawing really is: a few stray objects far away would shrink the plan to a speck
    x0, y0 = pts.min(axis=0); x1, y1 = pts.max(axis=0)
    if len(pts) > 200:
        qx0, qy0 = np.percentile(pts, 1, axis=0); qx1, qy1 = np.percentile(pts, 99, axis=0)
        m = max(qx1 - qx0, qy1 - qy0, 1) * 0.15
        x0, y0, x1, y1 = max(x0, qx0 - m), max(y0, qy0 - m), min(x1, qx1 + m), min(y1, qy1 + m)
        sym = [(e.dxf.insert.x, e.dxf.insert.y) for e in m_.query('INSERT') if not e.dxf.name.startswith('*')]
        if sym:   # never leave a symbol off the picture, or its ring would sit on blank paper
            sx, sy = zip(*sym); x0, y0, x1, y1 = min(x0, min(sx)), min(y0, min(sy)), max(x1, max(sx)), max(y1, max(sy))
    pad = max(x1 - x0, y1 - y0, 1) * 0.02; x0 -= pad; y0 -= pad; x1 += pad; y1 += pad
    w, h = x1 - x0, y1 - y0
    W = max_px if w >= h else max(400, int(max_px * w / h)); H = max(400, int(W * h / w)) if w >= h else max_px
    dpi = 100
    fig = plt.figure(figsize=(W / dpi, H / dpi), dpi=dpi)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.add_collection(LineCollection(segs, colors='#8f9189', linewidths=0.55, antialiaseds=True))
    ax.set_xlim(x0, x1); ax.set_ylim(y0, y1); ax.set_aspect('auto'); ax.axis('off')
    b = io.BytesIO(); fig.savefig(b, format='png', dpi=dpi, facecolor='white'); plt.close(fig)
    return b.getvalue(), [float(x0), float(y0), float(x1), float(y1)]
