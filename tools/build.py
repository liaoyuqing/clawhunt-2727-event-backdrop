# -*- coding: utf-8 -*-
"""Generate every deliverable from the single geometry model in design.py.

Inputs : tokens/*.json, assets/fonts/*
Outputs: templates/**.svg (editable), templates/**.pdf (press/screen),
         build/layout/*.json (geometry manifest), evidence/*.png,
         proof/*.jpg (72 dpi raster baseline), examples/launch-open-day/*
"""
import os
import sys
import json
import math
import shutil

import fitz
import design as D
from pypdf import PdfReader, PdfWriter
from pypdf.generic import RectangleObject
from PIL import Image, ImageDraw, ImageFont

MMPT = D.MMPT
ROOT = D.ROOT
TPL = os.path.join(ROOT, 'templates')
BLD = os.path.join(ROOT, 'build')
EVD = os.path.join(ROOT, 'evidence')
PRF = os.path.join(ROOT, 'proof')
EXA = os.path.join(ROOT, 'examples', 'launch-open-day')
LOG = []

FONT_FILE = os.path.join(ROOT, 'assets', 'fonts', 'NotoSansSC-Regular.ttf')


def log(msg):
    LOG.append(msg)
    print(msg)


def dpi_px(mm_size):
    return int(math.ceil(mm_size / 25.4 * 72.0))


def spec_rows(name, W, H, bleed):
    tr_w = W * 0.1
    tr_h = H * 0.1
    return [
        ('文件', name),
        ('比例', '1:10'),
        ('成品尺寸（实际）', '%d × %d mm' % (W, H)),
        ('1:10 页面（成品）', '%d × %d mm' % (tr_w, tr_h)),
        ('出血', '每边 %d mm（1:10 为 %.0f mm）' % (bleed, bleed * 0.1)),
        ('含出血页面', '%d × %d mm' % (tr_w + bleed * 0.2, tr_h + bleed * 0.2)),
        ('色彩', 'CMYK 四色印刷'),
        ('栅格图像', '0 张（全矢量，无位图）'),
        ('72 dpi 像素需求', '%d × %d px' % (dpi_px(W), dpi_px(H))),
        ('底部 1/4 保护区', '0 - %d mm 无文字' % int(H * 0.25)),
    ]


def set_boxes(path, W, H, scale, bleed_mm):
    """Write TrimBox/BleedBox measured from the artwork geometry."""
    trim_w = W * scale * MMPT
    trim_h = H * scale * MMPT
    b = bleed_mm * scale * MMPT
    r = PdfReader(path)
    w = PdfWriter()
    for p in r.pages:
        w.add_page(p)
    p0 = w.pages[0]
    mb = p0.mediabox
    p0.trimbox = RectangleObject([b, b, b + trim_w, b + trim_h])
    p0.bleedbox = RectangleObject([0, 0, float(mb.width), float(mb.height)])
    tmp = path + '.tmp.pdf'
    with open(tmp, 'wb') as fh:
        w.write(fh)
    os.replace(tmp, path)


def write_print(sheet, base, meta):
    tokens = META['tokens']
    W, H = sheet.W, sheet.H
    scale = meta['scale']
    bleed = meta['bleed_mm']
    note = '1:10 · 实际 %d × %d mm · 出血 %d mm · CMYK · 仅制作说明，位于出血区' % (W, H, bleed)
    sheet.text('size-note', note, -bleed + 4, -bleed + 6, 3.6, 'paper', key=False,
               purpose='production note inside the bleed strip')
    svg = D.to_svg(sheet, scale, bleed * scale, tokens, meta, unit_label='mm')
    svg_path = base + '.svg'
    with open(svg_path, 'w', encoding='utf-8') as fh:
        fh.write(svg)
    spec = D.spec_page(dict(meta, spec_rows=spec_rows(os.path.basename(base) + '.pdf', W, H, bleed)))
    pdf_path = base + '.pdf'
    D.render_pdf([(sheet, scale * MMPT, bleed * scale * MMPT), (spec, MMPT, 0.0)], pdf_path,
                 tokens, cmyk=True)
    set_boxes(pdf_path, W, H, scale, bleed)
    write_layout(sheet, base + '.layout.json', meta)
    return svg_path, pdf_path


def write_screen(sheet, base, meta):
    tokens = META['tokens']
    W, H = sheet.W, sheet.H
    svg = D.to_svg(sheet, 1.0, 0.0, tokens, meta, unit_label='px')
    svg_path = base + '.svg'
    with open(svg_path, 'w', encoding='utf-8') as fh:
        fh.write(svg)
    pdf_path = base + '.pdf'
    D.render_pdf([(sheet, 0.75, 0.0)], pdf_path, tokens, cmyk=False)
    write_layout(sheet, base + '.layout.json', meta)
    png_path = base + '.png'
    doc = fitz.open(pdf_path)
    page = doc[0]
    zoom_x = float(W) / page.rect.width
    zoom_y = float(H) / page.rect.height
    pix = page.get_pixmap(matrix=fitz.Matrix(zoom_x, zoom_y), alpha=False)
    pix.save(png_path)
    doc.close()
    return svg_path, pdf_path, png_path


