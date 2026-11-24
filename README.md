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

**`specs/2026-10-30-release-contract-v4.md`** — the contract is named **v1** (`schema: 2`; the
license protocol v1.1 raises it to `schema: 3` and governs the release-manifest license field). Four rounds of
design-it-twice converged here; v0–v3 and the absorption audit are evolution history marked
`DEPRECATED`, and **the criteria that killed rejected designs stay in canon §8 so nobody re-opens
them**. For static artifact trees without a v4 chunked manifest, **`specs/2026-11-24-license-contract-l1.0.md`**
splits out the standalone `l1.0` license & co-distributed certificate protocol (`rights.json`).
Handed over unpiloted, **not declared stable**.

## Toolchain

Reproduce self-tests locally:

```bash
python3 tools/make-manifest-v4.py --selftest && python3 tools/check-release-v4.py --selftest && python3 tools/check-license-l1.py --selftest
```

- `tools/make-manifest-v4.py`: generator (split into chunks → compress each chunk independently → sha → manifest; reverse-asserts the whitelist and cleans up on failure).
- `tools/check-release-v4.py`: validator (V1–V11 fail-closed; with `--base`, verifies bytes and sha per chunk against disk).
- `tools/check-license-l1.py`: standalone `l1.0` validator (`rights.json`, L1–L5 fail-closed; with `--base`, verifies co-distributed `LICENSE` / `notice` files on disk).

## Directory map

| Directory / File | Contents |
|---|---|
| `specs/` | Contract canon (`v4` + `v1.1` + `l1.0` license) and marked `DEPRECATED` v0–v3 evolution drafts |
| `tools/` | v4 manifest generator/validator (V1–V11) and `l1.0` license validator (L1–L5) |
| `scripts/` | Zero-dependency site scripts: `build-site.py`, `sync-catalogue.py` (G1–G7), `verify-channels.py` |
| `site/` | Metadata site source: `sources.json`, `channels.json` (`owned` channels), empty fallback `catalogue.json` |
| `worker/` | Cloudflare site-line Worker (`static.mango-mesa.ccwu.cc`): `OPTIONS` preflight, GitHub release Range proxy, runtime pull from `deploy-cf` with ACAO + CORP + nosniff |
| `examples/` | TypeScript browser reference client (`fetch-concurrent.ts`), offline tests (`examples/test/`), `verify-three-lines.py`, and producer workflow template (`examples/producer/`) |
| `questions/` | Open-questions ledger (`05`: zstd vs gzip on EdgeOne) |
| `zreflect/` + `reflect-local/` | Einfacht Trust v2 sealed core (`SEAL.json`, `ANCHORS.json`) + local extensions (`measure_static_contract.py`, `check_catalogue.py`, `check_site_build.py`, `check_site_lang.py`, `hook.py`, `principles.json`) |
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

- **Fetch roots** (canon v1.1 §5.3): `base` = cluster mirror, tried first; `base_proxy` = GitHub origin (`https://github.com/...`), the fallback when `base` is unreachable.
- **One deploy branch per mirror**: `push main` → `sync-deploy.yml` matrix derives catalogue, runs site gates, builds `site/dist`, and force-pushes orphan branches `deploy-eo` (`https://static.isui.ren/`) and `deploy-cf` (`https://static.mango-mesa.ccwu.cc/`).
- **Published surface is eight files** (enforced by `reflect-local/check_site_lang.py` H9): `index.html`, `files.json`, `catalogue.json`, `sources.json`, `LICENSE`, and the three current contract documents (`v4`, `v1.1`, `l1.0`).
- **Verification**: `gates.yml` runs the same Einfacht seal, ledger check, commit/start-of-work gates, `ruff`, `mypy`, `harness.py`, hook shell checks, and `examples/` tests on every push. For live state and open pilot items, see [`STATE.md`](STATE.md) and [`questions/`](questions/); for historical incidents, rulings, and overturned claims, see [`HISTORY.md`](HISTORY.md).
