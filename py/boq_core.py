"""Shared core: findings -> bill lines -> Excel bytes + PDF bytes. Used by the command line (generate.py)
and by the web page (runs in the browser with Pyodide). No Chrome, no files written here."""
import io, re, textwrap, os
from standard import CHAPTERS, RULES, PAGE_LAYERS, BASE_LAYERS
from lang import tr, visual, ROOMS_HE

def rnd(q): return round(q, 2) if abs(q - round(q)) > 1e-6 else int(round(q))

def build_lines(found, extras, P):
    """extras: list of dicts with chapter, description, location, unit, qty, notes"""
    WH = P.get('wall_height', 2.63); L = P.get('lang', 'en'); T = lambda x: tr(x, L)
    lines = {c: [] for c in CHAPTERS}; used = set()
    for key, chap, desc, unit, note in RULES:
        base = key.split('@')[0]
        if base.endswith('*'):
            keys = sorted([k for k in found if k.startswith(base[:-1]) and k not in used and k != 'outlet+45'],
                          key=lambda k: float(re.sub(r'[^\d.]', '', k) or 0))
        else:
            keys = [base] if base in found else []
        for k in keys:
            f = found[k]; used.add(k)
            if not f['qty']: continue        # nothing of it in this drawing (a wall layer with no wall fills, say)
            h = re.sub(r'^\D*', '', k)
            nt = T(note).format(len=rnd(found.get(k + '_len', {'qty': 0})['qty']), wh=WH)
            lines[chap].append(dict(desc=T(desc).format(h=h), unit=unit, qty=rnd(f['qty']), note=nt, src='Drawing',
                                    pos=f['pos'], geom=f.get('geom', []), count=len(f['pos'])))
    for k in sorted(found):   # items the designer wrote in themselves: 'custom:<chapter>:<what it is>'
        if not k.startswith('custom:'): continue
        try: _, c, d = k.split(':', 2); c = int(c)
        except ValueError: continue
        if c not in lines or not d.strip(): continue
        f = found[k]; used.add(k)
        lines[c].append(dict(desc=d.strip(), unit='unit', qty=rnd(f['qty']), note='', src='Drawing',
                             pos=f['pos'], geom=f.get('geom', []), count=len(f['pos'])))
    for r in extras:
        try: c = int(r.get('chapter') or 0); q = float(r.get('qty') or 0)
        except ValueError: continue
        if c in lines and (r.get('description') or '').strip():
            lines[c].append(dict(desc=r['description'].strip(), loc=r.get('location', ''), unit=r.get('unit', ''), qty=rnd(q),
                                 note=r.get('notes', ''), src='Added', pos=[], geom=[]))
    for c, ls in lines.items():
        for i, l in enumerate(ls, 1):
            l['no'] = '%d.%02d' % (c, i)
            if l['src'] == 'Drawing':
                l['loc'] = (T('%d places, ') % l['count'] if l['unit'] in ('point', 'unit', 'set', 'circuit') and l['count'] > 1 else '') + T('see plan %d') % c
    skip = {k for k in found if k.endswith('_len')} | {'window_removed', 'window_new'}
    unknown = [(k, f['qty'], f['pos']) for k, f in found.items() if k not in used and k not in skip]
    return lines, unknown

FOOT = ['Not included (priced separately once chosen): floor and wall tiles, sanitary ware and taps, appliances, light fittings, loose furniture and beds.',
        'The drawings take priority over this list. Contractors: tell us about anything you think is missing.']

def meta(P):
    return '%s  ·  %s  ·  %s %s  ·  %s' % (P.get('title', ''), P.get('client', ''), tr('drawings', P.get('lang', 'en')), P.get('drawings', ''), P.get('date', ''))

