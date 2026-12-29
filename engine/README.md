# Photographic Studio engine (v3.0.0)

The skill's main route as code. The steps are run by code, the two judgement calls go to model APIs, and everything after the
image model is the skill's own command (`photographic-studio/optional/pipeline.py`): for the same draft the engine and a phone
give the same photo, pixel for pixel.

| Step | Who | Notes |
|---|---|---|
| read + director's brief | vision model API | gets step 1 of `SKILL.md` and the reading references as they are; answers in JSON (`BRIEF_SCHEMA` in `prompts.py`): point and style, light, subject, moves, what to protect, crop |
| portrait? | code | stops with status `unsupported` |
| G | image-editing API | the prompt from `SKILL.md`, with this photo's moves and the extra sentences whose condition holds |
| finish | `pipeline.py --g-direct` | line-up, protected details, crop, highlights, the same fallbacks as in the skill |
| second G | code | only when the command asks for it (`REDRAW_G`); then `--g-draw=2` with the reason it gave |
| no G at all | `pipeline.py --quick-n` | the image model is not reachable: edited directly from the original |
| full size | `full_res.py` (`legacy/v1.4/`) | when the photo is larger than `work_size` and the detail is the original's own; the crop follows at full size. A photo AI redrew stays at the working size: carried back, its detail would show twice |

There is no second copy of the rules or the prompt. If `SKILL.md` loses a sentence the engine needs, the run stops with that
sentence named instead of leaving it out. Until v2.3.1 the engine ran the older v1.4 route with a prompt of its own.

Every run writes `receipt.json` (steps, seconds, model calls, estimated cost) and `tool_receipt.json` (the skill's receipt)
next to `final.png`.

## Setup

```
pip install -r engine/requirements.txt
cp engine/config.example.toml engine/config.toml      # git-ignored
# put the model names in config.toml; put keys in the environment (preferred) or config.toml:
export OPENAI_API_KEY=...        # and/or GEMINI_API_KEY=...
cd engine && python -m studio_engine.cli selftest          # what is configured (no paid call)
python -m studio_engine.cli selftest --live                # one small real call per model
```

Switching provider or model = editing `config.toml` (`provider = "openai" | "gemini" | "replay"`, `model = ...`).
No code change. Use a project-only key with a spending limit, and revoke it when testing is over.

## Use

```
python -m studio_engine.cli run photo.jpg out/                       # one photo
python -m studio_engine.eval eval_set/ results/ --runs=2             # the fixed evaluation set, each photo twice
uvicorn service.app:app                                              # HTTP service for the app (prototype)
```

`results/sheets/*.jpg` show original | run 1 | run 2 for scoring; `results/summary.md` has finish rate, seconds,
cost and run-to-run difference.

## Offline / tests

`provider = "replay"` answers from a recorded run folder (`params.json`, `g.png`, for a second draw `g2.png`), so the whole
pipeline runs without network. `tests/test_engine.py` covers it.

## Not done yet (by design, waiting for the API key or the app phase)

- Live calls are untested until a key is configured; `selftest --live` is the first thing to run.
- Speed target: **≤ 120 s per photo** (owner decision 2026-11-14), from upload to finished photo. The tools take about 7 s
  on a two-core server without OpenCV (replay of a simple photo; up to about half a minute when a very dark draft has to be
  rescued); the rest is the model calls. The eval summary flags every run over 120 s.
- HEIC/HEIF uploads need `pillow-heif` installed.
- Service: single process, in-memory queue, local disk, no accounts or payments.
