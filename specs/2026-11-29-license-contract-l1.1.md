# License & Rights Distribution Contract l1.1

> **Status**: **Pilot / Authority Candidate** (2026-11-29), manifest **`schema: "l1.1"`** (backward-compatible with `"l1.0"`).
> Implementation: `tools/check-license-l1.py` (invariants L1-L7, fail-closed, zero network).
> **Nothing counts as landed until the validator self-proves** (`python3 tools/check-license-l1.py --selftest`).
>
> **Relationship to l1.0 and v1.1**:
> - [`2026-11-24-license-contract-l1.0.md`](2026-11-24-license-contract-l1.0.md) (`schema: "l1.0"`)
>   remains valid and accepted by `tools/check-license-l1.py` for existing deployments.
> - `l1.1` absorbs the operational refinements measured in `S26-1_202609` (`licenses.json` +
>   `right-dist.json` + lockfile cross-checks): package `name` & `version`, optional root
>   `copyright`, `third_party[].version`, and `third_party[].copyright` verified against
>   the co-distributed `notice` text on disk.
> - [`2026-11-01-release-contract-v1.1-license.md`](2026-11-01-release-contract-v1.1-license.md)
>   (`schema: 3`) remains unchanged for `v4` chunked releases.

---

## 0. One sentence

> **An `l1.1` `rights.json` extends `l1.0` with package identity (`name`, `version`, optional `copyright`) and dependency traceability (`third_party[].version`, `third_party[].copyright` verified against the co-distributed `notice` file), while remaining 100% backward-compatible with `l1.0`.**

---

## 1. Why l1.1 is needed (measured in S26-1_202609)

Deploying `l1.0` and auditing `S26-1_202609` (`licenses.json` + `right.json` + `right-dist.json`) surfaced three concrete gaps in `l1.0`:

1. **Missing release identity (`name`, `version`)**: `l1.0` `rights.json` carried `schema` and `license` without naming which package/site and version the manifest described, making lockfile/manifest cross-checks (`package.json` / `Cargo.toml`) awkward.
2. **Missing third-party `version`**: `l1.0` `third_party[]` omitted `version`, whereas S26 tracked exact dependency versions (`katex@0.16.28`, `marked@18.0.13`, `js-yaml@5.4.2`) against `package-lock.json`.
3. **Unverified copyright attribution**: `l1.0` L5 only checked that `notice` files were non-empty, not whether a declared `copyright` line actually appeared inside the co-distributed notice text.

`l1.1` adds these three fields cleanly without breaking any `l1.0` producer or consumer.

---

## 2. Carrier & Schema (`schema: "l1.1"`)

```jsonc
{
  "schema": "l1.1",
  "name": "octave-full-wasm-and-wasi",
  "version": "0.1.0",
  "copyright": "Copyright (c) ArchivalEra",
  "license": {
    "id": "AGPL-3.0-or-later",
    "url": "https://www.gnu.org/licenses/agpl-3.0.html",
    "file": "LICENSE"
  },
  "source": {
    "url": "https://github.com/ArchivalEra/Octave-Full-WASM-and-WASI"
  },
  "third_party": [
    {
      "name": "katex",
      "version": "0.16.28",
      "copyright": "Copyright (c) 2013-2020 Khan Academy and other contributors",
      "license": {
        "id": "MIT",
        "url": "https://opensource.org/license/mit"
      },
      "notice": "THIRD_PARTY_LICENSES.txt"
    }
  ]
}
```

### 2.1 Fields (extending `l1.0` section 2.1)

| Field | Required (`l1.0`) | Required (`l1.1`) | Meaning |
|---|---|---|---|
| `schema` | `"l1.0"` | `"l1.1"` | Contract schema identifier |
| `name` | optional | **yes** | Non-empty trimmed package/distribution name |
| `version` | optional | **yes** | Non-empty trimmed version string with no internal whitespace |
| `copyright` | optional | optional | Non-empty copyright attribution string for the primary distribution |
| `license` | yes | yes | `{id, url, file, verified?}` (identical to `l1.0`) |
| `source.url` | conditional | conditional | Required `https://` URL for `AGPL*` / `GPL*` / `LGPL*` |
| `third_party[].name` | yes | yes | Non-empty component name |
| `third_party[].version` | optional | optional | Non-empty trimmed version string (no internal whitespace); strongly recommended for locked external dependencies |
| `third_party[].copyright` | optional | optional | Non-empty copyright string; when paired with `notice` under `--base DIR`, the `notice` file must contain this string |
| `third_party[].license` | yes | yes | `{id, url?}` (identical to `l1.0`) |
| `third_party[].notice` | optional | optional | Safe relative path to co-distributed notice/license file |

---

## 3. Invariants (L1-L7)

- **L1-L5**: Identical to [`2026-11-24-license-contract-l1.0.md`](2026-11-24-license-contract-l1.0.md), with L1 accepting `schema in {"l1.0", "l1.1"}`.
- **L6 (Package identity & version)**:
  - For `schema == "l1.1"`: root `name` is a non-empty trimmed string, root `version` is a non-empty trimmed string with no whitespace, and optional root `copyright` (if present) is a non-empty string.
  - For `schema == "l1.0"`: `name`, `version`, and `copyright` remain optional; if present, they must satisfy the same shape rules.
- **L7 (Third-party version & copyright traceability)**:
  - For every `third_party[i]`: if `version` is present, it must be a non-empty trimmed string with no whitespace; if `copyright` is present, it must be a non-empty string.
  - Under `--base DIR` (zero network), whenever `third_party[i]` declares both `copyright` and `notice`, the resolved `notice` file text MUST contain the `copyright` string verbatim.

---

## 4. Boundary and compatibility

1. **Existing `l1.0` manifests remain 100% valid**: `tools/check-license-l1.py` validates `"l1.0"` and `"l1.1"` through the same entrypoint.
2. **Cross-file lockfile parity stays in generic gates**: Checking that `rights.json` `version` or `third_party[].version` matches `package.json`, `package-lock.json`, or `Cargo.lock` belongs to repo-level consistency gates (such as `zreflect/check_right.py` `equals_from`), not hardcoded into `tools/check-license-l1.py`.
3. **Why root `copyright` is not substring-checked against `LICENSE`**: Standard GNU `AGPL-3.0` / `GPL-3.0` `LICENSE` files carry the verbatim FSF license text without the project's copyright line, whereas third-party `MIT`/`BSD` notices carry the upstream `Copyright (c) ...` header directly.

---

## 5. How to re-run

```bash
python3 tools/check-license-l1.py --selftest
python3 tools/check-license-l1.py path/to/dist/rights.json --base path/to/dist
```
