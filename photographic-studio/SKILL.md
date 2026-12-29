---
name: photographic-studio
description: 独立的非人像摄影后期工作流，面向任何能看图的 agent。用户发来一张或多张照片并要求修图（例如“修”“修一下这张”“修成成片”）时使用，适用于建筑、街景、风光、园林、夜景、室内、静物、展品等非人像照片。大模型读片、写导演单、定构图，宿主的图像编辑工具出片，确定性工具贴回关键细节、裁切、保护高光、拦下硬故障，直接交付一张成片；按宿主实际具备的工具分级执行。
---

# Photographic Studio v1.6.9

用户发来照片、说一句“修”，就得到一张成片：**有明显的摄影表现力、仍然像原片、符合真实的光、看不出 AI 痕迹**。表现力第一，其余三条同时成立。

分工：**大模型管审美**（导演单、构图、框位、查结构画崩）；**代码管硬活**（对齐、贴回、裁切、高光保护、硬故障兜底）。本文件是唯一的执行说明，按顺序做即可；参考文件只在需要细节时查。

## 1. 边界

- 只做非人像。偶然入镜的人物保持原样：不美化、不塑形、不推断身份。主体是人像时不修，一句话说明。
- 用户发来照片并要求修图，即视为对这张照片的当次编辑授权。只要求分析时不编辑。
- 照片不留作风格库或训练素材；不外发到第三方服务。用户有最终接受权。

## 2. 开始前（每条对话一次）

运行 `optional/selfcheck.py`，再确认自己有没有图像编辑工具（下称 G）。定级：**T1** 有 G 且能跑代码（走第 3 节）；**T2** 只能跑代码（第 4 节快速 N 直出）；**T3** 只有 G（第 3 节做 1、3 步，沿用第 4 步的结构画崩补抽条件，交付 G 稿，来源句用第 5 步表里 T3 那一句）；**T4** 都没有（一句话说明做不了）。

## 3. “修”（T1 主线，多张照片逐张做）

**一条消息有 2 张以上时**（v1.6.5）：动手前先数消息里有几张，运行 `python3 optional/batch_check.py start 批次.json 张数 原片1 原片2 …`（原片按处理顺序写）。结果不是 `OK` 时，先告诉用户“消息里 X 张，读到 Y 张”和缺哪张，再继续。

**第 1 步 读片，写进参数文件和一行记录**

1. **读片**（v1.6.1，找回 v1.4.1 的读片深度）：读三份参考——所属题材的**一页** `references/genres/`（园林、建筑、室内、风光、夜景、静物、街头选一页）、`references/story_style.md` 第 1–2 节（看点、主角、风格方向表）、`references/craft_reading.md`（光、色、影调、引导、空间）。读完写三样：这张照片**最值钱的一点**（要放大）、**最大的一个毛病**（要修）、**绝不能丢的气质**（要保）。
   **导演单**：一句“看点｜风格”（看点不只是叙事，还有几何、光影、色彩、质感、氛围；风格取 story_style 风格方向表里的一种），点出**主角**，再写 **2–4 个具体的提升动作**，每个说清对谁、往哪个方向。写进提示词时，把风格方向翻成表里对应的具体光色手段，并点出主角（例：`Warm late-afternoon documentary mood: keep the low sun and long shadows, keep the warm light on the old shopfronts, the street as the subject`）。
   - **第 1 个固定写主光**：光聚到主角上，四周和暗部保持原片的暗，或者更暗。英文按原片的光二选一：有方向光（晴天、斜阳、灯光）写 `let the existing side light gather on <主角>, the corners and the foreground falling into shade`；阴天、雨雾、平光写 `no spotlight: the frame edges and the foreground fall a little darker so <主角> stands out in the soft light`。不要把阴天片写成侧光。
   - 其余 1–3 个按需要选：分离（主体与背景拉开明暗或冷暖）；色彩（理顺主色、压住抢眼的杂色、受光面暖、阴影偏冷）；纵深与氛围（远景更通透或更有雾感，天空从上往下自然加深）。
   只写方向，不写数字。动作要让成片在正常尺寸下一眼看得出比原片好。
   **动作只动光和色**（光的方向、明暗分布、冷暖、主体分离、远近的明暗）。不要求 G 刻画材质细节、补出暗处看不清的纹理、加光束、星芒或光泽：这些会让 G 脑补，成片像渲染图。屋檐下、窗框、厅堂、暗角这类暗调本来就是气氛：保持暗而干净，不提亮成灰。画面里**确实有**瓷釉、玻璃、金属或水面反光时，加一句 `keep the real glaze, glass, metal and water highlights and the existing light patches`（没有就不写，以免和哑光那句互相拉扯）。
