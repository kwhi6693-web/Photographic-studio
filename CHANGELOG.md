# Changelog

## v1.7.0

成片不再使用 AI 画的画面。细节全部是原片的像素，只借 AI 稿的光和颜色，AI 味降到最低。

- 不太暗的照片：主体跟着 AI 稿的光色走，墙面、砖瓦保持原片本色，蓝天用原片加平滑的渐变（`optional/subject_light.py`）。同一种材质整片一起处理，不会只染中间。
- 黄昏的天空：原片自己就有冷暖渐变、AI 稿把它加强时，借 AI 稿 75% 的天空颜色；原片没有的晚霞不会造出来。云、月亮、楼的细节仍是原片的。
- 日落时整片偏暖、没有蓝色的天空：整片一起处理，不会一半浓一半淡、中间留一道分界，太阳上方也不会单独发粉。物体边缘不再把旁边的背景一起提亮，不留光边。
- 较暗的照片和展品：只学 AI 稿的整体影调，不留脏影，近黑的木头提亮后不发灰（`optional/photo_grade.py`）。展品要加 `--genre=museum`。
- 招牌、匾额不比原片暗；如果这样会露出框的边，就跟着周围走。
- AI 稿和原片不是同一画面或同一时段时，先补抽一次，再不行才用快速 N。
- 交付的话：不再出现“这张由 AI 重画”，改为“细节都来自原片，只借了 AI 的光和颜色”。没有代码环境（T3）时不变。
- 读片规则、G 提示词和裁切底线不变。
- 引擎：白天的照片也能还原到原图尺寸。
- 已知限制：黄昏天空只有 1 张真实照片验证过；不太暗的照片，工具出片比 v1.6.9 慢，原图越大越明显；还没有做过与 v1.6.9 的正式盲测。

Finals no longer use the picture the AI drew. Every detail is the original's own pixels; only light and colour come from the AI draft.

- Photos that are not dark: the subject follows the draft's light and colour, walls and tiles keep their own, a blue sky is the photo's with a smooth gradient (`optional/subject_light.py`). One material is treated as a whole, never only its middle.
- Dusk skies: where the photo itself already fades from cool to warm and the draft makes more of it, 75% of the draft's sky colour is taken. A sunset that is not in the photo is never made up; clouds, moon and buildings stay the photo's own.
- A sunset that is warm all over is treated as one sky, without a border between a rich and a dull half or a pink patch above the sun. The background beside an object is no longer lit with it, so no pale rim is left.
- Darker photos and exhibits: only the draft's overall tone is used, without smudges, and near-black wood does not turn grey when lifted (`optional/photo_grade.py`). Exhibits need `--genre=museum`.
- Signs and plaques never get darker than in the original, unless that would show the edge of the box; then they follow their surroundings.
- A draft of another scene or time of day is drawn again once before quick N is used.
- Delivery text: "This photo was redrawn by AI" is gone; it now says that all the detail is from your original. Hosts without code (T3) are unchanged.
- Reading rules, the G prompt and the crop limits are unchanged.
- Engine: daylight photos also come back at the size they were shot.
- Known limits: the dusk rule has been checked on one real photo only; photos that are not dark take the tools longer than in v1.6.9, large originals most of all; there is no formal blind test against v1.6.9 yet.

## v1.6.9

手机出片更快，读片参考去掉旧说法，引擎换到当前路线。画质没有变化，G 提示词与 v1.6.8 一字不差。

- 速度：手机实测 4 张合计少约两成（198.2 → 155.2 秒，ChatGPT，没有 OpenCV，每版各跑一次）；只算出片工具，不含 AI 画稿的时间。
- 画质没有提升：同一张 AI 稿、同一份参数，成片与 v1.6.8 逐像素相同。
- 回执：改走“原片像素 + G 光色”交付时，`next` 不再说“由快速 N 直出交付”。
- 读片参考：去掉处方表、clarity、`grade.py` 参数等旧路线说法；`physics.md` 只留现在用得上的部分。
- 引擎 v3.0.0：改走 Skill 的当前路线，用同一份工具；读片规则和提示词直接取自 `SKILL.md` 和参考页，不再各写一份。
- 已知问题：枝叶放大有 AI 味。AI 重画的枝叶、松针和远树放大看会发糊、像油画，这一版没有解决。

Photos finish sooner on a phone, the reading pages lose their old wording, and the engine runs the current route. Image quality is unchanged, and the G prompt is word for word that of v1.6.8.

