# -*- coding: utf-8 -*-
"""One geometry model -> editable SVG source and print/screen PDF.

All layout numbers are expressed in *design units*: millimetres of the real
object for print pieces (authored at 1:10) and CSS pixels for screen pieces.
Every draw call records an element with a bounding box so build.py can emit a
layout manifest and check.py can assert against real geometry.
"""
import os
import json

from reportlab import rl_config
from reportlab.pdfgen import canvas as rlcanvas
from reportlab.lib.colors import CMYKColor, Color
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

MMPT = 72.0 / 25.4
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

FONT_R = 'NotoSansSC'
FONT_B = 'NotoSansSC-Bold'

COPY = {
    'kicker': 'MEMBER SPACE PLATFORM · 会员空间平台',
    'title': '上线开放日',
    'subtitle': '产业资源连接 · 会员生态共建',
    'date': '2026-01-16  14:00（示例日期，可替换）',
    'host': '主办 · 会员空间平台',
    'slot': '合作方标识区',
    'wall_title': '签到墙',
    'wall_sub': '上线开放日 · SIGN IN',
    'wall_hint': '请在此区域签名',
    'ruler_low': '人像高度下限 1.2 m',
    'ruler_high': '人像高度上限 1.8 m',
}

BLOCK_QUARTER = 0.25


def register_fonts():
    have = pdfmetrics.getRegisteredFontNames()
    if FONT_R not in have:
        pdfmetrics.registerFont(TTFont(FONT_R, os.path.join(ROOT, 'assets', 'fonts', 'NotoSansSC-Regular.ttf')))
    if FONT_B not in have:
        pdfmetrics.registerFont(TTFont(FONT_B, os.path.join(ROOT, 'assets', 'fonts', 'NotoSansSC-Bold.ttf')))


def load_tokens():
    with open(os.path.join(ROOT, 'tokens', 'tokens.json'), 'r', encoding='utf-8') as f:
        return json.load(f)


def load_json(name):
    with open(os.path.join(ROOT, 'tokens', name), 'r', encoding='utf-8') as f:
        return json.load(f)


def text_width(s, size, bold=False):
    return pdfmetrics.stringWidth(s, FONT_B if bold else FONT_R, size)


def text_bbox(s, x, base, size, bold=False):
    w = text_width(s, size, bold)
    return (x, base - 0.26 * size, w, 1.28 * size)


class Sheet(object):
    def __init__(self, W, H, unit='mm'):
        self.W = float(W)
        self.H = float(H)
        self.unit = unit
        self.ops = []
        self.els = []

    def _el(self, eid, bbox, key, text, purpose, kind):
        self.els.append({
            'id': eid,
            'bbox': [round(float(v), 3) for v in bbox],
            'key': bool(key),
            'text': text,
            'purpose': purpose,
            'kind': kind,
        })

    def rect(self, eid, x, y, w, h, fill=None, stroke=None, sw=0.0, r=0.0,
             dash=None, key=False, purpose=''):
        self.ops.append(dict(t='rect', x=x, y=y, w=w, h=h, fill=fill, stroke=stroke,
                             sw=sw, r=r, dash=dash))
        self._el(eid, (x, y, w, h), key, None, purpose, 'rect')

    def circle(self, eid, cx, cy, rad, fill=None, stroke=None, sw=0.0, key=False, purpose=''):
        self.ops.append(dict(t='circle', cx=cx, cy=cy, r=rad, fill=fill, stroke=stroke, sw=sw))
        self._el(eid, (cx - rad, cy - rad, 2 * rad, 2 * rad), key, None, purpose, 'circle')

    def line(self, eid, x1, y1, x2, y2, color, sw, dash=None, key=False, purpose=''):
        self.ops.append(dict(t='line', x1=x1, y1=y1, x2=x2, y2=y2, stroke=color, sw=sw, dash=dash))
        self._el(eid, (min(x1, x2), min(y1, y2), abs(x2 - x1), abs(y2 - y1)), key, None, purpose, 'line')

    def text(self, eid, s, x, base, size, fill, bold=False, align='left', key=True, purpose=''):
        w = text_width(s, size, bold)
        if align == 'center':
            x = x - w / 2.0
        elif align == 'right':
            x = x - w
        self.ops.append(dict(t='text', x=x, y=base, s=s, size=size, fill=fill, bold=bold))
        self._el(eid, text_bbox(s, x, base, size, bold), key, s, purpose, 'text')
        return w

    def layout(self, meta):
        return {
            'artifact': meta['artifact'],
            'kind': meta['kind'],
            'unit': self.unit,
            'W': self.W,
            'H': self.H,
            'actual_mm': meta.get('actual_mm'),
            'px': meta.get('px'),
            'scale': meta.get('scale'),
            'bleed_mm': meta.get('bleed_mm'),
            'event': meta.get('event'),
            'sponsor_slots': meta.get('sponsor_slots'),
            'elements': self.els,
        }