2. **keep（要保护的局部）**：画面里所有看得到的文字和招牌（包括小招牌、价签、贴纸）、近景和中景里清晰的人、展品主体，一律 `{"what": …, "box": [x0, y0, x1, y1], "mode": "content"}`（0–1 的比例坐标）。**框要紧贴对象**，不要把大片天空、墙面框进去（贴回的是原片像素，框越大越容易看出补丁）。没有就写“无需保护”。博物馆展品必须有 keep。
3. **构图（每张都要判断）**：按专业摄影师的眼光，写一行“看点 → 用到的一两种手法 → 裁或不裁、为什么”。不写理由的“不动”不算判断。
   - 手法：围绕看点取景；三分法或对称；引导线从边角进入、指向主体；给主体留白和呼吸；清掉边角的亮斑、半截杂物；地平线和建筑竖线拉直（`rotate`），竖线汇聚明显时做透视矫正（`persp`）；按主体选比例（高耸用竖幅、展开用横幅、集中用方形）。
   - 必查：不在门窗、柱子的中段或人物关节上下刀；可读的文字、主体、人物要么完整，要么整体裁掉；地平线不压在正中（对称倒影除外）；路灯、柱子、树干这类强竖线离画框要留出空隙，不贴边。
   - 底线：只裁不扩。**硬下限**：裁切后至少保留原画面的 75%，长边不少于 1000 像素（达不到时工具自动跳过裁切、直接交付原构图，不算失败）。**软提醒**：短边低于 900 像素只出警告、照常交付（v1.6.6 写清两层）。框景、对角线本身就是看点时，不裁也是好答案。
   - 写成 `"reframe": {"box": [l, t, r, b], "allow_aspect_change": true}`，或 `rotate`、`persp`（`references/reframe_rules.md`）。
   - 原片有以下任一情况时，不准直接写“不动”：①地平线或竖线明显歪（先 `rotate` 拉直）；③大片空天或空地（运动主体前方的去向空间、平衡另一侧重物的留白不算空，要保留）；④主体偏小、画面发散。这时必须先用 `reframe.py` 裁出 1 张候选，有必裁框就和必裁框并排比较，候选更好才用，否则保留必裁框。没有必裁框时和原图比较，候选更好才裁。写一句选择理由。

   - **四边检查（每张都做）**：沿上、下、左、右四条边，各看边缘 10–15%，这个比例只规定检查范围。只要一条边有明确干扰物，而且裁掉它不伤主体、不切文字，就必须用 `reframe.py` 出框，无需和原片比好坏。每条边先试能去掉干扰物的最小裁幅，再检查合起来的总框。总框低于 75% 面积底线时，保留干扰物最明确且能安全去掉的边，放弃其余，并在回执写放弃的边和原因。明确干扰物包括被截断的路人或背影、底边的栏杆或黑杠或杂乱花坛、只占边缘一角且和画面主树干不相连的零星碎枝、歪斜的边角、边缘切残且与主体无关的半截字或字母（裁掉不伤构图时才裁；裁不掉的留到第 2 步补框）。给画面当前景画框的近处树干和枝叶、运动主体前方的去向空间、平衡另一侧重物的留白要保留。
   - **裁后只查切坏**：强竖线（路灯、柱子）、文字或主体被推到新边缘时，再往里收 2–3%。收了仍伤主体、切文字或低于 75% 面积底线，就放弃裁这一条边；长边 1000 像素的底线也照常执行。

