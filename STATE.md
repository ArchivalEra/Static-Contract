# Live State (Static-Contract)

This file answers one question: **what is true now**. Not what happened, not why.
Incident history and user rulings are kept in the repository under `docs/` and are not
published to the site. Numbers are never typed here — they are `[[...]]` references into the fact ledger.

## Role

**This repository maintains the contract. It hosts zero bytes of any release.**
Every package comes either from GitHub (release direct link) or through a reverse
proxy. The site publishes metadata and contract documents only.

Ruling text: `docs/rulings.md` R-001 (repository only, not published).

## Canon

| Document | Covers | Status |
|---|---|---|
| `specs/2026-10-30-release-contract-v4.md` | V1–V10, manifest structure | Authority for invariants; `schema: 2` clause superseded |
| `specs/2026-11-01-release-contract-v1.1-license.md` | V11, `schema: 3` | Authority for license |

v0, v1, v2, v3 and the v3 absorption audit are `DEPRECATED` — kept only so rejected
designs and their criteria are not re-opened. **Not yet piloted end to end; not
declared stable.**

## Tools

| Tool | Self-test |
|---|---|
| `tools/make-manifest-v4.py` | `[[tool_manifest_selftest_pass]]` PASS |
| `tools/check-release-v4.py` | `[[tool_check_release_selftest_pass]]` PASS |
| `scripts/sync-catalogue.py` | derivation: G1–G7 |
| `scripts/build-site.py` | `[[site_build_selftest_pass]]` PASS |
| `scripts/verify-channels.py` | deployment verification |

Reproduce: `python3 tools/check-release-v4.py --selftest`.

## Catalogue

**Derived, never hand-written.** `site/sources.json` lists which repositories are
subscribed; every tag is read from their releases at derivation time.

- Four sources: `Octave-Extra-Content` (forge), `LLVM-wasm` (toolchain),
  `Octave-Full-Wasm` (engine), `OpenModelica-Full-Wasm` (engine).
- Gates G1–G7 decide admission. Anything that fails is excluded **with its reason
  listed** — a bad release never goes live, and never disappears silently.
- A release with no license declaration reads `"license": null`. That is a
  legitimate state for static resources such as images, not an error.
- Derivation runs on every push and hourly (`cron: '17 * * * *'`).

Reproduce: `python3 scripts/sync-catalogue.py --dry-run`.

## Site

Built by `scripts/build-site.py` into `site/dist`. The page is plain XHTML 1.1 with
zero JavaScript and zero external resources. Numbers on the page are measured by the
builder at build time, never copied by hand.

`files.json` is published alongside the artifact. It is the exact file list; mirrors
copy it rather than maintaining their own list.

## Deployment

One build, **one deploy branch per mirror** (ruled 2026-11-04): `deploy-eo` and
`deploy-cf`. Each carries a catalogue whose `base` points at that mirror, so each site
line fetches from its nearest mirror. Adding a mirror means one matrix entry and one
branch — no code change.

| Branch | Mirror (`base` host) | Site line | Owned |
|---|---|---|---|
| `deploy-eo` | `https://static.isui.ren/` | `https://static.isui.ren/` | **yes** |
| `deploy-cf` | `https://static.mango-mesa.ccwu.cc/` | `https://static.mango-mesa.ccwu.cc/` | **yes** |

The EdgeOne site line **moved host** on 2026-11-04: it was `https://isui.ren/static/`
and is now `https://static.isui.ren/`. The intermediate layer on the apex domain was
removed upstream, so paths under the old host now answer with isui.ren's own landing
page rather than this repository's artifact. `static.isui.ren` is an EdgeOne
accelerated domain (CNAME → `static.isui.ren.eo.dnse4.com`) whose rule engine splits
by path: site paths → the `deploy-eo` branch on raw.githubusercontent.com, release paths
→ github.com. The same host therefore serves the site tree **and** the release bytes.

`base_proxy` is `https://github.com/...` in both — the fallback when a mirror fails.
The two catalogues are **not byte-identical** (different `base` host); each is
self-consistent. Cross-mirror range continuation was measured working, so a client may
start on one mirror and finish on another or on `base_proxy`.

GitHub Pages was removed on 2026-11-04: a Pages site is inert static hosting and can
never proxy or redirect release bytes, so as a fetch channel it was pure false signal.
The site itself is deleted rather than left serving a stale artifact.

