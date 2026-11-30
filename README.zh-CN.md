<p align="center">
  <img src="docs/images/banner.zh-CN.svg" alt="Photographic Studio — 一句「修」，一张成片" width="100%">
</p>

<p align="center">
  <a href="README.md">English</a> ·
  <b>简体中文</b> ·
  <a href="README.zh-TW.md">繁體中文</a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/version-1.6.5-c8963e?style=flat-square" alt="version 1.6.5">
  <img src="https://img.shields.io/badge/engine-2.3.1%20prototype-3a5ba8?style=flat-square" alt="engine 2.3.1">
  <img src="https://img.shields.io/badge/Agent%20Skill-SKILL.md-1d2f63?style=flat-square" alt="Agent Skill">
  <img src="https://img.shields.io/badge/非人像-建筑·街景·风光·夜景·展品-3a5ba8?style=flat-square" alt="非人像">
  <img src="https://img.shields.io/badge/python-numpy·Pillow·OpenCV-2b3a55?style=flat-square" alt="numpy Pillow OpenCV">
  <img src="https://img.shields.io/badge/license-MIT-c8963e?style=flat-square" alt="MIT">
</p>

<p align="center">
  <b>发一张照片，说一个字：「修」。</b><br>
  它会像一位后期摄影师那样先读懂这张照片，再交给你一张——<br>
  <b>看得出提升、仍然是你拍的那一刻、光线讲得通、看不出 AI 痕迹</b>——的成片。
</p>

---

## ⚡ 30 秒上手

1. 下载 [`photographic-studio/`](photographic-studio) 目录。
2. 在你的 AI agent 里安装它——或者打包成 zip，在新对话里作为附件发过去。最好是具备生图能力（能看图，也能用自带的图像模型改图）、又能运行 Python 的大模型 agent；能力少一些时它怎么做，见「能力分级」。
3. 发一张照片，说「**修**」。你会拿到一张成片。不用任何设置，也不需要 API 密钥。

下面依次说明它做什么、怎么做，以及另一种只面向开发者的用法。

---

## 🎯 解决什么问题

给**喜欢拍照、但不想花时间修图**的人用。

- 自己用 Lightroom 一类的软件修，每张都要技术和时间。
- 一键增强要么几乎没变化，要么处理过度：塑料感、假 HDR、凭空加光、补出相机没拍到的细节。

Photographic Studio 介于两者之间：**一句话，一张成片**。它先读懂照片，再修到明显更好，同时仍是你拍下的那一刻（不增删任何东西）、光线符合真实物理、看不出 AI 痕迹。适用于建筑、街景、风光、夜景、室内、静物与展品——**不处理人像**。

---

## 🎞️ 前后对比

> 左为原片，右为当前最新版 v1.6.5 的成片。照片都是作者自己拍的。

<table>
  <tr>
    <td><img src="docs/gallery/01_night_skyline_before_after.jpg" alt="黄昏城市天际线"><br><sub><b>黄昏城市天际线</b> · 灰闷的天空变成干净的深蓝，亮灯的楼群更突出</sub></td>
  </tr>
  <tr>
    <td><img src="docs/gallery/02_sea_pier_before_after.jpg" alt="海湾与栈桥"><br><sub><b>海湾与栈桥</b> · 海和天更蓝更深，树荫下的浪花更清楚</sub></td>
  </tr>
  <tr>
    <td><img src="docs/gallery/03_harbour_street_before_after.jpg" alt="通往海港的街道"><br><sub><b>通往海港的街道</b> · 远处大桥和码头去掉灰雾，路面洒上暖阳，画面略收紧</sub></td>
  </tr>
</table>

---

## 🔁 输入与输出示例

**在对话里（skill）**——输入：一张或几张照片，加一个字。走主线（T1）时，每张照片的输出：成片的 .jpg 链接（用了 G 时，另附所用的 G 稿，标明是中间稿）、一行看点与风格、一个说明怎么做出来的标签。交付格式如下：

```text
你：  （一条通向海港的街道的照片）修
它：  中间稿：G 稿（.jpg 链接）
      成片（.jpg 链接）
      看点：窄街尽头豁然开向海港｜风格：明亮的城市纪实
      G 直出 + 细节贴回＋重构
```

