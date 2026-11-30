<p align="center">
  <img src="docs/images/banner.zh-TW.svg" alt="Photographic Studio — 一句「修」，一張成片" width="100%">
</p>

<p align="center">
  <a href="README.md">English</a> ·
  <a href="README.zh-CN.md">简体中文</a> ·
  <b>繁體中文</b>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/version-1.6.5-c8963e?style=flat-square" alt="version 1.6.5">
  <img src="https://img.shields.io/badge/engine-2.3.1%20prototype-3a5ba8?style=flat-square" alt="engine 2.3.1">
  <img src="https://img.shields.io/badge/Agent%20Skill-SKILL.md-1d2f63?style=flat-square" alt="Agent Skill">
  <img src="https://img.shields.io/badge/非人像-建築·街景·風光·夜景·展品-3a5ba8?style=flat-square" alt="非人像">
  <img src="https://img.shields.io/badge/python-numpy·Pillow·OpenCV-2b3a55?style=flat-square" alt="numpy Pillow OpenCV">
  <img src="https://img.shields.io/badge/license-MIT-c8963e?style=flat-square" alt="MIT">
</p>

<p align="center">
  <b>發一張照片，說一個字：「修」。</b><br>
  它會像一位後期攝影師那樣先讀懂這張照片，再交給你一張——<br>
  <b>看得出提升、仍然是你拍的那一刻、光線講得通、看不出 AI 痕跡</b>——的成片。
</p>

---

## ⚡ 30 秒上手

1. 下載 [`photographic-studio/`](photographic-studio) 目錄。
2. 在一個具備生圖能力的大模型 agent（能看圖，也能用內建的影像模型改圖）裡安裝它——或者打包成 zip，在新對話裡作為附件發過去。
3. 發一張照片，說「**修**」。你會拿到一張成片。不用任何設定，也不需要 API 金鑰。

下面依次說明它做什麼、怎麼做，以及另一種只面向開發者的用法。

---

## 🎯 解決什麼問題

給**喜歡拍照、但不想花時間修圖**的人用。

- 自己用 Lightroom 一類的軟體修，每張都要技術和時間。
- 一鍵增強要麼幾乎沒變化，要麼處理過度：塑膠感、假 HDR、憑空加光、補出相機沒拍到的細節。

Photographic Studio 介於兩者之間：**一句話，一張成片**。它先讀懂照片，再修到明顯更好，同時仍是你拍下的那一刻（不增刪任何東西）、光線符合真實物理、看不出 AI 痕跡。適用於建築、街景、風光、夜景、室內、靜物與展品——**不處理人像**。

---

## 🎞️ 前後對比

> 左為原片，右為成片。照片都是作者自己拍的。這是 v1.2.6 驗收時同一批跑出的八張（2026-11-20），按交付原樣展示，沒有二次修圖，也沒有從多次結果裡挑。

<table>
  <tr>
    <td width="50%"><img src="docs/gallery/01_sunny_garden_before_after.jpg" alt="晴日園林水池"><br><sub><b>晴日園林水池</b> · 收緊水面框景，樹下的光和層次更分明</sub></td>
    <td width="50%"><img src="docs/gallery/02_rainy_pavilion_bridge_before_after.jpg" alt="雨中亭橋"><br><sub><b>雨中亭橋</b> · 裁出以橋為主角，保住陰雨的柔光，綠色更鮮活</sub></td>
  </tr>
  <tr>
    <td><img src="docs/gallery/03_rainy_koi_pond_before_after.jpg" alt="雨中錦鯉池"><br><sub><b>雨中錦鯉池</b> · 輕手修：魚和漣漪更清楚一點，雨天的氣氛不動</sub></td>
    <td><img src="docs/gallery/04_waterside_pavilion_before_after.jpg" alt="水榭與荷塘"><br><sub><b>水榭與荷塘</b> · 更通透，天更藍，人物與雕花原樣保留</sub></td>
  </tr>
  <tr>
    <td><img src="docs/gallery/05_night_tower_before_after.jpg" alt="夜色中的塔"><br><sub><b>夜色中的塔</b> · 重新取景突出塔和長倒影，黑色夜空裡不添一點假光</sub></td>
    <td><img src="docs/gallery/07_night_street_signs_before_after.jpg" alt="夜晚招牌街"><br><sub><b>夜晚招牌街</b> · 每塊招牌、每位行人都按原樣保留，只做輕微提升</sub></td>
  </tr>
  <tr>
    <td><img src="docs/gallery/06_backlit_canal_before_after.jpg" alt="逆光運河"><br><sub><b>逆光運河</b> · 雲有了體積，天邊的暖光透出來</sub></td>
    <td><img src="docs/gallery/08_sea_bay_pier_before_after.jpg" alt="海灣與棧橋"><br><sub><b>海灣與棧橋</b> · 海更藍更深，浪花更清楚，畫面更開闊</sub></td>
  </tr>