- Speed: on a phone, 4 photos took about a fifth less time in total (198.2 → 155.2 s, ChatGPT, no OpenCV, one run per version). This counts the finishing tools only, not the time the AI takes to draw.
- Image quality is not better: with the same AI draft and parameters, finals are identical to v1.6.8 pixel for pixel.
- Receipts: when "original pixels + G light & colour" delivers, `next` no longer says that quick N did.
- Reading pages: wording of the old route (prescription table, clarity, `grade.py` parameters) is gone; `physics.md` keeps what is still used.
- Engine v3.0.0: runs the skill's current route with the same tools and takes its reading rules and prompt from `SKILL.md` and the references instead of keeping a copy.
- Known issue: leaves still look AI-made when you zoom in. Leaves, pine needles and far trees the AI redrew are smeared, a little like an oil painting; this version does not fix that.

## v1.6.8

交图说人话、安装更简单、Display P3 照片颜色读对，太暗的 AI 稿不再直接交付。读片、G 提示词、裁切底线和补抽规则不变。

- 交图：先说哪张不要存、存哪张（`成片（存这张）`），再用一句话说改了什么、一句话说有没有用 AI 画面；技术标签、看点和风格只写在回执里，说“看回执”时照旧全部给出。中英文都有固定文字（`references/delivery.md`）。
- 颜色：带 Display P3 标签的照片先换算成 sRGB 再处理（`ps_common.py` 的 `as_srgb()`，`load_rgb()`、`keep_preview.py`、`to_jpeg.py` 共用）。这类照片的成片会和 v1.6.7 略有不同，这是修正，不是画质提升。没有颜色标签或标签是 sRGB 的照片，没有保护框的“G 直出”和“快速 N”的成片与 v1.6.7 逐像素一致。
- 太暗的 AI 稿：G 稿比原片暗太多时（回执 `too_dark`），不交付 G 直出，用同一张 G 稿改走“原片像素 + G 光色”，不补抽。
- “原片像素 + G 光色”的收尾重写（`optional/look_finish.py`）：防过暗时不再发灰，暗部不冒出原片和 G 稿都没有的颜色，本来就艳的东西不更艳，金黄的竹席这类颜色明确的东西和受光的浅色墙面不会变粉，天空和树叶之间不留浅边，蓝天压暗时不发灰，也不会蓝得刺眼。只有真正的天空才按天空处理：挨着蓝天的亮瓦不发绿，窗格、展台、湖面不会被当成天空，淡到发白的天际不会冒出云块或分界线，晚霞的光、薄云和挨着天空的白楼都照原样留着。最后一道检查：原片和 AI 稿都没有的颜色，一律拉回两者之间。这条路线的成片会和 v1.6.7 不同。
- 贴回的地方不再看得出（`optional/seamless.py`）：所有路线按同一条标准，成片放大看也难看出哪里是贴回的。每种材质跟着旁边同一种材质的光色走，AI 没画错的地方不贴，接缝走两边最一致的地方。交付前每个框都查色差、断线和颗粒；还看得出时，枝条、果实这类保留 AI 的画面，文字和人物则整张改用“原片像素 + G 光色”。13 张真实照片上随机放 312 个框，旧贴法 213 个超过看得出的线，现在交付的只剩 1 个略超。有保护框的“G 直出”成片会和 v1.6.7 不同。
- “G 直出”和“原片像素 + G 光色”里，一整片颜色明确的东西（例如金黄的竹席）被 AI 转色太多时都会转回来；没有这种情况的照片不变。
- “原片像素 + G 光色”里只有匾额、招牌、文字的框会保亮，枝条、果实、人物的框跟着周围一起变；保亮后边缘看得出就取消保亮。
- 天空：挡掉 AI 凭空画的云的那一步，不再在天空中间留下灰斑或硬边，蓝天里的白云不再发紫。
- 回执新增 `summary.commit`：代码的提交号，同一版本号也能分清新旧。
- 执行说明：核对框位时再看一遍框外的字，边缘切残的半截字可以裁；路标、来源句、存图说明照抄原文；整张变暗或变亮要直说。
- 安装：新增工作流 `release-zip.yml`，发布 Release 时自动附上 `photographic-studio.zip`；三份 README 改为直接下载这个 zip，并改掉过期说明。
- v1.6.7 之后合并、随本版一起发布：`pipeline.py` 遇到不认识的参数会记进回执 `summary.unknown_options` 并在 stderr 提示，照常出片；文档里写的参数由测试核对。

Plainer delivery wording, simpler installation, correct colour reading for Display P3 photos, and AI drafts that are far too dark are no longer delivered as they are. Reading, the G prompt, the crop limits and the redraw rules are unchanged.