def write_layout(sheet, path, meta):
    data = sheet.layout(meta)
    with open(path, 'w', encoding='utf-8') as fh:
        json.dump(data, fh, ensure_ascii=False, indent=1)


def render_png(pdf_path, png_path, target_w, page=0, clip=None, zoom=None):
    doc = fitz.open(pdf_path)
    pg = doc[page]
    rect = pg.rect if clip is None else fitz.Rect(clip)
    if zoom is None:
        zoom = float(target_w) / rect.width
    pix = pg.get_pixmap(matrix=fitz.Matrix(zoom, zoom), clip=rect, alpha=False)
    pix.save(png_path)
    size = (pix.width, pix.height)
    doc.close()
    return size


def trim_clip(pdf_path, W, H, scale, bleed):
    doc = fitz.open(pdf_path)
    pg = doc[0]
    b = bleed * scale * MMPT
    r = fitz.Rect(b, b, b + W * scale * MMPT, b + H * scale * MMPT)
    out = (r.x0, r.y0, r.x1, r.y1)
    doc.close()
    return out


def annotate_quarter(pdf_path, png_path, W, H, scale, bleed, label):
    clip = trim_clip(pdf_path, W, H, scale, bleed)
    doc = fitz.open(pdf_path)
    pg = doc[0]
    rect = fitz.Rect(clip)
    zoom = 1200.0 / rect.width
    pix = pg.get_pixmap(matrix=fitz.Matrix(zoom, zoom), clip=rect, alpha=False)
    doc.close()
    img = Image.frombytes('RGB', (pix.width, pix.height), pix.samples)
    dr = ImageDraw.Draw(img, 'RGBA')
    band_h = int(round(img.height * 0.25))
    top = img.height - band_h
    dr.rectangle([0, top, img.width, img.height], fill=(228, 87, 46, 170))
    dr.line([0, top, img.width, top], fill=(255, 255, 255, 255), width=3)
    f = ImageFont.truetype(FONT_FILE, max(18, img.width // 46))
    dr.text((img.width // 34, top + img.height // 40), label, font=f, fill=(255, 255, 255, 255))
    dr.text((img.width // 34, top - max(46, f.size + 14)), '底部 1/4 保护区 = 0 - %d mm（实际）' % int(H * 0.25),
            font=f, fill=(255, 255, 255, 255))
    img.save(png_path)
    return (img.width, img.height, band_h)


def contact_sheet(items, path, cols=2, tile_w=560):
    tiles = []
    for img_path, title in items:
        im = Image.open(img_path).convert('RGB')
        h = int(im.height * tile_w / im.width)
        tiles.append((im.resize((tile_w, h), Image.LANCZOS), title))
    pad = 26
    lab = 34
    rows = int(math.ceil(len(tiles) / float(cols)))
    col_h = [0] * cols
    for i, (im, t) in enumerate(tiles):
        c = i % cols
        col_h[c] += im.height + lab + pad
    height = max(col_h) + pad
    width = cols * tile_w + (cols + 1) * pad
    canvas = Image.new('RGB', (width, height), (24, 26, 32))
    f = ImageFont.truetype(FONT_FILE, 20)
    y = [pad] * cols
    for i, (im, t) in enumerate(tiles):
        c = i % cols
        x = pad + c * (tile_w + pad)
        canvas.paste(im, (x, y[c]))
        ImageDraw.Draw(canvas).text((x, y[c] + im.height + 6), t, font=f, fill=(232, 220, 200))
        y[c] += im.height + lab + pad
    canvas.save(path)
    return canvas.size


def main():
    D.register_fonts()
    tokens = D.load_tokens()
    events = D.load_json('event-types.json')['types']
    sizes = D.load_json('sizes.json')
    META['tokens'] = tokens
    base_ev = events['public']

    produced = []
    previews = []

    # ---- print pieces (1:10) ----
    for item in sizes['print']:
        W, H = item['actual_mm']
        if item['kind'] == 'backdrop':
            sheet = D.backdrop(W, H, base_ev)
            sub = 'backdrop'
            meta = dict(artifact='templates/backdrop/%s_1to10' % item['id'], kind='print',
                        actual_mm=[W, H], scale=item['scale'], bleed_mm=item['bleed_mm'],
                        event='public', sponsor_slots=base_ev['sponsor_slots'],
                        title='%s 主背景板 1:10' % item['id'],
                        desc='1:10 实际尺寸 %d × %d mm；出血 %d mm 每边；CMYK；可编辑矢量源文件。' % (W, H, item['bleed_mm']),
                        scale_label='1:10')
        else:
            sheet = D.wall(base_ev)
            sub = 'signin-wall'
            meta = dict(artifact='templates/signin-wall/%s_1to10' % item['id'], kind='print',
                        actual_mm=[W, H], scale=item['scale'], bleed_mm=item['bleed_mm'],
                        event='public', sponsor_slots=base_ev['sponsor_slots'],
                        title='%s 签到墙 1:10' % item['id'],
                        desc='1:10 实际尺寸 %d × %d mm；出血 %d mm 每边；签名区 60%%，人像高度 1.2-1.8 m。' % (W, H, item['bleed_mm']),
                        scale_label='1:10')
        base = os.path.join(TPL, sub, '%s_1to10' % item['id'])
        svg_p, pdf_p = write_print(sheet, base, meta)
        produced.append((item['id'], base, meta))
        pv = os.path.join(EVD, 'preview-%s.png' % item['id'])
        render_png(pdf_p, pv, 1200)
        previews.append((pv, '%s 主背景板' % item['id'] if item['kind'] == 'backdrop' else '%s 签到墙' % item['id']))
        log('print  %-26s svg+pdf  %s' % (item['id'], os.path.basename(pdf_p)))

    # ---- screen pieces ----
    for item in sizes['screen']:
        W, H = item['px']
        sheet = D.screen(W, H, base_ev)
        meta = dict(artifact='templates/screen/%s' % item['id'], kind='screen', px=[W, H],
                    actual_mm=None, scale=1.0, bleed_mm=0, event='public',
                    sponsor_slots=base_ev['sponsor_slots'],
                    title='%s 大屏版' % item['id'],
                    desc='大屏 %d × %d px（%s），与主背景板同一视觉与同一色彩令牌。' % (W, H, item['ratio']),
                    scale_label='1:1')
        base = os.path.join(TPL, 'screen', item['id'])
        svg_p, pdf_p, png_p = write_screen(sheet, base, meta)
        produced.append((item['id'], base, meta))
        pv = os.path.join(EVD, 'preview-%s.png' % item['id'])
        shutil.copyfile(png_p, pv)
        previews.append((pv, '%s 大屏版 %s' % (item['id'], item['ratio'])))
        log('screen %-26s svg+pdf+png' % item['id'])

    # ---- activity type variants ----
    for key, ev in events.items():
        sheet = D.backdrop(4000, 2500, ev)
        meta = dict(artifact='templates/variants/backdrop-4000x2500_%s' % key, kind='print',
                    actual_mm=[4000, 2500], scale=0.1, bleed_mm=50, event=key,
                    sponsor_slots=ev['sponsor_slots'],
                    title='backdrop 4000x2500 %s' % key,
                    desc='活动类型差异样张 %s：%s；主背景板 4000 × 2500 mm，1:10，出血 50 mm。' % (key, ev['label']),
                    scale_label='1:10')
        base = os.path.join(TPL, 'variants', 'backdrop-4000x2500_%s' % key)
        write_print(sheet, base, meta)
        render_png(base + '.pdf', os.path.join(EVD, 'preview-variant-%s.png' % key), 1200)
        log('variant %-25s %s slots=%d' % (key, ev['label'], ev['sponsor_slots']))

    # ---- co-host slot sweep (0..4) ----
    sweep = []
    for n in range(0, 5):
        ev = dict(events['public'])
        ev['sponsor_slots'] = n
        sheet = D.backdrop(6000, 3000, ev)
        base = os.path.join(BLD, 'slots', 'backdrop-6000x3000_slots-%d' % n)
        svg = D.to_svg(sheet, 0.1, 5.0, tokens,
                       dict(artifact='build/slots/slots-%d' % n, title='slots %d' % n,
                            desc='合作方标识区数量 %d' % n, scale_label='1:10', actual_mm=[6000, 3000], bleed_mm=50),
                       unit_label='mm')
        with open(base + '.svg', 'w', encoding='utf-8') as fh:
            fh.write(svg)
        D.render_pdf([(sheet, 0.1 * MMPT, 5.0 * MMPT)], base + '.pdf', tokens, cmyk=True)
        set_boxes(base + '.pdf', 6000, 3000, 0.1, 50)
        write_layout(sheet, base + '.layout.json',
                     dict(artifact='build/slots/slots-%d' % n, kind='print', actual_mm=[6000, 3000],
                          scale=0.1, bleed_mm=50, event='public', sponsor_slots=n))
        sweep.append({'slots': n, 'file': 'build/slots/backdrop-6000x3000_slots-%d.pdf' % n})
        log('sweep  slots=%d -> %s' % (n, os.path.basename(base + '.pdf')))
    with open(os.path.join(BLD, 'slots-manifest.json'), 'w', encoding='utf-8') as fh:
        json.dump({'note': 'co-host slot row generated for 0..4 boxes by tools/build.py',
                   'variants': sweep}, fh, ensure_ascii=False, indent=1)

    # ---- bottom quarter annotations ----
    ann = []
    for item in sizes['print']:
        if item['kind'] != 'backdrop':
            continue
        W, H = item['actual_mm']
        pdf_p = os.path.join(TPL, 'backdrop', '%s_1to10.pdf' % item['id'])
        out = os.path.join(EVD, 'bottom-quarter-%s.png' % item['id'])
        size = annotate_quarter(pdf_p, out, W, H, 0.1, 50,
                                '底部 1/4 无关键信息 · %s' % item['id'])
        ann.append({'file': 'evidence/bottom-quarter-%s.png' % item['id'], 'px': size})
        log('annot  %-26s %dx%d band=%dpx' % (item['id'], size[0], size[1], size[2]))

    # ---- 72 dpi raster baseline for the smallest print size ----
    W, H = 3000, 2000
    src = os.path.join(TPL, 'backdrop', 'backdrop-3000x2000_1to10.pdf')
    clip = trim_clip(src, W, H, 0.1, 50)
    px_w = dpi_px(W)
    px_h = dpi_px(H)
    zoom = px_w / (clip[2] - clip[0])
    doc = fitz.open(src)
    pg = doc[0]
    pix = pg.get_pixmap(matrix=fitz.Matrix(zoom, zoom), clip=fitz.Rect(clip), alpha=False)
    doc.close()
    im = Image.frombytes('RGB', (pix.width, pix.height), pix.samples)
    jpg = os.path.join(PRF, 'backdrop-3000x2000_72dpi.jpg')
    im.save(jpg, quality=90, dpi=(pix.width / (W / 25.4), pix.height / (H / 25.4)), subsampling=0)
    dpi_w = pix.width / (W / 25.4)
    dpi_h = pix.height / (H / 25.4)
    log('proof  72dpi baseline %dx%d px -> %.3f x %.3f dpi at %d x %d mm' %
        (pix.width, pix.height, dpi_w, dpi_h, W, H))
    with open(os.path.join(BLD, 'proof.json'), 'w', encoding='utf-8') as fh:
        json.dump({'file': 'proof/backdrop-3000x2000_72dpi.jpg',
                   'px': [pix.width, pix.height], 'actual_mm': [W, H],
                   'dpi': [round(dpi_w, 3), round(dpi_h, 3)],
                   'required_px_at_72dpi': [dpi_px(W), dpi_px(H)]}, fh, ensure_ascii=False, indent=1)

    # ---- contact sheet + example set ----
    cs = os.path.join(EXA, 'contact-sheet.png')
    csize = contact_sheet(previews, cs, cols=2, tile_w=520)
    for item in sizes['print']:
        name = '%s_1to10.pdf' % item['id']
        sub = 'backdrop' if item['kind'] == 'backdrop' else 'signin-wall'
        shutil.copyfile(os.path.join(TPL, sub, name), os.path.join(EXA, name))
    for item in sizes['screen']:
        shutil.copyfile(os.path.join(TPL, 'screen', item['id'] + '.png'),
                        os.path.join(EXA, item['id'] + '.png'))
    log('example set -> examples/launch-open-day/ (%dx%d contact sheet)' % csize)

    manifest = {
        'generated_by': 'tools/build.py',
        'tokens': 'tokens/tokens.json',
        'event_types': 'tokens/event-types.json',
        'sizes': 'tokens/sizes.json',
        'print': [{'id': i['id'], 'actual_mm': i['actual_mm'], 'scale': 0.1, 'bleed_mm': 50}
                  for i in sizes['print']],
        'screen': [{'id': i['id'], 'px': i['px']} for i in sizes['screen']],
        'variants': list(events.keys()),
        'slot_sweep': [0, 1, 2, 3, 4],
        'artifacts': sorted(os.path.relpath(os.path.join(dp, f), ROOT).replace('\\', '/')
                            for dp, _, fs in os.walk(TPL) for f in fs),
        'annotations': ann,
        'contact_sheet': 'examples/launch-open-day/contact-sheet.png',
        'raster_proof': 'proof/backdrop-3000x2000_72dpi.jpg',
    }
    with open(os.path.join(BLD, 'build-manifest.json'), 'w', encoding='utf-8') as fh:
        json.dump(manifest, fh, ensure_ascii=False, indent=1)

    with open(os.path.join(BLD, 'build.log'), 'w', encoding='utf-8') as fh:
        fh.write('\n'.join(LOG) + '\n')
    log('files under templates/: %d' % len(manifest['artifacts']))


META = {}

if __name__ == '__main__':
    main()
