# License Distribution Contract l2.2 (ORT + OSADL Policy)

> **Status**: **Final Authority** (2026-12-30) for distribution-agnostic compliance manifests (`schema: "l2.2"`, **100% backward-compatible with `"l2.1"`**), superseding `l2.1` (`2026-12-06`), `l2` (`2026-11-29`), `l1.0` (`rights.json`), and retired `l1.1`.
> Profiles:
>   - **Web / Rolling Profile** (`--profile rolling` / web static deployments): consumes `l2.2` (or `l2.1`) directly (`licenses.json` at site root or `/.well-known/licenses.json`), permits safe subdirectory relative `localLicense` paths (e.g., `licenses/THIRD_PARTY_LICENSES.txt`), and enforces 40- or 64-hex commit SHA `source` URLs (SHA-1 or SHA-256) on copyleft builds.
>   - **Defined Release Profile (`v2.1`)**: `v2.1 = l2.2 (or l2.1) + Flat Layout (R1/R3/R4) + GitHub Immutable Release & Sigstore Attestation (R5) + Catalogue` — see [`2026-12-06-release-contract-v2.1.md`](2026-12-06-release-contract-v2.1.md).
> Implementation:
>   - CI / Source Gate Layer: ORT policy `tools/ort/evaluator.rules.kts`, ScanCode-backed `tools/ort/license-classifications.yml`, repo `.ort.yml` / `resolutions.yml`, and bridge/adapter `tools/check-ort.py`.
>   - 0.1s Offline Validator Layer: `tools/check-license-l2.py` (invariants L1-L8, zero third-party dependencies, zero network, no custom `waivers.json`).
> **Nothing counts as landed until both validators self-prove** (`python3 tools/check-license-l2.py --selftest && python3 tools/check-ort.py --selftest`).

### Changes from l2.1

- **Git SHA-256 commit pinning under `--profile rolling`**: L3 commit-SHA URL checks accept both **40-hex (SHA-1)** and **64-hex (SHA-256)** commit hashes (path forms `/tree|blob|commit|commits|src/commit/<sha>`, `/archive/<sha>.(tar.gz|tgz|zip)`, and query forms `rev=<sha>` / `commit=<sha>`). Intermediate or invalid lengths remain rejected.
- **Full backward compatibility**: All `l2.1` manifests remain valid under `tools/check-license-l2.py` and `tools/check-release-v2.py` without modification (`schema` accepts `"l2.2"` and `"l2.1"`; legacy `"l2"`, `"l1.1"`, and `"l1.0"` remain rejected without silent downgrade). Zero changes to keys, kinds, L2/L4/L5/L6/L7/L8 semantics, or ORT/OSADL policy.

---

## 0. One sentence

