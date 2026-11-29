# Changelog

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