- Delivery: the reply first says which picture not to save and which one to save (`Finished photo (save this one)`), then one sentence on what changed and one on whether AI redrew it. Technical labels, point and style appear only in the receipt, which is still given in full on request. Chinese and English use fixed text (`references/delivery.md`).
- Colour: photos tagged Display P3 are converted to sRGB before processing (`as_srgb()` in `ps_common.py`, shared by `load_rgb()`, `keep_preview.py` and `to_jpeg.py`). Their finals differ slightly from v1.6.7; this is a correction, not a quality gain. With no colour tag or an sRGB tag, "quick N" finals and "G direct" finals without keep boxes are pixel-identical to v1.6.7.
- Drafts that are far too dark (`too_dark` in the receipt) are not delivered as G direct: the same draft is used for "original pixels + G light & colour" instead, without a second draft.
- "Original pixels + G light & colour" has a new finishing step (`optional/look_finish.py`): lifting a photo that is too dark no longer greys it, dark areas no longer show colours that neither the original nor the draft has, vivid objects do not get more vivid, things with a clear colour of their own (a golden mat) keep their hue, pale sunlit walls do not turn pink, leaves against the sky keep no pale rim, and a clear blue sky neither turns grey nor glows when it gets darker. Only real sky is treated as sky: sunlit tiles beside it do not turn green, window panes, display stands and lakes are not taken for it, and a sky that fades to white at the horizon gets no clouds and no line; a sunset keeps its glow, thin clouds stay white and a white building keeps its edges. As a last check, a colour that neither the photo nor the draft has goes back between the two. Finals of this route differ from v1.6.7.
- What is put back can no longer be made out (`optional/seamless.py`): one standard for every route, hard to see even zoomed in. Each material takes the light and colour of the same material around it, what the AI drew faithfully is not replaced, and the border runs where both pictures agree. Before delivery every box is checked for a step in tone, a broken line and a change of grain. If a join still shows, twigs or fruit stay as the AI drew them, while text and people move the whole photo to "original pixels + G light & colour". With 312 random boxes on 13 real photos, the old paste left 213 above the visible limit; now one is delivered slightly above it. "G direct" finals with keep boxes differ from v1.6.7.
- On "G direct" and on "original pixels + G light & colour", a whole thing with a clear colour of its own (a golden mat) is turned back when the AI changed its hue too much; photos without such a thing do not change.
- On "original pixels + G light & colour" only boxes around signs and lettering are held at their brightness, and are let go when their edge would show; boxes around twigs, fruit or people change with their surroundings.
- Sky: the step that leaves out clouds only the AI drew no longer leaves a grey patch or a hard edge in the middle of the sky, and white clouds in a blue sky no longer turn purple.
- Receipts gain `summary.commit`, the commit the code comes from, so two builds of one version can be told apart.
- Instructions: a second look for lettering outside the boxes, cut-off letters at an edge may be cropped, the signpost, source sentence and saving note are copied word for word, and a photo that became darker or brighter overall is described as such.
- Installation: a new workflow, `release-zip.yml`, attaches `photographic-studio.zip` to each published Release; the three READMEs link straight to that zip, and their outdated passages are corrected.
- Merged after v1.6.7 and released with this version: `pipeline.py` records options it does not know in the receipt (`summary.unknown_options`) and on stderr, and still delivers; tests check the options written in the docs.

## v1.6.7

补抽只看客观硬伤，四边裁切按清单判断。

- 补抽第 2 张 G 只剩两种情况：能指出具体位置的结构画崩，或命令返回 `REDRAW_G`（拼图、构图变了、对不上、`time_shift` 日夜光色颠倒、`clipping` 新增大片死白死黑）。每张最多补抽一次；变软、纹理变平、光色不理想只记进回执。补抽原因用 `--redraw-reason` 写进回执。
- 新增 `optional/redraw_checks.py`，检查 `time_shift` 和 `clipping`。第 2 稿仍有这两种问题时直接快速 N 直出。
- 原片极暗或 keep 超过画面 40% 时，两稿都先试“原片像素 + G 光色”，裁切和高光保护后的候选通过检查才交付。
- 构图新增四边检查：边缘有明确干扰物、裁掉不伤主体也不切文字时必须裁；仍守 75% 面积和长边 1000 像素的底线。

A second G draft only for objective failures, and a four-edge crop checklist.

- A second G draft is drawn in two cases only: broken structure whose place can be named, or `REDRAW_G` from the command (collage, changed framing, no match, `time_shift` for swapped day and night light, `clipping` for large new white or black areas). At most once per photo; softness, flatter texture and less than ideal light or colour are only recorded. `--redraw-reason` writes the reason to the receipt.
- New `optional/redraw_checks.py` checks `time_shift` and `clipping`. If the second draft still has either, quick N is delivered directly.
- For very dark originals, or keep boxes over 40% of the frame, both drafts first try "original pixels + G light & colour"; the candidate is delivered only if it passes the checks after crop and highlight protection.
- New four-edge check: a clear distraction at an edge must be cropped when that harms neither the subject nor any text, still within the 75% area and 1000 px long-side limits.

