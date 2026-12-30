# Static-Contract · Static Distribution Contract

The **authoritative repository for the Octave cluster's static distribution contract**: protocol
canon, toolchain, open-questions ledger, and the metadata site all live here.

> **Identity ruling (the core of the whole repository): this repository is a contract maintainer and
> nothing else. The site hosts no release artifacts at all (zero-byte hosting); every package comes
> from GitHub (a release direct link) or through a reverse proxy (the cluster edge).**

**License: this repository — documents, tools, and site — is [AGPL-3.0](LICENSE). Catalogued
releases are not covered by that grant: each release follows the terms of its publisher (see its
`manifest.json`).**

> **One release = one immutable tag = one `manifest.json` plus N flat assets.**
> Names admit only characters GitHub will not rewrite (a whitelist), so `manifest.file` is always
> identical to the real asset name. Clients take names from the manifest and never assemble them,
> so a 404 has exactly one meaning. All bytes travel over plain GET.
>
> **Goal: apt's robustness plus HTTP's simplicity.**

## Canon

Two active documents govern un-chunked **Immutable Releases** (`v2.1` + `l2.2` + ORT; prior `l2.1`/`v2`/`l2` and pre-`v2` chunked contracts and `l1.0` have been retired):

- **`specs/2026-12-30-license-contract-l2.2.md`** defines the distribution-agnostic, closed-schema **`licenses.json`** (`schema: "l2.2"`, 100% backward-compatible with `"l2.1"`) paired with root `LICENSE` (and mandatory `localLicense` on non-public-domain components, supporting `code`/`data`/`font`/`media`), ORT-classified copyleft `source` URLs (`--profile rolling` enforces 40- or 64-hex commit SHA URLs for SHA-1/SHA-256 repos), copyright matching, zero silent downgrade (`l2`/`l1.0`/`l1.1` and `rights.json` rejected), retiring custom `waivers.json` in favor of **ORT** (`tools/ort/license-classifications.yml` + `tools/ort/evaluator.rules.kts` + native `.ort.yml`/`resolutions.yml`) and **OSADL**.
- **`specs/2026-12-06-release-contract-v2.1.md`** defines un-chunked **GitHub Immutable Releases** (`immutable: true`, Draft-then-Publish) sealed by native Sigstore Bundle v0.3 (`in-toto.io/attestation/release/v0.2`, plus optional SLSA Build Provenance), verified offline by `scripts/sync-catalogue.py` using Python `cryptography` (works on hosts with older `gh` CLIs such as `2.46.0`; `gh release verify-asset` requires `gh >= 2.102.0`) and cached under `attestations/<owner>/<repo>/<tag>/attestation.sigstore.json` + append-only `trusted_root.jsonl` (zero detached `SHA256SUMS*` / `.minisig`).

## Toolchain

Reproduce self-tests locally:

```bash
python3 tools/check-license-l2.py --selftest && python3 tools/check-release-v2.py --selftest && python3 tools/check-ort.py --selftest
```

- `tools/check-license-l2.py`: `l2` (`licenses.json`) validator (L1–L8 fail-closed: closed keys, immutable copyleft `source` pinning, offline SPDX + OSADL + ORT `license-classifications.yml`, zero custom `waivers.json`, zero silent downgrade).
- `tools/check-release-v2.py`: 0.1s pure offline Python gate on staged `v2` release directories (`R1–R4` + `l2`; zero JVM/Docker calls, forbids `rights.json`/`waivers.json`/`SHA256SUMS*`/detached signatures and `manifest.json`).
- `tools/check-ort.py` + `tools/ort/` + `.ort.yml`: CI/source-gate layer running ORT (`analyze` + `scan` + `evaluate` with `evaluator.rules.kts` and native `.ort.yml`/`resolutions.yml` governance on expanded patched trees), passing ORT output & exit code verbatim, and emitting `l2` `licenses.json` (`--emit-l2`). See `examples/producer/release-v2-ort.yml`.

## Directory map

| Directory / File | Contents |
|---|---|
| `specs/` | Contract canon (`v2.1` + `l2.2`) |
| `tools/` | `l2.2` validator (L1–L8, `l2.1`-compatible), `v2.1` 0.1s gate (R1–R4), ORT policy/adapter (`tools/ort/`, `check-ort.py`) |
| `scripts/` | Zero-dependency site scripts: `build-site.py`, `sync-catalogue.py` (`v2.1` R1–R5), `verify-channels.py` |
| `site/` | Metadata site source: `sources.json`, `channels.json` (`owned` channels), `trusted_root.jsonl`, empty fallback `catalogue.json` |
| `worker/` | Cloudflare site-line Worker (`static.mango-mesa.ccwu.cc`): `OPTIONS` preflight, GitHub release proxy, runtime pull from `deploy-cf` with ACAO + CORP + nosniff |
| `examples/` | `verify-three-lines.py` and producer workflow template (`examples/producer/release-v2-ort.yml`) |
| `questions/` | Open-questions ledger (`05`–`09`) |
| `zreflect/` + `reflect-local/` | Einfacht Trust v2 sealed core (`SEAL.json`, `ANCHORS.json`) + local extensions (`check_catalogue.py`, `check_site_build.py`, `check_site_lang.py`, `measure_static_contract.py`, `hook.py`, `principles.json`) |
| `AGENTS.md` / `STATE.md` / `PRINCIPLES.md` / `HISTORY.md` | Operational rules & routing, live measured state, machine-checked principles, and non-public narrative/overturned-facts archive (repo-only, never published) |

## Where this repository sits in the cluster

| Repository | Relationship |
|---|---|
| `Octave-Extra-Content` | Home of content semantics (`form` · `content` · `consumer` axes, version policy, license ledger) |
| `Octave-Full-Wasm` | Host: engine artifacts and build facts (`octave.build.json`). Catalogue-integrated (`kind: engine`) |
| `OpenModelica-Full-Wasm` | Second engine source. Catalogue-integrated (`kind: engine`) |
| `Octave-UI` | Consumer: package manager, download manager |
| `Shirone-personalized` | EdgeOne edge and reverse proxy (`static.isui.ren`) |

## Deployment & channels

- **Fetch roots**: `base` = cluster mirror, tried first; `base_proxy` = GitHub origin (`https://github.com/...`), the fallback when `base` is unreachable.
- **One deploy branch per mirror**: `push main` → `sync-deploy.yml` matrix derives catalogue, runs site gates, builds `site/dist`, and force-pushes orphan branches `deploy-eo` (`https://static.isui.ren/`) and `deploy-cf` (`https://static.mango-mesa.ccwu.cc/`).
- **Published surface is seven files** (enforced by `reflect-local/check_site_lang.py` H9): `index.html`, `files.json`, `catalogue.json`, `sources.json`, `LICENSE`, and the two current contract documents (`l2.2`, `v2.1`).
- **Verification**: `gates.yml` runs the Einfacht seal, ledger check, commit/start-of-work gates, `ruff`, `mypy`, `harness.py`, and hook shell checks on every push. For live state and open pilot items, see [`STATE.md`](STATE.md) and [`questions/`](questions/); for historical incidents, rulings, and overturned claims, see [`HISTORY.md`](HISTORY.md).