走主线（T1）时，一条消息有 2 张以上，它会先核对收到了几张，最后再逐张核对是否都已交付；有没交付的会直接说明。能力少一些的 agent 输出不同（例如 T3 交付宿主自己的 G 稿），见「能力分级」。

<details>
<summary>展开引擎示例（开发者）</summary>

**在命令行里（引擎，原型）**——输入：一个照片文件。输出：一个文件夹，里面有 `final.png`（照片大于工作尺寸时为 `final_full.jpg`）、记录每一步耗时和估算模型费用的 `receipt.json`，以及中间文件。下面是一次真实运行（回放一张已记录的博物馆照片）：

```text
$ python -m studio_engine.cli run original.jpeg out/
{ "status": "done", "final": "out/final.png", "route": "museum_strength", "seconds": 66.7, "cost_usd": 0.0 }
steps: measure 1.3 s · brief · G · finish 26.0 s · settle 33.4 s · n_trim 0.3 s
```

（这里 `cost_usd` 为 0，是因为回放模式不发出付费调用；接上真实模型 API 后，回执里会显示估算费用。）

</details>

---

## 📖 本页用到的词

| 词 | 意思 |
|---|---|
| **Skill** | `photographic-studio/` 这个目录：一份让 AI agent 照着做的说明，加上一组工具 |
| **Agent / 宿主** | 你在用的 AI 应用。最好是**具备生图能力的大模型 agent**——能看图，也能用自带的图像模型改图——并且能运行 Python；能力少一些时见「能力分级」 |
| **G** | 你的 agent（或 API）自带的图像模型。它按导演单出一版草稿；通常对齐、把要保护的细节从原片贴回后，直接交付这版；原片极暗时只取它的光线和色彩 |
| **N** | 本项目自己的工具：固定规则、不是 AI；负责对齐、贴回要保护的细节、裁切和高光保护；G 稿不能用时由它单独出片 |
| **导演单** | agent 读片后写的方案：看点与风格、主角、2–4 个只动光和色的提升动作（第 1 个固定是主光）、要保护的局部、构图 |
| **成片标签** | 这张照片是怎么做出来的（v1.6.5）：`G 直出 + 细节贴回`（默认）·`原片像素 + G 光色`（原片极暗、保护区很大，或 G 直出失败时）·`N 直出`（G 稿不能用时）·裁过的加 `＋重构` |
| **回执** | 一张照片的处理记录：保护了哪些局部、检查结论、用了第几张 G 稿。默认只记两行，说「看回执」才给完整记录 |
| **能力分级** | 你的 agent 不能改图或不能运行 Python 时，skill 怎么做（T1–T4，见下文） |
| **引擎** | 同一套流程写成的 Python 程序，用你自己的密钥调用模型 API（面向开发者） |
| **回放** | 引擎的一种测试模式：用记录下来的真实运行结果代替付费模型调用 |
| **路线** | （引擎）自动重做阶梯里最终出片的是哪一级，例如 `default`（默认）、`museum_strength`（博物馆展品加强主角）、`n_direct`（N 直出） |

---

## 🎬 它怎么修一张照片

<p align="center">
  <img src="docs/images/pipeline.zh-CN.svg" alt="读片 → 导演单 → G 出稿 → 检查与收尾 → 一张成片" width="100%">
</p>

**1 · 读片**　先回答「这张照片凭什么值得看」——看点（叙事只是一种，还有几何、光影、色彩、质感、氛围）、主角、最需要修的一个毛病、绝不能丢的气质。

**2 · 写导演单**　一行看点与风格、点出主角，再写 2–4 个**只动光和色的提升动作**。第 1 个固定写主光：让原片已有的光聚到主角上，四周和暗部保持原来的暗。然后列出要保护的局部（所有文字和招牌、看得清的人、展品），每个都框好、在预览图上核对过；最后写构图要不要裁、为什么。导演单的格式如下：

