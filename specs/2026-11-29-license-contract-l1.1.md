# License Distribution Contract l1.1

> **Status**: **Pilot / Authority Candidate** (2026-11-29), canonical manifest **`licenses.json`** with **`schema: "l1.1"`**.
> Implementation: `tools/check-license-l1.py` (invariants L1-L7, fail-closed, zero network, no silent downgrade).
> **Nothing counts as landed until the validator self-proves** (`python3 tools/check-license-l1.py --selftest`).
>
> **Relationship to Einfacht (`right.json`), `l1.0`, and `v1.1`**:
> - **Strict boundary between Einfacht and releases**: `right.json` / `right-dist.json` belongs strictly to Einfacht source gates (`zreflect/check_right.py`) and MUST NOT appear in releases or `dist/` trees. Releases and static distributions keep **`LICENSE`** at the root and publish links/metadata in **`licenses.json`** (`rights.json` is retired).
> - **No silent downgrade or dialect mixing**: `check-license-l1.py --base DIR` strictly requires `DIR/licenses.json` (never falls back to `rights.json`). `schema: "l1.1"` accepts only the strict S26 flat contract (rejecting `l1.0` nested objects or implicit missing-field defaults). Historical `l1.0` validation remains isolated behind explicit `schema: "l1.0"` CLI checks on explicit `l1.0` manifests.
> - [`2026-11-01-release-contract-v1.1-license.md`](2026-11-01-release-contract-v1.1-license.md) (`schema: 3`) remains unchanged for `v4` chunked releases.

---

## 0. One sentence

> **A release or distribution tree keeps a standard `LICENSE` at its root for the project grant and publishes one strict `l1.1` `licenses.json` with explicit identity, license/source links, `localLicense`, and optional `components`; no silent downgrade to `l1.0` or fallback to `rights.json` is permitted.**

---

## 1. Why l1.1 replaces l1.0 cleanly

1. **`rights` belongs to Einfacht, not distributions**: Shipping `rights.json` next to `LICENSE` mixed `licenses` and `rights` in one package and collided with Einfacht's `right.json` / `right-dist.json`. `l1.1` uses **`licenses.json`** exclusively.
2. **S26 ergonomics without schema ambiguity**: Instead of permitting ambiguous nested/flat hybrids or silent field defaults, `l1.1` adopts `S26-1_202609`'s single flat layout (`name`, `version`, `license`, `licenseUrl`, `localLicense`, `source`, `components`).
3. **Version & copyright traceability**: `l1.1` makes release `name`/`version` mandatory (`L6`), adds `components.<slug>.version`, and verifies third-party `copyright` strings inside their `localLicense` text on disk (`L7`).

---

## 2. Canonical Carrier & Schema (`licenses.json`, `schema: "l1.1"`)

```jsonc
{
  "schema": "l1.1",
  "name": "s26-site",
  "version": "1.0.0",
  "copyright": "Copyright (c) ArchivalEra",
  "license": "AGPL-3.0-only",
  "licenseUrl": "https://www.gnu.org/licenses/agpl-3.0.html",
  "localLicense": "LICENSE",
  "source": "https://github.com/ArchivalEra/S26-1_202609",
  "components": {
    "katex": {
      "name": "KaTeX",
      "version": "0.16.28",
      "copyright": "Copyright (c) 2013-2020 Khan Academy and other contributors",
      "license": "MIT",
      "licenseUrl": "https://github.com/KaTeX/KaTeX/blob/main/LICENSE",
      "localLicense": "assets/katex/LICENSE"
    }
  }
}
```

### 2.1 Fields (strict `schema: "l1.1"`)

| Field | Required (`l1.1`) | Type & Rule |
|---|---|---|
| `schema` | yes | Exact string `"l1.1"` (`"l1.0"` is rejected by `v1.2` and `require_schema="l1.1"`) |
| `name` | yes | Non-empty trimmed package/distribution name |
| `version` | yes | Non-empty trimmed version string with zero whitespace |
| `copyright` | no | Optional non-empty trimmed copyright string for the primary distribution |
| `license` | yes | Non-empty SPDX expression string (`parse_spdx`; nested `{id, url, file}` rejected) |
| `licenseUrl` | yes | Authoritative `https://` license full-text URL |
| `localLicense` | yes | Explicit safe relative path to co-distributed license file (e.g. `"LICENSE"`; never silently defaulted) |
| `source` | conditional | `https://` corresponding-source URL string, mandatory for `AGPL*` / `GPL*` / `LGPL*` (`sourceUrl` or `{url}` rejected) |
| `components` | no | JSON object mapping `<slug>` to `{name, license, version?, licenseUrl?, localLicense?, copyright?}` (`third_party` and `notice` rejected) |

---

## 3. Invariants (L1-L7)

- **L1 (Root, schema & strict dialect)**: Root is a JSON object with explicit `schema`; `l1.1` rejects `third_party`, `l1.0` rejects `licenseUrl`/`localLicense`/`components`, and `--base DIR` fails if `DIR/licenses.json` is absent or if `DIR/rights.json` is present.
- **L2 (Primary license & links)**: Valid SPDX string `license`, `https://` `licenseUrl`, and explicit safe relative `localLicense` (never defaulted when omitted).
- **L3 (Copyleft corresponding source)**: `AGPL*` / `GPL*` / `LGPL*` requires an `https://` `source` URL string.
- **L4 (Components)**: Optional `components` object map with slug keys; each component has explicit non-empty `name`, valid SPDX `license` string, optional `https://` `licenseUrl`, and optional safe relative `localLicense`.
- **L5 (Co-distributed files on disk)**: Under `--base DIR` (zero network), `localLicense` and every `components.<slug>.localLicense` resolve strictly inside `realpath(DIR)` as non-empty non-symlink regular files.
- **L6 (Package identity & version)**: Mandatory non-empty trimmed `name` and whitespace-free `version`; optional `copyright` non-empty.
- **L7 (Component version & copyright traceability)**: Optional `version` (whitespace-free) and `copyright` (non-empty) per component. Under `--base DIR`, whenever a component declares both `copyright` and a `localLicense` path distinct from the root `localLicense`, the notice file text MUST contain that `copyright` substring verbatim.

---

## 4. Boundary and legacy isolation

1. **Einfacht (`right.json`) vs distribution (`licenses.json`)**: `zreflect/check_right.py` reads `right.json` / `right-dist.json` strictly inside source repositories. Neither enters releases or `dist/`.
2. **Primary GNU `LICENSE` vs third-party notices**: A self-owned component referencing root `"LICENSE"` is exempt from `L7` copyright substring search inside `"LICENSE"`, because verbatim FSF GNU license texts omit project copyright lines, whereas third-party notices carry upstream headers.
3. **No silent upgrade/downgrade**: Explicit historical `l1.0` manifests still pass when invoked directly via `python3 tools/check-license-l1.py path/to/rights.json --base dir`, whereas `--base DIR` discovery, `v1.2`, and `schema: "l1.1"` never silently downgrade to `l1.0` or `rights.json`.

---

## 5. How to re-run

```bash
python3 tools/check-license-l1.py --selftest
python3 tools/check-license-l1.py --base path/to/dist
python3 tools/check-license-l1.py path/to/dist/licenses.json --base path/to/dist
```
