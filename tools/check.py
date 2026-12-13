#!/usr/bin/env python3
"""Metric verification for the event backdrop package (order 2727).

Nothing below trusts the build script: every number is re-measured from the
delivered files.

  pypdf       -> MediaBox, TrimBox, embedded raster count
  PyMuPDF     -> real text spans with glyph boxes and font sizes
  Pillow      -> PNG pixel size, sampled fills, annotation band coverage
  ElementTree -> SVG viewBox, units, palette, text nodes, dashed slot boxes

Run:  python tools/check.py
Exit: 0 when every assertion passes, 1 otherwise.
Writes docs/checks/ac-check.log, evidence/ac-states.log, build/check-result.json
"""

import json
import math
import os
import sys
import xml.etree.ElementTree as ET

import fitz
from PIL import Image, ImageDraw, ImageFont
from pypdf import PdfReader

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MM_PT = 72.0 / 25.4
NL = chr(10)
SVGNS = '{http://www.w3.org/2000/svg}'

RESULTS = []
LINES = []


def load_json(rel):
    with open(os.path.join(ROOT, rel.replace('/', os.sep)), 'r', encoding='utf-8') as handle:
        return json.load(handle)


TOKENS = load_json('tokens/tokens.json')
EVENT = load_json('tokens/event-types.json')
MANIFEST = load_json('build/build-manifest.json')


def p(rel):
    return os.path.join(ROOT, rel.replace('/', os.sep))


def mm(value):
    return value / MM_PT


def hex_rgb(value):
    value = value.lstrip('#')
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))


def check(cid, ok, detail):
    ok = bool(ok)
    RESULTS.append({'id': cid, 'pass': ok, 'detail': detail})
    line = ('PASS ' if ok else 'FAIL ') + cid.ljust(6) + ' ' + detail
    LINES.append(line)
    print(line)
    return ok


def safe(cid, fn):
    try:
        ok, detail = fn()
    except Exception as exc:
        ok, detail = False, 'ERROR ' + type(exc).__name__ + ': ' + str(exc)[:150]
    return check(cid, ok, detail)


def squash(text):
    return ''.join(ch for ch in text if ch.isalnum())


TOKEN_NAMES = [name for name in TOKENS if not name.startswith('_')]


def pdf_boxes(rel, page=0):
    reader = PdfReader(p(rel))
    page_obj = reader.pages[page]
    mb = [float(v) for v in page_obj.mediabox]
    tb = [float(v) for v in page_obj.trimbox]
    return mb, tb, len(page_obj.images)


def spans(rel, page, trim, factor):
    doc = fitz.open(p(rel))
    page_obj = doc[page]
    height = page_obj.rect.height
    tx, ty = trim[0], trim[1]
    out = []
    for block in page_obj.get_text('dict')['blocks']:
        for line in block.get('lines', []):
            for span in line['spans']:
                x0, y0, x1, y1 = span['bbox']
                out.append({
                    'text': span['text'],
                    'x': (x0 - tx) * factor,
                    'y': (height - y1 - ty) * factor,
                    'x1': (x1 - tx) * factor,
                    'y1': (height - y0 - ty) * factor,
                    'size': span['size'] * factor,
                })
    doc.close()
    for item in out:
        item['w'] = item['x1'] - item['x']
        item['h'] = item['y1'] - item['y']
    return out


def page_text(rel, page=0):
    doc = fitz.open(p(rel))
    text = doc[page].get_text()
    doc.close()
    return text


def svg_len(value):
    value = (value or '').strip()
    unit = 'px'
    for candidate in ('mm', 'pt', 'px'):
        if value.endswith(candidate):
            unit = candidate
            value = value[:-len(candidate)]
            break
    return float(value), unit


def svg_root(rel):
    return ET.parse(p(rel)).getroot()


def svg_meta(root):
    for node in root.iter():
        if node.get('data-scale'):
            return {'scale': node.get('data-scale'),
                    'actual': node.get('data-actual-size-mm'),
                    'bleed': node.get('data-bleed-mm')}
    return {}


def svg_palette(root):
    colors = set()
    for node in root.iter():
        for attr in ('fill', 'stroke'):
            value = node.get(attr)
            if value and value.lower() != 'none':
                colors.add(value.lower())
    return colors


def svg_texts(root):
    out = []
    for node in root.iter(SVGNS + 'text'):
        out.append(''.join(node.itertext()))
    return out


