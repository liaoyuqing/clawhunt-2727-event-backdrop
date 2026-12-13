# 会员空间平台 · 活动主背景板与签到墙（三尺寸 + 大屏同步版）

一套可直接投产的活动视觉物料：可编辑矢量源文件（SVG）+ 印刷用 PDF + 大屏输出 PNG/PDF，外加一个可复跑的度量校验脚本 `tools/check.py`，把每条验收要求变成一条能算出数字的断言。

印刷文件按 **1:10** 制作，页面内标注实际尺寸；喷绘出血 50 mm（1:10 页面上 5 mm）；大屏版提供 1920×1080 与 3840×1080 两种规格，与背景板共用同一套版式锚点与色彩。画面文案全部为虚构示例（平台名、示例日期），不含任何真实品牌标识、企业名、人名、地址、电话或第三方商标。

## 交付清单

| 用途 | 文件 | 成品尺寸 / 像素 | 备注 |
| --- | --- | --- | --- |
| 主背景板 · 大 | `templates/backdrop/backdrop-6000x3000_1to10.pdf` `.svg` | 6000 × 3000 mm | 1:10，含 50 mm 出血 |
| 主背景板 · 中 | `templates/backdrop/backdrop-4000x2500_1to10.pdf` `.svg` | 4000 × 2500 mm | 同上 |
| 主背景板 · 小 | `templates/backdrop/backdrop-3000x2000_1to10.pdf` `.svg` | 3000 × 2000 mm | 同上 |
| 签到墙 | `templates/signin-wall/signin-wall-3000x2000_1to10.pdf` `.svg` | 3000 × 2000 mm | 签名区 60%，人像 1.2–1.8 m |
| 大屏 · 16:9 | `templates/screen/screen-1920x1080.svg` `.pdf` `.png` | 1920 × 1080 px | 投影/LED 标准 |
| 大屏 · 32:9 | `templates/screen/screen-3840x1080.svg` `.pdf` `.png` | 3840 × 1080 px | 双机融合宽屏 |
| 活动类型差异 | `templates/variants/backdrop-4000x2500_{public,member,closed}.pdf` `.svg` | 4000 × 2500 mm | 公开 / 会员专享 / 闭门会 |
| 协办位 0–4 | `build/slots/backdrop-6000x3000_slots-{0..4}.pdf` `.svg` | 6000 × 3000 mm | 增减合作方标识区的 5 个成品 |
| 底部保护区标注图 | `evidence/bottom-quarter-backdrop-*.png` | 1200 px 宽 | 红带 = 底部 1/4 保护区 |
| 出血/分辨率核对图 | `evidence/print-check.png` | 1000 × 170 px | 逐件列出实测页面盒与出血 |
| 72 dpi 像素基准 | `proof/backdrop-3000x2000_72dpi.jpg` | 8505 × 5671 px | 反算 72.009 × 72.022 dpi |
| 上线开放日示例成品 | `examples/launch-open-day/` | — | 6 个成品文件 + 联络单页 |

## 色彩与字体

| 名称 | HEX | CMYK | 用途 |
| --- | --- | --- | --- |
| 主色 ink | `#1F2A44` | 78 / 66 / 37 / 55 | 底色、正文 |
| 辅色 sand | `#E8DCC8` | 9 / 13 / 25 / 0 | 面板、反白文字 |
| 强调色 flame | `#E4572E` | 0 / 72 / 80 / 0 | 圆点、竖条、角标 |
| 纸白 paper | `#FFFFFF` | 0 / 0 / 0 / 0 | 规格页与出血区制作说明 |

字体为 Noto Sans SC Regular / Bold（SIL OFL 1.1，见 `assets/fonts/LICENSE-NOTES.txt`），PDF 内子集嵌入，SVG 引用字体族名。四支色值集中在 `tokens/tokens.json`，改一处即可全量重建。

## 重新生成与校验

```bash
python tools/build.py    # 重建 templates/ build/ evidence/ examples/
python tools/check.py    # 35 条断言，逐条打印实测值；任一失败退出码 1
```

`check.py` 不读建模过程的中间变量，全部从成品文件重新量：

- **pypdf** 读 MediaBox / TrimBox → 页面尺寸与四边出血
- **PyMuPDF** 读真实文字 span 的字形框与字号 → 底部保护区、锚点、最小字号
- **Pillow** 读 PNG 像素 → 大屏像素尺寸、活动类型底色、标注红带占比
- **ElementTree** 读 SVG → viewBox / 单位 / 调色板 / 虚线协办框几何

