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
2. 在你的 AI agent 裡安裝它——或者打包成 zip，在新對話裡作為附件發過去。最好是具備生圖能力（能看圖，也能用內建的影像模型改圖）、又能執行 Python 的大模型 agent；能力少一些時它怎麼做，見「能力分級」。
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

> 左為原片，右為目前最新版 v1.6.5 的成片。照片都是作者自己拍的。

<table>
  <tr>
    <td><img src="docs/gallery/01_night_skyline_before_after.jpg" alt="黃昏城市天際線"><br><sub><b>黃昏城市天際線</b> · 灰悶的天空變成乾淨的深藍，亮燈的樓群更突出</sub></td>
  </tr>
  <tr>
    <td><img src="docs/gallery/02_sea_pier_before_after.jpg" alt="海灣與棧橋"><br><sub><b>海灣與棧橋</b> · 海和天更藍更深，樹蔭下的浪花更清楚</sub></td>
  </tr>
  <tr>
    <td><img src="docs/gallery/03_harbour_street_before_after.jpg" alt="通往海港的街道"><br><sub><b>通往海港的街道</b> · 遠處大橋和碼頭去除灰霧，路面灑上暖陽，畫面略為收緊</sub></td>
  </tr>
</table>

---

## 🔁 輸入與輸出示例

**在對話裡（skill）**——輸入：一張或幾張照片，加一個字。走主線（T1）時，每張照片的輸出：成片的 .jpg 連結（用了 G 時，另附所用的 G 稿，標明是中間稿）、一行看點與風格、一個說明怎麼做出來的標籤。交付格式如下：

```text
你：  （一條通向海港的街道的照片）修
它：  中間稿：G 稿（.jpg 連結）
      成片（.jpg 連結）
      看點：窄街盡頭豁然開向海港｜風格：明亮的城市紀實
      G 直出 + 細節貼回＋重構
```

走主線（T1）時，一則訊息有 2 張以上，它會先核對收到了幾張，最後再逐張核對是否都已交付；有沒交付的會直接說明。能力少一些的 agent 輸出不同（例如 T3 交付宿主自己的 G 稿），見「能力分級」。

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
| **Agent / 宿主** | 你在用的 AI 應用。最好是**具備生圖能力的大模型 agent**——能看圖，也能用內建的影像模型改圖——並且能執行 Python；能力少一些時見「能力分級」 |
| **G** | 你的 agent（或 API）內建的影像模型。它按導演單出一版草稿；通常對齊、把要保護的細節從原片貼回後，直接交付這版；原片極暗時只取它的光線和色彩 |
| **N** | 本專案自己的工具：固定規則、不是 AI；負責對齊、貼回要保護的細節、裁切和高光保護；G 稿不能用時由它單獨出片 |
| **導演單** | agent 讀片後寫的方案：看點與風格、主角、2–4 個只動光和色的提升動作（第 1 個固定是主光）、要保護的局部、構圖 |
| **成片標籤** | 這張照片是怎麼做出來的（v1.6.5）：`G 直出 + 細節貼回`（預設）·`原片畫素 + G 光色`（原片極暗、保護區很大，或 G 直出失敗時）·`N 直出`（G 稿不能用時）·裁過的加 `＋重構` |
| **回執** | 一張照片的處理紀錄：保護了哪些局部、檢查結論、用了第幾張 G 稿。預設只記兩行，說「看回執」才給完整紀錄 |
| **能力分級** | 你的 agent 不能改圖或不能執行 Python 時，skill 怎麼做（T1–T4，見下文） |
| **引擎** | 同一套流程寫成的 Python 程式，用你自己的金鑰呼叫模型 API（面向開發者） |
| **重放** | 引擎的一種測試模式：用記錄下來的真實執行結果代替付費模型呼叫 |
| **路線** | （引擎）自動重做階梯裡最終出片的是哪一級，例如 `default`（預設）、`museum_strength`（博物館展品加強主角）、`n_direct`（N 直出） |

---

## 🎬 它怎麼修一張照片

<p align="center">
  <img src="docs/images/pipeline.zh-TW.svg" alt="讀片 → 導演單 → G 出稿 → 檢查與收尾 → 一張成片" width="100%">
</p>

**1 · 讀片**　先回答「這張照片憑什麼值得看」——看點（敘事只是一種，還有幾何、光影、色彩、質感、氛圍）、主角、最需要修的一個毛病、絕不能丟的氣質。

**2 · 寫導演單**　一行看點與風格、點出主角，再寫 2–4 個**只動光和色的提升動作**。第 1 個固定寫主光：讓原片已有的光聚到主角上，四周和暗部保持原來的暗。然後列出要保護的局部（所有文字和招牌、看得清的人、展品），每個都框好、在預覽圖上核對過；最後寫構圖要不要裁、為什麼。導演單的格式如下：

