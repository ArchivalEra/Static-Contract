# Release Contract v2 (Un-chunked Immutable Release + l2 + ORT)

> ## DEPRECATED — historical archive, superseded by [`2026-12-06-release-contract-v2.1.md`](2026-12-06-release-contract-v2.1.md)
>
> Archived on 2026-12-06; do not implement new releases from it.

> **Status**: **Historical** (2026-11-29) for un-chunked single-file releases (`contract: "v2"`), paired with [`2026-11-29-license-contract-l2.md`](2026-11-29-license-contract-l2.md) (`schema: "l2"`). Pre-`v2` chunked contracts and `l1.0` have been retired.
> Implementation:
>   - CI / Source Gate Layer: ORT (`tools/ort/`, `tools/check-ort.py`, repo `.ort.yml`) — see `examples/producer/release-v2-ort.yml`.
>   - 0.1s Offline Release Fast Gate: `tools/check-release-v2.py` (R1-R4, pure offline Python, zero JVM/Docker).
>   - Catalogue Deriver: `scripts/sync-catalogue.py` (R1-R5, offline Sigstore Bundle v0.3 + RFC 3161 TSA verification).
> **Nothing counts as landed until all validators self-prove** (`python3 tools/check-release-v2.py --selftest && python3 tools/check-ort.py --selftest && python3 scripts/sync-catalogue.py --selftest`).

---

## 0. One sentence

> **One `v2` release = ORT-verified expanded source & dependency compliance (`.ort.yml` / `resolutions.yml` native governance) -> adapter-generated `licenses.json` (`l2`) -> 0.1s offline `check-release-v2.py` check on N flat payload assets + local license files -> GitHub Immutable Release (`immutable: true`) sealed by `in-toto.io/attestation/release/v0.2` -> offline `sync-catalogue.py` verification storing 4 KB `attestation.sigstore.json` + `trusted_root.jsonl`.**

Architectural separation of concerns:

1. **ORT belongs in CI / source gates, NEVER inside `check-release-v2.py`**: ORT runs on JVM/Docker (`ghcr.io/oss-review-toolkit/ort`) with ScanCode scanning over the **expanded patched source tree** (for example `third_party/` + applied `patches/`). Repository `.ort.yml` excludes non-distributed test suites and license data tables (`TEST_OF`, `DATA_FILE_OF_UNRELATED_PROJECT`, `DOCUMENTATION_OF`, `BUILD_TOOL_OF`), and ORT's native `curations` / `resolutions.yml` govern audited rulings (replacing any home-brew `waivers.json`). `tools/check-release-v2.py` stays a pure 0.1s offline Python fast gate on the final `dist/` directory so manual changes or CI bypasses cannot ship.
2. **GitHub Immutable Releases supersede custom manifest/checksum formats**: Do not ship detached `SHA256SUMS.txt`, `*.minisig`, `.ort.yml`, `resolutions.yml`, `waivers.json`, or v4 `manifest.json` inside `v2` releases. Immutable Releases freeze tags and assets platform-side (`immutable: true`) and bind every asset SHA-256 plus `pkg:github/<owner>/<repo>@<tag>` and git commit SHA-1 inside GitHub's native Sigstore Bundle v0.3 release attestation.
3. **Offline verification without `gh` CLI version lock-in**: Local verifier nodes often ship older `gh` binaries (for example `gh 2.46.0`, whereas `gh release verify-asset` / `gh attestation` requires `gh >= 2.102.0`). `scripts/sync-catalogue.py` verifies the Sigstore Bundle v0.3 (`DSSEv1` PAE + Fulcio leaf cert + RFC 3161 CMS TSA timestamp + `trusted_root.jsonl`) offline directly via Python `cryptography` (`>= 42`), with zero network calls during verification. Consumer nodes with `gh >= 2.102.0` MAY additionally run `gh release verify-asset`.
4. **Zero-byte catalogue & mirror delegation**: `Static-Contract` publishes metadata only (`catalogue.json`, `trusted_root.jsonl`, `attestations/<owner>/<repo>/<tag>/attestation.sigstore.json` — outside banned `releases/` directories), never release binary payloads. Download acceleration stays on consumer mirrors (`base` / `base_proxy`).

---

## 1. Release Layout (`dist/` on GitHub Releases)

A `v2` GitHub Release MUST be a **flat** set of non-empty regular assets:
- One or more deliverable payload assets (for example `<name>-<version>-linux-x86_64.tar.gz`, `<name>.wasm`, source archives)
- Root `licenses.json` conforming strictly to `l2` (`schema: "l2"`, L1-L8 zero waivers)
- Every local license/notice file referenced by `licenses.json` (`localLicense` and `components.*.localLicense`, such as `LICENSE` and `THIRD_PARTY_LICENSES.txt`)

Forbidden inside `v2` releases:
- Legacy `rights.json`, `right.json`, `right-dist.json`
- Waiver/override files: `waivers.json`, `.ort.yml`, `resolutions.yml`
- Chunked `v4` `manifest.json`
- Hand-rolled `SHA256SUMS*` or detached signatures (`*.sig`, `*.minisig`, `*.asc`, `*.sigstore.json`)
- Directories, symlinks, zero-byte files, `..`, trailing `.`, or non-whitelist characters outside `[A-Za-z0-9_-][A-Za-z0-9._-]*`

---

## 2. Invariants (R1-R5)