```text
看点｜风格：窄街尽头豁然开向海港｜明亮的城市纪实
主角      ：洒满阳光的路口，以及远处的海
提升动作  ：A 让已有的侧光聚到路口上，四角落进阴影
            B 大桥和码头上方的空气更通透，天空从上往下自然加深
            C 受光的路面偏暖，阴影偏冷
保护      ：1 店招 · 2 路牌 · 3 出租车 · 4 路口的行人
构图      ：裁掉左边缘的杂物，让街道把视线引向海；至少保留 75%
```

**3 · G 出稿**　你的 agent 自带的图像模型（G）按导演单改一次。agent 对照原片看四条硬伤：假光或光圈（或者干脆不如原片）、大面积画崩、涂抹发糊像油画、脑补出原片没有的细节或像 3D 渲染。看到硬伤就补抽第 2 张——最多两张。

**4 · 一条命令收尾**　交给本项目自己的工具（N）。照片走哪条路，看它们查到什么：

- **原片极暗，或保护区合起来超过画面 40%**（在第 1 张 G 稿时判断）：先试「原片像素」路线——**每个像素都来自原片**，只借 G 的光和色。成功就出片；不成功就照下面继续。
- **一般情况**：对齐 G 稿，并另外检查原始 G 稿和原片是不是同一个画面。然后把要保护的细节从原片像素贴回、裁掉 G 没画到的窄边、按构图裁切、保护高光。
- **第 1 张是拼图、构图变了或对不齐**（回执显示 `REDRAW_G`）：agent 补抽第 2 张。
- **G 直出彻底失败**（第 2 张也不行，或其他硬故障）：先试「原片像素」路线，做不成再用确定性的快速 N 出片。

只报告不拦截的检查（纹理被重画、暗部被脑补、光圈或天空发光）会让 agent 回到那个位置再看一眼，再交付。

**5 · 一张成片**　你拿到成片的 .jpg 链接（iPhone 上点开先存到「文件」，再 **分享 → 存储图像** 就进了「照片」）；用了 G 时，G 稿也一并给出，标明是中间稿；再加一行「看点｜风格」，和一个说明怎么做出来的标签。

这些都由它自己处理，**不停下来问你**。都做不成时，它会直接说明，不拿一张不合格的照片交差。


---

## 🧭 它坚持的四件事

| | |
|:--:|---|
| 🔆 | **表现力第一**——“改了等于没改”算失败。 |
| 📷 | **还是你拍的那一刻**——同一场景、同一时刻、同一视角。 |
| 🕯️ | **光要讲得通**——放大照片里本来就有的光，不画现实中不存在的光。 |
| 🍃 | **看不出 AI**——没有磨皮感、塑料感、假细节、假 HDR。 |

---

## 🚀 安装

Photographic Studio 有**两种独立的用法**，下载的东西不同，要求也不同。大多数人用方式一就够了。

| | 方式一 · Skill | 方式二 · 引擎 |
|---|---|---|
| 下载什么 | `photographic-studio/` 目录 | 整个仓库（`engine/` 目录，加上它默认使用的归档工具 `legacy/v1.4/optional/`） |
| 适合谁 | 有具备生图能力的大模型 agent 的任何人 | 开发者；未来 App 的后端 |
| API 密钥 | **不需要** | **需要**——你自己的 OpenAI 或 Gemini 密钥 |
| AI 的费用谁付 | 照常包含在你的 agent 订阅里 | 你自己，按用量从你的 API 账户扣 |
| 照片发到哪里 | 发给你的 agent，和平时聊天一样 | 发给你配置的模型服务商 |
| 状态 | 日常在用 | 原型；还没有接真实 API 跑过 |

Skill 包里没有填 API 密钥的地方，也不包含引擎；引擎也不需要 agent。

### 方式一 · Skill（不需要 API 密钥）

**需要什么**：最好是一个**具备生图能力的大模型 agent**——能看图，也能用自带的图像模型改图——并且能运行 Python（T1 级，效果完整）。只能运行 Python 时，它仍能不用 AI 出片（T2）；见下面的「能力分级」。

**步骤**

1. 下载 [`photographic-studio/`](photographic-studio) 目录（或它的 zip 安装包）。
2. 如果你的 agent 支持安装 skill（`SKILL.md`），就安装这个目录。
   如果不支持，或者不想安装：把目录打包成 zip，在新对话里作为附件发过去，说一句：
   ```text
   按附件里的 Photographic Studio 处理这张照片
   ```