```text
看點｜風格：窄街盡頭豁然開向海港｜明亮的城市紀實
主角      ：灑滿陽光的路口，以及遠處的海
提升動作  ：A 讓已有的側光聚到路口上，四角落進陰影
            B 大橋和碼頭上方的空氣更通透，天空從上往下自然加深
            C 受光的路面偏暖，陰影偏冷
保護      ：1 店招 · 2 路牌 · 3 計程車 · 4 路口的行人
構圖      ：裁掉左邊緣的雜物，讓街道把視線引向海；至少保留 75%
```

**3 · G 出稿**　你的 agent 內建的影像模型（G）按導演單改一次。agent 對照原片看四條硬傷：假光或光圈（或者乾脆不如原片）、大面積畫崩、塗抹發糊像油畫、腦補出原片沒有的細節或像 3D 渲染。看到硬傷就補抽第 2 張——最多兩張。

**4 · 一條指令收尾**　交給本專案自己的工具（N）。照片走哪條路，看它們查到什麼：

- **原片極暗，或保護區合起來超過畫面 40%**（在第 1 張 G 稿時判斷）：先試「原片畫素」路線——**每個畫素都來自原片**，只借 G 的光和色。成功就出片；不成功就照下面繼續。
- **一般情況**：對齊 G 稿，並另外檢查原始 G 稿和原片是不是同一個畫面。然後把要保護的細節從原片畫素貼回、裁掉 G 沒畫到的窄邊、按構圖裁切、保護高光。
- **第 1 張是拼圖、構圖變了或對不齊**（回執顯示 `REDRAW_G`）：agent 補抽第 2 張。
- **G 直出徹底失敗**（第 2 張也不行，或其他硬故障）：先試「原片畫素」路線，做不成再用確定性的快速 N 出片。

只報告不攔截的檢查（紋理被重畫、暗部被腦補、光圈或天空發光）會讓 agent 回到那個位置再看一眼，再交付。

**5 · 一張成片**　你拿到成片的 .jpg 連結（iPhone 上點開先存到「檔案」，再 **分享 → 儲存影像** 就進了「照片」）；用了 G 時，G 稿也一併給出，標明是中間稿；再加一行「看點｜風格」，和一個說明怎麼做出來的標籤。

這些都由它自己處理，**不停下來問你**。都做不成時，它會直接說明，不拿一張不合格的照片交差。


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
| 下載什麼 | `photographic-studio/` 目錄 | 整個倉庫（`engine/` 目錄，加上它預設使用的歸檔工具 `legacy/v1.4/optional/`） |
| 適合誰 | 有具備生圖能力的大模型 agent 的任何人 | 開發者；未來 App 的後端 |
| API 金鑰 | **不需要** | **需要**——你自己的 OpenAI 或 Gemini 金鑰 |
| AI 的費用誰付 | 照常包含在你的 agent 訂閱裡 | 你自己，按用量從你的 API 帳戶扣 |
| 照片送到哪裡 | 送給你的 agent，和平時聊天一樣 | 送給你設定的模型服務商 |
| 狀態 | 日常在用 | 原型；還沒有接真實 API 跑過 |

Skill 包裡沒有填 API 金鑰的地方，也不包含引擎；引擎也不需要 agent。

### 方式一 · Skill（不需要 API 金鑰）

**需要什麼**：最好是一個**具備生圖能力的大模型 agent**——能看圖，也能用內建的影像模型改圖——並且能執行 Python（T1 級，效果完整）。只能執行 Python 時，它仍能不用 AI 出片（T2）；見下面的「能力分級」。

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
| `修` | 讀片 → 導演單 → G 出稿 → 一條指令收尾 → 交一張成片 |
| `非生成式` · `嚴格保真` | 不呼叫 G：自動白平衡、去灰、色階、對比度，再構圖裁切和高光保護（`N 直出`） |
| `太暖了` · `再通透一點` | 按你的話改這張照片的導演單重做（不當成以後所有照片的口味） |
| `看回執` | 保護了哪些局部、四條硬傷檢查、用了第幾張 G 稿；要的話給完整紀錄 |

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
| **T1** | 有圖像編輯模型，也能執行 Python | G 直出 + 細節貼回，或 原片畫素 + G 光色；G 稿都不能用時快速 N 直出 |
| **T2** | 只能執行 Python | 快速 N 直出（確定性工具，不用 AI） |
| **T3** | 只有圖像編輯模型 | 直接交付模型的結果，註明「未做確定性檢查」 |
| **T4** | 都沒有 | 一句話說明在這裡修不了 |

---

## ❓ 第一次用的人常問

**要花錢嗎？** Skill 本身免費（MIT 授權）。它執行在你的 agent 上。用到 agent 內建影像模型的級別（T1、T3）需要支援改圖的那檔方案；只用 Python 的 T2 不需要——見「能力分級」。引擎用你自己的 API 金鑰，按用量向服務商付費。

**需要 API 金鑰嗎？** 用 skill 不需要，只有引擎需要。

**手機上能用嗎？** 能。skill 就是在 iPhone app 裡用 image2.6 開發和測試的。

**在 iPhone 上怎麼存圖？** 在測試用的 iPhone app 裡：G 中間稿長按存到「照片」。成片是 .jpg 連結，點開先儲存到「檔案」，再在「檔案」裡打開 → **分享 → 儲存影像**，就存進了相簿。

