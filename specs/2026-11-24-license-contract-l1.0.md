# License & Rights Distribution Contract l1.0

> ## DEPRECATED — historical archive, superseded by [`2026-11-29-license-contract-l2.md`](2026-11-29-license-contract-l2.md)
>
> Archived on 2026-11-29; do not implement new releases from it.


> **Status**: **Pilot / Authority Candidate** (2026-11-24), standalone manifest **`schema: "l1.0"`**.
> Implementation: `tools/check-license-l1.py` (invariants L1-L5, fail-closed, zero network).
> **Nothing counts as landed until the validator self-proves** (`python3 tools/check-license-l1.py --selftest`).
>
> **Relationship to v1.1**: [`2026-11-01-release-contract-v1.1-license.md`](2026-11-01-release-contract-v1.1-license.md)
> remains unchanged and authoritative for `v4` chunked releases (`schema: 3`).
> `l1.0` splits out the manifest-independent license and co-distributed certificate protocol
> for static artifact trees and site deployments that do not use a `v4` chunked manifest.

---

## 0. One sentence

> **A static distribution tree carries one small `rights.json` at its root, naming its SPDX
> license expression, an `https://` full-text link, and a co-distributed local license file
> inside the same tree.**

Three design criteria:

1. **Decoupled from v4 chunking** -- static site builds (`dist/`, `deploy` branches) have no
   `chunkSize`, `codecs`, `products`, or `variants`; `l1.0` requires none of them.
2. **Co-distributed full text (`license.file`)** -- mirrors and offline artifact trees must
   carry the actual license text alongside the distributed bytes, not only a remote link.
3. **Zero runtime gate, zero glob** -- `l1.0` preserves `v1.1` boundaries: no DEP-5 `Files:`
   glob matching, no network verification during validation, and no claim that syntax checks
   prove semantic license truth.

---

## 1. Problem statement (why l1.0 is split out)

`v1.1` (`schema: 3`) embeds `license: {id, url}` inside a `v4` `manifest.json`. Static sites
and single-tree web/WASM deployments (such as `isui.ren-heart` and `isui.ren-Bahnhof`) distribute
a flat or asset-hashed directory tree directly without chunked GitHub Release manifests:

- Requiring `v1.1` (`schema: 3`) would force static sites to fabricate fake `v4` fields
  (`chunkSize`, `codecs`, `products`, `entries`).
- Relying only on a root repository `LICENSE` fails when build pipelines copy `dist/` to a
  deployment branch (`deploy`) and leave `LICENSE` and corresponding-source pointers behind.
- Under copyleft licenses such as `AGPL-3.0`, distributed frontends and network-interactive
  artifacts must ship the license text and a clear corresponding-source pointer alongside the
  built tree.

`l1.0` extracts the reusable license-declaration core from `v1.1` into a standalone file
(`rights.json`) tailored to directory-tree distributions.

---

## 2. Carrier & Schema (`schema: "l1.0"`)

A compliant artifact tree places **`rights.json`** at the distribution root together with the
referenced license text file (typically `LICENSE`):

```jsonc
{
  "schema": "l1.0",
  "license": {
    "id": "AGPL-3.0-only",
    "url": "https://www.gnu.org/licenses/agpl-3.0.html",
    "file": "LICENSE",
    "verified": {
      "by": "maintainer",
      "at": "2026-11-24",
      "how": "Matched root LICENSE text and Cargo.toml / package.json declarations"
    }
  },
  "source": {
    "url": "https://github.com/ArchivalEra/isui.ren-heart"
  },
  "third_party": [
    {
      "name": "preact",
      "license": {
        "id": "MIT",
        "url": "https://opensource.org/license/mit"
      },
      "notice": "THIRD_PARTY_LICENSES.txt"
    }
  ]
}
```

### 2.1 Fields

| Field | Required | Meaning |
|---|---|---|
| `schema` | yes | Exact string `"l1.0"` |
| `license.id` | yes | Non-empty SPDX expression passing `parse_spdx` (may be compound: `A AND B`; not checked against the SPDX vocabulary list) |
| `license.url` | yes | Must start with `https://` with non-empty host/path; points to the authoritative license text |
| `license.file` | yes | Safe relative path inside the artifact root pointing to the co-distributed license text file |
| `license.verified` | no | Optional human audit trace (`{by, at, how}`), identical to `v1.1` section 4.7; unread by validators |
| `source.url` | conditional | Required `https://` URL to corresponding source whenever `license.id` contains an `AGPL`, `GPL`, or `LGPL` family identifier; if `source` is present for any license, `source.url` must be `https://` |
| `third_party` | no | Array of third-party component notices (`{name, license: {id, url?}, notice?}`) |

### 2.2 Safe relative path rules (`license.file` and `third_party[].notice`)

