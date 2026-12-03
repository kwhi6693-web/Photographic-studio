# 盲测回归工具 / Blind test

在同一位置点照片，切换同一张照片的两个版本。每批有两道同图哨兵。作答后用私有答案表计分，判断候选版本是否达到合并门槛。

## 准备照片

```text
blindtest_data/
├── photos/
│   ├── s1/
│   │   ├── original.jpg
│   │   ├── v1.6.3.jpg
│   │   ├── v2.0-rc1.jpg
│   │   └── PROTECTED
│   └── o2/
└── sets/
    └── holdout.txt
```

`blindtest_data/` 已由 Git 忽略。每张照片一个文件夹，文件名对应版本，支持 `.jpg`、`.jpeg`、`.png`。常规出题会跳过缺少版本或无法对齐的照片，并列出原因。验收清单中只要有照片无法入题，就列出原因并停止出题。

有需要保留的拍摄意图时，在照片文件夹里放一个 UTF-8 的 `PROTECTED` 文本文件。第一行写一句话，例如「故意压暗环境，只留窗边一束光」。第一行留空时出题会停止。意图只写入私有 `key.json`，作答后随计分报告展示。剪影、硬光强反差、有意保留的氛围色或构图、素雅的雾天或雨天都适合考虑。

`sets/holdout.txt` 每行写一个照片 ID，`#` 开头的行和空行跳过。建议放 8 张，其中 3 张受保护。设计方案时选常规训练用的 ID，避免用默认的 `--ids all` 连验收照片一起选入。准备合并前用验收照片跑一次。没过关就回看方案方向，避免针对某一张改。每过 2–3 个大版本，换掉 2–3 张已经看熟的照片。

## 出题

```sh
python3 tools/blindtest/make_set.py --data blindtest_data --candidate v2.0-rc1 --baseline v1.6.3 --g-draft new --ids s1,o2 --inline
python3 tools/blindtest/make_set.py --data blindtest_data --candidate v2.0-rc1 --baseline v1.6.3 --g-draft new --set holdout --mode full --inline
```

| 选项 | 作用 |
|---|---|
| `--g-draft same\|new` | 必填。`same` 是同一张 G 稿，只改后处理。`new` 是 G 稿会变，例如改读片或提示词。 |
| `--ids s1,o2` | 只测指定照片，默认 `all`。与 `--set` 二选一。 |
| `--set holdout` | 从 `sets/holdout.txt` 选验收照片。 |
| `--force-holdout` | 放行同一候选的第二次及后续验收出题，并记录次数。 |
| `--gate normal\|parity` | 默认 `normal`。只整理代码且效果应一致时用 `parity`。 |
| `--mode tone` | 默认。对齐画框，裁到公共区域，只比较光色。 |
| `--mode full` | 比较整张照片。两张图放在原片比例的同一个框里居中显示。 |
| `--inline` | 每批额外输出一个单文件 HTML，内嵌图片，长边 ≤ 1800 px，JPEG 90。 |
| `--seed N` | 固定随机顺序，便于复现。 |
| `--max-questions 10` | 每批题数上限，默认 10。 |

每张照片出两题，两侧对调，题号相差至少 4（小批至少 3）。每批有两道同图哨兵。出题时将规则写入 `key.json`。答题页没有版本名或照片意图，请只发答题页。

验收出题次数按 `runs/*/key.json` 中的 `set: holdout` 和原样候选名统计。重复出题用新目录保留此前记录。自定义 `--out` 时，验收运行目录须直接位于 `blindtest_data/runs/` 下。次数约束依赖候选名和保留的历史记录。每次出题至少需要一张可用的常规照片。

## 作答

打开 `runs/<run>/batchN/page/index.html` 或单文件版。点照片切换，两张都看过才能选。选「图 1 / 图 2 更好」后，分别选把握度和能否发布。「差的这张不想发」会自动选中「明显更好」，可手动改回「略好一点」。若改选「两张都能发」，则恢复最近一次手选的把握度。此前没手选过就需要重新选。选「无明显差异」时直接进下一题。做完复制每批结果，例如 `1-03 2 明显 都能发 清透`。

## 计分

```sh
python3 tools/blindtest/score.py --run blindtest_data/runs/<run> --answers batch1.txt batch2.txt
```

重算 v1.6.7 旧结果示例：`python3 tools/blindtest/score.py --run blindtest_data/runs/<旧运行目录> --answers <旧答案第1批.txt> <旧答案第2批.txt>`。

- 哨兵有一题答错，整批作废。每张照片的两题都选同一版本才算胜，否则算平。
- 常规照片上，基准 2:0 胜且至少一次标「不想发」即为倒退。没有倒退时，`normal` 要求候选在常规照片上赢得更多，`parity` 允许打平。
- 受保护照片上，只要有一题选基准且标「不想发」就否决。`same` 下基准 2:0 胜也否决。`new` 下基准 2:0 胜且至少一题标「明显」才单独否决。若至少有三张受保护照片且全部基准 2:0 胜，整体也否决。
- G 稿变化时，单张照片可能因生成结果的随机性出现两次都偏好同一版。同版本自比也出现过这种现象，所以两次都标「略好」的单张损失仅记警告，除非触发上面的整体否决。
- 单次偏向某版、另一次选平会在报告中单列，供回看。旧答案的把握度记为「未标」。缺少 `g_draft` 的旧答案表沿用旧格式解析答案，并按常规照片及 `normal` 门槛计分。
- 退出码为 0（通过）、1（未通过）、2（缺答案或有批次作废）。同时写入 `result.json`。

## OpenCV

`tone` 模式对齐不同画框需要 OpenCV（`opencv-python-headless`）。没有 OpenCV 时，接受同尺寸或同比例的版本。同比例会缩放到同尺寸并假定画框一致，其他照片会被跳过并提示。`full` 模式可在两种环境中使用。

### 对比两批运行回执

```bash
python3 tools/blindtest/compare_runs.py blindtest_data/run_A blindtest_data/run_B
```

输入为两个目录，把 `A_1_receipt.json`、`B_1_receipt.json` 之类的回执放在各自目录下。工具按数字配对，只向终端输出 Markdown 表格。使用稿次表示成片实际用到的 G 稿，G 调用计数包括补抽但最终走 N 的运行；第 2 稿比例以已知使用稿次的成片为分母，另报发生补抽的比例。缺失或无法确定的指标单独显示，并排除在对应分母外。