> **Real source & dependency trees are scanned and evaluated in CI by ORT (`oss-review-toolkit`, using ORT's native `curations`, `.ort.yml`, and `resolutions.yml`), an adapter emits `licenses.json` (`schema: "l2.2"`, backward-compatible with `"l2.1"`), and the fast 0.1s offline `l2.2` checker verifies closed schema, ORT-classified copyleft corresponding-source URLs, local `LICENSE`/notice files, and strict zero-waiver OSADL + ORT compatibility.**

Four design criteria:

1. **Ban home-brew `waivers.json`; rely on ORT natively**: Custom `tools/data/waivers.json` is banned and retired. In CI, reviewed license curations, test/data exclusions, and rule-violation resolutions are governed natively by ORT (`.ort.yml`, `resolutions.yml`, `package-curations`, `tools/ort/evaluator.rules.kts`). On final staged artifacts, `check-license-l2.py` enforces L1-L8 deterministically without custom waiver files.
2. **Intentional strict L8 zero-waiver policy on weak copyleft**: `l2.2` intentionally rejects both OSADL `"No"` and `"Check dependency"` as `FATAL` in `check-license-l2.py` (and `error()` in `evaluator.rules.kts`). Permissive roots (`MIT`, `Apache-2.0`, `BSD-*`) MUST NOT pull in `MPL-2.0` or `LGPL-*` code dependencies under `l2.2` unless the root package adopts a compatible copyleft outbound license (such as `GPL-3.0-or-later` or `AGPL-3.0-or-later`) or resolves the dependency in CI via ORT `resolutions.yml` (while keeping emitted `l2.2`/`l2.1` manifests strictly compatible).
3. **Patched C/C++/WASI source & web static asset scanning**: Source repositories assembled from `third_party/` + `patches/` MUST run ORT Scanner against the **expanded patched source tree**. Root `.ort.yml` excludes non-distributed test suites, documentation, build scripts, or license-dictionary tables (`TEST_OF`, `DATA_FILE_OF_UNRELATED_PROJECT`, `DOCUMENTATION_OF`, `BUILD_TOOL_OF`) — and for JS/TS web apps excludes build-only `devDependencies` scopes — while ensuring distributed WASM, font, and media directories (`public/`, `static/`) stay in scan scope.
4. **Closed schema, zero patch bloat**: Root and component objects in `licenses.json` admit strict key whitelists only. Patch files and build recipes stay in source git repositories, never inside `licenses.json`.

---

## 1. Schema (`licenses.json`, `schema: "l2.2"` or `"l2.1"`)

### 1.1 Closed Root Keys

Allowed keys (all others rejected by L1):

`schema`, `name`, `version`, `copyright`, `license`, `licenseUrl`, `localLicense`, `source`, `components`

Required root fields:
- `schema`: `"l2.2"` (canonical) or `"l2.1"` (fully backward-compatible; legacy `"l2"`, `"l1.1"`, and `"l1.0"` rejected without silent downgrade)
- `name`: trimmed non-empty string
- `version`: trimmed non-empty string without internal whitespace (for Rolling / Web builds, recommended format `YYYY.MM.DD+<shortsha>`)
- `license`: valid SPDX license expression string matching pinned offline `spdx-licenses.json` / `spdx-exceptions.json`
- `licenseUrl`: `https://` URL with host and no whitespace
- `localLicense`: safe relative file path inside the distribution (for example `"LICENSE"` or `"licenses/LICENSE.txt"` in Web / Rolling deployments; flattened to a root filename in `v2.1`)
- Optional `copyright`: trimmed non-empty string
- Conditional `source`: mandatory `https://` immutable URL when root `license` evaluates to any ORT `copyleft` or `copyleft-limited` license over its SPDX AST (covering `AGPL`, `GPL`, `LGPL`, `MPL`, `EPL-1.0/2.0`, `CDDL-1.0/1.1`, `EUPL-1.1/1.2`, `OSL-3.0`, etc.; mutable branches like `/tree/main`, `/heads/master`, `/archive/refs/heads/` are rejected; Rolling / Web builds checked with `--profile rolling` MUST pin a 40- or 64-hex commit SHA URL — SHA-1 or SHA-256 — and reject movable git tag URLs); optional non-branch `https://` URL otherwise
- Optional `components`: JSON object mapping trimmed non-whitespace slug strings (`<slug>`) to component objects

### 1.2 Closed Component Keys (`components.<slug>`)

Allowed keys (all others rejected by L4):

`name`, `version`, `copyright`, `license`, `licenseUrl`, `localLicense`, `source`, `kind`

- `name`: required trimmed non-empty string
- `license`: required valid SPDX expression string (for dual-licensed packages like `MIT OR GPL-2.0-only`, `tools/check-ort.py --emit-l2` MUST emit the ORT `concluded` / `license_choices`-selected expression; L3 and L8 evaluate SPDX `AND`/`OR` AST semantics)
- `kind`: optional string `"code"` (default), `"data"`, `"font"`, or `"media"`:
  - `"code"`: linked/bundled software libraries evaluated under OSADL + ORT compatibility (`root <- component`).
  - `"data"`: datasets, tables, and icons; permits `CC-BY-4.0`, `CC-BY-3.0`, `ODC-By-1.0`, and universal public-domain licenses (`CC0-1.0`, `PDDL-1.0`, `Unlicense`).
  - `"font"`: bundled typography assets (`.woff2`, `.ttf`, `.otf`) distributed via mere aggregation alongside web/app bundles; permits `OFL-1.1`, `OFL-1.1-RFN`, `OFL-1.1-no-RFN`, and safe permissive/public-domain licenses without infecting `root` code licenses, provided `localLicense` and `copyright` are declared and distributed on disk.
  - `"media"`: standalone editorial/media assets (images, audio, video, static documents) distributed via mere aggregation with no code derivative link; permits `CC-BY-4.0`, `CC-BY-3.0`, `ODC-By-1.0`, universal public-domain licenses, and `CC-BY-SA-*` only when isolated as standalone media or matching `root` (non-commercial `-NC` and no-derivatives `-ND` remain forbidden).
- `version`: optional trimmed non-empty string without internal whitespace
- `copyright`: required trimmed non-empty string for `kind: "font"`, optional otherwise (verified verbatim against co-distributed `localLicense` text on disk when provided and distinct from root `localLicense`)
- `licenseUrl`: optional `https://` URL
- `localLicense`: **mandatory** safe relative file path inside the distribution for every component whose effective license is NOT purely public-domain (`public-domain` in ORT `license-classifications.yml`, `CC0-1.0`, `Unlicense`, `PDDL-1.0`, or `0BSD`). Multiple components may share a single aggregated notice file such as `THIRD_PARTY_LICENSES.txt` (or `licenses/THIRD_PARTY_LICENSES.txt` in Web deployments). For `Apache-2.0` components, the aggregated notice file MUST include upstream `NOTICE` attributions in addition to license text.
- `source`: mandatory immutable `https://` URL whenever the component's effective SPDX AST requires corresponding source under ORT `copyleft` or `copyleft-limited` classifications (excluding `kind: "font"` under `OFL-1.1*` and `kind` in `{"data", "media"}` under `CC-*`; for `OR` expressions, required only when all compatible branches require source; under `--profile rolling`, must pin a 40- or 64-hex commit SHA URL); optional non-branch `https://` URL otherwise.

---

## 2. Invariants (L1-L8)

| # | Invariant | Rejection condition |
|---|---|---|
| **L1** | JSON object root, `"schema"` in `{"l2.2", "l2.1"}`, and closed root key whitelist | Non-object root, missing/legacy schema (`l2`/`l1.1`/`l1.0`), extra root keys (`patches`, `third_party`, etc.) |
| **L2** | Root `license` parses cleanly via SPDX grammar and is a string; `licenseUrl` is `https://`; `localLicense` is a safe relative path | Non-string/nested `license`, syntax error (`MIT OR`, `GPL-3.0-OR-later`), omitted `localLicense`, `http://` `licenseUrl`, path traversal |
| **L3** | ORT-classified `copyleft` / `copyleft-limited` root and component licenses (evaluated over SPDX AST; excluding `font` `OFL-1.1*` and `data`/`media` `CC-*`) carry pinned immutable `https://` `source` URLs; `--profile rolling` enforces 40- or 64-hex commit SHA URLs (SHA-1/SHA-256) and rejects movable tags; non-copyleft `source` excludes mutable branch refs | Missing `source` on `AGPL`/`GPL`/`LGPL`/`MPL`/`EPL`/`CDDL`/`EUPL`/`OSL`, bare repo root URL, `/tree/main` or `/heads/master` URL, movable tag or non-40/64-hex commit SHA under `--profile rolling` |
| **L4** | Optional `components` is a slug-keyed object with valid closed keys, required `name` and `license`, valid `kind` in `{"code", "data", "font", "media"}`, and mandatory `localLicense` for non-public-domain licenses (`font` also requires `copyright`) | Array `components`, unknown keys (`modifications`, `notice`), invalid `kind`, missing `name`/`license`, omitted `localLicense` on MIT/Apache/BSD/MPL/GPL/OFL components |
| **L5** | Under `--base DIR`, every declared `localLicense` resolves inside `DIR` without symlink escape as a non-empty regular file; `rights.json` must not be used | Missing `licenses.json`, presence of legacy `rights.json`, 0-byte or symlink-escaped license/notice file |
| **L6** | Root `name` and `version` are non-empty trimmed strings (`version` has no whitespace); optional root `copyright` is trimmed non-empty | Blank `name`/`version`, whitespace in `version`, empty `copyright` |
| **L7** | Optional component `version` (trimmed, no whitespace) and `copyright` (trimmed non-empty) are valid; on disk under `--base DIR`, `copyright` appears verbatim in distinct component notice files | Empty `copyright`, whitespace in `version`, notice file missing declared copyright string |
| **L8** | Offline SPDX ID/exception check + OSADL directed matrix + ORT `license-classifications.yml` (`root <- component`, zero waivers): OSADL `Same`/`Yes`, safe ORT `public-domain`/`permissive` outside OSADL's 120-row subset, `kind="data"`/`"media"` `CC-BY-4.0`/`3.0`/`ODC-By-1.0`, and `kind="font"` `OFL-1.1*` pass; OSADL `"No"` and `"Check dependency"` fail `FATAL` | Unknown SPDX ID, `LicenseRef-*`, OSADL `Check dependency`/`No`/`Unknown`, `CC-BY-SA` into code, `CC-*-NC`/`-ND`, `OFL-1.1` on `kind="code"`, unlisted copyleft-limited, ORT forbidden categories |

---

## 3. Web & Rolling Deployment Profile

For live websites (SPA, static docs, WASM web apps) and continuous rolling deployments consuming `l2.2` (or `l2.1`) directly without `v2.1` release packaging:

1. **Standard discovery endpoint**: Publish `licenses.json` at `/licenses.json` (and optionally `/.well-known/licenses.json`), with a visible footer/about link and `/*! @license */` bundle headers (satisfying AGPL-3.0 §13 prominent notice requirements).
2. **CDN cache coherence**: Configure CDN/edge `Cache-Control` for `/licenses.json` and referenced `localLicense` files to match `index.html` (e.g., `no-cache` or short revalidation), preventing stale cached compliance manifests from pairing with newly hashed JS/WASM assets.
3. **Commit-pinned `source`**: CI MUST inject `GITHUB_SHA` (40-hex SHA-1 or 64-hex SHA-256) into `source` and pass `--profile rolling` to `tools/check-license-l2.py` so movable git tags cannot drift away from the live deployment.

---

## 4. ORT Integration & Policy (`tools/ort/`, `tools/check-ort.py`)

- `tools/ort/license-classifications.yml`: pinned from `oss-review-toolkit/ort-config` (ScanCode LicenseDB-backed, 2,000+ licenses, Apache-2.0).
- `tools/ort/evaluator.rules.kts`: enforces `NO_LICENSE_IN_PACKAGE`, `FORBIDDEN_OR_UNHANDLED_LICENSE`, and `OSADL_AND_ORT_COMPATIBILITY` (OSADL `CompatibilityMatrix` + ORT `public-domain`/`permissive` categories for entries absent from OSADL), letting ORT's native `.ort.yml` and `resolutions.yml` govern audited exceptions and curations.
- `tools/check-ort.py`: exports `l2`/`l2.1`/`l2.2` -> SPDX-2.2 (`SpdxDocumentFile`), runs ORT CLI/Docker (`--eval-repo`, `--eval-release`) passing ORT's stdout/stderr and exit code verbatim (`-P ort.severeIssueThreshold=HINT`, `-P ort.severeRuleViolationThreshold=HINT`), and adapts ORT output into `licenses.json` (`--emit-l2`, emitting `schema: "l2.2"`, preferring ORT `concluded_license` and populating `localLicense` for non-public-domain components).

---

## 5. Pinned Datasets (`tools/data/` & `tools/ort/`)

- `tools/data/spdx-licenses.json`, `tools/data/spdx-exceptions.json`: pinned from `spdx/license-list-data` (`CC0-1.0`).
- `tools/data/matrixseq.json`: verbatim OSADL Open Source License Checklists compatibility matrix (`CC-BY-4.0`, attributed in `tools/data/NOTICE`).
- `tools/ort/license-classifications.yml`: pinned ScanCode LicenseDB classifications from `oss-review-toolkit/ort-config` (`Apache-2.0`, attributed in `tools/ort/NOTICE`).

---

## 6. How to run

```bash
# Offline validator self-tests (zero network, zero Docker)
python3 tools/check-license-l2.py --selftest
python3 tools/check-ort.py --selftest

# Fast offline check on a staged directory (0.1s)
python3 tools/check-license-l2.py --base path/to/staged-release

# Rolling / Web deployment check (requires 40- or 64-hex commit SHA source URLs)
python3 tools/check-license-l2.py --base path/to/dist --profile rolling

# Run ORT against a repo or staged release (passes ORT output & exit code verbatim)
python3 tools/check-ort.py --eval-repo path/to/repo

# Adapt ORT evaluation-result.json into l2.2 licenses.json
python3 tools/check-ort.py --emit-l2 path/to/evaluation-result.json --out path/to/dist/licenses.json
```