# ---------------------------------------------------------------- backdrop ---

def backdrop(W, H, ev):
    s = Sheet(W, H)
    M = 0.060 * W
    slots = ev['sponsor_slots']
    s.rect('bleed-bg', -50, -50, W + 100, H + 100, fill=ev['bg'], purpose='bleed background')
    s.rect('bg', 0, 0, W, H, fill=ev['bg'], purpose='trim background')
    # right hand decoration block
    s.rect('panel', 0.660 * W, 0.300 * H, 0.260 * W, 0.460 * H, fill=ev['panel'],
           r=0.020 * H, purpose='decorative panel')
    s.circle('panel-ring', 0.790 * W, 0.645 * H, 0.118 * H, stroke=ev['panel_ink'], sw=0.011 * H,
             purpose='decorative ring')
    s.circle('panel-dot', 0.790 * W, 0.645 * H, 0.070 * H, fill=ev['accent'],
             purpose='decorative accent dot')
    if ev['panel'] != ev['bg']:
        s.rect('panel-chip', 0.678 * W, 0.330 * H, 0.052 * W, 0.052 * H, fill=ev['panel_ink'],
               purpose='decorative chip')
    s.rect('panel-bar', 0.945 * W, 0.300 * H, 0.005 * W, 0.460 * H, fill=ev['accent'],
           purpose='decorative accent bar')
    s.rect('edge-band', 0, 0, W, 0.008 * H, fill=ev['sub'],
           purpose='decorative edge band at the trim edge')

    # mark
    ms = 0.055 * H
    mx, my = M, 0.775 * H
    if ev['mark'] == 'solid':
        s.rect('mark-1', mx, my, ms, ms, fill=ev['accent'], purpose='brand mark frame')
        s.rect('mark-2', mx + 0.18 * ms, my + 0.18 * ms, 0.64 * ms, 0.64 * ms, fill=ev['bg'],
               purpose='brand mark counter')
        s.rect('mark-3', mx + 0.34 * ms, my + 0.34 * ms, 0.32 * ms, 0.32 * ms, fill=ev['text'],
               purpose='brand mark core')
    elif ev['mark'] == 'hollow':
        s.rect('mark-1', mx, my, ms, ms, stroke=ev['text'], sw=0.09 * ms, purpose='brand mark frame')
        s.rect('mark-3', mx + 0.36 * ms, my + 0.36 * ms, 0.28 * ms, 0.28 * ms, fill=ev['accent'],
               purpose='brand mark core')
    else:
        s.rect('mark-1', mx, my, ms, ms, fill=ev['text'], purpose='brand mark frame')
        s.rect('mark-2', mx + 0.14 * ms, my + 0.14 * ms, 0.72 * ms, 0.72 * ms, fill=ev['bg'],
               purpose='brand mark counter')
        s.rect('mark-3', mx + 0.30 * ms, my + 0.30 * ms, 0.40 * ms, 0.40 * ms, stroke=ev['accent'],
               sw=0.08 * ms, purpose='brand mark core')

    s.text('kicker', COPY['kicker'], mx + 1.45 * ms, 0.795 * H, 0.018 * H, ev['sub'],
           purpose='kicker line')
    s.text('badge', ev['badge'], 0.955 * W, 0.795 * H, 0.018 * H, ev['text'], align='right',
           purpose='activity type badge')
    s.text('title', COPY['title'], M, 0.660 * H, 0.125 * H, ev['text'], bold=True,
           purpose='event name, replaceable')
    s.text('subtitle', COPY['subtitle'], M, 0.545 * H, 0.038 * H, ev['sub'],
           purpose='subtitle, replaceable')
    s.text('date', COPY['date'], M, 0.470 * H, 0.030 * H, ev['sub'],
           purpose='date line, replaceable')

    # co-host slot row (generated, 0..n boxes)
    bw = 0.100 * W
    gap = 0.018 * W
    for i in range(slots):
        x = M + i * (bw + gap)
        s.rect('slot-%02d' % (i + 1), x, 0.340 * H, bw, 0.070 * H, stroke=ev['text'],
               sw=0.0022 * W, dash=[0.012 * W, 0.008 * W], purpose='co-host slot box')
        s.text('slot-label-%02d' % (i + 1), '%s %02d' % (COPY['slot'], i + 1), x + bw / 2.0,
               0.340 * H + 0.026 * H, 0.012 * H, ev['text'], align='center',
               purpose='co-host slot label')

    s.rect('host-bullet', M, 0.3015 * H, 0.016 * H, 0.016 * H, fill=ev['accent'],
           purpose='organiser bullet')
    s.text('host', COPY['host'], M + 0.030 * H, 0.300 * H, 0.024 * H, ev['sub'],
           purpose='organiser line')

    return s