# ------------------------------------------------------------------ Excel
def write_xlsx(lines, unknown, P, dxfname):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.comments import Comment
    NIS = '"₪"#,##0;-"₪"#,##0;"-"'; QTY = '#,##0.##;-#,##0.##;"-"'
    thin = Side(style='thin', color='B7B7B7'); BOX = Border(left=thin, right=thin, top=thin, bottom=thin)
    INPUT = PatternFill('solid', fgColor='FFF2CC'); HEAD = PatternFill('solid', fgColor='2F3B45')
    CHAP = PatternFill('solid', fgColor='E7E3DC'); SUB = PatternFill('solid', fgColor='F4F1EC')
    L = P.get('lang', 'en'); T = lambda t: tr(t, L); BQ = T('Bill of quantities'); RTL = L == 'he'
    def f(c, bold=False, size=10, color='000000', italic=False): c.font = Font(name='Arial', bold=bold, size=size, color=color, italic=italic)
    wb = Workbook(); sm = wb.active; sm.title = T('Summary'); ws = wb.create_sheet(BQ)
    for s in (sm, ws): s.sheet_view.showGridLines = False; s.sheet_view.rightToLeft = RTL
    for k, v in {'A': 7, 'B': 58, 'C': 30, 'D': 8, 'E': 9, 'F': 13, 'G': 14, 'H': 38, 'I': 12}.items(): ws.column_dimensions[k].width = v
    ws['A1'] = BQ; f(ws['A1'], True, 16)
    ws['A2'] = meta(P); f(ws['A2'], color='555555')
    ws['A3'] = T('Fill in the yellow Unit price cells only (in ₪, before VAT). Totals and the Summary sheet update by themselves. '
                 '"From: Drawing" lines were counted from the drawing and are marked on the plans in the PDF; check them on site before pricing.')
    f(ws['A3'], size=9, italic=True); ws.merge_cells('A3:I3'); ws['A3'].alignment = Alignment(wrap_text=True, vertical='top'); ws.row_dimensions[3].height = 26
    ws['A4'] = T('Units: LS = lump sum, m = running metre, m² = square metre, point = wiring or plumbing point with its box.'); f(ws['A4'], size=9, italic=True)
    r = 6
    for i, h in enumerate(['No.', 'Description', 'Location', 'Unit', 'Qty', 'Unit price (₪)', 'Total (₪)', 'Notes', 'From']):
        c = ws.cell(r, i + 1, T(h)); f(c, True, 10, 'FFFFFF'); c.fill = HEAD; c.border = BOX
        c.alignment = Alignment(horizontal=('right' if RTL else 'left') if i in (1, 2, 7) else 'center', vertical='center')
    ws.freeze_panes = 'A7'; r += 1; subtot = []
    for n, (title, sheets) in CHAPTERS.items():
        if not lines[n]: continue
        for col in range(1, 10): ws.cell(r, col).fill = CHAP; ws.cell(r, col).border = BOX
        ws.cell(r, 1, n); ws.cell(r, 2, T(title)); ws.cell(r, 8, '' if sheets == '-' else T('Sheet ') + sheets)
        for col in (1, 2, 8): f(ws.cell(r, col), True, 11)
        ws.cell(r, 1).alignment = Alignment(horizontal='center'); r += 1; first = r
        for l in lines[n]:
            vals = [l['no'], l['desc'], l['loc'], T(l['unit']), l['qty'], None, '=E%d*F%d' % (r, r), l['note'], T(l['src'])]
            for col, v in enumerate(vals, 1):
                c = ws.cell(r, col, v); f(c); c.border = BOX
                c.alignment = Alignment(vertical='top', wrap_text=col in (2, 3, 8), horizontal='center' if col in (1, 4, 9) else None)
            ws.cell(r, 5).number_format = QTY; f(ws.cell(r, 5), color='0000FF')
            ws.cell(r, 6).fill = INPUT; ws.cell(r, 6).number_format = NIS; ws.cell(r, 7).number_format = NIS
            f(ws.cell(r, 9), size=9, color='555555'); r += 1
        for col in range(1, 10): ws.cell(r, col).fill = SUB; ws.cell(r, col).border = BOX
        ws.cell(r, 2, T('Subtotal: ') + T(title)); f(ws.cell(r, 2), True)
        c = ws.cell(r, 7, '=SUM(G%d:G%d)' % (first, r - 1)); f(c, True); c.number_format = NIS
        subtot.append((n, title, sheets, r)); r += 2
    for t in FOOT:
        ws.cell(r, 2, T(t)); f(ws.cell(r, 2), size=9, italic=True); ws.merge_cells(start_row=r, start_column=2, end_row=r, end_column=9); r += 1
    r += 1; ws.cell(r, 2, T('Example of a filled-in line (not part of the totals):')); f(ws.cell(r, 2), True, 9, '555555'); r += 1
    for col, v in enumerate(['x.xx', T('Gypsum ceiling +{h}').format(h=250), T('see plan 8'), T('m²'), 33.64, 150, '=E%d*F%d' % (r, r), T('Example only: 150 is not a real price')], 1):
        c = ws.cell(r, col, v); f(c, size=9, color='777777', italic=True)
    ws.cell(r, 6).number_format = NIS; ws.cell(r, 7).number_format = NIS
    ws.print_title_rows = '6:6'; ws.page_setup.orientation = 'landscape'; ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.page_setup.fitToWidth = 1; ws.page_setup.fitToHeight = 0; ws.sheet_properties.pageSetUpPr.fitToPage = True
    for k, v in {'A': 7, 'B': 40, 'C': 18, 'D': 18}.items(): sm.column_dimensions[k].width = v
    sm['A1'] = T('Bill of quantities: summary'); f(sm['A1'], True, 16)
    sm['A2'] = meta(P); f(sm['A2'], color='555555')
    sm['A3'] = (T('Prepared by %s.') % (P.get('studio') or T('the designer'))) + ' ' + T('Prices are filled in on the "Bill of quantities" sheet.'); f(sm['A3'], size=9, italic=True)
    r = 5
    for i, h in enumerate(['No.', 'Chapter', 'Drawing', 'Total (₪)']):
        c = sm.cell(r, i + 1, T(h) if h != 'Drawing' else T('Sheet ').strip()); f(c, True, 10, 'FFFFFF'); c.fill = HEAD; c.border = BOX
    r += 1; s0 = r
    for n, title, sheets, row in subtot:
        for col, v in enumerate([n, T(title), sheets, "='%s'!G%d" % (BQ, row)], 1):
            c = sm.cell(r, col, v); c.border = BOX; f(c, color='008000' if col == 4 else '000000')
        sm.cell(r, 4).number_format = NIS; r += 1
    s1 = r - 1
    def sline(label, formula, bold=False, fill=None):
        nonlocal r
        sm.cell(r, 2, label); c = sm.cell(r, 4, formula); c.number_format = NIS
        for col in range(1, 5):
            sm.cell(r, col).border = BOX
            if fill: sm.cell(r, col).fill = fill
        f(sm.cell(r, 2), bold); f(c, bold); r += 1; return r - 1
    tot = sline(T('Total before VAT'), '=SUM(D%d:D%d)' % (s0, s1), True, SUB)
    vr = r; sm.cell(r, 2, T('VAT rate')); c = sm.cell(r, 4, P.get('vat', 0.18)); c.number_format = '0%'; f(c, color='0000FF'); c.fill = INPUT
    f(sm.cell(r, 2)); [setattr(sm.cell(r, col), 'border', BOX) for col in range(1, 5)]
    c.comment = Comment('Israeli VAT, 18% since 1 Jan 2025. Change it here if the rate changes.', 'Bill of quantities'); r += 1
    vat = sline(T('VAT'), '=D%d*D%d' % (tot, vr)); sline(T('Total including VAT'), '=D%d+D%d' % (tot, vat), True, CHAP)
    ck = wb.create_sheet(T('Check')); ck.sheet_view.rightToLeft = RTL
    ck['A1'] = T('For the designer: how this list was made'); f(ck['A1'], True, 13)
    ck['A2'] = T('Counted from %s. Lines marked "Drawing" come from the symbols; "Added" lines were typed in by hand.') % dxfname; f(ck['A2'], size=9)
    ck['A4'] = T('Symbols on trade layers that no rule recognised (check these by hand):'); f(ck['A4'], True)
    rr = 5
    for k, q, pos in unknown or [('none', 0, [])]:
        ck.cell(rr, 1, k); ck.cell(rr, 2, q); ck.cell(rr, 3, '; '.join('%d,%d' % p for p in pos[:8])); rr += 1
    ck.column_dimensions['A'].width = 20; ck.column_dimensions['C'].width = 60
    wb.calculation.fullCalcOnLoad = True
    b = io.BytesIO(); wb.save(b); return b.getvalue()