| # | Invariant | Scope | Rejection condition |
|---|---|---|---|
| **R1** | Flat whitelist filenames & clean release shape: `[A-Za-z0-9_-][A-Za-z0-9._-]*`, max 255 chars, no `..` or trailing `.`, regular non-empty files, zero legacy/manual signature or waiver files | Local gate (`check-release-v2.py`) + Deriver (`sync-catalogue.py`) | Unsafe filename, subdirectory, symlink, 0-byte asset, `rights.json`, `waivers.json`, `.ort.yml`, `resolutions.yml`, `SHA256SUMS*`, `*.minisig`/`*.sig` |
| **R2** | Strict zero-waiver `l2` compliance (L1-L8): `licenses.json` MUST set `"schema": "l2"`, pass SPDX + OSADL + ORT `license-classifications.yml` with zero waivers, and every referenced flat `localLicense` asset MUST exist in the release and attestation | Local gate + Deriver | Missing `licenses.json`, `"schema": "l1.1"` or `"l1.0"`, missing `localLicense` asset, any L8 incompatibility or unknown/custom SPDX ID |
| **R3** | Deliverable payload guarantee: after excluding `licenses.json` and declared local license files, at least one deliverable payload asset remains | Local gate + Deriver | Empty release or metadata/license-only release with zero payload files |
| **R4** | Contract isolation: `v2` releases MUST NOT contain a `v4` `manifest.json` | Local gate | Presence of `manifest.json` in a `v2` staged directory |
| **R5** | Immutable Release + offline Sigstore Bundle v0.3 verification + retraction guard | Deriver (`sync-catalogue.py`) | See §2.1 below |

### 2.1 R5 Attestation & Catalogue Verification Rules

Every published `v2` release entry MUST satisfy all of the following during `scripts/sync-catalogue.py`:

1. **Platform immutability**: GitHub Releases API object MUST report `"immutable": true`. Mutable or draft/prerelease objects are rejected.
2. **Sigstore Bundle v0.3 envelope**: `mediaType` equals `"application/vnd.dev.sigstore.bundle.v0.3+json"`, `dsseEnvelope.payloadType` equals `"application/vnd.in-toto+json"`.
3. **GitHub RFC 3161 TSA timestamp**: Embedded DER `TimeStampResp` MUST verify CMS `SignedData`, `messageImprint` matching DSSE signature hash, `SignerInfo` signature (`messageDigest` signed attribute over `TSTInfo`), and leaf X.509 TSA certificate chain (with `TIME_STAMPING` EKU) against `timestampAuthorities` in `trusted_root.jsonl` valid at `genTime`.
4. **Code-signing leaf identity**: Leaf X.509 certificate verifies at TSA `genTime` against `certificateAuthorities` in `trusted_root.jsonl` with `CODE_SIGNING` EKU, exact literal SAN URI match `"https://dotcom.releases.github.com"` (lookalikes rejected), and valid ECDSA/Ed25519/RSA signature over DSSEv1 PAE (`"DSSEv1 <len> <payloadType> <len> <payload>"`).
5. **Subject & asset bijection**: in-toto Statement (`_type == "https://in-toto.io/Statement/v1"`, `predicateType == "https://in-toto.io/attestation/release/v0.2"`) MUST include exact purl subject `"pkg:github/<owner>/<repo>@<tag>"` with 40-hex commit `sha1` matching the resolved git tag commit, and exact 1-to-1 asset set equality (`set(release_assets) == set(attested_subjects)`) including verified SHA-256 of `licenses.json` and all declared local license files.
6. **Catalogue entry & retraction**: Catalogue entries record:
   - `"id": "<owner>/<repo>@<tag>"`, `"contract": "v2"`, `"repo"`, `"tag"`, `"version"`, `"commitSha"`, `"immutable": true`
   - `"attestationPath": "attestations/<owner>/<repo>/<tag>/attestation.sigstore.json"`
   - `"base"`, `"base_proxy"`, `"license": {"id", "url"}`, `"verified_at"`
   Previously published `v2` entries missing from a later upstream listing remain in `catalogue.json` marked `"status": "retracted"` with `"retracted_at"` so mirrors cannot roll back deleted tags.

---

## 3. End-to-End 6-Stage Producer Chain

1. Assemble the **expanded patched source tree** (`third_party/` + `patches/`).
2. Run ORT (`analyze` + `scan` + `evaluate`) in CI against `tools/ort/evaluator.rules.kts` and `tools/ort/license-classifications.yml` (honoring repo `.ort.yml` & `resolutions.yml`).
3. Run `tools/check-ort.py --emit-l2` adapter to emit `licenses.json` (`schema: "l2"`) alongside `LICENSE` / notice files.
4. Run `tools/check-release-v2.py --base dist/` (0.1s offline gate on staged release directory).
5. Publish GitHub Immutable Release (`gh release create --immutable`).
6. Run `scripts/sync-catalogue.py` to cache `attestations/<owner>/<repo>/<tag>/attestation.sigstore.json` and update `catalogue.json`.

---

## 4. How to run

```bash
# 1. CI / Source Gate & ORT Adapter self-tests
python3 tools/check-ort.py --selftest

# 2. Local 0.1s pre-publish release gate (R1-R4 + l2 L1-L8)
python3 tools/check-release-v2.py --selftest
python3 tools/check-release-v2.py --base path/to/staged-release

# 3. Catalogue deriver (G1-G7 + v2 R1-R5 Sigstore/TSA offline verification)
python3 scripts/sync-catalogue.py --selftest
```