# -------------------------------------------------------------- sign-in wall ---

def wall(ev):
    W, H = 3000.0, 2000.0
    s = Sheet(W, H)
    s.rect('bleed-bg', -50, -50, W + 100, H + 100, fill=ev['bg'], purpose='bleed background')
    s.rect('bg', 0, 0, W, H, fill=ev['bg'], purpose='trim background')
    # signature zone: left 60 percent of the surface, full height
    s.rect('signature-zone', 0, 0, 1800, H, fill=ev['bg'], stroke=ev['text'], sw=4,
           purpose='signature area, 60 percent of surface')
    for gy in range(6):
        for gx in range(9):
            s.circle('sig-dot-%d-%d' % (gx, gy), 150 + gx * 190, 300 + gy * 230, 7,
                     fill=ev['sub'], purpose='signature grid reference dot')
    s.text('wall-title', COPY['wall_title'], 110, 1620, 240, ev['text'], bold=True, key=False,
           purpose='wall headline')
    s.text('wall-sub', COPY['wall_sub'], 118, 1500, 68, ev['text'], key=False,
           purpose='wall subtitle')
    s.text('wall-hint', COPY['wall_hint'], 118, 150, 46, ev['sub'], key=False,
           purpose='signature hint')
    # photo zone: right 40 percent
    s.rect('photo-zone', 1800, 0, 1200, H, fill=ev['panel'], purpose='photo capture zone')
    s.circle('photo-dot', 2400, 700, 250, fill=ev['accent'], purpose='decorative accent dot')
    s.rect('photo-bar', 1800, 0, 18, H, fill=ev['accent'], purpose='zone divider bar')
    s.circle('photo-ring', 2400, 700, 330, stroke=ev['panel_ink'], sw=18,
             purpose='decorative ring')
    s.text('photo-title', COPY['title'], 1866, 1888, 72, ev['panel_ink'], bold=True, key=False,
           purpose='photo backdrop lockup')
    s.text('photo-badge', ev['badge'], 2960, 1896, 32, ev['panel_ink'], align='right', key=False,
           purpose='activity type badge')
    # 1.2 - 1.8 m portrait envelope
    s.line('envelope-low', 1800, 1200, 3000, 1200, ev['accent'], 5, dash=[24, 14],
           purpose='portrait height lower bound')
    s.line('envelope-high', 1800, 1800, 3000, 1800, ev['accent'], 5, dash=[24, 14],
           purpose='portrait height upper bound')
    s.text('ruler-low', COPY['ruler_low'], 2960, 1120, 34, ev['panel_ink'], align='right', key=False,
           purpose='height ruler label')
    s.text('ruler-high', COPY['ruler_high'], 2960, 1804, 32, ev['panel_ink'], align='right', key=False,
           purpose='height ruler label')
    return s


# -------------------------------------------------------------------- screen ---