Each matrix job verifies **only its own branch and mirror** (`SC_CHANNELS_ONLY`), so
`deploy-eo` never waits on `deploy-cf`. `site/channels.json` carries `owned`. **Only a failure on an owned channel blocks a
release.** External channels report a warning and never silently disappear. A channel
list with no `owned` entry is a fatal configuration error, not a pass.

Pipeline: push `main` → for each matrix entry: derive its catalogue → gates → build →
force-push orphan branch → verify. No dispatch step: EdgeOne pulls the `deploy-eo`
branch directly, so the branch push *is* the update (measured — a new path appeared on
the edge within 10 s of the push). Both site lines cache for `max-age=300`, so the
online acceptance runs 12 × 30 s to cover the TTL.

## Gates

The roster is rendered from declaration lines at the bottom of this file.
Execution reads the roster (`registry --run commit`), never a filename glob.
**An `off` gate is not a passing gate** — it is reported separately.

## base_proxy ruling (2026-11-03)

Canon v1.1 §5.3 defines both fields: **`base` = cluster mirror, tried first;
`base_proxy` = GitHub origin, the fallback.** Same path shape, host only.

`base_proxy` is `base` with the host swapped: `https://github.com/<owner>/<repo>/releases/download/<tag>/`.
Same shape as `base` — clients need zero changes, and the proxy provider's path
layout never leaks into the contract (same criterion that rejected platform
capacity limits in canon §3).

Both are filled by `scripts/sync-catalogue.py` at derivation time. Live as of
2026-11-04: mirrors verified byte-passing, 18/18 releases reachable on **both**
roots (36/36 HEAD checks against `manifest.json`).

## License URL content check (2026-11-04)

`V11` checks only the shape of `license.url` (https, non-empty), so a page that
answers `200` with no license text passes silently. The deriver now also fetches each
`license.url` and emits a **warning** to stderr when the body is under `200` characters
or contains no known license token. It never fails a release: splitting the license
across file headers is a legitimate upstream layout, and failing would push producers
to invent a URL. **It proves only that something is there, not that it is the right
license.**

## Open

- `questions/05` — zstd vs gzip on the real EdgeOne link (5 runs, median). Unresolved.
- U1 codec order (= question 05), U2 per-entry `chunkSize`, U3 asset name prefix,
  U4 rollout schedule for remaining repositories.
- `contract.json` fingerprint file (machine-checkable contract version for downstream
  CI) — proposed, not implemented.

## Pilot chain acceptance

1. [ ] Producer publishes a real GitHub release (candidate: `optim 1.6.3`).
2. [ ] This catalogue lists it (id + base only, no bytes).
3. [ ] Consumer pulls manifest and assets from base: plain GET throughout, per-chunk
   and total sha match byte for byte.
4. [ ] Reproduction recorded here, next to the number.

<!-- AUTO:FACTS -->
> This block is rendered by `zreflect/facts.py --render-doc` from `FACTS.json`; **do not edit by hand** (pre-commit recomputes and `git add`s it).
> 'Measured numbers' in the prose are produced only here: to cite one, write `[[key]]`; never copy the number by hand.

