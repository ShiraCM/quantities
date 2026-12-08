"""Descriptions from the drawing: every counted item placed in its room, with heights and the drawing's own notes.
Two layouts: by room (each room, all trades) or by trade (each trade, room by room). English or Hebrew. Output: PDF bytes."""
import re
from shapely.geometry import Polygon, Point, LineString
from standard import CHAPTERS
from lang import tr, visual, ROOMS_HE

TEXT_LAYERS = {2: ['Demolition'], 3: ['Floor fill', 'New window', 'Plan notes'],
               4: ['Plumbing - drain', 'Plumbing - tags'], 5: ['Elec - text', 'Elec - notes'], 7: ['Elec - HVAC'], 9: ['Kitchen text']}
GENERAL = 'Whole apartment'
WALL_ITEMS = ('Double outlet', 'Outlet', 'Waterproof outlet', 'Wall light', 'Switch', 'Water heater', 'Intercom', 'Wall controller',
              'בית תקע', 'נקודת תאורת קיר', 'נקודת מפסק', 'מפסק', 'נקודת אינטרקום', 'שלט קיר')
HEB = re.compile(r'[֐-׿]')

def rooms(F):
    polys = [Polygon([(p[0], p[1]) for p in e.get_points()]) for e in F.q('Rooms', 'LWPOLYLINE') if e.closed]
    names = [(t, Point(p)) for t, p in F.texts('Rooms')]
    out = []
    for pg in polys:
        inside = [t for t, pt in names if pg.contains(pt)]
        if inside: out.append((inside[0], pg))
    return sorted(out, key=lambda r: r[1].area)          # small rooms first, so a bathroom inside a suite wins

def room_of(R, p, reach=60):
    pt = Point(p)
    for n, pg in R:
        if pg.contains(pt): return n
    best = min(R, key=lambda r: r[1].distance(pt), default=None)
    return best[0] if best and best[1].distance(pt) <= reach else GENERAL

def merged_texts(F, layer):
    """Join notes written over several lines (same left edge, one under the other) into one sentence."""
    ents = [e for e in F.q(layer, 'TEXT')]
    items = []
    for e in ents:
        t = e.dxf.text.replace('‫', '').replace('‬', '').strip()
        items.append([t, e.dxf.insert.x, e.dxf.insert.y, e.dxf.height or 5, (e.dxf.insert.x, e.dxf.insert.y)])
    items.sort(key=lambda i: (round(i[1]), -i[2]))
    out, used = [], set()
    for i, a in enumerate(items):
        if i in used: continue
        text, x, y, h, p = a; cur_y = y
        for j, b in enumerate(items):
            if j <= i or j in used: continue
            if abs(b[1] - x) < h * 3 and abs(b[3] - h) < 0.5 and 0 < cur_y - b[2] < h * 2.2:
                text += ' ' + b[0]; cur_y = b[2]; used.add(j)
        out.append((text, p))
    return out

def notes_in(F, R, chap):
    out = {}
    for L in TEXT_LAYERS.get(chap, []):
        for t, p in merged_texts(F, L):
            t = re.sub(r'\s+', ' ', t).strip()
            if len(t) < 5 or not re.search(r'[A-Za-z֐-׿]{3}', t): continue
            if re.fullmatch(r'[a-z ]+(\+\d+)?', t) or re.fullmatch(r'AC|VRF|C', t): continue
            if not HEB.search(t) and t.isupper(): t = t[0] + t[1:].lower()
            out.setdefault(room_of(R, p, reach=0), []).append(t)
    return out

def heights(F, lines):
    """'+NNN' labels go to the nearest wall-mounted electrical symbol (outlets, switches, wall lights, controllers)."""
    pts = [(l['no'], p) for l in lines.get(5, []) + lines.get(7, []) for p in l['pos']
           if l['unit'] in ('point', 'unit') and any(l['desc'].startswith(w) for w in WALL_ITEMS)]
    got = {}
    for t, p in F.texts('Elec - text') + F.texts('Elec - HVAC'):
        m = re.fullmatch(r'(?:[A-Za-z֐-׿][A-Za-z֐-׿ ]*)?\+(\d+)', t.strip())   # 's +110' = light s at +110
        if not m or not pts: continue
        no, q = min(pts, key=lambda a: (a[1][0] - p[0]) ** 2 + (a[1][1] - p[1]) ** 2)
        if ((q[0] - p[0]) ** 2 + (q[1] - p[1]) ** 2) ** .5 < 30: got.setdefault((no, q), int(m.group(1)))
    return got

def fmt(q): return '%g' % round(q, 2)

def _words(t): return re.findall(r'[\w\u0590-\u05FF"]+', t.lower())