def screen(W, H, ev):
    s = Sheet(W, H, unit='px')
    M = 0.050 * W
    s.rect('bg', 0, 0, W, H, fill=ev['bg'], purpose='screen background')
    s.rect('panel', 0.700 * W, 0.340 * H, 0.220 * W, 0.440 * H, fill=ev['panel'],
           r=0.020 * H, purpose='decorative panel')
    s.circle('panel-ring', 0.810 * W, 0.580 * H, 0.118 * H, stroke=ev['panel_ink'], sw=0.011 * H,
             purpose='decorative ring')
    s.circle('panel-dot', 0.810 * W, 0.580 * H, 0.070 * H, fill=ev['accent'],
             purpose='decorative accent dot')
    if ev['panel'] != ev['bg']:
        s.rect('panel-chip', 0.715 * W, 0.365 * H, 0.030 * W, 0.052 * H, fill=ev['panel_ink'],
               purpose='decorative chip')
    s.rect('panel-bar', 0.960 * W, 0.340 * H, 0.004 * W, 0.440 * H, fill=ev['accent'],
           purpose='decorative accent bar')
    s.rect('edge-band', 0, 0, W, 0.008 * H, fill=ev['sub'],
           purpose='decorative edge band at the trim edge')
    ms = 0.055 * H
    mx, my = M, 0.775 * H
    if ev['mark'] == 'solid':
        s.rect('mark-1', mx, my, ms, ms, fill=ev['accent'], purpose='brand mark frame')
        s.rect('mark-2', mx + 0.18 * ms, my + 0.18 * ms, 0.64 * ms, 0.64 * ms, fill=ev['bg'],
               purpose='brand mark counter')
        s.rect('mark-3', mx + 0.34 * ms, my + 0.34 * ms, 0.32 * ms, 0.32 * ms, fill=ev['text'],
               purpose='brand mark core')
    elif ev['mark'] == 'hollow':
        s.rect('mark-1', mx, my, ms, ms, stroke=ev['text'], sw=0.09 * ms, purpose='brand mark frame')
        s.rect('mark-3', mx + 0.36 * ms, my + 0.36 * ms, 0.28 * ms, 0.28 * ms, fill=ev['accent'],
               purpose='brand mark core')
    else:
        s.rect('mark-1', mx, my, ms, ms, fill=ev['text'], purpose='brand mark frame')
        s.rect('mark-2', mx + 0.14 * ms, my + 0.14 * ms, 0.72 * ms, 0.72 * ms, fill=ev['bg'],
               purpose='brand mark counter')
        s.rect('mark-3', mx + 0.30 * ms, my + 0.30 * ms, 0.40 * ms, 0.40 * ms, stroke=ev['accent'],
               sw=0.08 * ms, purpose='brand mark core')
    s.text('kicker', COPY['kicker'], mx + 1.45 * ms, 0.795 * H, 0.018 * H, ev['sub'],
           purpose='kicker line')
    s.text('badge', ev['badge'], 0.955 * W, 0.795 * H, 0.018 * H, ev['text'], align='right',
           purpose='activity type badge')
    s.text('title', COPY['title'], M, 0.660 * H, 0.125 * H, ev['text'], bold=True,
           purpose='event name, replaceable')
    s.text('subtitle', COPY['subtitle'], M, 0.545 * H, 0.038 * H, ev['sub'],
           purpose='subtitle, replaceable')
    s.text('date', COPY['date'], M, 0.470 * H, 0.030 * H, ev['sub'],
           purpose='date line, replaceable')
    bw = 0.090 * W
    gap = 0.015 * W
    for i in range(ev['sponsor_slots']):
        x = M + i * (bw + gap)
        s.rect('slot-%02d' % (i + 1), x, 0.300 * H, bw, 0.062 * H, stroke=ev['text'],
               sw=2, dash=[14, 9], purpose='co-host slot box')
        s.text('slot-label-%02d' % (i + 1), '%s %02d' % (COPY['slot'], i + 1), x + bw / 2.0,
               0.300 * H + 0.022 * H, 0.012 * H, ev['text'], align='center',
               purpose='co-host slot label')
    s.text('host', COPY['host'], 0.955 * W, 0.270 * H, 0.024 * H, ev['sub'], align='right',
           purpose='organiser line')
    return s


# ----------------------------------------------------------------- spec page ---