## v1.6.6

夜景开关接入“原片像素 + G 光色”路线，并清理参考文件。

- `look_route.py`：夜景（`--genre=night`）或极暗原片改用夜景方式迁移光色，回执记 `night_mode`；裁切也守 75% 面积和长边 1000 像素的底线，达不到就不裁，照常交付。
- 参考文件去掉已移到 `legacy/v1.4` 的旧文件引用；裁切底线写清“硬下限”和“软提醒”两层；`night.md` 的旧数值例子改为只写方向。

The night switch now reaches the "original pixels + G light & colour" route, and the reference files are cleaned up.

- `look_route.py`: night scenes (`--genre=night`) and very dark originals use the night transfer, recorded as `night_mode` in the receipt; crops on this route also keep the 75% area and 1000 px long-side limits, otherwise the photo is delivered uncropped.
- References no longer mention files moved to `legacy/v1.4`; crop limits are written as two tiers (hard limit, soft warning); the old numeric example in `night.md` is replaced by direction only.

## v1.6.5

运行可靠性的轻量改动，不改光色算法、路线、阈值和提示词；`--g-direct` 与 `--quick-n` 的成片在回归夹具上逐像素不变。

- `pipeline.py` 回执新增 `summary` 块（只增不改原有字段）：skill_version、mode、source_file、原片尺寸、成片尺寸、成片文件是否存在、g_draw、status、成片标签、是否重构。读不到的值记 null 并列进 `summary.missing`，不猜。`g_draw` 只记命令行写了的 `--g-draw`，所以 SKILL.md 第 4 步第 1 张也要写 `--g-draw=1`。回执里 `pipeline.py` 的版本标记改为 v1.6.5；其他脚本未改，仍显示原版本。
- 新增 `optional/batch_check.py`：一条消息 2 张以上时，开头 `start` 核对张数，结尾 `end` 逐张核对回执和本地成片 .jpg（存在且非空）。合法的未交付（没补抽的 REDRAW_G、STOP）和缺原片只标出状态，让模型如实说明，不要求重试。
- 两张测试夹具（`improve/08_book_showcase.jpg`、`real_g/b2_10/original.jpeg`）去掉拍摄时间和时区，像素不变。

Light run-reliability changes; light/colour, routes, thresholds and prompts are unchanged, and `--g-direct` / `--quick-n` outputs are pixel-identical on the regression fixtures.

- `pipeline.py` receipts gain a `summary` block (added only; no existing field changes): skill version, mode, source file, source and output size, whether the output file exists, g_draw, status, label, reframed. Unreadable values are null and listed in `summary.missing`, never guessed. `g_draw` records only an explicit `--g-draw`, so SKILL.md step 4 now passes `--g-draw=1` on the first draw too. The receipt's `pipeline.py` version marker is now v1.6.5; other scripts are unchanged and keep their markers.
- New `optional/batch_check.py`: for 2+ photos in one message, `start` checks the count and `end` checks each receipt and the local final .jpg (exists, not empty). Legitimate non-deliveries (REDRAW_G not redrawn, STOP) and missing originals are labelled for the model to report honestly; no retries are demanded.
- Two test fixtures (`improve/08_book_showcase.jpg`, `real_g/b2_10/original.jpeg`) lose their capture time and time zone; pixels unchanged.

### 仓库工具（v1.6.4 之后合并，随 v1.6.5 一起记录；不影响 Skill）

新增 `tools/blindtest/`：同位点按切换盲测工具（对齐画框、每批含两道同图哨兵、答案表与页面分离、自动计分并判定合并门槛：无倒退且净胜）。测试照片放在本地 `blindtest_data/`，不进仓库。Skill 本身没有改动。

Added `tools/blindtest/`: same-position tap-to-toggle blind tests (frame alignment, two identical-image sentinels per batch, answer key kept out of the page, automatic scoring with the merge gate: no regression and a net win). Test photos stay in a local `blindtest_data/` folder and are never committed. The Skill itself is unchanged.

## v1.6.4

只更新构图判断的三处文字：近景画框不算杂物，保留主体运动方向的空间和平衡画面的留白，强竖线与画框留出空隙。其余与 v1.6.3 相同。

脚本未改动，回执中的版本标记仍显示 v1.6.3，属正常。

Only three composition guidelines changed: keep foreground framing, preserve space for subject movement and visual balance, and leave room between strong vertical lines and the frame edge. Everything else is the same as in v1.6.3.

The scripts are unchanged, so the version shown in receipts is still v1.6.3. This is expected.