3. 发一张照片，说：
   ```text
   修
   ```

目前在 image2.6 上实测过（手机与网页版）；支持 `SKILL.md` 的 agent 可使用。

### 方式二 · 引擎（使用你自己的 API 密钥）

<details>
<summary>展开引擎安装步骤（开发者）</summary>

**需要什么**：Python 3.11 或更新版本；OpenAI 或 Google Gemini 的 API 密钥；要用的模型名称（以服务商当前的模型列表为准）。一个模型负责读片、写导演单，一个模型负责改图（G），两者可以来自同一家服务商。

**步骤**

1. 下载仓库并安装依赖：
   ```bash
   git clone https://github.com/kwhi6693-web/Photographic-studio.git
   cd Photographic-studio
   pip install -r engine/requirements.txt
   ```
2. 建立配置文件，填上两个模型名（`[vision]` 和 `[editor]`）：
   ```bash
   cp engine/config.example.toml engine/config.toml
   ```
   `engine/config.toml` 已被 git 忽略，不会上传到 GitHub。
3. 提供密钥——建议用环境变量（也可以填进 `config.toml` 的 `api_key`）：
   ```bash
   export OPENAI_API_KEY=...        # 或 GEMINI_API_KEY=...
   ```
4. 先检查配置，再给每个模型发一次很小的真实调用：
   ```bash
   cd engine
   python -m studio_engine.cli selftest           # 显示配置情况，不产生费用
   python -m studio_engine.cli selftest --live    # 每个模型发一次很小的真实调用
   ```

**需要知道的**

- 没有密钥时不会发出任何调用：`selftest` 显示「NOT CONFIGURED」，修图会直接停下并说明「not configured」，不会跑到一半才失败。
- 换服务商或换模型，只改 `config.toml`（`provider = "openai" | "gemini"`、`model = ...`），不用改代码。
- 费用：每次运行都会在 `receipt.json` 里写一个估算费用，按 `config.toml` 里的 `price_per_call_usd` 计算；实际以服务商的账单为准。建议为这个项目单独建一个密钥，设好每月花费上限，测完就作废。
- 隐私：这种用法会把你的照片发给你配置的模型服务商，适用该服务商的条款。
- 状态：引擎已经用「重放真实运行记录」的方式离线测试过；还没有接真实的模型 API 跑过。

</details>

---

## 🕹️ 使用方法

### 在对话里（skill）

| 你说 | 它做 |
|---|---|
| `修` | 读片 → 导演单 → G 出稿 → 一条命令收尾 → 交一张成片 |
| `非生成式` · `严格保真` | 不调用 G：自动白平衡、去灰、色阶、对比度，再构图裁切和高光保护（`N 直出`） |
| `太暖了` · `再通透一点` | 按你的话改这张照片的导演单重做（不当成以后所有照片的口味） |
| `看回执` | 保护了哪些局部、四条硬伤检查、用了第几张 G 稿；要的话给完整记录 |

### 在命令行里（引擎）

<details>
<summary>展开引擎命令（开发者）</summary>

| 命令 | 作用 |
|---|---|
| `python -m studio_engine.cli run 照片 输出目录` | 一张照片 → `输出目录/final.png` + `receipt.json` |
| `python -m studio_engine.eval 照片目录 输出目录 --runs=2` | 目录里每张照片各跑 N 次 → 对比图 + `summary.md`（完成率、耗时、费用、两次之间的差别、超过 2 分钟的次数） |
| `uvicorn service.app:app` | 给未来 App 用的 HTTP 接口：上传、查询、下载、删除（原型：还没有账号和支付） |

</details>

### 能力分级

它会先看宿主有什么工具，再决定怎么做：

| 级别 | 宿主能力 | 出片方式 |
|:--:|---|---|
| **T1** | 有图像编辑模型，也能运行 Python | G 直出 + 细节贴回，或 原片像素 + G 光色；G 稿都不能用时快速 N 直出 |
| **T2** | 只能运行 Python | 快速 N 直出（确定性工具，不用 AI） |
| **T3** | 只有图像编辑模型 | 直接交付模型的结果，注明「未做确定性检查」 |
| **T4** | 都没有 | 一句话说明在这里修不了 |