| key | value | measured at | replay cmd |
|---|---|---|---|
| `catalogue_releases` | **0** | 2026-11-11T08:58:46+0800 | `python3 -c "import json;print(len(json.load(open('site/catalogue.json'))['releases']))"` |
| `mail_unread` | **0** | 2026-11-11T08:58:46+0800 | `find mail -maxdepth 1 -name '[0-9]*.md' | wc -l` |
| `principle.assertion_lifecycle` | **ok** | 2026-11-11T08:58:46+0800 | `python3 zreflect/check_retractions.py` |
| `principle.declared_not_globbed` | **ok** | 2026-11-11T08:58:46+0800 | `python3 zreflect/registry.py --gates` |
| `principle.falsifiable` | **ok** | 2026-11-11T08:58:46+0800 | `python3 zreflect/registry.py --selftest` |
| `principle.host_agnostic` | **ok** | 2026-11-11T08:58:46+0800 | `python3 -c "import os,sys;w=['.'+chr(122)+chr(99)+chr(111)+chr(100)+chr(101)+'/','ZCODE_'+'PROJECT_DIR','hook'+'SpecificOutput'];bad=[(d,f) for d in ('zreflect','reflect-hooks') for r,_,fs in os.walk(d) for f in fs if f.endswith(('.py','.sh')) and any(k in open(os.path.join(r,f),encoding='utf-8',errors='replace').read() for k in w)];print('host_coupled=%d' % len(bad));sys.exit(1 if bad else 0)"` |
| `principle.machine_rows` | **ok** | 2026-11-11T08:58:46+0800 | `python3 zreflect/machine.py --selftest` |
| `principle.no_retired_names` | **ok** | 2026-11-11T08:58:46+0800 | `python3 zreflect/check_stale.py` |
| `principle.number_once` | **ok** | 2026-11-11T08:58:46+0800 | `python3 zreflect/check_facts.py` |
| `principle.off_is_visible` | **ok** | 2026-11-11T08:58:46+0800 | `python3 -c "import sys;sys.path.insert(0,'zreflect');import registry, criteria;gs=registry.gates()[0];p=criteria.off_reason_problems(gs);print('off_reason_ok gates=%d problems=%d' % (len(gs), len(p)));sys.exit(0 if gs and not p else 1)"` |
| `principle.only_measured` | **ok** | 2026-11-11T08:58:46+0800 | `python3 -c "import json,sys;d=json.load(open('FACTS.json', encoding='utf-8'))['facts'];bad=[k for k,v in d.items() if not (isinstance(v,dict) and str(v.get('cmd','')).strip())];print('facts_without_cmd=%d' % len(bad));sys.exit(1 if bad else 0)"` |
| `principle.open_questions_settle` | **ok** | 2026-11-11T08:58:46+0800 | `python3 zreflect/check_questions.py` |
| `principle.selfcert_harness` | **ok** | 2026-11-11T08:58:46+0800 | `python3 -c "import sys;sys.path.insert(0,'zreflect');import registry;u=registry.modules()[1];print('undeclared_modules=%d' % len(u));sys.exit(1 if u else 0)"` |
| `principle.snapshot_hygiene` | **ok** | 2026-11-11T08:58:46+0800 | `python3 zreflect/check_snapshots.py` |
| `principle.three_readmes` | **ok** | 2026-11-11T08:58:46+0800 | `python3 zreflect/check_readme_sync.py` |
| `principle.zero_language` | **ok** | 2026-11-11T08:58:46+0800 | `python3 zreflect/check_i18n.py` |
| `site_build_selftest_pass` | **14** | 2026-11-11T08:58:46+0800 | `python3 scripts/build-site.py --selftest 2>/dev/null | grep -c '^PASS'` |
| `specs_md` | **7** | 2026-11-11T08:58:45+0800 | `ls specs/*.md | wc -l` |
| `tool_check_release_selftest_pass` | **37** | 2026-11-11T08:58:46+0800 | `python3 tools/check-release-v4.py --selftest 2>/dev/null | grep -c '^PASS'` |
| `tool_manifest_selftest_pass` | **43** | 2026-11-11T08:58:46+0800 | `python3 tools/make-manifest-v4.py --selftest 2>/dev/null | grep -c '^PASS'` |

20 facts.
<!-- /AUTO:FACTS -->

<!-- AUTO:GATES -->
> This block is rendered by `zreflect/facts.py --render-doc` from the discovered roster (declaration lines in zreflect/registry.py); **do not hand-edit**.
> The execution plane (hooks / CI) reads `registry --run <phase>` — the phase is a declared field (`runs_at`), not a file name.