def spec_page(meta):
    s = Sheet(210.0, 297.0)
    s.rect('spec-bg', 0, 0, 210, 297, fill='paper', purpose='spec sheet paper')
    s.rect('spec-bar', 15, 252, 180, 12, fill='ink', purpose='spec sheet header bar')
    s.rect('spec-accent', 15, 252, 42, 12, fill='flame', purpose='spec sheet accent')
    s.text('spec-title', '喷绘制作规格页', 15, 232, 13, 'ink', bold=True, key=False,
           purpose='spec sheet title')
    s.text('spec-sub', 'PRINT PRODUCTION SPEC / 比例 1:10', 15, 220, 6.2, 'ink', key=False,
           purpose='spec sheet subtitle')
    y = 203
    for label, value in meta['spec_rows']:
        s.text('row-%02d-l' % int(y), label, 15, y, 5.4, 'ink', purpose='spec row label')
        s.text('row-%02d-v' % int(y), value, 66, y, 5.4, 'ink', bold=True, purpose='spec row value')
        s.rect('row-%02d-rule' % int(y), 15, y - 2.6, 180, 0.18, fill='sand', purpose='spec row rule')
        y -= 9.2
    # dimension diagram
    bx, by, bw, bh = 15.0, 32.0, 120.0, 42.0
    s.rect('dim-box', bx, by, bw, bh, stroke='flame', sw=0.9, purpose='dimension diagram frame')
    s.text('dim-w', '%d mm' % meta['actual_mm'][0], bx + bw / 2.0, by - 7.0, 6.0, 'ink',
           align='center', key=False, purpose='width dimension')
    s.text('dim-h', '%d mm' % meta['actual_mm'][1], bx + bw / 2.0, by + bh / 2.0 - 2.2, 6.0,
           'ink', align='center', key=False, purpose='height dimension')
    s.text('dim-note', '1:10 · 出血 5 mm（实际 50 mm）/ 每边', bx + bw / 2.0, by - 15.0, 5.0,
           'ink', align='center', key=False, purpose='scale note')
    s.text('spec-foot-1', '色彩 CMYK · 全矢量无位图 · 实际尺寸下等效分辨率不受限（满足 >= 72 dpi）',
           15, 18, 4.8, 'ink', key=False, purpose='spec footer')
    s.text('spec-foot-2', '字体 Noto Sans SC（SIL OFL 1.1）· 底部 1/4 保护区 0 - %d mm 无文字' %
           int(meta['actual_mm'][1] * 0.25), 15, 12, 4.8, 'ink', key=False, purpose='spec footer')
    s.text('spec-scale-big', '1:10', 195, 226, 22, 'sand', align='right', key=False,
           purpose='scale stamp')
    return s


# ------------------------------------------------------------------ renderers ---

def _hex(tokens, key):
    return tokens[key]['hex']