# ------------------------------------------------------------------ plans (matplotlib -> PNG)
COL = ['#c0392b', '#1f6fb2', '#1e8449', '#8e44ad', '#d35400', '#117a65', '#b7950b', '#6c3483', '#2e4053', '#a04000']

def plan_images(F, lines, dpi=170, progress=None):
    import matplotlib; matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from ezdxf.addons.drawing import RenderContext, Frontend
    from ezdxf.addons.drawing.matplotlib import MatplotlibBackend
    from ezdxf.addons.drawing.config import Configuration, ColorPolicy, HatchPolicy, LineweightPolicy
    from ezdxf import bbox
    base_ents = [x for x in F.m if x.dxf.layer in ('walls', 'New walls')] or [x for x in F.m if x.dxf.layer in BASE_LAYERS]
    ext = bbox.extents(base_ents) if base_ents else bbox.extents(F.m)
    x0, y0, x1, y1 = ext.extmin.x - 40, ext.extmin.y - 40, ext.extmax.x + 40, ext.extmax.y + 40
    cfg = Configuration(color_policy=ColorPolicy.CUSTOM, custom_fg_color='#c8c8c8', hatch_policy=HatchPolicy.SHOW_OUTLINE,
                        lineweight_policy=LineweightPolicy.RELATIVE, lineweight_scaling=0.4)
    out = []
    for n, (title, sheets) in CHAPTERS.items():
        mark = [l for l in lines[n] if l['pos']]
        if not mark: continue
        if progress: progress('Drawing plan %d: %s' % (n, title))
        fig = plt.figure(figsize=(12.6, 8.9))
        ax = fig.add_axes([0, 0, 1, 1])
        show = set(BASE_LAYERS) | set(PAGE_LAYERS.get(n, []))
        Frontend(RenderContext(F.doc), MatplotlibBackend(ax), config=cfg).draw_layout(F.m, finalize=False, filter_func=lambda x: x.dxf.layer in show)
        for i, l in enumerate(mark):
            c = COL[i % len(COL)]; num = l['no'].split('.')[1].lstrip('0')
            for g in l['geom']:
                xs, ys = zip(*g); ax.plot(xs, ys, color=c, lw=2.2, alpha=0.75, solid_capstyle='round')
            for (px, py) in l['pos']:
                ax.plot(px, py, 'o', ms=11, mfc='white', mec=c, mew=1.4)
                ax.text(px, py, num, color=c, fontsize=6.5, ha='center', va='center', fontweight='bold')
        ax.set_xlim(x0, x1); ax.set_ylim(y0, y1); ax.set_aspect('equal', adjustable='datalim'); ax.axis('off')
        b = io.BytesIO(); fig.savefig(b, format='png', dpi=dpi); plt.close(fig)
        out.append((n, title, sheets, mark, b.getvalue()))
    return out

