# 活动类型差异规则 / Event type rules

三种活动类型共用同一套版式锚点，只切换配色、角标文案、协办位数量与标识样式。规则写在 `tokens/event-types.json`，改完重跑 `python tools/build.py` 即生成新的样张。

| 类型 | 底色 | 正文 | 强调色 | 面板 | 面板描边 | 协办位 | 角标 | 标识样式 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| public 公开活动 | ink `#1F2A44` | sand `#E8DCC8` | flame `#E4572E` | sand | ink | 3 | 公开活动 · 对外开放 | 实心方块 |
| member 会员专享 | sand `#E8DCC8` | ink `#1F2A44` | flame `#E4572E` | ink | sand | 2 | 会员专享 · 凭证入场 | 方框（空心） |
| closed 闭门会 | ink `#1F2A44` | sand `#E8DCC8` | 无（沿用 sand） | ink | sand | 1 | 闭门会 · 仅限受邀 | 双方框 |

差异是刻意的：

- **公开活动**用 ink 底压场，是三个尺寸的默认版；协办位最多（3 个），适合对外场次。
- **会员专享**整体翻转为 sand 底、ink 正文，观感更轻；协办位降到 2 个。
- **闭门会**去掉强调色（画面里不出现橙红），协办位只留 1 个，标识改为双方框，用于不外传的场次。

实测（`python tools/check.py` 的 D2.x 行）：

```text
PASS D2.1  public bg fill=0.78,0.66,0.37,0.55 want=0.78,0.66,0.37,0.55
           member bg fill=0.09,0.13,0.25,0.00 want=0.09,0.13,0.25,0.00
           closed bg fill=0.78,0.66,0.37,0.55 want=0.78,0.66,0.37,0.55
PASS D2.2  public slots=3 want=3; member slots=2 want=2; closed slots=1 want=1
PASS D2.4  public accent=flame flame_present=True; member accent=flame flame_present=True; closed accent=sand flame_present=False
PASS D2.5  public x=0.0600 y=0.6450; member x=0.0600 y=0.6450; closed x=0.0600 y=0.6450
```

底色取的是 PDF 内容流里第一处填充算子（CMYK），不是屏幕预览的 RGB，因此 D2.1 直接证明印张上真的用了这四支色。

## 增删协办位

`sponsor_slots` 为 0–4 时，虚线框与编号标签整行增删，其它元素位置不变：

```text
build/slots/backdrop-6000x3000_slots-0.pdf   (0 个)
build/slots/backdrop-6000x3000_slots-1.pdf   (1 个)
build/slots/backdrop-6000x3000_slots-2.pdf   (2 个)
build/slots/backdrop-6000x3000_slots-3.pdf   (3 个)
build/slots/backdrop-6000x3000_slots-4.pdf   (4 个)
```

每个框实测 600 × 210 mm，底边距页面底 1020 mm（在底部保护区之上 270 mm），框内只有编号标签，不放任何标识。
