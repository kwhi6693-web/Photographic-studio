# Tests

Evidence that does not depend on anyone's word. Run `pip install -r tests/requirements.txt && python -m pytest tests -rx`.

The tests live outside `photographic-studio/`, so the installable package and its `SHA256SUMS.txt` are unchanged.
The tools are run unmodified, each as its own process, the way an agent runs them.

| File | What it proves |
|---|---|
| `synth.py` | Scenes built from fixed seeds (day, museum, night) whose light is known by construction, and defects that each break one rule of `references/physics.md` |
| `test_manifest.py` | The package is exactly what `SHA256SUMS.txt` lists |
| `test_tools.py` | Every tool starts; grading is deterministic and keeps to its limits |
| `test_pipeline.py` | The default route's promises: same input gives the same output, the final keeps the original's size and fine detail, light G invented is mostly blocked, light G removed is put back, a wrong scene is refused, an invisible edit is never a clean pass |
| `test_g_first.py` | The opt-in light route checks the raw draft and aligned pixels, restores keep regions on both backends, and verifies the default 2% residual gate and byte-identical legacy delivery on synthetic fallbacks |
| `test_checkers.py` | Which defects `physics_check.py` reports, and that it does not accuse an honest edit |
| `test_real_g.py` | Fifteen real G outputs from two of the owner's batches in an LLM agent with image generation (`fixtures/real_g/`, `b1_*` and `b2_*`): each must take the route written down for it (G kept on all but `b2_01` and `b2_05`, where N direct was checked by eye to be right), pass the physics checks, and not raise the leftover-glow flag |
| `test_improve.py` | v1.2.0: on three real photos the 2026-11-15 run left nearly unchanged (lake, book, gate), briefs written under the new rules give moves that are visible in their own areas and pass the physics checks; a move nobody can see is strengthened; an ellipse lift around the gate leaves a halo in the sky, which is found and moved onto the building; a brief without moves is reported |
| `test_keep_regions.py` | `keep_regions.py` (v1.1.0): a whole-frame cast stays out of a `colour` region and nothing outside changes; on b2_01 a `content` region removes what G repainted, keeps the scene's warmth and leaves no visible seam; a box cut through smooth sky is reported as a seam |
| `test_settle.py` | `settle.py` only removes what is over a limit and leaves a light edit as the brief chose it; `--bands` keeps the old floor lift and anchoring for comparison |
| `test_engine.py` | The engine replays recorded runs offline and takes the same routes; a missing key is reported, never called; the brief is clamped and portraits stop; eval harness, HTTP service and full-resolution output work |
| `test_full_res.py` | `full_res.py` carries an edit made at a smaller size back to the original's size with the original's detail |
| `test_selfcheck.py` | `selfcheck.py` lists only the libraries the tools need |
| `test_v168.py` | v1.6.8 colour reading: untagged and sRGB photos match v1.6.7 pixel for pixel on all three routes; a Display P3 photo equals v1.6.7 run on the converted original; a broken tag still delivers |
| `test_v168_seamless.py` | v1.6.8: nothing put back can be made out. Boxes are placed on real photos automatically and all three routes run through the pipeline; the finals are measured by a check that does not know how they were made. A drawn copy of the 2026-12-27 flower arrangement (mat, wall, twig, label) fails with the old paste and passes with the new one; what still shows is let go or changes the route; a golden mat drawn brown is golden again on every route (direct, lifted, not lifted, exhibit), and photos without such a thing keep every pixel |
| `test_v168_look_finish.py` | v1.6.8: drafts that are far too dark change the route, and the photo made from them is not grey, not more vivid, and has no new edges. On eight photo and draft pairs no colour appears that neither the photo nor the draft has, and no spot on an even surface; window panes, a display stand, a lake and sunlit tiles are not taken for sky; a sky that fades to white or to a sunset gets no clouds and no line, thin clouds and a white building beside the sky stay as they are, and a dark sky does not glow |
| `test_v168_docs.py` | The fixed Chinese and English delivery lines are all there, and the reading, prompt, crop and redraw rules match v1.6.7 |
| `test_release_zip.py` | The build-and-check step of `release-zip.yml`, run for real; a changed or unlisted file stops it |
| `test_real.py` | The same questions on the owner's ten real photos (`fixtures/real/`), including the originals of all six taste samples; every defect tested there was first judged by eye. It also feeds the six approved finals in as G and requires that the glow check stays quiet on them |

