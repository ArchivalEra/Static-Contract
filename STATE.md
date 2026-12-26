# Live State · Static-Contract

> Every line below is rendered from the ledger. Never copy a number into prose.
> Unchanging rules: [`PRINCIPLES.md`](PRINCIPLES.md). Narrative history:
> [`HISTORY.md`](HISTORY.md).

<!-- AUTO:FACTS -->
> This block is rendered by `zreflect/facts.py --render-doc` from `FACTS.json`; **do not edit by hand** (pre-commit recomputes and `git add`s it).
> 'Measured numbers' in the prose are produced only here: to cite one, write `[[key]]`; never copy the number by hand.

| key | value | measured at | replay cmd |
|---|---|---|---|
| `catalogue_releases` | **0** | 2026-12-26T21:00:25+0800 | `python3 -c "import json;print(len(json.load(open('site/catalogue.json',encoding='utf-8'))['releases']))"` |
| `core_seal` | `117cac104b1d8de4...` | 2026-12-26T21:00:25+0800 | `python3 zreflect/trust.py --verify-seal` |
| `retractions_count` | **8** | 2026-12-26T21:00:25+0800 | `python3 -c "import json;print(len(json.load(open('retractions.json',encoding='utf-8'))['retractions']))"` |
| `site_build_selftest_pass` | **21** | 2026-12-26T21:00:23+0800 | `python3 -c "import subprocess,sys;p=subprocess.run([sys.executable,'scripts/build-site.py','--selftest'],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,encoding='utf-8');sys.exit(p.returncode) if p.returncode else print(sum(1 for l in p.stdout.splitlines() if l.startswith('PASS')))"` |
| `specs_md` | **12** | 2026-12-26T21:00:23+0800 | `python3 -c "import glob;print(len(glob.glob('specs/*.md')))"` |
| `sync_catalogue_selftest_pass` | **22** | 2026-12-26T21:00:25+0800 | `python3 -c "import subprocess,sys;p=subprocess.run([sys.executable,'scripts/sync-catalogue.py','--selftest'],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,encoding='utf-8');sys.exit(p.returncode) if p.returncode else print(sum(1 for l in p.stdout.splitlines() if l.startswith('PASS')))"` |
| `tool_check_license_selftest_pass` | **58** | 2026-12-26T21:00:23+0800 | `python3 -c "import subprocess,sys;p=subprocess.run([sys.executable,'tools/check-license-l2.py','--selftest'],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,encoding='utf-8');sys.exit(p.returncode) if p.returncode else print(sum(1 for l in p.stdout.splitlines() if l.startswith('PASS')))"` |
| `tool_check_ort_selftest_pass` | **8** | 2026-12-26T21:00:23+0800 | `python3 -c "import subprocess,sys;p=subprocess.run([sys.executable,'tools/check-ort.py','--selftest'],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,encoding='utf-8');sys.exit(p.returncode) if p.returncode else print(sum(1 for l in p.stdout.splitlines() if l.startswith('PASS')))"` |
| `tool_check_release_v2_selftest_pass` | **35** | 2026-12-26T21:00:23+0800 | `python3 -c "import subprocess,sys;p=subprocess.run([sys.executable,'tools/check-release-v2.py','--selftest'],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,encoding='utf-8');sys.exit(p.returncode) if p.returncode else print(sum(1 for l in p.stdout.splitlines() if l.startswith('PASS')))"` |
| `verify_channels_selftest_pass` | **10** | 2026-12-26T21:00:25+0800 | `python3 -c "import subprocess,sys;p=subprocess.run([sys.executable,'scripts/verify-channels.py','--selftest'],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,encoding='utf-8');sys.exit(p.returncode) if p.returncode else print(sum(1 for l in p.stdout.splitlines() if l.startswith('PASS')))"` |

10 facts.
<!-- /AUTO:FACTS -->

<!-- AUTO:GATES -->
> This block is rendered by `zreflect/facts.py --render-doc` from the discovered roster; **do not hand-edit**.
> The execution plane (hooks / CI) reads `registry --run <phase>` -- the phase is a declared field (`runs_at`), not a file name.

| Gate | Phase | What it guards | Knobs consumed | Why it may be off |
|---|---|---|---|---|
| `check_catalogue.py`（catalogue 派生闸门） | commit | 派生器自证全绿 + 兜底源文件不得含手写条目（条目只由派生产出） | -- | -- |
| `check_site_build.py`（站点构建自证） | commit | build-site.py 自证 14 条（catalogue 校验 + 0 字节闸门 + 确定性） | -- | -- |
| `check_site_lang.py`（站点语言闸门） | commit | HTML 产物必须全英文；废弃契约必须在页面与文档里被标出 | -- | -- |
| `check_facts.py`（Facts gate） | commit | block agreement / bare numbers / bad citations | `REFLECT_DOC`, `REFLECT_DOCS`, `REFLECT_FACTS`, `REFLECT_NAKED_MIN`, `REFLECT_QUESTIONS` | -- |
| `check_facts_replay.py`（Replay gate） | commit | ledger fact and principle steps re-run verbatim (bare-value contract: stdout must equal the value) | `REFLECT_FACTS`, `REFLECT_QUESTIONS`, `REFLECT_REPLAY`, `REFLECT_REPLAY_TIMEOUT` | closes only when REFLECT_REPLAY=off is explicitly set |
| `check_i18n.py`（language coverage gate） | commit | zero-language core output via M(code) and optional language pack sync/coverage | `REFLECT_I18N_ROOT`, `REFLECT_I18N`, `REFLECT_LANGS` | -- |
| `check_questions.py`（Question ledger gate） | commit | an unresolved question must carry a runnable settler | `REFLECT_QUESTIONS` | -- |
| `check_readme_sync.py`（Trilingual README gate） | commit | language versions are three copies of one assertion: structural cross-links + same-batch on every push | `REFLECT_READMES` | a repo that sets REFLECT_READMES to an empty list states it has no README group; unset is different and uses the registry default |
| `check_secrets.py`（Secrets gate） | commit | plain-text credential detection with explicit paths and justified exact exemptions | `REFLECT_SECRETS` | a repo that declares no credential-scanning spec keeps this gate off; a spec named explicitly but absent is a configuration error, never a disable |
| `check_snapshots.py`（module-level snapshot gate） | commit | a mutable global imported across modules is a value copy (stale snapshot): switch to importing the module and reading the attribute | `REFLECT_SNAPSHOT_ROOT` | -- |
| `check_stale.py`（Stale-assertion gate） | commit | sha provenance / retired names / age check | `REFLECT_DOCS`, `REFLECT_FACTS`, `REFLECT_HISTORY_SECS`, `REFLECT_RETIRED`, `REFLECT_STALE_DAYS` | -- |
| `check_history.py`（History document） | start-of-work | the one carrier where prose is allowed: must exist and stay off every scan surface | `REFLECT_HISTORY`, `REFLECT_DOCS`, `REFLECT_READMES`, `REFLECT_QUESTIONS`, `REFLECT_FACTS` | a repo that keeps no history document states so by pointing REFLECT_HISTORY at nothing; the exemption then has no subject |
| `doctor.py`（start-of-work doctor） | start-of-work | process / port liveness (probes things that can die => runs_at=start-of-work, not in pre-commit) | `REFLECT_DOCTOR`, `REFLECT_DOCTOR_TIMEOUT` | this repo has no doctor.json spec: no process/port liveness is checked => state it is off |

13 gates; 5 may be disabled.
<!-- /AUTO:GATES -->
