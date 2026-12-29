<p align="center">
  <img src="docs/images/banner.svg" alt="Photographic Studio — Send a photo. Say “fix”. Get one finished photo." width="100%">
</p>

<p align="center">
  <b>English</b> ·
  <a href="README.zh-CN.md">简体中文</a> ·
  <a href="README.zh-TW.md">繁體中文</a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Agent%20Skill-SKILL.md-1d2f63?style=flat-square" alt="Agent Skill">
  <img src="https://img.shields.io/badge/non--portrait-architecture·street·landscape·night·museum-3a5ba8?style=flat-square" alt="non-portrait">
  <img src="https://img.shields.io/badge/python-numpy·Pillow·OpenCV-2b3a55?style=flat-square" alt="numpy Pillow OpenCV">
  <img src="https://img.shields.io/badge/license-MIT-c8963e?style=flat-square" alt="MIT">
</p>

<p align="center">
  <b>Send a photo. Say one word: “fix” (or 「修」).</b><br>
  Like a seasoned retoucher, it first reads what your photo is about — then hands you back one finished image<br>
  that <b>clearly looks better, is still the moment you captured, has light that makes sense, and shows no trace of AI</b>.
</p>

---

## ⚡ Start in 30 seconds

1. Download **[photographic-studio.zip](https://github.com/kwhi6693-web/Photographic-studio/releases/latest/download/photographic-studio.zip)**. On iPhone it goes to Files → Downloads. Don't tap it there: that unzips it.
2. Open a new chat in your AI app. Pick the zip from Files and a photo from Photos, and send them together with:
   `Fix this photo with the attached Photographic Studio`
3. Save the photo marked "save this one". In the same chat, just say **fix** for every photo after that.

Your AI app needs to see and edit images, and ideally run code (Python). See *Capability tiers* for what happens when it can do less. If your app can import skill packages, import this zip and you can say **fix** in any new chat. If you can't find that option, skip it; everything still works.

Everything below explains what it does, how, and the second, developer-only way to run it.

---

## 🎯 What problem it solves

For people who **love taking photos but don't want to spend time on post-processing**.

- Doing it yourself (Lightroom and the like) takes skill and time for every photo.
- One-tap enhance buttons either change almost nothing, or over-process: plastic textures, fake HDR, invented light, details the camera never saw.

Photographic Studio sits in between: **one word, one finished photo**. It reads the photo first, then edits it so that it is clearly better, still the moment you captured (with as little as possible added or removed), with light that obeys real physics, and no AI look. Architecture, street, landscape, night, interiors, still life and museum pieces — **not portraits**.

---

## 🎞️ Before &amp; after

> Left: original. Right: edited with Photographic Studio. All photos were taken by the author.

<table>
  <tr>
    <td><img src="docs/gallery/01_night_skyline_before_after.jpg" alt="City skyline at dusk"><br><sub><b>City skyline at dusk</b> · the dull grey sky turns a clean deep blue and the lit towers stand out</sub></td>
  </tr>
  <tr>
    <td><img src="docs/gallery/02_sea_pier_before_after.jpg" alt="Island bay and pier"><br><sub><b>Island bay and pier</b> · deeper sea and sky, crisper surf under the framing tree</sub></td>
  </tr>
  <tr>
    <td><img src="docs/gallery/03_harbour_street_before_after.jpg" alt="Street down to the harbour"><br><sub><b>Street down to the harbour</b> · haze lifted from the bridge and port, warm sun on the road, a slightly tighter frame</sub></td>
  </tr>
</table>

---

## 🔁 Input &amp; output

**In a chat (the skill)** — input: one or more photos and one word. Output on the main route (tier T1), for each photo, in this order: the finished photo as a .jpg link marked "save this one", one sentence on what changed, and one sentence on whether AI redrew it; when an AI draft was used, that draft follows for comparison. How to save to Photos comes once, at the end. A delivery has this format:

```text
you:  (photo of a street running down to the harbour)  fix
it:   The picture above is an AI draft. Don't save it. Save the finished photo below, marked "save this one".

      Finished photo (save this one): final_01.jpg
      Evening sun falls on the street and the sea, the grey haze in the distance is thinner, and the clutter on the left is cropped out.
      This photo was redrawn by AI; the signs and people are from your original.

      AI draft (for comparison): draft_01.jpg

      To save to Photos: tap the finished photo link and save it to Files → open it in Files → Share → Save Image.
```

On the main route (T1), with two or more photos in one message, it first checks how many photos it received, and at the end checks that each one was delivered; if one was not, it says so. In agents that can do less, the output differs (for example T3 delivers the agent's own G draft); see *Capability tiers*.

<details>
<summary>Show the engine example (developers)</summary>

**On the command line (the engine, prototype)** — input: a photo file. Output: a folder with `final.png` (or `final_full.jpg` at full size, when the photo is larger than the working size and the detail comes from the original), `receipt.json` with every step, its time and the estimated model cost, plus the intermediate files. A real run, replaying a recorded photo of a palace roof:

```text
$ python -m studio_engine.cli run original.jpeg out/
{ "status": "done", "final": "out/final.png", "route": "G 直出 + 细节贴回", "seconds": 6.5, "cost_usd": 0.0 }
steps: brief · G · draw 1 6.5 s
```

(`cost_usd` is 0 here because the replay provider makes no paid call; with a real model API the receipt shows the estimate.)

</details>

---

## 📖 Words used on this page

| Word | Meaning |
|---|---|
| **Skill** | the `photographic-studio/` folder: instructions plus tools that an AI agent follows |
| **Agent / host** | the AI app you chat with. Best is an **LLM agent with image generation** — it can look at a photo and edit it with its own image model — that can also run Python; with less, see *Capability tiers* |
| **G** | the image model of your agent (or of an API). It makes a draft from the brief; usually that draft is delivered after alignment, with protected details pasted back from your original. For very dark photos, or when the draft itself comes out far too dark, only its light and colour are used |
| **N** | this project's own tools: fixed rules, no AI; they align the draft, paste back protected details, crop and protect highlights — and make the photo on their own when no G draft is usable |
| **Director's brief** | what the agent writes after reading the photo: point of interest and style, subject, 2–4 light-and-colour moves (the first is always the key light), protected areas, crop |
| **Label** | how a photo was made: `G direct + detail restore` (default) · `original pixels + G light & colour` (very dark photos, large protected areas, a draft that is far too dark, or when G direct fails) · `N direct` (no usable G draft) · `+ reframe` when cropped. Shown only in the receipt |
| **Receipt** | the record of one photo: protected areas, check results, which G draft was used. Not shown by default; say `show receipt` to get it |
| **Capability tiers** | what the skill does when your agent can't edit images or run Python (T1–T4, below) |
| **Engine** | the same pipeline as a Python program, using model APIs with your own key (developers) |
| **Replay** | an engine test mode that answers from recorded real runs instead of calling a paid model |
| **Route** | (engine) how the photo was made, in the same words as the skill's receipt: `G 直出 + 细节贴回` (AI draft with your details pasted back), `原片像素 + G 光色` (your pixels with the AI's light and colour) or `N 直出` (no AI picture) |

---

## 🎬 How it edits a photo

<p align="center">
  <img src="docs/images/pipeline.svg" alt="Read → Director's brief → G draft → Check &amp; finish → One photo" width="100%">
</p>

**1 · Read the photo** — First it answers *why is this photo worth looking at?* — its point of interest (a story is only one kind; also geometry, light, colour, texture, mood), the subject, the one biggest problem to fix, and the mood that must stay.

**2 · Write a director's brief** — One line of point and style, the subject, and 2–4 **moves that only touch light and colour**. The first is always the key light: gather the light already in the photo on the subject, and keep the corners and shadows as dark as they were. Then the protected areas (all text and signs, people seen clearly, exhibits), each boxed and checked on a preview, and a crop decision with its reason. A brief has this format:

```text
Point | style : a narrow street opening onto the harbour | bright city documentary
Subject       : the sunlit crossing and the sea beyond
Moves         : A let the existing side light gather on the crossing, the corners falling into shade
                B clearer air over the bridge and the port, the sky deepening from the top
                C warm sunlit road, cooler shade
Protect       : 1 shop sign · 2 street sign · 3 taxi · 4 people on the crossing
Composition   : trim the clutter on the left edge so the street leads to the sea; keep at least 75%
```

**3 · The G draft** — Your agent's image model (G) edits the photo once from the brief. The agent compares the draft with your original and, outside the protected areas, looks only for **broken structure**: a subject that is missing, twisted or out of place, or parts added or lost. It draws a second draft — once at most — only when it can point to where the structure broke, or when the tools find a collage, a draft that doesn't line up with your original, day and night light swapped, or large new areas of pure white or black. A softer picture, flatter texture or less than ideal light and colour is only noted in the receipt.

**4 · One command** — The project's own tools (N) take over. Which way the photo goes depends on what they find:

- **Very dark photo, or protected areas over 40% of the frame** (checked on both drafts): it first tries the original-pixels route — **every pixel comes from your original**, only G's light and colour are taken. If that works, the photo is done; if not, it carries on as below.
- **Normal case**: it aligns the draft and, separately, checks that the raw draft still shows the same scene as your original. Then it pastes the protected details back from your original's pixels, trims edges G didn't paint, crops, and protects the highlights.
- **First draft is a collage, is re-framed, can't be aligned, has day and night light swapped, or has large new areas of pure white or black** (`REDRAW_G` in the receipt): the agent draws a second draft.
- **The draft is far darker than your original**: it switches to the original-pixels route with the same draft; no second draft is drawn.
- **G direct fails outright** (on the second draft, or any other hard failure): it tries the original-pixels route, and if that can't be done either, a tools-only quick N edit. If the second draft still has day and night swapped, or large new white or black areas, it goes straight to the quick N edit.

Report-only checks (redrawn texture, invented detail in dark areas, halos or a glowing sky) are only noted in the receipt; the photo is still delivered.

**5 · One photo** — First comes the finished photo as a .jpg link marked "save this one", then one sentence on what changed and one on whether AI redrew it. When an AI draft was used, that draft follows for comparison. On iPhone, tap the finished photo to save it to Files, open it there, then **Share → Save Image** puts it in Photos.

All of this happens **without stopping to ask you**. If nothing works, it says so plainly instead of handing you a bad photo.


---

## 🧭 Four things it never compromises on

| | |
|:--:|---|
| 🔆 | **Expression first** — an edit nobody can see counts as a failure. |
| 📷 | **Still your moment** — same scene, same time, same viewpoint. |
| 🕯️ | **Light that makes sense** — amplify the light already in the photo; never paint light that couldn't exist. |
| 🍃 | **No AI look** — nothing waxy or plastic, no fake detail, no fake HDR. |

---

## 🚀 Installation

There are **two separate ways** to use Photographic Studio. They are different downloads, with different requirements. Most people want option 1.

| | Option 1 · Skill | Option 2 · Engine |
|---|---|---|
| What you download | [photographic-studio.zip](https://github.com/kwhi6693-web/Photographic-studio/releases/latest/download/photographic-studio.zip) | the whole repository (the `engine/` folder uses the skill's own tools in `photographic-studio/`) |
| Who it is for | anyone with an LLM agent with image generation | developers; the future app's back end |
| API key | **not needed** | **needed** — your own OpenAI or Gemini key |
| Who pays for the AI | your agent subscription, as usual | you, per use, on your own API account |
| Where your photos go | to your agent, as in any chat | to the model provider you configure |
| Status | in daily use | prototype; not yet run against a live API |

The skill package has no place for an API key and does not contain the engine. The engine does not need an agent.

### Option 1 · Skill (no API key)

**What you need**: ideally an **LLM agent with image generation** — it can look at a photo and edit it with its own image model — that can also run Python (tier T1, the full result). With Python only, it still edits the photo without AI (T2); see *Capability tiers* below.

**Steps**

1. Download **[photographic-studio.zip](https://github.com/kwhi6693-web/Photographic-studio/releases/latest/download/photographic-studio.zip)**. On iPhone it goes to Files → Downloads. Don't tap it there: that unzips it.
2. Open a new chat in your AI app. Pick the zip from Files and a photo from Photos, and send them together with:
   `Fix this photo with the attached Photographic Studio`
3. Save the photo marked "save this one". In the same chat, just say **fix** for every photo after that.

Your AI app needs to see and edit images, and ideally run code (Python). See *Capability tiers* for what happens when it can do less. If your app can import skill packages, import this zip and you can say **fix** in any new chat. If you can't find that option, skip it; everything still works.

Tested so far on image2.6 (phone and web apps); agents that support `SKILL.md` can use it.

### Option 2 · Engine (your own API key)

<details>
<summary>Show engine setup (developers)</summary>

**What you need**: Python 3.11 or newer; an API key from OpenAI or Google Gemini; the names of the models you want (check the provider's current model list). One model reads the photo and writes the brief; one edits images (G). They can come from the same provider.

**Steps**

1. Get the repository and install the dependencies:
   ```bash
   git clone https://github.com/kwhi6693-web/Photographic-studio.git
   cd Photographic-studio
   pip install -r engine/requirements.txt
   ```
2. Create your configuration and fill in the two model names (`[vision]` and `[editor]`):
   ```bash
   cp engine/config.example.toml engine/config.toml
   ```
   `engine/config.toml` is git-ignored, so it is never uploaded.
3. Provide the key — preferably as an environment variable (or as `api_key` in `config.toml`):
   ```bash
   export OPENAI_API_KEY=...        # or GEMINI_API_KEY=...
   ```
4. Check, then make one small real call to each model:
   ```bash
   cd engine
   python -m studio_engine.cli selftest           # what is configured; no paid call
   python -m studio_engine.cli selftest --live    # one tiny real call per model
   ```

**Good to know**

- Without a key nothing is called: `selftest` reports *NOT CONFIGURED*, and a run stops with *not configured* instead of failing halfway.
- Switching provider or model means editing `config.toml` only (`provider = "openai" | "gemini"`, `model = ...`); no code change.
- Cost: every run writes an estimated cost in `receipt.json`, from the `price_per_call_usd` values in `config.toml`. Your provider's bill is what counts. Use a key made only for this project, with a monthly spending limit, and revoke it when you stop testing.
- Privacy: in this mode your photos are sent to the model provider you configured, under that provider's terms.
- Status: the engine has been tested offline by replaying recorded real runs; it has not yet been run against a live model API.

</details>

---

## 🕹️ Usage

### In a chat (the skill)

| You say | It does |
|---|---|
| `fix` · `修` | read → brief → G draft → one command → one finished photo |
| `non-generative` · `非生成式` · `严格保真` | no G: automatic white balance, dehaze, levels and contrast, then crop and highlight protection (`N direct`) |
| `too warm` · `a bit clearer` | rewrites this photo's brief and redoes it (not stored as a taste for other photos) |
| `show receipt` · `看回执` | how the photo was made, point of interest and style, what was protected, problems found, which G draft was used, why a second draft was drawn |

### On the command line (the engine)

<details>
<summary>Show engine commands (developers)</summary>

| Command | Does |
|---|---|
| `python -m studio_engine.cli run PHOTO OUT_DIR` | one photo → `OUT_DIR/final.png` + `receipt.json` |
| `python -m studio_engine.eval SET_DIR OUT_DIR --runs=2` | every photo in a folder, N times each → comparison sheets + `summary.md` (finish rate, time, cost, run-to-run difference, runs over 2 minutes) |
| `uvicorn service.app:app` | HTTP API for the future app: upload, poll, download, delete (prototype: no accounts or payments) |

</details>

### Capability tiers

It looks at what the host can do first, then decides how to work:

| Tier | Host can… | How the photo is made |
|:--:|---|---|
| **T1** | edit images with a model **and** run Python | G direct + detail restore, or original pixels + G light &amp; colour; quick N direct if no G draft is usable |
| **T2** | run Python only | quick N direct (deterministic, no AI) |
| **T3** | edit images with a model only | the model's edit; its details are not checked against your original, so you are asked to look at any text and signs yourself |
| **T4** | neither | says in one line that it can't edit photos here |

---

## ❓ Questions first-time users ask

**Does it cost anything?** The skill is free (MIT). It runs on your agent. For the tiers that use your agent's image model (T1, T3) you need whatever plan your agent requires for image editing; with Python only (T2) you don't — see *Capability tiers*. The engine uses your own API key; you pay your provider per use.

**Do I need an API key?** Not for the skill. Only for the engine.

**Can I use it on my phone?** Yes — the skill was developed and tested on image2.6 in an iPhone app.

**How do I save the photos to my iPhone?** In the iPhone app it was tested in, the finished photo comes as a .jpg link — tapping it saves it to Files; open it in Files, then **Share → Save Image** to put it in Photos.

**How long does one photo take?** Mostly as long as your agent's image model takes to make one draft; the project's own tools then took 12 to 88 seconds per photo in a phone test (ChatGPT, 4 photos, v1.6.9), about a fifth less in total than v1.6.8, with identical finals. The engine's target is 2 minutes or less per photo.

**Can I send several photos at once?** Yes. It edits them one by one, one finished photo each. On the main route (T1) it also counts them first and checks at the end that none was missed; if one could not be delivered, it says so.

**Will it retouch portraits?** No. People as the main subject are out of scope.

**Will it change what is in my photo?** The aim is not to add or remove anything, and the frame is never extended (it may straighten, correct perspective or crop where that presents the photo better). When your agent can run code, the protected text, signs, people and exhibits are put back from your original; elsewhere, an AI redraw can still differ in small ways, and leaves can look AI-made when you zoom in (a known issue). When it can't run code (T3), that step isn't available, so please check the photo yourself.

**What if I don't like the result?** Say what's wrong in a few words (`too warm`, `a bit clearer`): it rewrites the brief and redoes the photo.

**Where do my photos go?** With the skill: to your agent, as in any chat. With the engine: to the model provider you configured, under its terms.

---

## 🏗️ Architecture

<p align="center">
  <img src="docs/images/architecture.svg" alt="Two entry points — the skill (in an LLM agent with image generation) and the engine — with their deterministic tools" width="100%">
</p>

Two ways in. Both run the same route with the same tools in `photographic-studio/optional/`, and the engine takes its reading rules and its prompt straight from the skill's files, so the two cannot drift apart. Only the step that carries an edit back to a very large photo still comes from the archive (`legacy/v1.4/optional/full_res.py`). Both test sets (with and without OpenCV) run on every pull-request update and every push to `main`, and cover both.

| | Skill in an LLM agent with image generation (`photographic-studio/`) | Engine (`engine/`) |
|---|---|---|
| Status | in daily use | prototype, waiting for an API key |
| Route | latest: G direct + detail restore, or original pixels + G light &amp; colour | the same |
| Who runs the steps | the agent, reading `SKILL.md` | code |
| G (image model) | the host's built-in image tool | an image-editing API (OpenAI / Gemini, set in `config.toml`) |
| Good for | editing photos today | batch evaluation, full-size output where the detail is the original's, the future app's back end |
| Target time | — | ≤ 2 minutes per photo |

API keys are left empty on purpose: set `OPENAI_API_KEY` / `GEMINI_API_KEY` or fill `engine/config.toml` (git-ignored). Details in [`engine/README.md`](engine/README.md).

## 🗂️ Repository layout

```text
photographic-studio/          ← the skill itself (install this folder)
├── SKILL.md                  ← entry point and instructions
├── references/               ← reading, story & style, physics, reframe rules, delivery, capability tiers
│   └── genres/               ← one page per genre: architecture · street · landscape · garden · night · interior · still life
├── optional/                 ← tools (numpy · Pillow · OpenCV, with a no-OpenCV fallback)
│   ├── pipeline.py           ← one command after the G draft: align, restore, crop, protect highlights, receipt
│   ├── look_route.py         ← original pixels + G light & colour
│   ├── quick_n.py            ← deterministic edit when there is no usable G draft
│   ├── keep_regions.py       ← pastes protected details back from the original
│   ├── seamless.py           ← puts them back without a visible join, and checks it
│   ├── keep_preview.py       ← draws the protected boxes for checking
│   ├── reframe.py            ← crop, straighten, perspective
│   ├── check_g_output.py     ← scene-match check: blocks a draft that no longer matches the photo
│   ├── sentinel.py · physics_check.py   ← report-only checks (noted in the receipt)
│   ├── batch_check.py        ← photo count and delivery check for batches
│   └── to_jpeg.py            ← .jpg links that save to iPhone Photos
└── SHA256SUMS.txt
legacy/v1.4/                  ← the archived v1.4 route
engine/                       ← the pipeline as code (prototype)
├── studio_engine/            ← pipeline · model providers · evaluation · CLI
├── service/app.py            ← HTTP API for the future app
└── config.example.toml       ← models and keys (copy to config.toml)
tools/blindtest/              ← blind-test regression tool (the photos stay private)
tests/                        ← tests + real photo fixtures (GitHub Actions on every PR update and push to main)
docs/images/                  ← illustrations for this page
docs/gallery/                 ← the before/after examples on this page
docs/experiments/             ← experiment records
docs/history/                 ← early before/after examples, taste notes and the v0.x changelog (not shipped in the skill)
README.md · README.zh-CN.md · README.zh-TW.md
LICENSE                       ← MIT
```

> The skill's own instructions and references are written in Chinese; any capable agent can follow them.

---

## 📝 Changes

See [Releases](https://github.com/kwhi6693-web/Photographic-studio/releases) for version history.

## 📜 License

The skill — instructions, references and tools — is licensed under the [MIT License](LICENSE) (since 2026-11-14; earlier versions were AGPL-3.0).
The example and test photographs (`docs/gallery/`, `docs/history/taste/`, `tests/fixtures/`, `docs/images/`) are © the author and are **not** covered by this license; please do not reuse them without permission.

---

<p align="center">
  <sub>Photographic Studio · made for non-portrait photography · built together with Claude · code &amp; docs MIT · photos © the author</sub>
</p>