## v1.6.7 pixel compatibility

The pixel regression fetches the v1.6.6 tag at depth 1 in a temporary Git repository and verifies its pinned commit before running it. The real-fixture false-positive test is independent of that baseline. When a later PR intentionally changes output pixels, list the affected fixtures and expected changes in the PR and explicitly update the pixel baseline.

v1.6.8 does so for Display P3 originals, which are now converted to sRGB first. In `test_v167.py`, `b2_01`–`b2_04` and `10_cafe_counter` are compared with v1.6.7 run on the converted original; every other fixture keeps the v1.6.6 comparison. It also does so inside keep boxes, which are put back in another way (`c1_04`, `c1_05`, `10_cafe_counter`): there only the pixels away from the boxes are compared. In `test_keep_regions.py`, the `03_canal` "nothing changed" check compares with the converted original.

## Known gaps

Shown as `xfail` in the test output. They are recorded, not fixed: changing a threshold must be shown not to make
any other photo worse, and these tests are the means to show that.

**On real photos** (each seen by eye before it was written down):

| Photo | Defect | What happens |
|---|---|---|
| clock tower, arcade, glass lotus, canal, willow, blue vase | white, black or crunchy rims along strong edges | `physics_check.py` passes them. A regional edge-gain measure catches them, but it scored real G shadow detail (2026-11-13 batch) as high, so it is reported (`edge_contrast_gain_info`), not used |
| orchid panels | invented glow on a mid-dark wall (L* ~30) | not caught. v1.0.1 removed it only by falling back to N direct; with the G route now preferred it is delivered (~17 L*). Three fixes each also hit approved or real G lifts. Not yet seen on a real G output |
| glass sunflowers (synthetic glow) | v1.0.9: the museum-strength step no longer runs for a photo that is merely under a floor, and it used to press this leftover glow under 3 L*; about 4.6 L* now remains, under the 5 L* at which `look_transfer.py` flags it | not yet seen on a real G output |

**Fixed in v1.0.9:** blue vase with the approved final as G — the fixed museum level-3 grade stacked clarity 0.4 on G's own local contrast (harsh gold rims, edge gain 0.86); the G route is now delivered as it is.

**Fixed in v1.0.2:** shade turned warmer than the light (the sky was counted as "lit"). G's invented glow on a dark background used to reach the final (4–9 L* above its surroundings on
sunflowers, night tower, glass lotus, blue vase; once with a clean `DELIVER`). Now 0.8–1.8, with G's look kept.
`test_real.py` also guards the six approved finals: fed in as G, the glow handling must leave them alone.

**On synthetic scenes only:**

| Scene | Defect | Note |
|---|---|---|
| museum | ring of light around the exhibit | caught on all ten real photos: the synthetic exhibit is unlike real ones |
| night | whole frame lifted flat | `intensity_check.py` objects; caught on the real night photo |
| museum | exhibit highlights pressed down | not separable from `grade.py`'s own highlight recovery; `look_transfer.py` puts back light G removed |

What did not go wrong: on all ten real photos, an unchanged photo and an honest global edit were never accused;
a texture-wiped G still gave a final with the original's detail; the same input gave byte-identical output.

## 中文

这里的测试不依赖任何人的说法。合成场景的光线由构造决定，缺陷逐条对应 `references/physics.md` 的规则；工具原样运行，不做修改。
测试放在安装包之外，安装包和哈希清单不变。`fixtures/real/` 是仓库所有者的十张真实照片（含六组口味样本的原片），`fixtures/real_g/` 是两批共 15 组真实 G 稿。输出里的 `xfail` 是已记录、尚未修的漏报（见上表），真实照片上的每一条都先用眼睛确认过。
