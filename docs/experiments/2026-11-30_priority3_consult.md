# 2026-11-30 · 第三优先：明牌会诊（v1.6.5 基线）

> 实验记录，只记结论，不改代码和修图规则。照片和成片属于作者私有，不进仓库。
> Experiment record only — no code or rule change. Photos stay private and are not committed.

## 结论 / Outcome
- **止损：v1.6.5 保持不变。** 4 张照片里没有满足定稿条件的共同短板（两位评审都判"2 明显"、至少 2 张、方向和所在层一致）。
- **Stop: v1.6.5 unchanged.** No shared weakness met the agreed bar (both reviewers at "2 – clear", on ≥ 2 photos, same direction and same layer).

## 方法 / Method
- 原因：找不到合适的非人像修图师，原定"人工精修对比"改为明牌会诊。
- 样本：4 张跨题材原片（晴天城市建筑、阴天湖景、很暗的中式室内厅堂、甜品静物），在 ChatGPT iOS 的同一个对话里用 v1.6.5 批量各跑 1 次，不挑稿。batch_check：start 4/4，end `ALL_OK`。
  - 定稿原本要求每张单独开对话；这里改成了同一对话批量跑，结论里注明这一点。
- 路线：3 张走 G 直出 + 细节贴回（其中 1 张用了第 2 稿）。厅堂走了 look 路线（原片像素 + G 光色），原因是它满足 very_dark：源码要求全图中位 L* < 15，并且 L* < 20 的像素占比 > 60%（`optional/look_route.py` 的 `triggers()`）。该样本回执的 `look_trigger` 为 `median_L 7.3`、`dark_share 0.68`、`very_dark true`。这个自动分流发生在 `--g-direct` 拿到可用的 G 第 1 稿之后。
- 会诊：Claude 和 Gemini 背靠背，各自按六类清单填写；用户的一句痛点在两份都填完后才亮出来，只作佐证。

## 会诊结果 / Findings
| 照片 | Claude | Gemini | 用户痛点（指原片）| 成片是否改善 |
|---|---|---|---|---|
| 晴天城市建筑 | 色彩 2：天空过蓝（G 层）| 影调 2：天空压得太暗（G 层）| 地标不突出，天空灰蒙 | 是。成片改善了用户指出的问题；两位评审对天空分别指出色彩和影调问题，未形成共同观察项 |
| 阴天湖景 | 无 | 无 | 灰蒙蒙，缺层次 | 部分改善 |
| 很暗的中式厅堂 | 光 2：G 的暖光没带到成片（后处理层）| 影调 1：暗部偏沉（后处理层）| 偏暗不均，暗部细节丢失 | **否**，全图中位 L* 从 7.3 降到 6.8（原片和成片的全图统计）|
| 甜品静物 | 质感 1（1:1 看有轻微重画）| 质感 1 | 偏闷偏暗 | 是 |

## 观察项与重开条件 / Watch item and reopen trigger
- **观察项**：很暗原片走 look 路线后，暗部改善受限（单样本，Claude、Gemini 和用户都指向这张）。本样本的回执有两处相关标记：`LIFT_LIMITED 0.072`，即 G 提亮暗部的幅度超出了原片暗部细节能承载的程度，这部分提亮被限制了；`LOOK_ONLY_PARTLY_CAPTURED 0.487`，这是成片光色与 G 光色的整体接近程度，低于 0.5，说明部分 G 光色没有保留下来。另有 `G_GLOW_NOT_CARRIED 0.011`：G 在没有光源的平坦暗背景上加出的光斑没有带入成片，这是按 v0.3.7 的设计有意不带的。
- 本样本观察到提亮受限、部分 G 光色未保留。这种情况会不会在其他 very_dark 样本上复现，**待验证**。
- **重开触发**：再出现第 2 张满足 very_dark、走 look 路线的照片，并且在第 7 问（改善程度）上满足下面任一条：两位评审都判 2（没改善），或用户判 2。满足就启动盲选。
- **盲选做法**：
  - 把两张样本放进私有的 `blindtest_data/<照片编号>/`，每个文件夹放 `g1.jpg`（G 第 1 稿）和 `look.jpg`（look 路线成片）。
  - 出题：`python3 tools/blindtest/make_set.py --data blindtest_data --candidate g1 --baseline look --mode tone`
  - 计分：用 `tools/blindtest/score.py`，按 README 的作答格式。
- **重开规则讨论的条件**：哨兵全部通过，并且两张样本都是 g1 胜（每张两题都选 g1）。否则关闭这个观察项。
- **单独的验收项（重开后才需要）**：
  1. 暗部偏好要先定下来：以前定过"暗部保持暗"，这次用户嫌暗部细节丢失；
  2. 文字保真：g1 是没做细节贴回的 G 稿，任何改动都必须保住文字、标识和画作。
- 晴天城市建筑的天空：两位评审分别归到不同的类，没有形成共同观察项，不列入。

## 清单改进 / Checklist change
六类清单只问"成片有什么毛病"，漏掉了"没改善"的情况：厅堂成片挑不出硬伤，但几乎没改善。下次会诊加第 7 问：

> **7 改善程度**：原片的主要问题改善了没有？0 已改善 / 1 部分改善 / 2 没改善

## 局限 / Limits
4 张照片、两位 AI 评审加一位用户，结论只用来指导下一步，不能当作定论。
4 photos, two AI reviewers plus the owner: directional only.