def match_rooms(loc, names):
    """'Main bath, suite bath' -> ['Main bathroom', 'Suite bathroom']: for each comma part, the room whose every word
    appears in it (a word may be cut short: bath = bathroom), preferring the room with the most words."""
    out = []
    for part in re.split(r'[,;/]| and | ו', loc):
        pw = _words(part)
        best, score = [], 0
        for n in names:
            nw = _words(n) + _words(ROOMS_HE.get(n, ''))
            for words in (_words(n), _words(ROOMS_HE.get(n, ''))):
                if not words: continue
                ok = all(any(a == b or (len(a) >= 4 and b.startswith(a)) or (len(b) >= 4 and a.startswith(b)) for a in pw) for b in words)
                if ok and len(words) > score: best, score = [n], len(words)
                elif ok and len(words) == score and n not in best: best.append(n)
        if not best:   # 'Living room' -> 'Living and dining', 'laundry' -> 'Laundry and linen': the room's first word is enough
            best = [n for n in names if any(len(w[0]) >= 4 and w[0] not in ('room', 'main', 'חדר') and w[0] in pw for w in (_words(n), _words(ROOMS_HE.get(n, ''))) if w)]
        for n in best:
            if n not in out: out.append(n)
    return out

def collect(F, lines, lang='en'):
    T = lambda s: tr(s, lang)
    R = rooms(F) or [(GENERAL, Polygon([(-1e9, -1e9), (1e9, -1e9), (1e9, 1e9), (-1e9, 1e9)]))]
    H = heights(F, lines)
    order = [n for n, _ in sorted(R, key=lambda r: (-r[1].centroid.y // 400, r[1].centroid.x))] + [GENERAL]
    data = {}
    def put(room, chap, s): data.setdefault(room, {}).setdefault(chap, []).append(s)
    for chap, ls in lines.items():
        for l in ls:
            if l['src'] == 'Added':
                hit = match_rooms(l.get('loc') or '', [n for n, _ in R])
                q = '' if l['unit'] == 'LS' else ': %s %s' % (fmt(l['qty']), '' if l['unit'] == 'unit' else T(l['unit']))
                if len(hit) > 1 and q: q += T(' in all')
                s = l['desc'] + q.rstrip() + ('. ' + l['note'] if l['note'] else '')
                for n in hit or [GENERAL]: put(n, chap, s)
                continue
            if l['unit'] in ('m', 'm²') and not l['geom']: continue      # walls, floors: see the bill and plan 3
            if l['geom'] and l['unit'] in ('m', 'm²'):
                per = {}
                for g in l['geom']:
                    shp = Polygon(g) if l['unit'] == 'm²' else LineString(g)
                    left = shp
                    for n, pg in R:
                        part = left.intersection(pg)
                        v = part.area / 1e4 if l['unit'] == 'm²' else part.length / 100
                        if v > 0.05: per[n] = per.get(n, 0) + v
                        left = left.difference(pg)
                    rest = left.area / 1e4 if l['unit'] == 'm²' else left.length / 100
                    if rest > 0.05:
                        c = shp.centroid; n = room_of(R, (c.x, c.y)); per[n] = per.get(n, 0) + rest
                for n, v in per.items(): put(n, chap, '%s: %s %s' % (l['desc'], fmt(v), T(l['unit'])))
                continue
            per = {}
            for p in l['pos']: per.setdefault(room_of(R, p), []).append(H.get((l['no'], p)))
            for n, hs in per.items():
                hh = sorted({h for h in hs if h})
                extra = (T(' at ') + ', '.join('+%d' % h for h in hh)) if hh and '+' not in l['desc'] else ''
                put(n, chap, '%s: %d%s' % (l['desc'], len(hs), extra))
    for chap in TEXT_LAYERS:
        for n, ts in notes_in(F, R, chap).items():
            seen = []
            for t in ts:
                if t not in seen: seen.append(t)
            put(n, chap, T('On the drawing: ') + '; '.join(seen))
    return order, data

def write_pdf(F, lines, P, mode):
    from fpdf import FPDF
    from boq_core import _fonts, meta
    L = P.get('lang', 'en'); RTL = L == 'he'; T = lambda s: tr(s, L)
    def RN(n): return T(n) if n == GENERAL else (ROOMS_HE.get(n, n) if RTL else n)
    order, data = collect(F, lines, L)
    studio = P.get('studio') or ''
    AL = 'R' if RTL else 'L'
    class PDF(FPDF):
        def footer(self):
            self.set_y(-10); self.set_font('S', '', 7); self.set_text_color(120)
            t = '%s%s  ·  %s' % (studio + '  ·  ' if studio else '', P.get('title', ''), T('page %d of {nb}') % self.page_no())
            self.cell(0, 4, visual(self, t, 300) if RTL else t, align='L' if RTL else 'R')
    pdf = PDF(format='A4'); _fonts(pdf); pdf.alias_nb_pages(); pdf.set_margins(16, 14, 16); pdf.set_auto_page_break(True, 16)
    W = pdf.w - 32
    def para(t, size, style='', h=None, fill=False, indent=0, bullet=False):
        pdf.set_font('S', style, size); h = h or size * 0.5
        w = W - indent - (4 if bullet else 0)
        txt = visual(pdf, t, w - 1) if RTL else t
        x0 = 16 + (0 if RTL else indent)
        if bullet:
            if RTL: pdf.set_x(16 + W - indent - 4); pdf.cell(4, h, '·'); pdf.set_x(16)
            else: pdf.set_x(x0); pdf.cell(4, h, '·'); x0 += 4
        if not (bullet and RTL): pdf.set_x(x0)
        pdf.multi_cell(w, h, txt, align=AL, fill=fill, new_x='LMARGIN', new_y='NEXT')
    pdf.add_page()
    pdf.set_text_color(20); para(T('Room by room: every trade') if mode == 'room' else T('Trade by trade: room by room'), 18, 'B', 9)
    pdf.set_text_color(85); para(meta(P), 8.5, '', 4.5); pdf.ln(1)
    pdf.set_text_color(40)
    para(T('Made from the drawing: every symbol is placed in its room and counted; heights are in cm from the finished floor. '
           '"On the drawing" repeats the notes written on the plans. Lines added by hand are included. The drawings take priority; check on site.'), 8.5, 'I', 4.3)
    pdf.ln(3)
    def head(t, size, gap):
        if pdf.get_y() > 262: pdf.add_page()
        pdf.ln(gap); pdf.set_text_color(25); pdf.set_fill_color(231, 227, 220)
        para(t, size, 'B', size * 0.55, fill=size > 11); pdf.ln(0.8)
    def bullets(items):
        pdf.set_text_color(35)
        for s in items: para(s, 8.8, '', 4.4, indent=4, bullet=True)
    used = [r for r in order if r in data]
    if mode == 'room':
        for r in used:
            head(RN(r), 12.5, 4)
            for c, (ct, sheet) in CHAPTERS.items():
                if c in data[r]:
                    head('%s%s' % (T(ct), '' if sheet == '-' else ' (' + sheet.split(' (')[0] + ')'), 9.8, 1); bullets(data[r][c])
    else:
        for c, (ct, sheet) in CHAPTERS.items():
            rs = [r for r in used if c in data[r]]
            if not rs: continue
            head('%d. %s%s' % (c, T(ct), '' if sheet == '-' else T('  ·  sheet ') + sheet.split(' (')[0]), 12.5, 4)
            for r in rs:
                head(RN(r), 9.8, 1); bullets(data[r][c])
    return bytes(pdf.output())

def write_xlsx(F, lines, P, mode):
    """The same description as a spreadsheet: one row per item, filterable by room and trade."""
    import io
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from boq_core import meta
    L = P.get('lang', 'en'); RTL = L == 'he'; T = lambda s: tr(s, L)
    def RN(n): return T(n) if n == GENERAL else (ROOMS_HE.get(n, n) if RTL else n)
    order, data = collect(F, lines, L)
    wb = Workbook(); ws = wb.active
    title = T('Room by room: every trade') if mode == 'room' else T('Trade by trade: room by room')
    ws.title = (T('Room by room') if mode == 'room' else T('Trade by trade'))[:31]
    ws.sheet_view.rightToLeft = RTL; ws.sheet_view.showGridLines = False
    F_ = lambda c, b=False, s=10, col='000000', i=False: setattr(c, 'font', Font(name='Arial', bold=b, size=s, color=col, italic=i))
    ws['A1'] = title; F_(ws['A1'], True, 15)
    ws['A2'] = meta(P); F_(ws['A2'], col='555555')
    thin = Side(style='thin', color='C9C2B8'); BOX = Border(left=thin, right=thin, top=thin, bottom=thin)
    heads = [T('Room'), T('Trade'), T('Sheet ').strip(), T('Item')] if mode == 'room' else [T('Trade'), T('Sheet ').strip(), T('Room'), T('Item')]
    for i, h in enumerate(heads, 1):
        c = ws.cell(4, i, h); F_(c, True, 10, 'FFFFFF'); c.fill = PatternFill('solid', fgColor='2F3B45'); c.border = BOX
    r = 5; band = PatternFill('solid', fgColor='F4F1EC'); shade = False; last = None
    used = [x for x in order if x in data]
    rows = []
    if mode == 'room':
        for rm in used:
            for c, (ct, sheet) in CHAPTERS.items():
                for s in data[rm].get(c, []): rows.append((RN(rm), T(ct), sheet.split(' (')[0], s))
    else:
        for c, (ct, sheet) in CHAPTERS.items():
            for rm in used:
                for s in data[rm].get(c, []): rows.append((T(ct), sheet.split(' (')[0], RN(rm), s))
    for row in rows:
        if row[0] != last: shade = not shade; last = row[0]
        for i, v in enumerate(row, 1):
            c = ws.cell(r, i, v); F_(c, i == 1); c.border = BOX
            c.alignment = Alignment(wrap_text=True, vertical='top', horizontal='right' if RTL else 'left')
            if shade: c.fill = band
        r += 1
    widths = [22, 24, 12, 90] if mode == 'room' else [24, 12, 22, 90]
    for i, w in enumerate(widths): ws.column_dimensions['ABCD'[i]].width = w
    ws.auto_filter.ref = 'A4:D%d' % (r - 1); ws.freeze_panes = 'A5'
    ws.page_setup.orientation = 'landscape'; ws.page_setup.fitToWidth = 1; ws.page_setup.fitToHeight = 0; ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.print_title_rows = '4:4'
    b = io.BytesIO(); wb.save(b); return b.getvalue()