样例输出（完整记录见 `docs/checks/ac-check.log`、`evidence/ac-states.log`、`build/check-result.json`）：

```text
PASS AC5.1  backdrop-6000x3000 bleed 5.00/5.00/5.00/5.00 mm at 1:10 = 50.0 mm actual
PASS AC2.1  backdrop-6000x3000_1to10 lowest=891.4 limit=750.0
PASS AC2.3  bottom-quarter-backdrop-6000x3000.png band=0.2467 top=0.7533 px=1200x600
PASS AC4.4  backdrop x/W=0.0600 y/H=0.6450 size=375.0; screen-1920x1080 x/W=0.0500 y/H=0.6450
PASS AC5.3  proof/backdrop-3000x2000_72dpi.jpg 8505x5671 px over 3000x2000 mm -> 72.009 x 72.022 dpi
PASS D4.1   smallest font size in actual mm: backdrop-6000x3000 min=36.0 mm

35 assertions, 35 passed, 0 failed
```

## 验收对照

| 要求 | 断言 | 主要产物 |
| --- | --- | --- |
| 6×3、4×2.5、3×2 m 三种尺寸均为 1:10 且标注实际尺寸 | AC1.1–AC1.4 | `templates/backdrop/` |
| 画面下方 1/4 无关键信息（附标注图） | AC2.1–AC2.4 | `evidence/bottom-quarter-*.png` |
| 协办位可增减，画面无真实品牌标识 | AC3.1–AC3.4 | `build/slots/` |
| 大屏 1920×1080 与 3840×1080，与背景板视觉一致 | AC4.1–AC4.6 | `templates/screen/` |
| 出血 5 cm，实际尺寸下 ≥ 72 dpi | AC5.1–AC5.4 | 全部印刷 PDF |
| 签到墙 3×2 m，签名区 60%，人像 1.2–1.8 m | D1.1–D1.4 | `templates/signin-wall/` |
| 公开 / 会员专享 / 闭门会差异规则 | D2.1–D2.5 | `templates/variants/` |
| 可编辑源文件 | D3.1–D3.3 | 全部 SVG |
| 远距离可读 | D4.1 | 全部印刷 PDF |

## 目录

```text
templates/     印刷件（SVG + PDF + 版式 JSON），大屏件（SVG + PDF + PNG + 版式 JSON）
tokens/        tokens.json 色彩、sizes.json 尺寸、event-types.json 活动类型规则
tools/         design.py 版式引擎 / build.py 全量重建 / check.py 度量校验
build/         协办位 0–4 成品、版式清单与校验结果
evidence/      标注图、预览图、出血核对图、断言明细
proof/         72 dpi 像素基准图
examples/      上线开放日示例成品与联络单页
docs/          制作规格、活动类型规则、校验日志
assets/fonts/  字体（OFL 1.1）
```

## 设计说明

1. 三种尺寸共用一套比例锚点：左边距 6% 宽、标题基线 66% 高、右侧面板 66%–92% 宽、底部色带 0.8% 高，因此 6×3 与 3×2 是同一张画的不同缩放，不重新排版。
2. 大屏沿用同一组锚点，仅把左边距改为 5%（屏幕不裁切、近看有框感），标题的归一化位置与背景板误差 0.0100 / 0.0000。
3. 底部 1/4 保护区：所有文字最低点 ≥ 29.4% 高（6×3 版实测 891 mm，余量 141 mm），底部只留底色与 0.8% 色带。
4. 协办位是虚线框 + 编号标签，数量由 `event-types.json` 的 `sponsor_slots` 决定，0 个时整行消失（`build/slots/..._slots-0`）。
5. 活动类型只改配色与协办位数量，版式锚点不动；闭门会去掉强调色，只留单一协办位。
6. 出血区内的制作说明（1:10、实际尺寸、出血量）随裁切一起被切掉，不会进入成品画面。

## 已知边界

- 1:10 文件交给制作方后需按 1000% 输出；PDF 首页写着实际尺寸与出血，第二页是逐项规格页。
- 4×2.5 与 3×2 是等比缩放，最小字号 30 mm / 24 mm；若用于 3 m 以下近距观看，建议把字号令牌整体放大一级再重建。
- 32:9 沿用 16:9 的左对齐锚点，中部留白较大，这是「与背景板视觉一致」优先于重新排版的结果。
- CMYK 色值按 ink / sand / flame 的 HEX 换算而来，实际打样请以三支 HEX 为准核对，不以屏幕预览为准。
- 所有画面文案为示例，替换文本后需重跑 `tools/build.py` 与 `tools/check.py`，底部保护区与最小字号断言会自动复验。