**修一張要多久？** 主要取決於你的 agent 的影像模型出一版草稿要多久；本專案自己的工具幾秒鐘就跑完。引擎的目標是每張 2 分鐘以內。

**能一次發好幾張嗎？** 能。它會逐張處理，每張交一張成片。走主線（T1）時還會先核對張數、最後核對有沒有漏掉；有交付不了的會直接說明。

**能修人像嗎？** 不能。以人為主角的照片不在處理範圍內。

**會改動照片裡的內容嗎？** 不會增刪任何東西，不會加入原片之外的畫面（可以拉直、透視矯正或按審美裁切，但從不擴展畫面），你看到的文字、招牌、人物、展品都保留原片。

**不滿意怎麼辦？** 用幾個字說哪裡不對（「太暖了」「再通透一點」），它會改導演單重修。

**照片會送到哪裡？** 用 skill：送給你的 agent，和平時聊天一樣。用引擎：送給你設定的模型服務商，適用它的條款。

---

## 🏗️ 架構

<p align="center">
  <img src="docs/images/architecture.zh-TW.svg" alt="兩個入口——skill（在具備生圖能力的大模型 agent 裡執行）和引擎——以及各自使用的確定性工具" width="100%">
</p>

兩個入口。Skill 走目前路線（v1.6.5），用 `photographic-studio/optional/` 裡的工具；引擎仍走早先的 v1.4 路線，用歸檔在 `legacy/v1.4/optional/` 裡的那份工具（這是它的預設工具路徑，見 `engine/studio_engine/config.py` 的 `DEFAULT_TOOLS`），還沒有遷到 v1.6 路線。PR 更新或推送到 `main` 時，會自動執行有、無 OpenCV 兩套測試，兩邊都涵蓋。

| | Skill 版（在生圖大模型 agent 裡，`photographic-studio/`） | 引擎（`engine/`） |
|---|---|---|
| 狀態 | 日常在用 | 原型，等 API 金鑰 |
| 出片路線 | v1.6.5：G 直出 + 細節貼回，或 原片畫素 + G 光色 | 歸檔的 v1.4 路線（`legacy/v1.4/`） |
| 誰來執行步驟 | agent 讀 `SKILL.md` 自己執行 | 程式 |
| G（影像模型） | 宿主內建的圖像工具 | 圖像編輯 API（OpenAI / Gemini，在 `config.toml` 裡設定） |
| 適合 | 現在修圖 | 批次評測、全尺寸輸出、未來 App 的後端 |
| 目標耗時 | — | 每張 ≤ 2 分鐘 |

API 金鑰特意留空：設定環境變數 `OPENAI_API_KEY` / `GEMINI_API_KEY`，或填進 `engine/config.toml`（不會上傳到 GitHub）。詳見 [`engine/README.md`](engine/README.md)。

## 🗂️ 倉庫結構

```text
photographic-studio/          ← skill 本體（安裝這個目錄）
├── SKILL.md                  ← 入口與說明
├── references/               ← 讀片、看點與風格、物理、構圖規則、交付、能力分級
│   └── genres/               ← 每類題材一頁：建築 · 街頭 · 風光 · 園林 · 夜景 · 室內 · 靜物
├── optional/                 ← 工具（numpy · Pillow · OpenCV，沒有 OpenCV 時有替代實作）
│   ├── pipeline.py           ← G 出稿後的一條指令：對齊、貼回、裁切、高光保護、回執
│   ├── look_route.py         ← 原片畫素 + G 光色
│   ├── quick_n.py            ← 沒有可用 G 稿時的確定性出片
│   ├── keep_regions.py       ← 把要保護的細節從原片貼回
│   ├── keep_preview.py       ← 畫出保護框，供核對
│   ├── reframe.py            ← 裁切、拉直、透視矯正
│   ├── check_g_output.py     ← 場景對應檢查：G 稿和原片對不上時攔下
│   ├── sentinel.py · physics_check.py   ← 只報告不攔截的檢查（agent 再看一眼）
│   ├── batch_check.py        ← 批次時核對張數與交付
│   └── to_jpeg.py            ← 能存進 iPhone 相簿的 .jpg 連結
└── SHA256SUMS.txt
legacy/v1.4/                  ← 歸檔的 v1.4 路線（引擎在用）
engine/                       ← 寫成程式的流程（原型）
├── studio_engine/            ← 流程 · 模型服務商 · 評測 · 命令列
├── service/app.py            ← 給未來 App 用的 HTTP 介面
└── config.example.toml       ← 模型與金鑰（複製成 config.toml）
tools/blindtest/              ← 盲測回歸工具（照片不進倉庫）
tests/                        ← 測試 + 真實照片樣例（PR 更新或推送到 main 時執行 GitHub Actions）
docs/images/                  ← 本頁插圖
docs/gallery/                 ← 本頁的前後對比示例
docs/experiments/             ← 實驗紀錄
docs/history/                 ← 早期前後對比、審美筆記和 v0.x 更新紀錄（不隨 skill 發布）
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