</table>

---

## 🔁 輸入與輸出示例

**在對話裡（skill）**——輸入：一張照片加一個字。輸出：一張成片、一行看點與風格、一個說明怎麼做出來的標籤。下面是測試中的兩次真實交付：

```text
你：  （天窗下枯藤的照片）修
它：  （成片）
      看點：枯藤在幾何天窗下投出交錯影子｜風格：靜謐現代室內，藤影與建築幾何對話
      原片像素 + G 光色 → N 精修
```

```text
你：  （灰牆前紅楓的照片）修
它：  （成片）
      看點：晴日古牆前紅楓與瓦影相映｜風格：清透園林建築，灰磚襯紅葉
      N 直出          ← 圖像模型兩次都把天空壓暗，被檢查攔下，只用確定性調色出片
```

<details>
<summary>展開引擎示例（開發者）</summary>

**在命令列裡（引擎，原型）**——輸入：一個照片檔案。輸出：一個資料夾，裡面有 `final.png`（照片大於工作尺寸時為 `final_full.jpg`）、記錄每一步耗時和估算模型費用的 `receipt.json`，以及中間檔案。下面是一次真實執行（重放一張已記錄的博物館照片）：

```text
$ python -m studio_engine.cli run original.jpeg out/
{ "status": "done", "final": "out/final.png", "route": "museum_strength", "seconds": 66.7, "cost_usd": 0.0 }
steps: measure 1.3 s · brief · G · finish 26.0 s · settle 33.4 s · n_trim 0.3 s
```

（這裡 `cost_usd` 為 0，是因為重放模式不發出付費呼叫；接上真實模型 API 後，回執裡會顯示估算費用。）

</details>

---

## 📖 本頁用到的詞

| 詞 | 意思 |
|---|---|
| **Skill** | `photographic-studio/` 這個目錄：一份讓 AI agent 照著做的說明，加上一組工具 |
| **Agent / 宿主** | 你在用的 AI 應用。必須是**具備生圖能力的大模型 agent**：能看圖，也能用內建的影像模型改圖 |
| **G** | 你的 agent（或 API）內建的影像模型。它先出一版草圖，**只取它的光線和色彩** |
| **N** | 本專案自己的工具：固定規則、不是 AI；負責對齊、貼回要保護的細節、裁切和高光保護；G 稿不能用時由它單獨出片 |
| **導演單** | agent 讀片後寫的方案：看點（敘事、幾何、光影、色彩、質感、氛圍……）、診斷、主角、影調、色彩、不能動的、構圖 |
| **成片標籤** | 這張照片是怎麼做出來的（v1.6.5）：`G 直出 + 細節貼回`（預設）·`原片畫素 + G 光色`（原片極暗、保護區很大，或 G 直出失敗時）·`N 直出`（G 稿不能用時）·裁過的加 `＋重構` |
| **回執** | 一張照片的處理記錄：導演單、提示詞、參數、檢查結論。預設不顯示，說「看回執」才給 |
| **能力分級** | 你的 agent 不能改圖或不能執行 Python 時，skill 怎麼做（T1–T4，見下文） |
| **引擎** | 同一套流程寫成的 Python 程式，用你自己的金鑰呼叫模型 API（面向開發者） |
| **重放** | 引擎的一種測試模式：用記錄下來的真實執行結果代替付費模型呼叫 |
| **路線** | 自動重做階梯裡最終出片的是哪一級，例如 `default`（預設）、`museum_strength`（博物館展品加強主角）、`n_direct`（N 直出） |

---

## 🎬 它怎麼修一張照片