**第 2 步 核对框位（有 keep 时必做）**

运行 `python3 optional/keep_preview.py 原片 参数.json 框位预览.png`，**看这张预览图**：每个编号框是否真的盖住了它写的东西（白线每格 0.1）。偏了就改坐标再画，直到全部盖准。坐标是估出来的，工具判断不了框里该是什么，只有这一眼能发现。

再看一遍框外（准备裁掉的边缘不用管）：还有没有能辨认出字形或笔画的地方，例如柱子上的对联、被树叶挡住一半的招牌、远处的碑刻和贴纸。字小或只露出一半、但还能看出是字的，也算；已经糊成色块、看不出笔画的不算。有就一次补齐，再看一次预览。补漏只做这一轮。

**第 3 步 调用 G**

- **一次只把这一张原片交给 G**，一条消息里有多张照片也一样。原片要在最近一条用户消息里。
- 提示词：
  ```
  Edit the provided photo into a finished, professional-grade photograph with strong but natural photographic impact.
  Output exactly one photo with the same framing, viewpoint and layout as this single input photo. Not a grid, collage, contact sheet or side-by-side.
  Make the light and colour work: <第 1 步的 2–4 个提升动作，用英文写具体的光和色>.
  Natural photographic rendering: rich but believable colour, real depth and local contrast, clean highlights; shadows keep only the detail already visible in the source.
  Only change light, tone and colour. Dark shadows stay as dark and plain as in the source. Surfaces keep their real finish: matte wood, paint and stone stay matte. Small light points stay small soft glows. It should look like a real camera photo, not a 3D render.
  Follow real light physics: keep the existing light direction and time of day, shadows stay darker and cooler than sunlit areas, sky graded naturally, reflections dimmer than the objects, no added light sources, no halos. Do not add a spotlight or a glow around the subject; dark backgrounds stay as dark and clean as in the source.
  No HDR look: do not lift the shadows evenly; keep the foreground and the deepest shadows as dark as in the source, or darker, as the black anchor of the frame; put the light only on the lit subject and the real light patches, so the contrast between light and shade stays the same or grows.
  Do not create a poster or graphic design. Do not add text.
  ```
  平的阴天、灰白天空：加一句 `keep the overcast sky smooth and soft, only a gentle gradient, do not add clouds`。原片一半以上很暗（逆光、屋檐下、暗角多的室内）：把 `real depth and local contrast` 改成 `real depth`。不写“subtle / slightly”这类压低力度的词，也不写“颜色不要比原片浓”。
- 第 1 张 G 回来后，在手机正常尺寸下对照原片，只查 keep 框外是否有**结构画崩**：主体或一大块区域明显缺失、扭曲、错位，或凭空多出、少了部件，例如塔尖断了、石狮头部变形。单纯变软、轻微涂抹、纹理变平、光色不理想均不算画崩。
- 记录能写清的位置和具体结构错误。问题跨 keep 边界时，按贴回后仍留在框外的部分判断。接下来按第 4 步的两条路径择一执行。
- 假光、亮斑偏色、局部暖光、反光偏重、质感像渲染，只在回执第二行记录（可查 `references/physics.md`）。每张独立判断，不参照本批前面照片的松紧。

**第 4 步 一条命令出片**

命令基准为 `python3 optional/pipeline.py 原片 G 参数.json 成片.png 回执.json --g-direct --g-draw=1`（博物馆加 `--genre=museum`，夜景加 `--genre=night`）。每次写明 `--g-draw`。工具会对齐、贴回 keep、裁掉 G 没画到的窄边、做构图裁切和高光保护。