---

## ❓ 第一次用的人常问

**要花钱吗？** Skill 本身免费（MIT 许可证）。它运行在你的 agent 上。用到 agent 自带图像模型的级别（T1、T3）需要支持改图的那档套餐；只用 Python 的 T2 不需要——见「能力分级」。引擎用你自己的 API 密钥，按用量向服务商付费。

**需要 API 密钥吗？** 用 skill 不需要，只有引擎需要。

**手机上能用吗？** 能。skill 就是在 iPhone app 里用 image2.6 开发和测试的。

**在 iPhone 上怎么存图？** 在测试用的 iPhone app 里：G 中间稿长按存到「照片」。成片是 .jpg 链接，点开先保存到「文件」，再在「文件」里打开 → **分享 → 存储图像**，就存进了相册。

**修一张要多久？** 主要取决于你的 agent 的图像模型出一版草稿要多久；本项目自己的工具几秒钟就跑完。引擎的目标是每张 2 分钟以内。

**能一次发好几张吗？** 能。它会逐张处理，每张交一张成片。走主线（T1）时还会先核对张数、最后核对有没有漏掉；有交付不了的会直接说明。

**能修人像吗？** 不能。以人为主角的照片不在处理范围内。

**会改动照片里的内容吗？** 不会增删任何东西，不会加入原片之外的画面（可以拉直、透视矫正或按审美裁剪，但从不扩展画面），你看到的文字、招牌、人物、展品都保留原片。

**不满意怎么办？** 用几个字说哪里不对（「太暖了」「再通透一点」），它会改导演单重修。

**照片会发到哪里？** 用 skill：发给你的 agent，和平时聊天一样。用引擎：发给你配置的模型服务商，适用它的条款。

---

## 🏗️ 架构

<p align="center">
  <img src="docs/images/architecture.zh-CN.svg" alt="两个入口——skill（运行在具备生图能力的大模型 agent 里）和引擎——以及各自使用的确定性工具" width="100%">
</p>

两个入口。Skill 走当前路线（v1.6.5），用 `photographic-studio/optional/` 里的工具；引擎仍走早先的 v1.4 路线，用归档在 `legacy/v1.4/optional/` 里的那份工具（这是它的默认工具路径，见 `engine/studio_engine/config.py` 的 `DEFAULT_TOOLS`），还没有迁到 v1.6 路线。PR 更新或推送到 `main` 时，会自动跑有、无 OpenCV 两套测试，两边都覆盖。

| | Skill 版（在生图大模型 agent 里，`photographic-studio/`） | 引擎（`engine/`） |
|---|---|---|
| 状态 | 日常在用 | 原型，等 API 密钥 |
| 出片路线 | v1.6.5：G 直出 + 细节贴回，或 原片像素 + G 光色 | 归档的 v1.4 路线（`legacy/v1.4/`） |
| 谁来执行步骤 | agent 读 `SKILL.md` 自己执行 | 代码 |
| G（图像模型） | 宿主自带的图像工具 | 图像编辑 API（OpenAI / Gemini，在 `config.toml` 里设置） |
| 适合 | 现在修图 | 批量评测、全尺寸输出、未来 App 的后端 |
| 目标耗时 | — | 每张 ≤ 2 分钟 |

API 密钥特意留空：设置环境变量 `OPENAI_API_KEY` / `GEMINI_API_KEY`，或填进 `engine/config.toml`（不会上传到 GitHub）。详见 [`engine/README.md`](engine/README.md)。

## 🗂️ 仓库结构

