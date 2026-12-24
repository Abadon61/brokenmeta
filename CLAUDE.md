# BrokenMeta.gg

Static site (FR + EN) about three games: WoW: Forever (the main one), TFT and League of Legends. Python generates every page; there is no server except four Cloudflare workers.

## Rules
- Answer the user in French.
- Never build, commit, push or deploy unprompted. Ask first, for each action, and end the message with that question.
- **The GitHub repository is public.** Never commit licensed music, video sources (`social_content/reels/`), data about real players, backups or keys. Stage files by name, never `git add -A` on `main`.
- Never read out, print or edit keys (`.env`, worker secrets). Workers and secrets are deployed by the user.
- Never invent a figure. Every DPS number comes from the engine or a cited source; say when something is not simulated.
- Wowhead: 1.5 s between tooltip requests, 4-5 s between pages. Stop at the first refusal, never work around a block.
- Before publishing on a social network, read the name of the account on screen and check it is the BrokenMeta one.
- Look inside a file or folder before deleting it, and ask first.

## Where things are
| Path | What |
|---|---|
| `site_build/build_site.py` | the generator, writes `site_build/dist/` (not in git) |
| `site_build/wow_*.py`, `templates/`, `js/` | the WoW pages |
| `site_build/wow_articles.py` | news and briefs (format at the top of the file, skill `brokenmeta-article`) |
| `site_build/wowsims_rank/` | DPS figures, computed with the WoWSims Forever engine |
| `../wowsims-forever` | clone of that engine; our local changes are saved in `wowsims_rank/engine_patches/` |
| `site_build/sim60/` | our older JavaScript engine |
| `src/tft_tracker/`, `run.py` | TFT match collection (README.md) |
| `lol_run.py`, `lol_guide_run.py` | League data |
| `lol-worker/`, `metascope-worker/`, `wow-worker/`, `discord-notify-worker/` | Cloudflare workers |
| `social_content/` | cards and videos |
| `../brokenmeta-deploy` | worktree of the `deploy` branch: what Hostinger publishes |

## Build and check
From `site_build/`, in Git Bash, as a background task (about 4 min):

    env -u RIOT_API_KEY PYTHONIOENCODING=utf-8 py -u build_site.py > build.log 2>&1
    py tests/check_dist.py                  # must end with "problems: 0"
    node transmog_bake/check_guides.js      # 225/230 pieces is the normal result

Then look at the changed pages in the preview `brokenmeta-dist` (port 8947).

## Tests
pytest is not installed: run the files one by one.

    PYTHONPATH=src py -3.11 tests/<file>.py
    py -3.11 site_build/test_wow_dps_sim.py ; py -3.11 site_build/test_wow_bis_optimizer.py
    node site_build/tests/test_wow_logs.mjs ; node site_build/sim60/test/<file>.test.mjs

## Recompute the DPS after a tuning change
1. Change the engine in `../wowsims-forever`, keep the old programs in `bin/before_<date>/`, rebuild (from the clone):

       go build -o bin/bmbatch.exe --tags=with_db ./cmd/bmbatch
       go build -o bin/bmstat.exe --tags=with_db ./cmd/bmstat
       go build --tags=with_db -o bin/wowsimcli.exe ./cmd/wowsimcli
       GOOS=js GOARCH=wasm go build --tags=with_db -ldflags '-w -s' -o dist_bm/lib_db.wasm ./sim/wasm/

   Save the change in `engine_patches/`.
2. From `site_build/wowsims_rank/`: `py -3.11 recompute.py --spec a,b` (about 1 h per spec, in the background). `--dry-run` shows the plan, `--resume` goes on after a stop.
3. Read its summary. It compares with the last commit and fails if a gear set got worse or if a spec nobody asked for moved. Do not publish in that case.
4. Update the typed figures: `wow_articles.py`, `chg_reason` and `chg_p` in `wow_tierlist_ws.py`, `data/wow_ranking_pending.json`. A "before / after" pair must come from the same measure (same data file).
5. Build and check.

One build per spec everywhere (ranking, guide, BiS, simulator): the one of `data/wow_max_dps.json`. Item rules: no caster items on physical specs; Enhancement plays a two-hander, never a polearm or a fist weapon; items without a known source stay out (exception: 278488, flagged on the site).

## Publish (only when asked)
1. `git commit --only -- <files>` on `main`, then push.
2. From `site_build/`: `py deploy_sync.py --dry-run`, read the list, then `py deploy_sync.py`.
3. In `../brokenmeta-deploy`: `git add -A`, commit `Deploy <main hash>: ...`, `git push origin deploy`.
4. Check the live pages with curl (Python on this PC wrongly reports an expired certificate). A page can answer 404 for a moment while Hostinger copies the files.

Usually left out of commits because other tasks write them: `data/game_news/`, `data/wow_news/`, `data/wow_ah/`, `.claude/launch.json`.

## Site rules
- Ads only on the home page and on indexable WoW content (`site_policy.py`); none on the simulator, the optimiser and "Mon personnage". Do not touch `ads.txt`.
- BrokenLogs, the addon and Artisans were removed from the site: do not link them again.
- Article title 60 characters at most, description 120 to 155.
- Source files mix LF and CRLF: keep what the file has (in Python, open with `newline=""`).