- Non-empty string, no leading or trailing whitespace mismatch.
- Must not start with `/`, must not contain `\`, must not contain URL scheme `://`.
- Must not contain `.` or `..` traversal segments, and under `--base DIR` must resolve
  strictly inside `realpath(DIR)` without traversing symlinks outside the root.

---

## 3. Invariants (L1-L5)

| # | Invariant | Counter-case (must reject) |
|---|---|---|
| **L1** | Root is a JSON object and `schema == "l1.0"` | Non-object root (`[]`, `null`), missing or mismatched `schema` |
| **L2** | `license` is `{id, url, file}`; `id` passes `parse_spdx` (same grammar as `v1.1` section 4.1-4.2, including the `-AND-`/`-OR-` hyphen guard); `url` is valid `https://`; `file` is a safe relative path | Missing `license`, string `license`, invalid SPDX (`MIT OR`, `GPL-3.0-OR-later`), plain `http://`, bare `https://`, missing or escaping `file` (`../LICENSE`, `/etc/passwd`) |
| **L3** | Copyleft licenses (`AGPL*`, `GPL*`, `LGPL*` tokens in `license.id`) require `source.url` starting with `https://`; when `source` is present on any license, `source.url` must be `https://` | `AGPL-3.0-only` missing `source` or `source.url`, `http://` `source.url`, non-object `source` |
| **L4** | Optional `third_party` is an array of objects with non-empty `name`, `license.id` passing `parse_spdx`, optional `license.url` starting with `https://`, and optional safe relative `notice` path | Non-list `third_party`, empty `name`, bad SPDX in `third_party[].license.id`, `http://` `third_party[].license.url`, unsafe `notice` path |
| **L5** | Under `--base DIR` (disk verification, zero network), `license.file` and every `third_party[].notice` resolve strictly inside `DIR` as non-empty regular files | Missing `LICENSE` in `dist/`, 0-byte `LICENSE`, directory instead of file, symlink pointing outside `DIR` |

### 3.1 SPDX expression grammar (shared with v1.1)

```text
expr        := term (("AND" | "OR") term)*
term        := id ["WITH" exception] | "(" expr ")" | license-ref
id          := ^[A-Za-z0-9][A-Za-z0-9.+-]*$
license-ref := ^LicenseRef-[A-Za-z0-9._-]+$
```

- Operators `AND`, `OR`, `WITH` must be uppercase; `WITH` applies to one identifier and does not chain.
- Identifiers must not contain `-AND-` / `-OR-` or end with `-AND` / `-OR` (catching regex replacement bugs such as `GPL-3.0-or-later` -> `GPL-3.0-OR-later`).
- The SPDX vocabulary list itself is not hardcoded, because the list drifts across releases.

---

## 4. Boundary and relationship to v1.1 and Einfacht

1. **`v1.1` stays intact**: `v4` chunked releases continue using `schema: 3` and
   `tools/check-release-v4.py` (V1-V11) plus `scripts/sync-catalogue.py` (G1-G7).
2. **Cross-file consistency is orthogonal**: keeping repository manifests (`Cargo.toml`,
   `package.json`, root `LICENSE`) consistent with built `dist/` files (`dist/LICENSE`,
   `dist/rights.json`) is the job of generic repo gates (such as Einfacht `check_right` using
   `declarations` and `copies` primitives), not hardcoded into `l1.0`.
3. **Known limit (stated plainly)**: passing L1-L5 proves declaration shape and local file
   presence/non-emptiness; it does not prove over the network that `url` is reachable or that
   the publisher chose the right SPDX identifier for their code. Human review remains final.

---

## 5. Rejected designs (do not reopen)

| Design | Rejection criterion |
|---|---|
| Reusing `v1.1` (`schema: 3`) directly for static sites | Forces non-chunked sites to fabricate `chunkSize`, `codecs`, `products`, `entries` |
| DEP-5 `Files:` glob + precedence table | Forces every consumer to reimplement glob matching and precedence rules |
| Embedding full license text inside `rights.json` | Bloats JSON with multi-kilobyte escaped prose instead of keeping standard `LICENSE` files |
| Network check of `license.url` / `source.url` in validator | Breaks offline CI / air-gapped mirrors and turns local egress issues into false failures |
| Putting `l1.0` schema rules inside Einfacht core (`zreflect/`) | Couples the generic gate suite to one contract schema; `zreflect/` stays contract-agnostic |

---

## 6. How to re-run

```bash
# 1. Self-proof (must pass all tiers: valid / negative / empty input)
python3 tools/check-license-l1.py --selftest

# 2. Validate a built static tree on disk (zero network)
python3 tools/check-license-l1.py path/to/dist/rights.json --base path/to/dist
```