> **v1.6.5 說明：** 下面的步驟描述的是 v1.2.6 的設計。之後交付路線已經改變：多數照片以 **G 直出 + 細節貼回** 交付（你看到的文字、招牌、人物、展品從原片畫素貼回）；原片極暗、或保護區合起來超過畫面 40% 時，走 **原片畫素 + G 光色**。第 4 步的精修與協調屬於舊的 v1.4 路線，已歸檔在 `legacy/v1.4/`。見[更新紀錄](#-更新紀錄)。

<p align="center">
  <img src="docs/images/pipeline.zh-TW.svg" alt="讀片 → 導演單 → 只借光與色 → 精修與檢查 → 一張成片" width="100%">
</p>

**1 · 讀片**　先回答“這張照片為什麼值得看”：看點（敘事只是一種，還有幾何、光影、色彩、質感、氛圍、空間、極簡）、主角、情緒、風格方向；再看光從哪來、顏色怎麼搭、空間怎麼分層。

**2 · 導演單**　先定目標：2–3 個讓這張照片**看得出更好**的提升動作，各自落在一個區域（天空、主體、水面……）；再寫缺陷和不能動的地方，例如：

```text
看點｜風格：暗展櫃中，藍釉與金飾承接展燈｜低調博物館靜物，深藍與暖金分明
提升動作：A 瓶身受光面的體積更立體　B 只在瓶身加濃鈷藍與金色　C 浮雕紋樣的局部反差
主角：中央藍釉瓶；怎麼突出：放大已有受光面的體積與金飾反差，背景保持深暗
影調：黑場保留，高光輕壓，主體中間調展開，局部反差增加
色彩：鈷藍與暖金為主，加強釉色與金飾，收斂臺座偏色
不能動：瓶形、紋樣、頂珠、展簽、玻璃裡的真實反光
構圖：保持——線圖、瓶子與右側映像共同交代展陳
```

**3 · 用 AI 的草圖，護住要緊的部分**　讓你所用 AI 內建的影像模型（G）出一版。通常這一版在對齊、並把文字、招牌、人物、展品從原片畫素貼回之後直接交付。原片極暗或保護區很大時，**只拿走它的光線和色彩**，成片的每一個畫素都來自原片。

**4 · 精修與檢查**　本專案的確定性工具（N）按導演單補齊，再過三道關：

- **物理關**：加亮只落在原本有光的地方；不給展品憑空加光圈，也不把真實的光斑、釉光抹掉；明暗次序、天空漸變、倒影都要講得通。
- **提升關**：每個提升動作都要在它的區域裡看得出來；看不出就一點點加強，前提是物理關仍然通過。會在天空裡留下光圈的動作，自動改成只作用在建築和物體上。
- **力度關**：看得出提升，又不過頭；博物館展品按主角來判斷。

**最後，對你收到的那個檔案**，按「先光、再層次、最後顏色」的固定順序收口一次：物理檢查發現的錯光只在出錯的地方修回（不丟掉 G）；黑場、明暗分離和細微反差不會比原片更平；白牆灰石保持本來的顏色，陽光比陰影暖，不會有哪一塊顏色比周圍濃出一截。

不合格？它會自己換一級更穩的做法重來，直到交出一張合格的成片——**不停下來問你**。

**5 · 一張成片**　只交一張圖，配一行 `看點｜風格`。

---

## 🧭 它堅持的四件事

| | |
|:--:|---|
| 🔆 | **表現力第一**——“改了等於沒改”算失敗。 |
| 📷 | **還是你拍的那一刻**——同一場景、同一時刻、同一視角。 |
| 🕯️ | **光要講得通**——放大照片裡本來就有的光，不畫現實中不存在的光。 |
| 🍃 | **看不出 AI**——沒有磨皮感、塑膠感、假細節、假 HDR。 |

---

## 🚀 安裝

Photographic Studio 有**兩種獨立的用法**，下載的東西不同，要求也不同。大多數人用方式一就夠了。

| | 方式一 · Skill | 方式二 · 引擎 |
|---|---|---|
| 下載什麼 | `photographic-studio/` 目錄 | 整個倉庫（`engine/` 目錄加上 skill 的工具） |
| 適合誰 | 有具備生圖能力的大模型 agent 的任何人 | 開發者；未來 App 的後端 |
| API 金鑰 | **不需要** | **需要**——你自己的 OpenAI 或 Gemini 金鑰 |
| AI 的費用誰付 | 照常包含在你的 agent 訂閱裡 | 你自己，按用量從你的 API 帳戶扣 |
| 照片送到哪裡 | 送給你的 agent，和平時聊天一樣 | 送給你設定的模型服務商 |
| 狀態 | 日常在用 | 原型；還沒有接真實 API 跑過 |

Skill 包裡沒有填 API 金鑰的地方，也不包含引擎；引擎也不需要 agent。

### 方式一 · Skill（不需要 API 金鑰）

**需要什麼**：一個**具備生圖能力的大模型 agent**——能看圖，也能用內建的影像模型改圖。要得到完整效果，它還要能執行 Python；做不到時會怎樣，見下面的「能力分級」。

**步驟**

1. 下載 [`photographic-studio/`](photographic-studio) 目錄（或它的 zip 安裝包）。
2. 如果你的 agent 支援安裝 skill（`SKILL.md`），就安裝這個目錄。
   如果不支援，或者不想安裝：把目錄打包成 zip，在新對話裡作為附件發過去，說一句：
   ```text
   按附件裡的 Photographic Studio 處理這張照片
   ```
3. 發一張照片，說：
   ```text
   修
   ```

目前在 image2.6 上實測過（手機與網頁版）；支援 `SKILL.md` 的 agent 可使用。

### 方式二 · 引擎（使用你自己的 API 金鑰）

<details>
<summary>展開引擎安裝步驟（開發者）</summary>

**需要什麼**：Python 3.11 或更新版本；OpenAI 或 Google Gemini 的 API 金鑰；要用的模型名稱（以服務商目前的模型列表為準）。一個模型負責讀片、寫導演單，一個模型負責改圖（G），兩者可以來自同一家服務商。

**步驟**

1. 下載倉庫並安裝相依套件：
   ```bash
   git clone https://github.com/kwhi6693-web/Photographic-studio.git
   cd Photographic-studio
   pip install -r engine/requirements.txt
   ```
2. 建立設定檔，填上兩個模型名（`[vision]` 和 `[editor]`）：
   ```bash
   cp engine/config.example.toml engine/config.toml
   ```
   `engine/config.toml` 已被 git 忽略，不會上傳到 GitHub。
3. 提供金鑰——建議用環境變數（也可以填進 `config.toml` 的 `api_key`）：
   ```bash
   export OPENAI_API_KEY=...        # 或 GEMINI_API_KEY=...
   ```
4. 先檢查設定，再給每個模型發一次很小的真實呼叫：
   ```bash
   cd engine
   python -m studio_engine.cli selftest           # 顯示設定情況，不產生費用
   python -m studio_engine.cli selftest --live    # 每個模型發一次很小的真實呼叫
   ```

**需要知道的**

- 沒有金鑰時不會發出任何呼叫：`selftest` 顯示「NOT CONFIGURED」，修圖會直接停下並說明「not configured」，不會跑到一半才失敗。
- 換服務商或換模型，只改 `config.toml`（`provider = "openai" | "gemini"`、`model = ...`），不用改程式。
- 費用：每次執行都會在 `receipt.json` 裡寫一個估算費用，按 `config.toml` 裡的 `price_per_call_usd` 計算；實際以服務商的帳單為準。建議為這個專案單獨建一個金鑰，設好每月花費上限，測完就作廢。
- 隱私：這種用法會把你的照片送給你設定的模型服務商，適用該服務商的條款。
- 狀態：引擎已經用「重放真實執行記錄」的方式離線測試過；還沒有接真實的模型 API 跑過。

</details>

---

## 🕹️ 使用方法

### 在對話裡（skill）

| 你說 | 它做 |
|---|---|
| `修` | 讀片 → 導演單 → 出片 → 檢查 → 交一張成片 |
| `精修` | 多出幾個方向，比較後挑最好的一張（更慢） |
| `太暖了` · `再通透一點` | 按你的話改這張照片的導演單重做（不當成以後所有照片的口味） |
| `看回執` | 導演單、提示詞、參數、檢查結論 |
| `看標記表` | 每張照片的處理標記彙總 |

### 在命令列裡（引擎）

<details>
<summary>展開引擎指令（開發者）</summary>

| 指令 | 作用 |
|---|---|
| `python -m studio_engine.cli run 照片 輸出目錄` | 一張照片 → `輸出目錄/final.png` + `receipt.json` |
| `python -m studio_engine.eval 照片目錄 輸出目錄 --runs=2` | 目錄裡每張照片各跑 N 次 → 對比圖 + `summary.md`（完成率、耗時、費用、兩次之間的差別、超過 2 分鐘的次數） |
| `uvicorn service.app:app` | 給未來 App 用的 HTTP 介面：上傳、查詢、下載、刪除（原型：還沒有帳號和支付） |

</details>

### 能力分級

它會先看宿主有什麼工具，再決定怎麼做：

| 級別 | 宿主能力 | 出片方式 |
|:--:|---|---|
| **T1** | 有影像編輯模型，也能執行 Python | G 直出 + 細節貼回，或 原片畫素 + AI 光色 |
| **T2** | 只能執行 Python | 確定性調色直出 |
| **T3** | 只有影像編輯模型 | 直接用模型的結果，並如實說明 |
| **T4** | 都沒有 | 給出讀片與後期建議 |

---

## ❓ 第一次用的人常問

**要花錢嗎？** Skill 本身免費（MIT 授權）。它執行在你的 agent 上，所以需要你的 agent 本身支援改圖的那檔方案。引擎用你自己的 API 金鑰，按用量向服務商付費。

**需要 API 金鑰嗎？** 用 skill 不需要，只有引擎需要。

**手機上能用嗎？** 能。skill 就是在 iPhone app 裡用 image2.6 開發和測試的。

**在 iPhone 上怎麼存圖？** 在測試用的 iPhone app 裡：G 中間稿長按存到「照片」。成片是 .jpg 連結，點開先儲存到「檔案」，再在「檔案」裡打開 → **分享 → 儲存影像**，就存進了相簿。

**修一張要多久？** 在 agent app 裡實測，每張大約 3–4 分鐘，多張會一張一張來。引擎的目標是每張 2 分鐘以內。

**能一次發好幾張嗎？** 能。它會逐張處理，每張交一張成片。

**能修人像嗎？** 不能。以人為主角的照片不在處理範圍內。

**會改動照片裡的內容嗎？** 不會增刪任何東西，不會加入原片之外的畫面（可以拉直、透視矯正或按審美裁切，但從不擴展畫面），你看到的文字、招牌、人物、展品都保留原片。

**不滿意怎麼辦？** 用幾個字說哪裡不對（「太暖了」「再通透一點」），它會改導演單重修。

**照片會送到哪裡？** 用 skill：送給你的 agent，和平時聊天一樣。用引擎：送給你設定的模型服務商，適用它的條款。

---

## 🏗️ 架構

<p align="center">
  <img src="docs/images/architecture.zh-TW.svg" alt="兩個入口——skill（執行在具備生圖能力的大模型 agent 裡）和引擎——共用一套確定性工具" width="100%">
</p>

兩個入口，**同一套規則**。兩邊都呼叫 `photographic-studio/optional/` 裡的同一套確定性工具，所以每次改進兩邊同時生效，測試也同時涵蓋兩邊。

| | Skill 版（在生圖大模型 agent 裡，`photographic-studio/`） | 引擎（`engine/`） |
|---|---|---|
| 狀態 | 日常在用 | 原型，等 API 金鑰 |
| 誰來執行步驟 | agent 讀 `SKILL.md` 自己執行 | 程式 |
| G（光色模型） | 宿主內建的圖像工具 | 圖像編輯 API（OpenAI / Gemini，在 `config.toml` 裡設定） |
| 適合 | 現在修圖 | 批次評測、全尺寸輸出、未來 App 的後端 |
| 目標耗時 | — | 每張 ≤ 2 分鐘 |

API 金鑰特意留空：設定環境變數 `OPENAI_API_KEY` / `GEMINI_API_KEY`，或填進 `engine/config.toml`（不會上傳到 GitHub）。詳見 [`engine/README.md`](engine/README.md)。

## 🗂️ 倉庫結構

```text
photographic-studio/          ← Skill 本體（安裝這個目錄）
├── SKILL.md                  ← 執行說明，入口
├── references/               ← 總則、讀片與處方、七類題材（含園林）、導演單、物理、力度、交付……
│   └── genres/               ← 建築 · 街景 · 風光 · 園林 · 夜景 · 室內 · 靜物與展品
├── optional/                 ← 工具（numpy · Pillow · OpenCV）
│   ├── finish.py             ← 一步出片，含自動重做階梯
│   ├── look_transfer.py      ← 原片畫素 + AI 光色
│   ├── grade.py              ← 按導演單調色
│   ├── settle.py             ← 只去掉超出上限的部分，這張照片的參數說了算
│   ├── full_res.py           ← 把修圖帶回原圖尺寸
│   ├── physics_check.py      ← 自然光物理檢查
│   ├── intensity_check.py    ← 力度檢查
│   └── harmonize.py          ← 最後收口：光、層次、顏色
└── SHA256SUMS.txt
engine/                       ← 流程寫成程式（原型）
├── studio_engine/            ← 流程 · 模型介面 · 評測 · 命令列
├── service/app.py            ← 給未來 App 用的 HTTP 介面
└── config.example.toml       ← 模型和金鑰（複製為 config.toml）
tests/                        ← 測試與真實照片樣例（每次提交自動跑）
docs/images/                  ← 本頁的插圖
docs/history/                 ← 早期的前後對比示例、口味記錄和 v0.x 版本歷史（不隨 Skill 安裝）
README.md · README.zh-CN.md · README.zh-TW.md
LICENSE                       ← MIT
```

---

## 📝 更新紀錄

- **v1.6.5** — 執行可靠性：回執新增 `summary` 區塊（尺寸、標籤、採用第幾次生成的 G 稿、缺失欄位）；新增 `batch_check.py`，一則訊息含 2 張以上照片時，開頭核對張數，結尾逐張核對回執和成片 .jpg。出圖不變：46 組回歸測試在有、無 OpenCV 時均與 v1.6.4 逐位元組一致。
- **v1.6.4** — 構圖規則：作前景畫框的近景樹幹枝葉不算雜物；保留運動主體前方空間和平衡留白；讓明顯的垂直線條與畫面邊緣留出空隙。光色不變。
- **v1.6.3** — 新增路線：原片極暗、保護區合起來超過畫面 40%、或 G 直出失敗時，走「原片畫素 + G 光色」；快速 N 先替暗部去灰再提亮。與 Lightroom 自動盲測（同位置點按切換，含同圖哨兵）：8 張 8 勝 0 負（晴天 4、陰天 4；見 v1.6.3 Release）。v1.6.4 Release 引用 v1.6.3 原樣成片 12 張 12 勝 0 負（另加食物 2、昏暗室內 1、夜街 1），v1.6.4 未重測光色。僅一位評審，樣本數少。早先的 2 勝 0 平 2 負因左右並排測試存在位置偏差而作廢。
- **v1.6.2** — 精簡安裝包：只服務於 v1.4 路線的腳本和參考檔案移到 `legacy/v1.4/`；出圖結果不變（逐像素一致）。
- **v1.6.1** — 第 1 步讀片恢復到 v1.4.1 的深度（題材頁、story_style、craft_reading）；未單獨做盲測。
- **v1.6.0** — 新增只報告不攔截的檢查（紋理被重畫、暗部被編造）；改進極暗照片的快速 N；細節貼回更快、小框更穩；成片和 G 中間稿以 .jpg 連結交付。

更早的版本：見 [Releases](https://github.com/kwhi6693-web/Photographic-studio/releases) 和 `photographic-studio/README.md`。

## 📜 授權條款

Skill 本身（執行說明、參考檔案和工具）採用 [MIT 授權條款](LICENSE)（2026-11-14 起；此前的版本為 AGPL-3.0）。
示例與測試照片（`docs/gallery/`、`docs/history/taste/`、`tests/fixtures/`、`docs/images/`）版權歸作者所有，**不在**此授權範圍內，未經許可請勿轉載。

---

<p align="center">
  <sub>Photographic Studio v1.6.5 · 為非人像攝影而做 · 與 Claude 共同打造 · 程式碼與文件 MIT · 照片 © 作者本人</sub>
</p>