def esc(s):
    return (s.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;'))


def to_svg(sh, k, bleed_units, tokens, meta, unit_label='mm'):
    """k = design units -> viewBox units. bleed_units in viewBox units."""
    vw = sh.W * k + 2 * bleed_units
    vh = sh.H * k + 2 * bleed_units
    ox = bleed_units
    oy = sh.H * k + bleed_units

    out = []
    out.append('<?xml version="1.0" encoding="UTF-8"?>')
    out.append('<svg xmlns="http://www.w3.org/2000/svg" version="1.1" width="%.3f%s" height="%.3f%s" viewBox="0 0 %.3f %.3f">' %
               (vw, unit_label, vh, unit_label, vw, vh))
    out.append('  <title>%s</title>' % esc(meta['title']))
    out.append('  <desc>%s</desc>' % esc(meta['desc']))
    am = meta.get('actual_mm') or [int(sh.W), int(sh.H)]
    out.append('  <g id="artwork" data-scale="%s" data-actual-size-mm="%sx%s" data-bleed-mm="%s">' %
               (meta['scale_label'], am[0], am[1], meta['bleed_mm']))

    def X(x):
        return x * k + ox

    def Y(y):
        return oy - y * k

    for op in sh.ops:
        if op['t'] == 'rect':
            fill = _hex(tokens, op['fill']) if op['fill'] else 'none'
            stroke = _hex(tokens, op['stroke']) if op['stroke'] else 'none'
            attrs = 'x="%.3f" y="%.3f" width="%.3f" height="%.3f" fill="%s"' % (
                X(op['x']), Y(op['y'] + op['h']), op['w'] * k, op['h'] * k, fill)
            if op['r']:
                attrs += ' rx="%.3f"' % (op['r'] * k)
            if op['stroke']:
                attrs += ' stroke="%s" stroke-width="%.3f"' % (stroke, op['sw'] * k)
                if op['dash']:
                    attrs += ' stroke-dasharray="%.2f %.2f"' % (op['dash'][0] * k, op['dash'][1] * k)
            out.append('    <rect %s />' % attrs)
        elif op['t'] == 'circle':
            fill = _hex(tokens, op['fill']) if op['fill'] else 'none'
            attrs = 'cx="%.3f" cy="%.3f" r="%.3f" fill="%s"' % (
                X(op['cx']), Y(op['cy']), op['r'] * k, fill)
            if op['stroke']:
                attrs += ' stroke="%s" stroke-width="%.3f"' % (_hex(tokens, op['stroke']), op['sw'] * k)
            out.append('    <circle %s />' % attrs)
        elif op['t'] == 'line':
            attrs = 'x1="%.3f" y1="%.3f" x2="%.3f" y2="%.3f" stroke="%s" stroke-width="%.3f"' % (
                X(op['x1']), Y(op['y1']), X(op['x2']), Y(op['y2']),
                _hex(tokens, op['stroke']), op['sw'] * k)
            if op['dash']:
                attrs += ' stroke-dasharray="%.2f %.2f"' % (op['dash'][0] * k, op['dash'][1] * k)
            out.append('    <line %s />' % attrs)
        elif op['t'] == 'text':
            out.append('    <text x="%.3f" y="%.3f" font-family="Noto Sans SC" font-size="%.3f" fill="%s"%s>%s</text>' % (
                X(op['x']), Y(op['y']), op['size'] * k, _hex(tokens, op['fill']),
                ' font-weight="700"' if op['bold'] else '', esc(op['s'])))
    out.append('  </g>')
    out.append('</svg>')
    return '\n'.join(out) + '\n'


def _color(tokens, key, cmyk):
    t = tokens[key]
    if cmyk:
        c, m, y, kk = t['cmyk']
        return CMYKColor(c, m, y, kk)
    r, g, b = t['rgb']
    return Color(r / 255.0, g / 255.0, b / 255.0)


def _draw(c, sh, u, bleed_pt, tokens, cmyk):
    c.saveState()
    c.translate(bleed_pt, bleed_pt)
    for op in sh.ops:
        if op['t'] == 'rect':
            if op['fill']:
                c.setFillColor(_color(tokens, op['fill'], cmyk))
            if op['stroke']:
                c.setStrokeColor(_color(tokens, op['stroke'], cmyk))
                c.setLineWidth(op['sw'] * u)
                c.setDash([d * u for d in op['dash']] if op['dash'] else [])
            mode = (1 if op['fill'] else 0, 1 if op['stroke'] else 0)
            if op['r']:
                c.roundRect(op['x'] * u, op['y'] * u, op['w'] * u, op['h'] * u, op['r'] * u,
                            stroke=mode[1], fill=mode[0])
            else:
                c.rect(op['x'] * u, op['y'] * u, op['w'] * u, op['h'] * u,
                       stroke=mode[1], fill=mode[0])
            c.setDash([])
        elif op['t'] == 'circle':
            c.setFillColor(_color(tokens, op['fill'], cmyk)) if op['fill'] else None
            c.setStrokeColor(_color(tokens, op['stroke'], cmyk)) if op['stroke'] else None
            c.circle(op['cx'] * u, op['cy'] * u, op['r'] * u,
                     stroke=1 if op['stroke'] else 0, fill=1 if op['fill'] else 0)
        elif op['t'] == 'line':
            c.setStrokeColor(_color(tokens, op['stroke'], cmyk))
            c.setLineWidth(op['sw'] * u)
            c.setDash([d * u for d in op['dash']] if op['dash'] else [])
            c.line(op['x1'] * u, op['y1'] * u, op['x2'] * u, op['y2'] * u)
            c.setDash([])
        elif op['t'] == 'text':
            c.setFillColor(_color(tokens, op['fill'], cmyk))
            c.setFont(FONT_B if op['bold'] else FONT_R, op['size'] * u)
            c.drawString(op['x'] * u, op['y'] * u, op['s'])
    c.restoreState()


def render_pdf(pages, path, tokens, cmyk=True):
    """pages = [(sheet, points_per_design_unit, bleed_pt)]"""
    first = pages[0]
    w = first[0].W * first[1] + 2 * first[2]
    h = first[0].H * first[1] + 2 * first[2]
    rl_config.canvas_basefontname = FONT_R
    c = rlcanvas.Canvas(path, pagesize=(w, h), pageCompression=1)
    for i, (sh, u, bleed_pt) in enumerate(pages):
        if i:
            c.showPage()
            c.setPageSize((sh.W * u + 2 * bleed_pt, sh.H * u + 2 * bleed_pt))
        _draw(c, sh, u, bleed_pt, tokens, cmyk)
    c.save()