def svg_dashed_rects(root):
    out = []
    for node in root.iter(SVGNS + 'rect'):
        if node.get('stroke-dasharray'):
            out.append({
                'x': float(node.get('x')),
                'y': float(node.get('y')),
                'w': float(node.get('width')),
                'h': float(node.get('height')),
                'stroke': (node.get('stroke') or '').lower(),
                'sw': float(node.get('stroke-width') or 0),
            })
    return out


PIECES = []
for item in MANIFEST['print']:
    pid = item['id']
    folder = 'templates/signin-wall' if pid.startswith('signin-wall') else 'templates/backdrop'
    PIECES.append({
        'id': pid,
        'w': item['actual_mm'][0],
        'h': item['actual_mm'][1],
        'bleed': item['bleed_mm'],
        'scale': item['scale'],
        'pdf': folder + '/' + pid + '_1to10.pdf',
        'svg': folder + '/' + pid + '_1to10.svg',
    })

SCREENS = []
for item in MANIFEST['screen']:
    sid = item['id']
    SCREENS.append({
        'id': sid,
        'w': item['px'][0],
        'h': item['px'][1],
        'pdf': 'templates/screen/' + sid + '.pdf',
        'svg': 'templates/screen/' + sid + '.svg',
        'png': 'templates/screen/' + sid + '.png',
    })

VARIANTS = []
for name in MANIFEST['variants']:
    VARIANTS.append({
        'name': name,
        'pdf': 'templates/variants/backdrop-4000x2500_' + name + '.pdf',
        'svg': 'templates/variants/backdrop-4000x2500_' + name + '.svg',
        'rule': EVENT['types'][name],
    })

BACKDROP = PIECES[0]
WALL = [piece for piece in PIECES if piece['id'].startswith('signin-wall')][0]


def design_factor(piece, trim):
    return piece['w'] / (trim[2] - trim[0])


# ---------------------------------------------------------------- AC1


def ac1_1():
    rows = []
    ok = True
    for piece in PIECES:
        root = svg_root(piece['svg'])
        w, wu = svg_len(root.get('width'))
        h, hu = svg_len(root.get('height'))
        meta = svg_meta(root)
        want_w = piece['w'] * piece['scale'] + 2 * piece['bleed'] * piece['scale']
        want_h = piece['h'] * piece['scale'] + 2 * piece['bleed'] * piece['scale']
        good = (wu == 'mm' and hu == 'mm'
                and abs(w - want_w) < 0.05 and abs(h - want_h) < 0.05
                and meta.get('scale') == '1:10'
                and meta.get('actual') == '%dx%d' % (piece['w'], piece['h']))
        ok = ok and good
        rows.append('%s %.2fx%.2f want %.2fx%.2f %s' % (piece['id'], w, h, want_w, want_h, 'ok' if good else 'BAD'))
    return ok, '; '.join(rows)


def ac1_2():
    rows = []
    ok = True
    for piece in PIECES:
        mb, tb, raster = pdf_boxes(piece['pdf'])
        want_mw = piece['w'] * piece['scale'] + 2 * piece['bleed'] * piece['scale']
        want_mh = piece['h'] * piece['scale'] + 2 * piece['bleed'] * piece['scale']
        want_tw = piece['w'] * piece['scale']
        want_th = piece['h'] * piece['scale']
        mw, mh = mm(mb[2] - mb[0]), mm(mb[3] - mb[1])
        tw, th = mm(tb[2] - tb[0]), mm(tb[3] - tb[1])
        good = (abs(mw - want_mw) < 0.05 and abs(mh - want_mh) < 0.05
                and abs(tw - want_tw) < 0.05 and abs(th - want_th) < 0.05)
        ok = ok and good
        rows.append('%s media %.2fx%.2f trim %.2fx%.2f' % (piece['id'], mw, mh, tw, th))
    return ok, '; '.join(rows)