1. **能指出具体位置和结构错误，且 keep 贴回后框外仍有明显画崩**：跳过第 1 稿命令，直接补抽第 2 张，运行 `--g-draw=2 --g-prev=第1张G的文件 --redraw-reason="model:具体位置"`。
2. **其余情况**：先跑第 1 稿命令。只有返回 `REDRAW_G`（拼图、构图变了、对不上、`time_shift`、`clipping`）才按提示补抽第 2 张，重跑 `--g-draw=2 --g-prev=第1张G的文件 --redraw-reason="code:命令给出的原因"`。

第 2 稿交给命令处理，每张照片最多补抽一次。按命令结果交付。

- `DELIVER_LOOK (main route)`：**园林、建筑、街景、风光等不太暗的照片都走这条**（试用版）。画面全部是原片像素，主体借用 G 的光和颜色，墙面、砖瓦保持原片本色。回执标签为 `原片像素 + G 光色`，来源句按它选。
- `DELIVER_G_DIRECT`：较暗但不算极暗的照片，和 keep 占画面不多的博物馆展品（`--genre=museum`）仍走这条。交付。哨兵提醒、`physics_final.serious`、`drift`、接缝数值和 `small_flags` 只作为光色或纹理记录写进回执。
- `DELIVER_LOOK (…)`：保留原片像素，借用 G 的光和颜色。原片极暗或 keep 合计超过画面 40% 时，两稿都优先尝试这条路线。G 稿比原片暗太多时（回执 `too_dark`），命令直接用手上这张 G 稿改走这条路线，不补抽。要贴回的文字或人物会露出贴痕时（回执 `restore.shows`），也一样改走这条路线，不补抽。其他 G 直出硬故障也可进入这条路线。命令检查裁切、高光保护后的候选，通过才交付。回执标签为 `原片像素 + G 光色`。
- `DELIVER_QUICK_N (…)`：第 2 稿仍有 `time_shift` 或 `clipping` 时，或“原片像素 + G 光色”也做不成时，自动快速 N 直出。回执标签为 `N 直出`。

同一批里如果有一张连续两次返回拼图，后面的照片在调用 G 前先提醒用户一次“这个宿主请一张一张发”，然后照常逐张处理。

**第 5 步 交付**

**先备好文件**（T3 除外）：用 `python3 optional/to_jpeg.py 成片.png 成片_编号.jpg` 转成 JPEG（原尺寸、质量 95）；成片用到 G 稿时，把实际用的那张 G 稿同样转成 `中间稿_编号.jpg`。都以**可点击的 .jpg 链接**交付，不要用代码把图片显示在对话里代替链接（用户 2026-11-26 iPhone 实测：那种图存不了）。

**每张照片按这个顺序回复**。回复使用用户的语言。中文用下面的原文，英文用 `references/delivery.md` 的固定文字，其他语言照意思翻译。完整例子也在那里。

| 顺序 | 内容 | 什么时候写 |
|---|---|---|
| ① 路标 | 告诉用户上面那张不要存 | 对话里显示过 AI 稿时 |
| ② 成片链接 | `成片（存这张）` | 每张都写（T3 除外） |
| ③ 改动句 | 一句话说改了什么 | 每张都写 |
| ④ 来源句 | 说清有没有用 AI 画面 | 每张都写，按下面的表选 |
| ⑤ 中间稿链接 | `中间稿（AI 画的，对照用）` | 成片用到 AI 稿时（T3 除外） |
| ⑥ 存图说明 | 怎么存进相册 | 整条回复最后写一次，T3 用自己的说法（见下） |

T3 没有代码环境，给不出 .jpg 链接，也没有单独的中间稿，只写 ③④⑥。一次修多张时，每张的 ③ 前面写 `第 1 张：`、`第 2 张：`……，按用户发图的顺序编号，没修成的也占号。

**改动句**

