# License Distribution Contract l2 (ORT + OSADL Policy)

> ## DEPRECATED — historical archive, superseded by [`2026-12-06-license-contract-l2.1.md`](2026-12-06-license-contract-l2.1.md)
>
> Archived on 2026-12-06; do not implement new releases from it.

> **Status**: **Historical** (2026-11-29) for un-chunked `v2` releases (`schema: "l2"`), superseding `l1.0` (`rights.json`) and retired `l1.1`.
> Implementation:
>   - CI / Source Gate Layer: ORT policy `tools/ort/evaluator.rules.kts`, ScanCode-backed `tools/ort/license-classifications.yml`, repo `.ort.yml` / `resolutions.yml`, and bridge/adapter `tools/check-ort.py`.
>   - 0.1s Offline Validator Layer: `tools/check-license-l2.py` (invariants L1-L8, zero third-party dependencies, zero network, no custom `waivers.json`).
> **Nothing counts as landed until both validators self-prove** (`python3 tools/check-license-l2.py --selftest && python3 tools/check-ort.py --selftest`).

---

## 0. One sentence

> **Real source & dependency trees are scanned and evaluated in CI by ORT (`oss-review-toolkit`, using ORT's native `curations`, `.ort.yml`, and `resolutions.yml`), an adapter emits `licenses.json` (`schema: "l2"`), and the fast 0.1s offline `l2` checker verifies closed schema, pinned copyleft corresponding-source URLs, local `LICENSE`/notice files, and OSADL + ORT compatibility.**

Three design criteria:

1. **Ban home-brew `waivers.json`; rely on ORT natively**: Custom `tools/data/waivers.json` is banned and retired. In CI, reviewed license curations, test/data exclusions, and rule-violation resolutions are governed natively by ORT (`.ort.yml`, `resolutions.yml`, `package-curations`, `tools/ort/evaluator.rules.kts`). On final staged artifacts, `check-license-l2.py` enforces L1-L8 deterministically without custom waiver files.
2. **Patched C/C++/WASI source scanning & `.ort.yml` excludes**: Source repositories assembled from `third_party/` + `patches/` MUST run ORT Scanner against the **expanded patched source tree**. Root `.ort.yml` excludes non-distributed test suites, documentation, build scripts, or license-dictionary tables (`TEST_OF`, `DATA_FILE_OF_UNRELATED_PROJECT`, `DOCUMENTATION_OF`, `BUILD_TOOL_OF`) so ORT does not false-positive on SPDX/OSADL rule tables themselves.
3. **Closed schema, zero patch bloat**: Root and component objects in `licenses.json` admit strict key whitelists only. Patch files and build recipes stay in source git repositories, never inside `licenses.json`.

---

## 1. Schema (`licenses.json`, `schema: "l2"`)

### 1.1 Closed Root Keys

Allowed keys (all others rejected by L1):

`schema`, `name`, `version`, `copyright`, `license`, `licenseUrl`, `localLicense`, `source`, `components`

Required root fields:
- `schema`: exact string `"l2"`
- `name`: trimmed non-empty string
- `version`: trimmed non-empty string without internal whitespace
- `license`: valid SPDX license expression string matching pinned offline `spdx-licenses.json` / `spdx-exceptions.json`
- `licenseUrl`: `https://` URL with host and no whitespace
- `localLicense`: safe relative file path inside the release (for example `"LICENSE"`)
- Optional `copyright`: trimmed non-empty string
- Conditional `source`: mandatory `https://` immutable URL when root `license` contains any `AGPL`/`GPL`/`LGPL`/`MPL` token (tag/commit/archive URL; mutable branches like `/tree/main`, `/heads/master`, `/archive/refs/heads/` are rejected); optional non-branch `https://` URL otherwise
- Optional `components`: JSON object mapping trimmed non-whitespace slug strings (`<slug>`) to component objects

### 1.2 Closed Component Keys (`components.<slug>`)

Allowed keys (all others rejected by L4):

`name`, `version`, `copyright`, `license`, `licenseUrl`, `localLicense`, `source`, `kind`

- `name`: required trimmed non-empty string
- `license`: required valid SPDX expression string
- `kind`: optional string `"code"` (default) or `"data"`
- `version`: optional trimmed non-empty string without internal whitespace
- `copyright`: optional trimmed non-empty string (verified against co-distributed `localLicense` text on disk when provided and distinct from root `localLicense`)
- `licenseUrl`: optional `https://` URL
- `localLicense`: optional safe relative file path inside the release
- `source`: mandatory immutable `https://` URL whenever component `license` contains `AGPL`/`GPL`/`LGPL`/`MPL`; optional non-branch `https://` URL otherwise

---

## 2. Invariants (L1-L8)

| # | Invariant | Rejection condition |
|---|---|---|
| **L1** | JSON object root, `"schema": "l2"`, and closed root key whitelist | Non-object root, missing/legacy schema (`l1.0`/`l1.1`), extra root keys (`patches`, `third_party`, etc.) |
| **L2** | Root `license` parses cleanly via SPDX grammar and is a string; `licenseUrl` is `https://`; `localLicense` is a safe relative path | Non-string/nested `license`, syntax error (`MIT OR`, `GPL-3.0-OR-later`), omitted `localLicense`, `http://` `licenseUrl`, path traversal |
| **L3** | Copyleft root and component licenses (`AGPL*`, `GPL*`, `LGPL*`, `MPL*`) carry pinned immutable `https://` `source` URLs; non-copyleft `source` (if present) excludes mutable branch refs | Missing `source` on AGPL/GPL/LGPL/MPL, bare repo root URL, `/tree/main` or `/heads/master` URL |
| **L4** | Optional `components` is a slug-keyed object with valid closed keys, required `name` and `license`, and `kind` in `{"code", "data"}` | Array `components`, unknown keys (`modifications`, `notice`), invalid `kind`, missing `name`/`license` |
| **L5** | Under `--base DIR`, every declared `localLicense` resolves inside `DIR` without symlink escape as a non-empty regular file; `rights.json` must not be used | Missing `licenses.json`, presence of legacy `rights.json`, 0-byte or symlink-escaped license/notice file |
| **L6** | Root `name` and `version` are non-empty trimmed strings (`version` has no whitespace); optional root `copyright` is trimmed non-empty | Blank `name`/`version`, whitespace in `version`, empty `copyright` |
| **L7** | Optional component `version` (trimmed, no whitespace) and `copyright` (trimmed non-empty) are valid; on disk under `--base DIR`, `copyright` appears verbatim in distinct component notice files | Empty `copyright`, whitespace in `version`, notice file missing declared copyright string |
| **L8** | Offline SPDX ID/exception check + OSADL directed matrix + ORT `license-classifications.yml` (`root <- component`, zero waivers): OSADL `Same`/`Yes` or safe ORT-classified `public-domain`/`permissive` (outside OSADL's 120-row subset) or `kind="data"` `CC-BY-4.0`/`3.0`/`ODC-By-1.0` pass; everything else fails `FATAL` | Unknown SPDX ID, `LicenseRef-*`, OSADL `Check dependency`/`No`/`Unknown`, `CC-BY-SA`, `CC-*-NC`/`-ND`, `OFL-1.1` / unlisted copyleft-limited, ORT forbidden categories |

---

## 3. ORT Integration & Policy (`tools/ort/`, `tools/check-ort.py`)

- `tools/ort/license-classifications.yml`: pinned from `oss-review-toolkit/ort-config` (ScanCode LicenseDB-backed, 2,000+ licenses, Apache-2.0).
- `tools/ort/evaluator.rules.kts`: enforces `NO_LICENSE_IN_PACKAGE`, `FORBIDDEN_OR_UNHANDLED_LICENSE`, and `OSADL_AND_ORT_COMPATIBILITY` (OSADL `CompatibilityMatrix` + ORT `public-domain`/`permissive` categories for entries absent from OSADL), letting ORT's native `.ort.yml` and `resolutions.yml` govern audited exceptions and curations.
- `tools/check-ort.py`: exports `l2` -> SPDX-2.2 (`SpdxDocumentFile`), runs ORT CLI/Docker (`--eval-repo`, `--eval-release`) passing ORT's stdout/stderr and exit code verbatim (`-P ort.severeIssueThreshold=HINT`, `-P ort.severeRuleViolationThreshold=HINT`), and adapts ORT output into `licenses.json` (`--emit-l2`).

---

## 4. Pinned Datasets (`tools/data/` & `tools/ort/`)

- `tools/data/spdx-licenses.json`, `tools/data/spdx-exceptions.json`: pinned from `spdx/license-list-data` (`CC0-1.0`).
- `tools/data/matrixseq.json`: verbatim OSADL Open Source License Checklists compatibility matrix (`CC-BY-4.0`, attributed in `tools/data/NOTICE`).
- `tools/ort/license-classifications.yml`: pinned ScanCode LicenseDB classifications from `oss-review-toolkit/ort-config` (`Apache-2.0`, attributed in `tools/ort/NOTICE`).

---

## 5. How to run

```bash
# Offline validator self-tests (zero network, zero Docker)
python3 tools/check-license-l2.py --selftest
python3 tools/check-ort.py --selftest

# Fast offline check on a staged directory (0.1s)
python3 tools/check-license-l2.py --base path/to/staged-release

# Run ORT against a repo or staged release (passes ORT output & exit code verbatim)
python3 tools/check-ort.py --eval-repo path/to/repo

# Adapt ORT evaluation-result.json into l2 licenses.json
python3 tools/check-ort.py --emit-l2 path/to/evaluation-result.json --out path/to/dist/licenses.json
```
