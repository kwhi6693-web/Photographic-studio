# 交付（v1.6.8）

## 默认

- 成片和实际用到的那张中间稿都用 `optional/to_jpeg.py` 转成 JPEG（原尺寸、质量 95），以**可点击的 .jpg 链接**交付。不要用代码把图片显示在对话里代替链接（iPhone 上那种图存不了）。
- 回执（导演单、提示词、参数、`pipeline.py` 回执、检查结论）都要产生并保留，只在用户要求时给。
- 回复使用用户的语言。中文用下面的原文，英文用“英文固定文字”一节的固定文字，其他语言照意思翻译。

### 每张照片的回复顺序

| 顺序 | 内容 | 什么时候写 |
|---|---|---|
| ① 路标 | 告诉用户上面那张不要存 | 对话里显示过 AI 稿时 |
| ② 成片链接 | `成片（存这张）` | 每张都写（T3 除外） |
| ③ 改动句 | 一句话说改了什么 | 每张都写 |
| ④ 来源句 | 说清有没有用 AI 画面 | 每张都写，按下面的“来源句”选 |
| ⑤ 中间稿链接 | `中间稿（AI 画的，对照用）` | 成片用到 AI 稿时（T3 除外） |
| ⑥ 存图说明 | 怎么存进相册 | 整条回复最后写一次，T3 用自己的说法（见“存进手机照片”） |

T3 没有代码环境，给不出 .jpg 链接，也没有单独的中间稿，只写 ③④⑥。一次修多张时，每张的 ③ 前面写 `第 1 张：`、`第 2 张：`……，按用户发图的顺序编号，没修成的也占号。

### 改动句

- 15–40 个字。写之前对照原片和成片各看一眼，只写真的看得出来的变化。
- 裁过就要说裁了哪里。
- 不自夸（“惊艳”“大片感”），不写没核对过的保证（“其他都没变”）。
- 改动小就直说：`这张改动不大，主要是……`
- 整张画面明显变暗或变亮时，直接说“整张压暗了”或“整张提亮了”，不能只说其中一处，例如只说“压暗了树影”。
- 例：`灯光更暖，四周压暗了一点，左边的杂物裁掉了。`

下面的路标、来源句、存图说明三项照抄模板原文，不缩短、不改写；只替换模板里明确标明按实际情况填写的部分（例如“按实际保护的东西写”）。

### 来源句（按回执标签选）

| 回执标签 | 写给用户的话 |
|---|---|
| G 直出 + 细节贴回，有保护框 | `这张由 AI 重画，招牌和行人用回了原片。`（按实际保护的东西写） |
| G 直出 + 细节贴回，没有保护框 | `这张由 AI 重画。` |
| 原片像素 + G 光色 | `细节都来自原片，只借了 AI 的光和颜色。` |
| N 直出，AI 稿没用上 | `AI 稿没达标，这张是直接在原片上修的。` |
| N 直出，没调用 G | `这张没用 AI 重画，是直接在原片上修的。` |
| G（T3，未检查） | `这张由 AI 直接重画，没和原片核对细节，文字和招牌请你看一眼。` |

“用回了原片”只写回执 `restore.kept` 里的东西。`restore.released` 里的贴回会露痕迹，保留的是 AI 画面，不能写进去；`kept` 为空就按“没有保护框”写。

### 路标

- 一张，AI 稿被用到：`上面那张是 AI 画的中间稿，不要存；请存下面写着“存这张”的成片。`
- 一张，AI 稿没被用到：`上面的 AI 稿没达标，已经不用了，不要存；请存下面写着“存这张”的成片。`
- 多张，或只有一张但补抽过、上面有两张 AI 稿：`上面的图都不是成片，请存下面写着“存这张”的。`
- T3 除外：宿主显示的那张就是成片，不写路标。

### 没修成或漏了照片

- 没修成：`第 2 张这次没修成：（一句原因），所以没有成片。` 只有一张时去掉“第 2 张”。
  重试有用时再加一句：`可以把这张单独再发一次试试。` 重试没用时（例如照片以人像为主）不加。
- 没收到：`第 2 张没有收到，请再发一次。`
- `batch_check.py` 的 `lines`、`notes` 要如实转成人话，不能省略，也不原样贴技术标签。

### 默认回复里不出现的词

G、N、T1–T4、keep、导演单、回执、路线、哨兵、直出、贴回、重构、看点｜风格，以及 `REDRAW_G` 这类命令结果。

用户说“看回执”时全部照旧给出，顺序为：标签 → 看点｜风格 → 保护了什么 → 发现的问题、用了第几张 AI 稿、补抽原因。

**诚实底线**：来源句必须和回执里的实际路线一致，不能因为改用人话就漏掉。

## 存进手机“照片”（按宿主写，用户 2026-11-26 实测）

- **ChatGPT iPhone App（T1、T2）**：代码交付的 .jpg 链接点开后存进的是“文件”App，还要再存一次才进照片。写：

  `存进相册：点开成片链接，存到“文件” → 在“文件”里打开 → 分享 → 存储图像。`

  用户设置过“存到照片”快捷指令的，可以在分享里直接选它。