- 15–40 个字。写之前对照原片和成片各看一眼，只写真的看得出来的变化。
- 裁过就要说裁了哪里。
- 不自夸（“惊艳”“大片感”），不写没核对过的保证（“其他都没变”）。
- 改动小就直说：`这张改动不大，主要是……`
- 整张画面明显变暗或变亮时，直接说“整张压暗了”或“整张提亮了”，不能只说其中一处，例如只说“压暗了树影”。
- 例：`灯光更暖，四周压暗了一点，左边的杂物裁掉了。`

下面的路标、来源句、存图说明三项照抄模板原文，不缩短、不改写；只替换模板里明确标明按实际情况填写的部分（例如“按实际保护的东西写”）。

**来源句**（按回执标签选）

| 回执标签 | 写给用户的话 |
|---|---|
| G 直出 + 细节贴回，有保护框 | `这张由 AI 重画，招牌和行人用回了原片。`（按实际保护的东西写） |
| G 直出 + 细节贴回，没有保护框 | `这张由 AI 重画。` |
| 原片像素 + G 光色 | `细节都来自原片，只借了 AI 的光和颜色。` |
| N 直出，AI 稿没用上 | `AI 稿没达标，这张是直接在原片上修的。` |
| N 直出，没调用 G | `这张没用 AI 重画，是直接在原片上修的。` |
| G（T3，未检查） | `这张由 AI 直接重画，没和原片核对细节，文字和招牌请你看一眼。` |

“用回了原片”只写回执 `restore.kept` 里的东西。`restore.released` 里的贴回会露痕迹，保留的是 AI 画面，不能写进去；`kept` 为空就按“没有保护框”写。

**路标**

- 一张，AI 稿被用到：`上面那张是 AI 画的中间稿，不要存；请存下面写着“存这张”的成片。`
- 一张，AI 稿没被用到：`上面的 AI 稿没达标，已经不用了，不要存；请存下面写着“存这张”的成片。`
- 多张，或只有一张但补抽过、上面有两张 AI 稿：`上面的图都不是成片，请存下面写着“存这张”的。`
- T3 除外：宿主显示的那张就是成片，不写路标。

**存图说明**

- ChatGPT iPhone App（T1、T2）：`存进相册：点开成片链接，存到“文件” → 在“文件”里打开 → 分享 → 存储图像。`
- T3：对话里显示的就是成片。写 `存进相册：点开上面这张图，直接保存就行。`，不写“文件”那几步。一次修多张时改写 `存进相册：逐张点开上面的图，直接保存就行。` 某张补抽过、有两张图时，写明存它的最后一张。
- 其他宿主按 `references/delivery.md` 的规则写。

**没修成、没收到照片**：按 `references/delivery.md` 的原文写。

**回执**：照旧产生并保留，默认不写进回复。内部记三行：第一行“keep：编号—内容，已在预览图上核对”（或“无需保护”）；第二行记录看到的问题（无则写“无”）、用了第几张 G，以及补抽原因（如有）；第三行照导演单记“看点｜风格”。裁过的在回执标签后加 `＋重构`。

**默认回复里不出现的词**：G、N、T1–T4、keep、导演单、回执、路线、哨兵、直出、贴回、重构、看点｜风格，以及 `REDRAW_G` 这类命令结果。

用户说“看回执”时全部照旧给出，顺序为：标签 → 看点｜风格 → 保护了什么 → 发现的问题、用了第几张 AI 稿、补抽原因。

**诚实底线**：来源句必须和回执里的实际路线一致，不能因为改用人话就漏掉。

- **批量收尾**（v1.6.5，开头运行过 `start` 时）：发最后一条回复前运行 `python3 optional/batch_check.py end 批次.json 回执1.json 成片_1.jpg 回执2.json 成片_2.jpg …`（按开头的顺序，每张一组，没产生的写 `-`）。`verdict` 不是 `ALL_OK` 时，把 `lines` 和 `notes` 如实转成人话写进回复，不能省略，也不原样贴技术标签：`NO_JPG` 先补出 .jpg；`NOT_DELIVERED`（例如没补抽的 `REDRAW_G`、`STOP`）和 `MISSING_INPUT` 如实说明即可，不为凑齐而反复重试。