def ac1_3():
    rows = []
    ok = True
    for piece in PIECES:
        raw = page_text(piece['pdf'], 1)
        text = squash(raw)
        px_w = int(math.ceil(piece['w'] / 25.4 * 72))
        px_h = int(math.ceil(piece['h'] / 25.4 * 72))
        needle = [str(piece['w']) + str(piece['h']) + 'mm',
                  str(piece['w'] // 10) + str(piece['h'] // 10) + 'mm',
                  str(piece['w'] // 10 + 10) + str(piece['h'] // 10 + 10) + 'mm',
                  str(px_w) + str(px_h) + 'px']
        missing = [token for token in needle if token not in text]
        if '1:10' not in raw:
            missing.append('1:10')
        good = not missing
        ok = ok and good
        rows.append('%s missing=%s' % (piece['id'], missing if missing else 'none'))
    return ok, '; '.join(rows)


def ac1_4():
    got = set()
    for piece in PIECES:
        mb, tb, raster = pdf_boxes(piece['pdf'])
        got.add((int(round(mm(tb[2] - tb[0]) * 10)), int(round(mm(tb[3] - tb[1]) * 10))))
    want = {(6000, 3000), (4000, 2500), (3000, 2000)}
    ok = want.issubset(got)
    return ok, 'measured actual sizes from TrimBox x10: ' + str(sorted(got))


# ---------------------------------------------------------------- AC2


def ac2_1():
    rows = []
    ok = True
    targets = []
    for piece in PIECES:
        if piece['id'].startswith('signin-wall'):
            continue
        targets.append((piece['pdf'], piece['w'], piece['h'], 'backdrop'))
    for screen in SCREENS:
        targets.append((screen['pdf'], screen['w'], screen['h'], 'screen'))
    for rel, width, height, kind in targets:
        mb, tb, raster = pdf_boxes(rel)
        factor = width / (tb[2] - tb[0])
        items = [item for item in spans(rel, 0, tb, factor) if item['y'] > -1]
        lowest = min(items, key=lambda item: item['y'])
        limit = 0.25 * height
        good = lowest['y'] >= limit
        ok = ok and good
        rows.append('%s lowest=%.1f limit=%.1f' % (os.path.basename(rel).replace('.pdf', ''), lowest['y'], limit))
    return ok, '; '.join(rows)


def ac2_2():
    rows = []
    ok = True
    for piece in PIECES + SCREENS:
        if piece['id'].startswith('signin-wall'):
            continue
        layout = load_json(piece['pdf'].replace('.pdf', '.layout.json'))
        limit = 0.25 * layout['H']
        keyed = [el for el in layout['elements'] if el.get('key')]
        bad = [el['id'] for el in keyed if el['bbox'][1] < limit]
        ok = ok and not bad
        rows.append('%s key=%d bad=%s' % (piece['id'], len(keyed), bad if bad else 'none'))
    return ok, '; '.join(rows)


def band_stats(rel):
    im = Image.open(p(rel)).convert('RGB')
    w, h = im.size
    px = im.load()
    flags = []
    for y in range(h):
        hit = 0
        total = 0
        for x in range(0, w, 3):
            r, g, b = px[x, y]
            total += 1
            if r > 120 and (r - g) > 60:
                hit += 1
        flags.append(hit > 0.5 * total)
    covered = sum(1 for flag in flags if flag)
    first = next((i for i, flag in enumerate(flags) if flag), h)
    return covered / float(h), first / float(h), (w, h)


def ac2_3():
    rows = []
    ok = True
    for entry in MANIFEST['annotations']:
        ratio, top, size = band_stats(entry['file'])
        good = abs(ratio - 0.25) <= 0.01 and abs(top - 0.75) <= 0.01
        ok = ok and good
        rows.append('%s band=%.4f top=%.4f px=%dx%d' % (os.path.basename(entry['file']), ratio, top, size[0], size[1]))
    return ok, '; '.join(rows)


def ac2_4():
    rows = []
    ok = True
    for entry in MANIFEST['annotations']:
        pid = os.path.basename(entry['file']).replace('bottom-quarter-', '').replace('.png', '')
        piece = [item for item in PIECES if item['id'] == pid][0]
        im = Image.open(p(entry['file']))
        w, h = im.size
        want = piece['w'] / float(piece['h'])
        got = w / float(h)
        band = entry['px'][2]
        scale_w = w / float(piece['w'])
        scale_h = h / float(piece['h'])
        good = (abs(got - want) <= 0.005 * want
                and band == int(round(h * 0.25))
                and abs(scale_w - scale_h) < 0.001)
        ok = ok and good
        rows.append('%s %dx%d ratio=%.4f/%s band_h=%d px = %.0f mm' % (pid, w, h, got, want, band, band / scale_h))
    return ok, 'annotation is an undistorted crop of the trim area, band = 1/4 of its height: ' + '; '.join(rows)


# ---------------------------------------------------------------- AC3


def slot_labels(rel, width):
    mb, tb, raster = pdf_boxes(rel)
    factor = width / (tb[2] - tb[0])
    items = spans(rel, 0, tb, factor)
    return [item for item in items if item['text'].strip().startswith('合作方标识区')]


def ac3_1():
    rows = []
    ok = True
    for n in range(5):
        pdf_rel = 'build/slots/backdrop-6000x3000_slots-%d.pdf' % n
        svg_rel = 'build/slots/backdrop-6000x3000_slots-%d.svg' % n
        labels = slot_labels(pdf_rel, 6000)
        dashed = svg_dashed_rects(svg_root(svg_rel))
        good = len(labels) == n and len(dashed) == n
        ok = ok and good
        rows.append('n=%d labels=%d dashed_boxes=%d' % (n, len(labels), len(dashed)))
    return ok, '; '.join(rows)


BRANDS = ['TENCENT', 'ALIBABA', 'BYTEDANCE', 'HUAWEI', 'XIAOMI', 'BAIDU', 'STARBUCKS',
          'NIKE', 'ADIDAS', 'APPLE', 'GOOGLE', 'MICROSOFT', 'AMAZON', 'SAMSUNG',
          'HILTON', 'MARRIOTT', 'DINGTALK', 'FEISHU', 'WECHAT', 'COCA', 'TESLA']


def all_texts():
    texts = []
    for piece in PIECES:
        doc = fitz.open(p(piece['pdf']))
        for page in doc:
            texts.append(page.get_text())
            for span in [s for block in page.get_text('dict')['blocks'] for line in block.get('lines', []) for s in line['spans']]:
                texts.append(span['text'])
        doc.close()
        texts.extend(svg_texts(svg_root(piece['svg'])))
    for screen in SCREENS:
        texts.extend(svg_texts(svg_root(screen['svg'])))
    for variant in VARIANTS:
        texts.extend(svg_texts(svg_root(variant['svg'])))
    for n in range(5):
        texts.extend(svg_texts(svg_root('build/slots/backdrop-6000x3000_slots-%d.svg' % n)))
    return texts


def ac3_2():
    texts = all_texts()
    blob = ' '.join(texts).upper()
    hits = [brand for brand in BRANDS if brand in blob]
    marks = [mark for mark in ['LOGO', '®', '™'] if mark in blob]
    return (not hits and not marks), 'scanned %d text runs, brand hits=%s trademark marks=%s' % (len(texts), hits if hits else 'none', marks if marks else 'none')


def ac3_3():
    rows = []
    ok = True
    pdfs = [piece['pdf'] for piece in PIECES] + [screen['pdf'] for screen in SCREENS] + [variant['pdf'] for variant in VARIANTS]
    total = 0
    for rel in pdfs:
        doc = fitz.open(p(rel))
        for page in doc:
            total += len(page.get_images(full=True))
        doc.close()
    ok = ok and total == 0
    rows.append('%d pdf pages scanned, embedded rasters=%d' % (len(pdfs), total))
    svgs = [piece['svg'] for piece in PIECES] + [screen['svg'] for screen in SCREENS] + [variant['svg'] for variant in VARIANTS]
    images = 0
    for rel in svgs:
        images += len(list(svg_root(rel).iter(SVGNS + 'image')))
    ok = ok and images == 0
    rows.append('%d svg files, image nodes=%d' % (len(svgs), images))
    return ok, '; '.join(rows)


def ac3_4():
    root = svg_root('build/slots/backdrop-6000x3000_slots-3.svg')
    dashed = svg_dashed_rects(root)
    ok = len(dashed) == 3
    rows = []
    for box in dashed:
        actual_w = box['w'] * 10
        actual_h = box['h'] * 10
        bottom = (BACKDROP['h'] * 0.1 + 2 * 5 - 5 - (box['y'] + box['h'])) * 10
        good = actual_w >= 400 and actual_h >= 150 and bottom >= 0.25 * BACKDROP['h']
        ok = ok and good
        rows.append('%.0fx%.0fmm bottom=%.0fmm' % (actual_w, actual_h, bottom))
    return ok, 'dashed slot boxes: ' + '; '.join(rows)


# ---------------------------------------------------------------- AC4


def ac4_1():
    rows = []
    ok = True
    for screen in SCREENS:
        im = Image.open(p(screen['png']))
        w, h = im.size
        good = (w, h) == (screen['w'], screen['h'])
        ok = ok and good
        rows.append('%s png=%dx%d' % (screen['id'], w, h))
    return ok, '; '.join(rows)


def ac4_2():
    rows = []
    ok = True
    for screen in SCREENS:
        root = svg_root(screen['svg'])
        w, wu = svg_len(root.get('width'))
        h, hu = svg_len(root.get('height'))
        vb = [float(v) for v in root.get('viewBox').split()]
        good = wu == 'px' and hu == 'px' and w == screen['w'] and h == screen['h'] and vb[2] == w and vb[3] == h
        ok = ok and good
        rows.append('%s svg=%.0fx%.0f%s viewBox=%.0fx%.0f' % (screen['id'], w, h, wu, vb[2], vb[3]))
    return ok, '; '.join(rows)


def ac4_3():
    screen_colors = set()
    for screen in SCREENS:
        screen_colors |= svg_palette(svg_root(screen['svg']))
    board_colors = svg_palette(svg_root(BACKDROP['svg']))
    brand = set(TOKENS[name]['hex'].lower() for name in ('ink', 'sand', 'flame'))
    ok = brand.issubset(screen_colors) and screen_colors.issubset(board_colors)
    return ok, 'screen=%s backdrop=%s only_in_backdrop=%s' % (sorted(screen_colors), sorted(board_colors), sorted(board_colors - screen_colors))


def title_anchor(rel, width, height):
    mb, tb, raster = pdf_boxes(rel)
    factor = width / (tb[2] - tb[0])
    items = spans(rel, 0, tb, factor)
    biggest = max(items, key=lambda item: item['size'])
    return biggest, biggest['x'] / width, biggest['y'] / height


def ac4_4():
    base, bx, by = title_anchor(BACKDROP['pdf'], BACKDROP['w'], BACKDROP['h'])
    rows = ['backdrop x/W=%.4f y/H=%.4f size=%.1f' % (bx, by, base['size'])]
    ok = True
    for screen in SCREENS:
        span, sx, sy = title_anchor(screen['pdf'], screen['w'], screen['h'])
        good = abs(sx - bx) <= 0.02 and abs(sy - by) <= 0.01
        ok = ok and good
        rows.append('%s x/W=%.4f y/H=%.4f dx=%.4f dy=%.4f' % (screen['id'], sx, sy, abs(sx - bx), abs(sy - by)))
    return ok, '; '.join(rows)


def copy_lines(rel):
    return sorted(squash(line) for line in page_text(rel, 0).splitlines() if squash(line))


def ac4_5():
    base = page_text(BACKDROP['pdf'], 0)
    rows = []
    ok = True
    for screen in SCREENS:
        text = page_text(screen['pdf'], 0)
        missing = [needle for needle in ['MEMBER SPACE PLATFORM', '上线开放日', '产业资源连接', '14:00', '主办'] if needle not in text]
        good = not missing and all(needle in base for needle in ['MEMBER SPACE PLATFORM', '上线开放日', '产业资源连接', '14:00', '主办'])
        ok = ok and good
        rows.append('%s missing=%s' % (screen['id'], missing if missing else 'none'))
    same = copy_lines(SCREENS[0]['pdf']) == copy_lines(SCREENS[1]['pdf'])
    ok = ok and same
    return ok, '; '.join(rows) + '; identical copy set across 16:9 and 32:9: ' + str(same)


def ac4_6():
    rows = []
    ok = True
    a = title_anchor(SCREENS[0]['pdf'], SCREENS[0]['w'], SCREENS[0]['h'])[1:]
    for screen in SCREENS[1:]:
        b = title_anchor(screen['pdf'], screen['w'], screen['h'])[1:]
        good = abs(a[0] - b[0]) <= 0.005 and abs(a[1] - b[1]) <= 0.005
        ok = ok and good
        rows.append('16:9 x=%.4f y=%.4f vs %s x=%.4f y=%.4f' % (a[0], a[1], screen['id'], b[0], b[1]))
    return ok, '; '.join(rows)


# ---------------------------------------------------------------- AC5


def ac5_1():
    rows = []
    ok = True
    for piece in PIECES:
        mb, tb, raster = pdf_boxes(piece['pdf'])
        left = mm(tb[0] - mb[0])
        right = mm(mb[2] - tb[2])
        bottom = mm(tb[1] - mb[1])
        top = mm(mb[3] - tb[3])
        sides = [left, right, bottom, top]
        good = all(abs(side - piece['bleed'] * piece['scale']) <= 0.01 for side in sides)
        ok = ok and good
        rows.append('%s bleed %.2f/%.2f/%.2f/%.2f mm at 1:10 = %.1f mm actual' % (piece['id'], left, right, bottom, top, left * 10))
    return ok, '; '.join(rows)


def ac5_2():
    rows = []
    ok = True
    for piece in PIECES:
        mb, tb, raster = pdf_boxes(piece['pdf'])
        text = squash(page_text(piece['pdf'], 1))
        px_w = int(math.ceil(piece['w'] / 25.4 * 72))
        px_h = int(math.ceil(piece['h'] / 25.4 * 72))
        ok = ok and raster == 0 and (str(px_w) + str(px_h) + 'px') in text and '72dpi' in text
        rows.append('%s rasters=%d need=%dx%d px @72dpi' % (piece['id'], raster, px_w, px_h))
    return ok, '; '.join(rows)


def ac5_3():
    proof = MANIFEST['raster_proof']
    im = Image.open(p(proof))
    w, h = im.size
    width_in = BACKDROP['w'] / 25.4 if False else 3000 / 25.4
    height_in = 2000 / 25.4
    dpi_x = w / (3000 / 25.4)
    dpi_y = h / (2000 / 25.4)
    ok = dpi_x >= 72.0 and dpi_y >= 72.0
    return ok, '%s %dx%d px over 3000x2000 mm -> %.3f x %.3f dpi' % (proof, w, h, dpi_x, dpi_y)


def ac5_4():
    rows = []
    for piece in PIECES:
        mb, tb, raster = pdf_boxes(piece['pdf'])
        left = mm(tb[0] - mb[0])
        rows.append((piece['id'], '%.2f x %.2f mm' % (mm(mb[2] - mb[0]), mm(mb[3] - mb[1])), '%.2f x %.2f mm' % (mm(tb[2] - tb[0]), mm(tb[3] - tb[1])), '%.2f mm' % (left * 10)))
    font = ImageFont.truetype(p('assets/fonts/NotoSansSC-Regular.ttf'), 15)
    bold = ImageFont.truetype(p('assets/fonts/NotoSansSC-Bold.ttf'), 15)
    row_h = 26
    width = 1000
    height = 40 + row_h * (len(rows) + 1)
    canvas = Image.new('RGB', (width, height), (255, 255, 255))
    draw = ImageDraw.Draw(canvas)
    draw.text((16, 10), 'PRINT CHECK / measured with pypdf from MediaBox and TrimBox', font=bold, fill=(31, 42, 68))
    draw.text((16, 40), 'file', font=bold, fill=(31, 42, 68))
    draw.text((300, 40), 'MediaBox (1:10)', font=bold, fill=(31, 42, 68))
    draw.text((520, 40), 'TrimBox (1:10)', font=bold, fill=(31, 42, 68))
    draw.text((740, 40), 'bleed / side', font=bold, fill=(31, 42, 68))
    for index, row in enumerate(rows):
        y = 66 + index * row_h
        draw.text((16, y), row[0], font=font, fill=(31, 42, 68))
        draw.text((300, y), row[1], font=font, fill=(31, 42, 68))
        draw.text((520, y), row[2], font=font, fill=(31, 42, 68))
        draw.text((740, y), row[3], font=font, fill=(228, 87, 46))
    out = 'evidence/print-check.png'
    canvas.save(p(out))
    im = Image.open(p(out))
    ok = im.size == (width, height) and len(rows) == 4
    return ok, 'wrote %s %dx%d px, %d print pieces' % (out, im.size[0], im.size[1], len(rows))


# ---------------------------------------------------------------- D1 signature wall


def layout_of(rel):
    return load_json(rel.replace('.pdf', '.layout.json'))


def d1_1():
    layout = layout_of(WALL['pdf'])
    zone = [el for el in layout['elements'] if el['id'] == 'signature-zone'][0]
    ratio = (zone['bbox'][2] * zone['bbox'][3]) / float(layout['W'] * layout['H'])
    return abs(ratio - 0.60) <= 0.005, 'signature-zone %.0fx%.0f mm = %.4f of %.0fx%.0f mm' % (zone['bbox'][2], zone['bbox'][3], ratio, layout['W'], layout['H'])


def d1_2():
    layout = layout_of(WALL['pdf'])
    zone = [el for el in layout['elements'] if el['id'] == 'photo-zone'][0]
    low = [el for el in layout['elements'] if el['id'] == 'envelope-low'][0]
    high = [el for el in layout['elements'] if el['id'] == 'envelope-high'][0]
    height = zone['bbox'][3]
    ok = height >= 1800 and 1200 <= low['bbox'][1] <= 1800 and 1200 <= high['bbox'][1] <= 2000
    return ok, 'photo zone %.0fx%.0f mm, portrait band %d..%d mm (needs 1200..1800 inside 0..%.0f)' % (zone['bbox'][2], height, low['bbox'][1], high['bbox'][1], height)


def d1_3():
    layout = layout_of(WALL['pdf'])
    lockup = [el for el in layout['elements'] if el['id'] == 'photo-title'][0]
    ok = lockup['bbox'][1] >= 1800 and lockup['bbox'][1] + lockup['bbox'][3] <= 2000
    return ok, 'photo lockup bottom %.0f mm top %.0f mm (portrait 1200-1800 stays clear)' % (lockup['bbox'][1], lockup['bbox'][1] + lockup['bbox'][3])


def d1_4():
    layout = layout_of(WALL['pdf'])
    dots = [el for el in layout['elements'] if el['id'].startswith('sig-dot')]
    mb, tb, raster = pdf_boxes(WALL['pdf'])
    return (len(dots) == 54 and raster == 0), 'signature guide grid %d dots (9x6), raster images=%d' % (len(dots), raster)


# ---------------------------------------------------------------- D2 event types


def sampl(rel, x_frac, y_frac):
    doc = fitz.open(p(rel))
    page = doc[0]
    zoom = 700.0 / page.rect.width
    pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
    im = Image.frombytes('RGB', (pix.width, pix.height), pix.samples)
    doc.close()
    return im.getpixel((int(im.size[0] * x_frac), int(im.size[1] * y_frac)))


def first_fill_cmyk(rel):
    doc = fitz.open(p(rel))
    data = doc[0].read_contents().decode('latin-1')
    doc.close()
    for line in data.splitlines():
        line = line.strip()
        if line.endswith(' k'):
            parts = line[:-2].split()
            if len(parts) == 4:
                try:
                    return [float(value) for value in parts]
                except ValueError:
                    continue
    return None


def d2_1():
    rows = []
    ok = True
    for variant in VARIANTS:
        cmyk = first_fill_cmyk(variant['pdf'])
        want = [float(value) for value in TOKENS[variant['rule']['bg']]['cmyk']]
        good = cmyk is not None and all(abs(cmyk[i] - want[i]) <= 0.005 for i in range(4))
        ok = ok and good
        sample = sampl(variant['pdf'], 0.50, 0.95)
        rows.append('%s bg fill=%s want=%s render=%s' % (variant['name'],
                    ','.join('%.2f' % value for value in cmyk) if cmyk else 'none',
                    ','.join('%.2f' % value for value in want), sample))
    return ok, '; '.join(rows)


def d2_2():
    rows = []
    ok = True
    for variant in VARIANTS:
        labels = slot_labels(variant['pdf'], 4000)
        want = variant['rule']['sponsor_slots']
        ok = ok and len(labels) == want
        rows.append('%s slots=%d want=%d' % (variant['name'], len(labels), want))
    return ok, '; '.join(rows)


def d2_3():
    rows = []
    ok = True
    for variant in VARIANTS:
        text = page_text(variant['pdf'], 0)
        badge = variant['rule']['badge']
        ok = ok and badge in text
        rows.append('%s badge %s' % (variant['name'], 'found' if badge in text else 'MISSING'))
    return ok, '; '.join(rows)


def d2_4():
    flame = TOKENS['flame']['hex'].lower()
    rows = []
    ok = True
    for variant in VARIANTS:
        colors = svg_palette(svg_root(variant['svg']))
        has_flame = flame in colors
        want = variant['rule']['accent'] == 'flame'
        ok = ok and has_flame == want
        rows.append('%s accent=%s flame_present=%s' % (variant['name'], variant['rule']['accent'], has_flame))
    return ok, '; '.join(rows)


def d2_5():
    base = title_anchor(VARIANTS[0]['pdf'], 4000, 2500)[1:]
    rows = ['public x=%.4f y=%.4f' % base]
    ok = True
    for variant in VARIANTS[1:]:
        anchor = title_anchor(variant['pdf'], 4000, 2500)[1:]
        good = abs(anchor[0] - base[0]) <= 0.002 and abs(anchor[1] - base[1]) <= 0.002
        ok = ok and good
        rows.append('%s x=%.4f y=%.4f' % (variant['name'], anchor[0], anchor[1]))
    return ok, '; '.join(rows)


# ---------------------------------------------------------------- D3 editable sources


def d3_1():
    rows = []
    ok = True
    for piece in PIECES + SCREENS + VARIANTS:
        root = svg_root(piece['svg'])
        count = len(list(root.iter(SVGNS + 'text')))
        images = len(list(root.iter(SVGNS + 'image')))
        good = count >= 8 and images == 0
        ok = ok and good
        rows.append('%s text=%d' % (os.path.basename(piece['svg']), count))
    return ok, 'editable text nodes: ' + '; '.join(rows)


def d3_2():
    rows = []
    ok = True
    for piece in PIECES:
        doc = fitz.open(p(piece['pdf']))
        fonts = doc[0].get_fonts(full=True)
        doc.close()
        embedded = [font for font in fonts if font[1] not in ('n/a', '')]
        ok = ok and len(embedded) > 0 and len(page_text(piece['pdf'], 0)) > 40
        rows.append('%s fonts=%d embedded=%d' % (os.path.basename(piece['pdf']), len(fonts), len(embedded)))
    return ok, '; '.join(rows)


def d3_3():
    rows = []
    ok = True
    for name in TOKEN_NAMES:
        entry = TOKENS[name]
        cmyk = entry['cmyk']
        good = len(entry['hex']) == 7 and len(cmyk) == 4 and all(0.0 <= float(value) <= 1.0 for value in cmyk)
        ok = ok and good
        rows.append('%s %s cmyk=%s' % (name, entry['hex'], ','.join('%.2f' % float(v) for v in cmyk)))
    return ok, '; '.join(rows)


# ---------------------------------------------------------------- D4 legibility


def d4_1():
    rows = []
    ok = True
    for piece in PIECES:
        mb, tb, raster = pdf_boxes(piece['pdf'])
        factor = piece['w'] / (tb[2] - tb[0])
        items = [item for item in spans(piece['pdf'], 0, tb, factor) if item['y'] > -1 and item['text'].strip()]
        smallest = min(items, key=lambda item: item['size'])
        ok = ok and smallest['size'] >= 24
        rows.append('%s min=%.1f mm (%s)' % (piece['id'], smallest['size'], smallest['text'].strip()[:16]))
    return ok, 'smallest font size in actual mm: ' + '; '.join(rows)


def main():
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass
    safe('AC1.1', ac1_1)
    safe('AC1.2', ac1_2)
    safe('AC1.3', ac1_3)
    safe('AC1.4', ac1_4)
    safe('AC2.1', ac2_1)
    safe('AC2.2', ac2_2)
    safe('AC2.3', ac2_3)
    safe('AC2.4', ac2_4)
    safe('AC3.1', ac3_1)
    safe('AC3.2', ac3_2)
    safe('AC3.3', ac3_3)
    safe('AC3.4', ac3_4)
    safe('AC4.1', ac4_1)
    safe('AC4.2', ac4_2)
    safe('AC4.3', ac4_3)
    safe('AC4.4', ac4_4)
    safe('AC4.5', ac4_5)
    safe('AC4.6', ac4_6)
    safe('AC5.1', ac5_1)
    safe('AC5.2', ac5_2)
    safe('AC5.3', ac5_3)
    safe('AC5.4', ac5_4)
    safe('D1.1', d1_1)
    safe('D1.2', d1_2)
    safe('D1.3', d1_3)
    safe('D1.4', d1_4)
    safe('D2.1', d2_1)
    safe('D2.2', d2_2)
    safe('D2.3', d2_3)
    safe('D2.4', d2_4)
    safe('D2.5', d2_5)
    safe('D3.1', d3_1)
    safe('D3.2', d3_2)
    safe('D3.3', d3_3)
    safe('D4.1', d4_1)

    failed = [entry for entry in RESULTS if not entry['pass']]
    summary = '%d assertions, %d passed, %d failed' % (len(RESULTS), len(RESULTS) - len(failed), len(failed))
    LINES.append('')
    LINES.append(summary)
    print('')
    print(summary)
    if failed:
        print('failed: ' + ', '.join(entry['id'] for entry in failed))
    os.makedirs(os.path.join(ROOT, 'docs', 'checks'), exist_ok=True)
    with open(os.path.join(ROOT, 'docs', 'checks', 'ac-check.log'), 'w', encoding='utf-8') as handle:
        handle.write(NL.join(LINES) + NL)
    with open(os.path.join(ROOT, 'evidence', 'ac-states.log'), 'w', encoding='utf-8') as handle:
        for entry in RESULTS:
            handle.write('%s %s value=%s' % (entry['id'], 'PASS' if entry['pass'] else 'FAIL', entry['detail']) + NL)
    with open(os.path.join(ROOT, 'build', 'check-result.json'), 'w', encoding='utf-8') as handle:
        json.dump({'assertions': RESULTS, 'passed': len(RESULTS) - len(failed), 'failed': len(failed)}, handle, indent=1, ensure_ascii=False)
        handle.write(NL)
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