- **T3**：对话里显示的就是成片。写 `存进相册：点开上面这张图，直接保存就行。`，不写“文件”那几步。一次修多张时改写 `存进相册：逐张点开上面的图，直接保存就行。` 某张补抽过、有两张图时，写明存它的最后一张。
- **桌面网页、本地 agent**：直接给文件下载即可，不写手机存图说明。
- 其他宿主没有实测：如实给出真实文件，不保证能一步存进照片。

## 英文固定文字

README 让用户找 “save this one”，所以英文不能由模型自由翻译。

| 用途 | English |
|---|---|
| 成片链接 | `Finished photo (save this one)` |
| 中间稿链接 | `AI draft (for comparison)` |
| 路标：AI 稿被用到 | `The picture above is an AI draft. Don't save it. Save the finished photo below, marked "save this one".` |
| 路标：AI 稿没用上 | `The AI draft above wasn't good enough and isn't being used. Don't save it. Save the finished photo below, marked "save this one".` |
| 路标：多张 | `The pictures above are not the finished photos. Save the ones below marked "save this one".` |
| 路标：一张，但上面有两张 AI 稿 | `The pictures above are not the finished photo. Save the one below marked "save this one".` |
| G 直出，有保护框 | `This photo was redrawn by AI; the signs and people are from your original.`（按实际保护的东西写） |
| G 直出，没有保护框 | `This photo was redrawn by AI.` |
| 原片像素 + G 光色 | `All the detail is from your original; only the light and colour come from AI.` |
| N 直出，AI 稿没用上 | `The AI draft wasn't good enough, so this photo was edited directly from your original instead.` |
| N 直出，没调用 G | `This photo wasn't redrawn by AI—it was edited directly from your original.` |
| T3 | `This photo was redrawn by AI, and the details weren't checked against your original. Please take a quick look at any text or signs.` |
| 存图：ChatGPT iPhone | `To save to Photos: tap the finished photo link and save it to Files → open it in Files → Share → Save Image.` |
| 存图：T3 | `To save to Photos: open the picture above and save it.` |
| 存图：T3，一次修多张 | `To save to Photos: open each picture above and save it.` |
| T3 一次修多张时的编号 | `Photo 1:` |
| 没修成 | `Photo 2 couldn't be edited this time—(one short reason)—so there's no finished photo.`（只有一张时把 `Photo 2` 换成 `This photo`） |
| 没修成，重试有用时再加 | `You can try sending this photo again on its own.` |
| 没收到 | `Photo 2 didn't come through. Please send it again.` |

## 完整例子

**例 1：普通照片**

> 上面那张是 AI 画的中间稿，不要存；请存下面写着“存这张”的成片。
>
> **成片（存这张）**：成片_01.jpg
> 夕阳落在街道和海面上，远处的灰雾淡了，左边的杂物裁掉了。
> 这张由 AI 重画，招牌和行人用回了原片。
>
> 中间稿（AI 画的，对照用）：中间稿_01.jpg
>
> 存进相册：点开成片链接，存到“文件” → 在“文件”里打开 → 分享 → 存储图像。

**例 2：很暗的夜景**

> 上面那张是 AI 画的中间稿，不要存；请存下面写着“存这张”的成片。
>
> **成片（存这张）**：成片_01.jpg
> 塔身和水面的灯更清楚，夜空保持黑，上方多余的天空裁掉了一点。
> 细节都来自原片，只借了 AI 的光和颜色。
>
> 中间稿（AI 画的，对照用）：中间稿_01.jpg
>
> 存进相册：……

**例 3：AI 稿没达标**

> 上面的 AI 稿没达标，已经不用了，不要存；请存下面写着“存这张”的成片。
>
> **成片（存这张）**：成片_01.jpg
> 去掉了灰蒙蒙的感觉，天空和墙面分得更开。
> AI 稿没达标，这张是直接在原片上修的。
>
> 存进相册：……

**例 4：一次发两张**

> 上面的图都不是成片，请存下面写着“存这张”的。
>
> **第 1 张 · 成片（存这张）**：成片_01.jpg
> （改动句）（来源句）
> 中间稿（AI 画的，对照用）：中间稿_01.jpg
>
> **第 2 张 · 成片（存这张）**：成片_02.jpg
> （改动句）（来源句）
> 中间稿（AI 画的，对照用）：中间稿_02.jpg
>
> 存进相册：……（只写一次）

## 成片尺寸

- 只支持从手机相册上传照片。宿主会压缩上传的照片（实测长边约 1536 像素）。成片是 G 的像素，尺寸跟着对齐后的原片和构图裁切走；把收到的原片尺寸写进回执。**不提示用户改用文件方式上传。**

## 如实

- “可以点开图片”与“已经存进用户的照片 App”是两件事；后者需要用户确认。
- 文件不存在时不编造链接、哈希或保存回执。
- 做了几何重构时，回执写明做了什么（裁剪／拉直／透视）、保留面积和尺寸变化。不把重构说成“生成”。
- 用户对这一张说“满意”“采纳”，只代表这一张；不上升为所有场景的质量保证。