```text
photographic-studio/          ← skill 本体（安装这个目录）
├── SKILL.md                  ← 入口与说明
├── references/               ← 读片、看点与风格、物理、构图规则、交付、能力分级
│   └── genres/               ← 每类题材一页：建筑 · 街头 · 风光 · 园林 · 夜景 · 室内 · 静物
├── optional/                 ← 工具（numpy · Pillow · OpenCV，没有 OpenCV 时有替代实现）
│   ├── pipeline.py           ← G 出稿后的一条命令：对齐、贴回、裁切、高光保护、回执
│   ├── look_route.py         ← 原片像素 + G 光色
│   ├── quick_n.py            ← 没有可用 G 稿时的确定性出片
│   ├── keep_regions.py       ← 把要保护的细节从原片贴回
│   ├── keep_preview.py       ← 画出保护框，供核对
│   ├── reframe.py            ← 裁切、拉直、透视矫正
│   ├── check_g_output.py     ← 场景对应检查：G 稿和原片对不上时拦下
│   ├── sentinel.py · physics_check.py   ← 只报告不拦截的检查（agent 再看一眼）
│   ├── batch_check.py        ← 批量时核对张数与交付
│   └── to_jpeg.py            ← 能存进 iPhone 相册的 .jpg 链接
└── SHA256SUMS.txt
legacy/v1.4/                  ← 归档的 v1.4 路线（引擎在用）
engine/                       ← 写成代码的流程（原型）
├── studio_engine/            ← 流程 · 模型服务商 · 评测 · 命令行
├── service/app.py            ← 给未来 App 用的 HTTP 接口
└── config.example.toml       ← 模型与密钥（复制成 config.toml）
tools/blindtest/              ← 盲测回归工具（照片不进仓库）
tests/                        ← 测试 + 真实照片样例（PR 更新或推送到 main 时跑 GitHub Actions）
docs/images/                  ← 本页插图
docs/gallery/                 ← 本页的前后对比示例
docs/experiments/             ← 实验记录
docs/history/                 ← 早期前后对比、审美笔记和 v0.x 更新记录（不随 skill 发布）
README.md · README.zh-CN.md · README.zh-TW.md
LICENSE                       ← MIT
```

---

## 📝 更新记录

- **v1.6.5** — 运行可靠性：回执新增 `summary` 块（尺寸、标签、用了第几张 G、缺失字段）；新增 `batch_check.py`，一条消息含 2 张以上照片时，开头核对张数，结尾逐张核对回执和成片 .jpg。出图不变：46 组回归测试在有、无 OpenCV 时均与 v1.6.4 逐字节一致。
- **v1.6.4** — 构图规则：作前景画框的近景树干枝叶不算杂物；保留运动主体前方空间和平衡留白；强竖线离开画框边缘。光色不变。
- **v1.6.3** — 新增路线：原片极暗、保护区合起来超过画面 40%、或 G 直出失败时，走“原片像素 + G 光色”；快速 N 先给暗部去灰再提亮。与 Lightroom 自动盲测（同位置点按切换，含同图哨兵）：8 张 8 胜 0 负（晴天 4、阴天 4；见 v1.6.3 Release）。v1.6.4 Release 引用 v1.6.3 原样成片 12 张 12 胜 0 负（另加食物 2、昏暗室内 1、夜街 1），v1.6.4 未重测光色。单评判人，样本小。早先的 2 胜 0 平 2 负因左右并排测试存在位置偏差而作废。
- **v1.6.2** — 精简安装包：只服务于 v1.4 路线的脚本和参考文件移到 `legacy/v1.4/`；出图结果不变（逐像素一致）。
- **v1.6.1** — 第 1 步读片恢复到 v1.4.1 的深度（题材页、story_style、craft_reading）；未单独做盲测。
- **v1.6.0** — 新增只报告不拦截的检查（纹理被重画、暗部被编造）；改进极暗照片的快速 N；细节贴回更快、小框更稳；成片和 G 中间稿以 .jpg 链接交付。

更早的版本：见 [Releases](https://github.com/kwhi6693-web/Photographic-studio/releases) 和 `photographic-studio/README.md`。

## 📜 许可证

Skill 本身（执行说明、参考文件和工具）采用 [MIT 许可证](LICENSE) 授权（2026-11-14 起；此前的版本为 AGPL-3.0）。
示例与测试照片（`docs/gallery/`、`docs/history/taste/`、`tests/fixtures/`、`docs/images/`）版权归作者所有，**不在**此许可证范围内，未经许可请勿转载。

---

<p align="center">
  <sub>Photographic Studio v1.6.5 · 为非人像摄影而做 · 与 Claude 共同打造 · 代码与文档 MIT · 照片 © 作者本人</sub>
</p>