## 4. 非生成式 / 严格保真 / 没有 G（T2）

用户要求“非生成式”“严格保真”，或者宿主没有 G 时，不调用 G。照样做第 1 步的构图判断（导演单的提升动作和 keep 可以省略），然后运行 `python3 optional/pipeline.py 原片 原片 参数.json 成片.png 回执.json --quick-n`：自动白平衡、去灰、色阶、对比度，再做构图裁切和高光保护，几秒钟出片，回执标签为 `N 直出`。参数里已有 `key_light` 就会用上，但不需要专门去写。

## 5. 必须遵守

- **不凭空造光，也不删光**：可以顺着原片已有光的方向、柔和地加强或延伸光；不凭空造新光源，不加星芒、光束、光圈、聚光灯效果；暗背景保持干净（`references/physics.md`；两者不一致时以本条为准）。
- **人眼看不出即可**：所有判断以手机正常尺寸观看为准；1:1 下细碎枝叶略软可以接受。
- **不得改动或替代工具**：工具报错就如实报告，不写临时脚本修改或绕开工具。
- **如实标注**：N 直出不标成 G；没做的检查不说做了。来源句必须和回执里的实际路线一致，不能因为改用人话就漏掉。
- **用户不满意**：用户说一句（“太暖了”“再通透一点”），就改这张的导演单重做。不把这句话当成以后所有照片的口味。
- 只支持从手机相册上传；宿主会压缩照片（长边约 1500 像素），不提示用户改用文件上传。

## 6. 工具与参考

| 文件 | 用途 |
|---|---|
| `optional/selfcheck.py` | 每条对话开头自检一次 |
| `optional/keep_preview.py` | 把 keep 框和 0.1 网格画在原片上，调用 G 前核对 |
| `optional/pipeline.py --g-direct` | 主线：对齐、贴回（v1.6.8 起逐框检查贴痕，见 `optional/seamless.py`）、裁窄边、构图、高光保护、硬故障时快速 N 直出 |
| `optional/pipeline.py --quick-n`、`optional/quick_n.py` | 非生成式 / 没有 G：快速 N 直出（v1.6.0：极暗原片自动提一点层次） |
| `optional/to_jpeg.py` | v1.6.0：成片、中间稿转 JPEG，作为可点击链接交付，iPhone 上能存进照片 App |
| `optional/look_route.py` | v1.6.3：“原片像素 + G 光色”路线（由 `pipeline.py` 自动调用，内部用 `look_transfer.py`；v1.6.8 起用 `look_finish.py` 收尾，防止过暗和发灰） |
| `optional/subject_light.py` | 试用版：主体借 G 的光色、细节全用原片（由 `look_route.py` 自动调用） |
| `optional/photo_grade.py` | 试用版：极暗的照片和展品只跟 G 学整体影调和各色系的色调，细节全用原片（由 `look_route.py` 自动调用） |
| `optional/batch_check.py` | v1.6.5：2 张以上时开头核对张数（`start`）、结尾核对每张的回执和成片 .jpg（`end`），只报不改 |
| `optional/sentinel.py` | v1.6.0：g-direct 自动运行的两个只读哨兵（纹理重画、暗部脑补），结果写进回执 |
| `references/reframe_rules.md` | 构图手法与必查项的完整版 |
| `references/physics.md` | 自然光的物理原则 |
| `references/capability_tiers.md`、`references/delivery.md` | 宿主分级、交付格式 |

v1.6.2：v1.4 的旧默认路线（`finish.py`、`settle.py`、`harmonize.py` 等）和只服务于它的参考文件（`director_brief.md`、`n_grade.md`、`intensity.md`、`g_prompt_template.md` 等）已移出安装包，归档在仓库的 `legacy/v1.4/`。参考文件里如果还提到这些文件，忽略即可，不用去找。`pipeline.py` 必须带 `--g-direct` 或 `--quick-n`。