# ------------------------------------------------------------------ PDF (fpdf2)
def _fonts(pdf):
    import matplotlib
    p = os.path.join(matplotlib.get_data_path(), 'fonts', 'ttf')
    pdf.add_font('S', '', os.path.join(p, 'DejaVuSans.ttf')); pdf.add_font('S', 'B', os.path.join(p, 'DejaVuSans-Bold.ttf'))
    pdf.add_font('S', 'I', os.path.join(p, 'DejaVuSans-Oblique.ttf'))

def _hex(h): return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))

def write_pdf(lines, P, plans):
    from fpdf import FPDF
    from fpdf.fonts import FontFace
    L = P.get('lang', 'en'); RTL = L == 'he'; T = lambda t: tr(t, L)
    studio = P.get('studio') or ''
    def V(pdf, t, w):  # text as it should be drawn in a box w mm wide
        return visual(pdf, t, w) if RTL else t
    class PDF(FPDF):
        def footer(self):
            self.set_y(-9); self.set_font('S', '', 6.5); self.set_text_color(120)
            t = '%s%s  ·  %s  ·  %s' % (studio + '  ·  ' if studio else '', P.get('title', ''), T('Bill of quantities'), T('page %d of {nb}') % self.page_no())
            self.cell(0, 4, V(self, t, 400), align='L' if RTL else 'R')
    pdf = PDF(orientation='L', format='A4'); _fonts(pdf); pdf.set_auto_page_break(True, 13); pdf.set_margins(10, 10, 10)
    pdf.alias_nb_pages()
    AL = 'R' if RTL else 'L'
    def para(t, size, style='', h=5, w=0, color=30):
        pdf.set_font('S', style, size); pdf.set_text_color(color)
        ww = w or (pdf.w - pdf.l_margin - pdf.r_margin)
        if RTL and w: pdf.set_x(pdf.w - pdf.r_margin - w)
        pdf.multi_cell(ww, h, V(pdf, t, ww - 1), align=AL, new_x='LMARGIN', new_y='NEXT')
    pdf.add_page()
    para(T('Bill of quantities'), 17, 'B', 9, color=20)
    para(meta(P) + ('  ·  ' + studio if studio else ''), 8.5, '', 5, color=85); pdf.ln(1)
    para(T('"From: Drawing" lines were counted from the drawing and are marked on the plans at the back. Write the unit price (₪, before VAT) '
           'and the line total for each item. Check quantities on site before pricing. Units: LS = lump sum, m = running metre, '
           'm² = square metre, point = wiring or plumbing point with its box.'), 8.5, '', 4, w=200)
    pdf.ln(2)
    head = FontFace(emphasis='B', color=(255, 255, 255), fill_color=(47, 59, 69))
    chap = FontFace(emphasis='B', fill_color=(231, 227, 220), size_pt=8.6)
    sub = FontFace(emphasis='B', fill_color=(244, 241, 236))
    pdf.set_font('S', '', 7.4); pdf.set_draw_color(183)
    def q(v): return ('%g' % v) if isinstance(v, (int, float)) else ''
    W = [11, 80, 46, 11, 13, 23, 23, 50, 14]
    def order(cells): return list(reversed(cells)) if RTL else cells
    def row_cells(t, cells, style=None):
        """cells: list of (text, colspan); widths from W so Hebrew can be wrapped to its box."""
        row = t.row(); i = 0; out = []
        for text, span in cells:
            w = sum(W[i:i + span]) - 2.4; i += span
            out.append((V(pdf, text, w) if RTL else text, span))
        for text, span in order(out):
            row.cell(text, style=style, colspan=span)
    with pdf.table(col_widths=order(W), text_align=('RIGHT' if RTL else 'LEFT',) * 9, headings_style=head,
                   line_height=3.6, padding=1.1, repeat_headings=1) as t:
        pdf.set_font('S', 'B', 7.4)
        row_cells(t, [(T(h), 1) for h in ['No.', 'Description', 'Location', 'Unit', 'Qty', 'Unit price ₪', 'Total ₪', 'Notes', 'From']])
        pdf.set_font('S', '', 7.4)
        for n, (title, sheets) in CHAPTERS.items():
            if not lines[n]: continue
            row_cells(t, [(str(n), 1), (T(title), 4), ('' if sheets == '-' else T('Sheet ') + sheets, 4)], chap)
            for l in lines[n]:
                row_cells(t, [(l['no'], 1), (l['desc'], 1), (l['loc'], 1), (T(l['unit']), 1), (q(l['qty']), 1), ('', 1), ('', 1), (l['note'], 1), (T(l['src']), 1)])
            row_cells(t, [('', 1), (T('Subtotal: ') + T(title), 5), ('', 1), ('', 2)], sub)
    pdf.ln(2)
    for f in FOOT: para(T(f), 7.4, 'I', 4)
    # summary page
    pdf.add_page(); para(T('Summary'), 17, 'B', 9, color=20); para(meta(P), 8.5, '', 5, color=85); pdf.ln(3)
    pdf.set_font('S', '', 9)
    W = [12, 80, 36]
    with pdf.table(col_widths=order(W), width=128, align='RIGHT' if RTL else 'LEFT', text_align=('RIGHT' if RTL else 'LEFT',) * 3,
                   headings_style=head, line_height=5.5) as t:
        row_cells(t, [(T('No.'), 1), (T('Chapter'), 1), (T('Total ₪'), 1)])
        for n, (title, s) in CHAPTERS.items():
            if lines[n]: row_cells(t, [(str(n), 1), (T(title), 1), ('', 1)])
        for label, st in ((T('Total before VAT'), sub), (T('VAT %g%%') % (P.get('vat', 0.18) * 100), None), (T('Total including VAT'), sub)):
            row_cells(t, [('', 1), (label, 1), ('', 1)], st)
    pdf.ln(6); para(T('Contractor name: ______________________     Date: ____________     Signature: ______________________'), 8.5, 'I', 5)
    # plans: legend on the reading side
    for n, title, sheets, mark, png in plans:
        pdf.add_page(format='A3', orientation='L')
        pdf.set_xy(12, 10); para(T('Plan %d · %s: where each counted line is') % (n, T(title)), 16, 'B', 8, color=20)
        pdf.set_x(12); para(T('%s · %s · read with sheet %s. Each circle is one item; the number is its line in chapter %d.') % (P.get('title', ''), P.get('date', ''), sheets, n), 8.5, '', 5, color=85)
        lx, ix = (10, 94) if RTL else (334, 10)
        pdf.image(io.BytesIO(png), x=ix, y=26, w=320)
        y = 28
        pdf.set_xy(lx, y); pdf.set_text_color(20); pdf.set_font('S', 'B', 9.5); pdf.cell(84, 6, V(pdf, T('Lines on this plan'), 84), align=AL); y += 8
        for i, l in enumerate(mark):
            u = T(l['unit']) if RTL else (l['unit'] if l['unit'] in ('m', 'm²', 'LS') or l['qty'] == 1 else l['unit'] + 's')
            nx, tx = (lx + 73, lx) if RTL else (lx, lx + 11)
            pdf.set_xy(nx, y); pdf.set_text_color(*_hex(COL[i % len(COL)])); pdf.set_font('S', 'B', 7.6); pdf.cell(11, 3.6, l['no'], align=AL)
            pdf.set_text_color(30); pdf.set_font('S', '', 7.3); pdf.set_xy(tx, y)
            pdf.multi_cell(73, 3.6, V(pdf, '%s (%g %s)' % (l['desc'], l['qty'], u), 71), align=AL); y = pdf.get_y() + 1.6
    return bytes(pdf.output())

def run(dxf_path, extras, P, progress=None, plans=True):
    from measure import Finder
    if progress: progress('Reading the drawing')
    F = Finder(dxf_path, P.get('mapping')); found = F.run(P.get('wall_height', 2.63) * 100)
    lines, unknown = build_lines(found, extras, P)
    if progress: progress('Writing the Excel file')
    xlsx = write_xlsx(lines, unknown, P, os.path.basename(dxf_path))
    imgs = plan_images(F, lines, progress=progress) if plans else []
    if progress: progress('Writing the PDF')
    pdf = write_pdf(lines, P, imgs)
    desc = {}
    for mode in P.get('describe', []):
        import describe
        if progress: progress('Writing the description ' + ('by room' if mode == 'room' else 'by trade'))
        desc[mode] = {'pdf': describe.write_pdf(F, lines, P, mode), 'xlsx': describe.write_xlsx(F, lines, P, mode)}
    stats = dict(drawing=sum(1 for c in lines.values() for l in c if l['src'] == 'Drawing'),
                 added=sum(1 for c in lines.values() for l in c if l['src'] == 'Added'), unknown=[k for k, *_ in unknown])
    return xlsx, pdf, stats, desc