| Gate | Phase | What it guards | Knobs consumed | Why it may be off |
|---|---|---|---|---|
| `check_ab.py`（A/B gate） | commit | A/B same-flags invariant (a difference outside the allow axis = confounding variable, A/B void) | `REFLECT_AB` | repos that run no A/B experiments do not need it: spec unset => explicitly not enabled |
| `check_catalogue.py`（catalogue 派生闸门） | commit | 派生器自证全绿 + 兜底源文件不得含手写条目（条目只由派生产出） | — | — |
| `check_envfile.py`（env-file gate） | commit | guards the hooks' REFLECT_* carrier (knob typos / dangling targets / empty values) | `REFLECT_ENV_FILE` | a repo without an env carrier (all knobs at their defaults) does not need it: spec not configured ⇒ state it is off |
| `check_facts.py`（Facts gate） | commit | block agreement / bare numbers / bad citations | `REFLECT_FACTS`, `REFLECT_DOC`, `REFLECT_NAKED_MIN` | — |
| `check_facts_replay.py`（Replay gate） | commit | ledger cmds re-run verbatim (bare-value contract: stdout must equal the value) | `REFLECT_FACTS`, `REFLECT_REPLAY`, `REFLECT_REPLAY_TIMEOUT` | the whole gate closes only when REFLECT_REPLAY=off is set explicitly (this is the repo-wide exit; unset it still runs) |
| `check_i18n.py`（language coverage gate） | commit | the core is zero-language: user-visible text must go through M(code); language packs are optional | `REFLECT_I18N_ROOT` | — |
| `check_instruments.py`（Instrument lifecycle gate） | commit | constancy detection (first_seen) + falsified-method registry | `REFLECT_INSTRUMENTS`, `REFLECT_INSTRUMENT_DAYS`, `REFLECT_FACTS` | both knobs unset => the specialized mechanism is not enabled (pluggable; this repo turns it on when needed) |
| `check_invariants.py`（Invariants gate） | commit | declarative invariants: repo files must / must not contain a snippet (grep level) | `REFLECT_INVARIANTS` | repos that write no declarative invariants do not need it: spec unset => explicitly not enabled (pluggable) |
| `check_lint.py`（Static machine check） | commit | ruff's C901/F/E9/B, criteria in ruff.toml -- the 'all clear' must be re-established by every commit, not handwritten into the ledger from a single manual run (R-004) | — | ruff not installed on this machine (external tool, not a repo dependency) => explicitly not enabled; CI pip-installs it, and there the gate really runs |
| `check_locks.py`（Locked-sources gate） | commit | locked-sources list (content fingerprints of URL + file + sha256) | `REFLECT_LOCKS` | repos that do not pin upstream bytes do not need it: spec unset => explicitly not enabled |
| `check_pins.py`（pin gate） | commit | derived-tree pin consistency (stamp commit / dirty / version string cross-read) | `REFLECT_PINS` | repos without a derived tree do not need it: spec unset => explicitly not enabled |
| `check_questions.py`（Question ledger gate） | commit | an unresolved question must carry a runnable settler | `REFLECT_QUESTIONS` | — |
| `check_readme_sync.py`（Trilingual README gate） | commit | language versions are three copies of one assertion: structural cross-links + same-batch on every push | `REFLECT_READMES` | — |
| `check_retractions.py`（Retraction-resurfacing check） | commit | a retracted assertion may not quietly return as the current state | `REFLECT_RETRACTIONS`, `REFLECT_DOCS`, `REFLECT_HISTORY_SECS` | — |
| `check_site_build.py`（站点构建自证） | commit | build-site.py 自证 10 条（catalogue 校验 + 0 字节闸门 + 确定性） | — | — |
| `check_site_lang.py`（站点语言闸门） | commit | HTML 产物必须全英文；废弃契约必须在页面与文档里被标出 | — | — |
| `check_snapshots.py`（module-level snapshot gate） | commit | a mutable global imported across modules is a value copy (stale snapshot): switch to importing the module and reading the attribute | `REFLECT_SNAPSHOT_ROOT` | — |
| `check_stale.py`（Stale-assertion gate） | commit | sha provenance / retired names / age check | `REFLECT_DOCS`, `REFLECT_FACTS`, `REFLECT_HISTORY_SECS`, `REFLECT_RETIRED`, `REFLECT_STALE_DAYS` | — |
| `check_world.py`（world gate） | commit | declarative validation target: world reconciliation of a multi-line repo's shared validation environment | `REFLECT_WORLD`, `REFLECT_WORLD_LINE` | a single-line repo does not need it: spec not configured ⇒ state it is off |
| `doctor.py`（start-of-work doctor） | start-of-work | process / port liveness (probes things that can die ⇒ runs_at=start-of-work, not in pre-commit) | `REFLECT_DOCTOR`, `REFLECT_DOCTOR_TIMEOUT` | this repo has no doctor.json spec: no process/port liveness is checked ⇒ state it is off |

20 gates (derived from the discovered roster — a hand-written list drifts; adding a gate = landing one declaration line, and it grows here automatically); 10 of them **may be disabled** (the last column is a **declared** justification, not runtime state — who is off right now is seen via `registry --run <phase>`).
<!-- /AUTO:GATES -->
