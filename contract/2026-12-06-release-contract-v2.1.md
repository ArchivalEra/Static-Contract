# Release Contract v2.1 (Un-chunked Immutable Release + l2.1 + ORT)

> **Status**: **Final Authority** (2026-12-06) for un-chunked defined releases (`contract: "v2.1"`), paired with [`2026-12-06-license-contract-l2.1.md`](2026-12-06-license-contract-l2.1.md) (`schema: "l2.1"`). Supersedes `v2` (`2026-11-29`); pre-`v2` chunked contracts and `l1.0` have been retired.
> Architecture: `v2.1 = l2.1 (Content Compliance) + Flat Release Layout (R1/R3/R4) + GitHub Immutable Release & Sigstore Attestation (R5) + Catalogue Ledger`.
> Implementation:
>   - CI / Source Gate Layer: ORT (`tools/ort/`, `tools/check-ort.py`, repo `.ort.yml`) — see `examples/producer/release-v2-ort.yml`.
>   - 0.1s Offline Release Fast Gate: `tools/check-release-v2.py` (R1-R4, pure offline Python, zero JVM/Docker).
>   - Catalogue Deriver: `scripts/sync-catalogue.py` (R1-R5, offline Sigstore Bundle v0.3 + RFC 3161 TSA verification).
> **Nothing counts as landed until all validators self-prove** (`python3 tools/check-release-v2.py --selftest && python3 tools/check-ort.py --selftest && python3 scripts/sync-catalogue.py --selftest`).

---

## 0. One sentence

> **One `v2.1` release = ORT-verified expanded source & dependency compliance (`.ort.yml` / `resolutions.yml` native governance) -> adapter-generated `licenses.json` (`l2.1`, union across all platform assets) -> 0.1s offline `check-release-v2.py` check on N flat payload assets + local license files -> Draft-then-Publish GitHub Immutable Release (`immutable: true`) sealed by `in-toto.io/attestation/release/v0.2` (plus optional SLSA Build Provenance) -> offline `sync-catalogue.py` verification storing 4 KB `attestation.sigstore.json` + append-only `trusted_root.jsonl`.**

Architectural separation of concerns & threat model boundary:

1. **ORT belongs in CI / source gates, NEVER inside `check-release-v2.py`**: ORT runs on JVM/Docker (`ghcr.io/oss-review-toolkit/ort`) with ScanCode scanning over the **expanded patched source tree** (for example `third_party/` + applied `patches/`). Repository `.ort.yml` excludes non-distributed test suites and license data tables (`TEST_OF`, `DATA_FILE_OF_UNRELATED_PROJECT`, `DOCUMENTATION_OF`, `BUILD_TOOL_OF`), and ORT's native `curations` / `resolutions.yml` govern audited rulings (replacing any home-brew `waivers.json`). `tools/check-release-v2.py` stays a pure 0.1s offline Python fast gate on the final `dist/` directory so local/manual staging mistakes cannot pass pre-publish checks.
2. **Threat model boundary (`release/v0.2` vs SLSA Build Provenance)**: GitHub's automatic `in-toto.io/attestation/release/v0.2` (`SAN URI == "https://dotcom.releases.github.com"`) proves **post-publish distribution immutability** — that tags and asset bytes have not changed since transitioning from Draft to Published. It does **not** prove CI build provenance (a compromised maintainer token could upload locally built artifacts to a Draft and publish). Producers seeking build-origin guarantees SHOULD additionally attach **SLSA Build Provenance (`https://slsa.dev/provenance/v1`)** via `actions/attest-build-provenance`, binding asset SHA-256 digests to the exact workflow identity (`https://github.com/<owner>/<repo>/.github/workflows/<file>@refs/tags/<tag>`); `sync-catalogue.py` supports verifying SLSA provenance bundles alongside `release/v0.2`.
3. **GitHub Immutable Releases supersede custom manifest/checksum formats**: Do not ship detached `SHA256SUMS.txt`, `*.minisig`, `.ort.yml`, `resolutions.yml`, `waivers.json`, or v4 `manifest.json` inside `v2.1` releases. Immutable Releases freeze tags and assets platform-side (`immutable: true`) and bind every asset SHA-256 plus `pkg:github/<owner>/<repo>@<tag>` and git commit SHA-1 inside GitHub's native Sigstore Bundle v0.3 release attestation.
4. **Offline verification without `gh` CLI version lock-in**: Local verifier nodes often ship older `gh` binaries (for example `gh 2.46.0`, whereas `gh release verify-asset` / `gh attestation` requires `gh >= 2.102.0`). `scripts/sync-catalogue.py` verifies the Sigstore Bundle v0.3 (`DSSEv1` PAE + Fulcio leaf cert + RFC 3161 CMS TSA timestamp + `trusted_root.jsonl`) offline directly via Python `cryptography` (`>= 42`), with zero network calls during verification. Consumer nodes with `gh >= 2.102.0` MAY additionally run `gh release verify-asset`.
5. **Zero-byte catalogue & mirror delegation**: `Static-Contract` publishes metadata only (`catalogue.json`, `trusted_root.jsonl`, `attestations/<owner>/<repo>/<tag>/attestation.sigstore.json` — outside banned `releases/` directories), never release binary payloads. Download acceleration stays on consumer mirrors (`base` / `base_proxy`).

---

## 1. Release Layout (`dist/` on GitHub Releases)

A `v2.1` GitHub Release MUST be a **flat** set of non-empty regular assets:
- One or more deliverable payload assets (for example `<name>-<version>-linux-x86_64.tar.gz`, `<name>.wasm`)
- **Recommended deterministic source archive** (especially for copyleft `v2.1` archival releases): an explicit flat source archive (such as `<name>-<version>-src.tar.gz`) containing the expanded patched source tree (`third_party/` + applied `patches/`). GitHub's auto-generated `Source code (tar.gz)` / `(zip)` tarballs are dynamic, omit submodules/applied patches, and are NOT covered by `release/v0.2` attestation subjects.
- Root `licenses.json` conforming strictly to `l2.1` (`schema: "l2.1"`, L1-L8 zero waivers). For multi-platform releases sharing one root `licenses.json`, `licenses.json` MUST represent the **union of all components** across every published asset in that release.
- Every local license/notice file referenced by `licenses.json` (`localLicense` and `components.*.localLicense`, such as `LICENSE` and `THIRD_PARTY_LICENSES.txt`) as flat root filenames.

Forbidden inside `v2.1` releases:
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
| **R2** | Strict zero-waiver `l2.1` compliance (L1-L8): `licenses.json` MUST set `"schema": "l2.1"`, pass SPDX + OSADL + ORT `license-classifications.yml` with zero waivers, and every referenced flat `localLicense` asset MUST exist in the release and attestation | Local gate + Deriver | Missing `licenses.json`, `"schema": "l2"`/`"l1.1"`/`"l1.0"`, missing `localLicense` asset, any L8 incompatibility or unknown/custom SPDX ID |
| **R3** | Deliverable payload guarantee: after excluding `licenses.json` and declared local license files, at least one deliverable payload asset remains | Local gate + Deriver | Empty release or metadata/license-only release with zero payload files |
| **R4** | Contract isolation: `v2.1` releases MUST NOT contain a `v4` `manifest.json` | Local gate | Presence of `manifest.json` in a `v2.1` staged directory |
| **R5** | Immutable Release + offline Sigstore Bundle v0.3 verification + `l2.1` cross-check + retraction/lifecycle guard | Deriver (`sync-catalogue.py`) | See §2.1 below |

### 2.1 R5 Attestation, Cross-Layer & Catalogue Rules

Every published `v2.1` release entry MUST satisfy all of the following during `scripts/sync-catalogue.py`:

1. **Platform immutability**: GitHub Releases API object MUST report `"immutable": true`. Mutable or draft/prerelease objects are rejected.
2. **Sigstore Bundle v0.3 envelope**: `mediaType` equals `"application/vnd.dev.sigstore.bundle.v0.3+json"`, `dsseEnvelope.payloadType` equals `"application/vnd.in-toto+json"`.
3. **GitHub RFC 3161 TSA timestamp**: Embedded DER `TimeStampResp` MUST verify CMS `SignedData`, `messageImprint` matching DSSE signature hash, `SignerInfo` signature (`messageDigest` signed attribute over `TSTInfo`), and leaf X.509 TSA certificate chain (with `TIME_STAMPING` EKU) against `timestampAuthorities` in `trusted_root.jsonl` valid at `genTime`.
4. **Code-signing leaf identity**: Leaf X.509 certificate verifies at TSA `genTime` against `certificateAuthorities` in `trusted_root.jsonl` with `CODE_SIGNING` EKU, exact literal SAN URI match `"https://dotcom.releases.github.com"` (lookalikes rejected), and valid ECDSA/Ed25519/RSA signature over DSSEv1 PAE (`"DSSEv1 <len> <payloadType> <len> <payload>"`).
5. **Subject & asset bijection**: in-toto Statement (`_type == "https://in-toto.io/Statement/v1"`, `predicateType == "https://in-toto.io/attestation/release/v0.2"`) MUST include exact purl subject `"pkg:github/<owner>/<repo>@<tag>"` with 40-hex commit `sha1` matching the resolved git tag commit, and exact 1-to-1 asset set equality (`set(release_assets) == set(attested_subjects)`) including verified SHA-256 of `licenses.json` and all declared local license files.
6. **Cross-layer `l2.1` consistency (R5 <-> `l2.1`)**: `licenses.json` `version` MUST match `tag` (allowing an optional leading `v` strip where `tag` equals `version` or `v<version>`), and when root `source` points to `https://github.com/<owner>/<repo>/...`, it MUST reference the matching `<tag>` or `<commitSha>` so stale `licenses.json` files from an earlier release cannot be reused.
7. **Optional SLSA Build Provenance (`https://slsa.dev/provenance/v1`)**: When enabled or present (`slsa` / `--require-slsa`), `sync-catalogue.py` additionally verifies a Sigstore Bundle v0.3 carrying `predicateType == "https://slsa.dev/provenance/v1"` whose Fulcio leaf certificate binds SAN URI to `https://github.com/<owner>/<repo>/.github/workflows/<workflow>@refs/tags/<tag>` and whose `subject[]` digests cover the release assets.
8. **Append-only `trusted_root.jsonl`**: Updates to `site/trusted_root.jsonl` MUST be **append-only**. Never remove expired historical Fulcio CA or GitHub TSA root entries; preserve their `validFor` windows so historical 2026+ releases remain offline-verifiable at their TSA `genTime` decades later.
9. **Catalogue lifecycle (`retracted` & `superseded`) + anti-freeze**:
   - Catalogue entries record: `"id": "<owner>/<repo>@<tag>"`, `"contract": "v2.1"`, `"repo"`, `"tag"`, `"version"`, `"commitSha"`, `"immutable": true`, `"attestationPath": "attestations/<owner>/<repo>/<tag>/attestation.sigstore.json"`, `"base"`, `"base_proxy"`, `"license": {"id", "url"}`, `"verified_at"`, and optional `"slsaVerified": true` / `"status"` / `"supersededBy"`.
   - **Pagination & 404 confirmation**: `sync-catalogue.py` MUST paginate upstream release listings (never silently truncating at page 1). Previously published `v2.1` entries missing from a listing MUST NOT be marked `"status": "retracted"` solely on listing absence or transient 5xx/rate-limit errors; the deriver MUST confirm via single-tag lookup (`/repos/<owner>/<repo>/releases/tags/<tag>`) that the release returns HTTP `404` (or was demoted to `prerelease: true`, recorded with `"retracted_reason": "demoted-to-prerelease"`) before retaining the tombstone with `"status": "retracted"` and `"retracted_at"`.
   - **`superseded` for CVE / security replacements**: When a CVE or regression is discovered in an immutable release, keep the upstream immutable release intact (preserving reproducibility) and publish a patched release (e.g. `v1.2.1`); declare `"superseded": {"<old_tag>": "<new_tag>"}` in `site/sources.json` so `sync-catalogue.py` marks the old entry `"status": "superseded"` and `"supersededBy": "<new_tag>"` without deleting it.
   - **Anti-freeze freshness**: `catalogue.json` carries top-level `"verified_at"` (UTC ISO-8601) and `"expires_at"` (default `verified_at + 7d`). Consumers MUST fetch `catalogue.json` from an authenticated/trusted origin (or verify its age against `verified_at` / `expires_at`) rather than blindly trusting an unauthenticated third-party mirror, preventing freeze attacks that hide `"retracted"` or `"superseded"` entries.

---

## 3. End-to-End 6-Stage Producer Chain

1. Assemble the **expanded patched source tree** (`third_party/` + `patches/`), and optionally package a deterministic source archive (`<name>-<version>-src.tar.gz`) into `dist/`.
2. Run ORT (`analyze` + `scan` + `evaluate`) in CI against `tools/ort/evaluator.rules.kts` and `tools/ort/license-classifications.yml` (honoring repo `.ort.yml` & `resolutions.yml`).
3. Run `tools/check-ort.py --emit-l2` adapter to emit `licenses.json` (`schema: "l2.1"`) alongside `LICENSE` / notice files (union of all platform deliverables).
4. Run `tools/check-release-v2.py --base dist/` (0.1s offline gate on staged release directory).
5. Publish GitHub Immutable Release **atomically via Draft** (repository MUST already be `public` before publishing, otherwise GitHub signs with a private Sigstore instance incompatible with public `trusted_root.jsonl`):
   - Create draft release (`gh release create "<tag>" --draft --title "<tag>"`)
   - Upload all flat `dist/*` assets (`gh release upload "<tag>" dist/*`)
   - Optionally generate SLSA Build Provenance (`actions/attest-build-provenance`)
   - Atomically publish (`gh release edit "<tag>" --draft=false`; once published on an immutable-enabled repo, assets are frozen and deleting the release permanently locks the tag name)
6. Run `scripts/sync-catalogue.py` to cache `attestations/<owner>/<repo>/<tag>/attestation.sigstore.json` and update `catalogue.json`.

### 3.5 Consumer Zero-Trust Verification Chain

Consumers fetching binaries through untrusted `base` / `base_proxy` mirrors verify every release offline as follows:

1. **Fetch & check catalogue freshness**: Obtain `catalogue.json` from a trusted `Static-Contract` channel, check `"verified_at"` / `"expires_at"` freshness, and confirm the target release is NOT `"status": "retracted"` (warn or upgrade if `"status": "superseded"`).
2. **Verify Sigstore Bundle offline**: Validate `attestation.sigstore.json` against append-only `trusted_root.jsonl` (RFC 3161 TSA `genTime`, Fulcio CA chain, `SAN == "https://dotcom.releases.github.com"`, DSSEv1 signature, `pkg:github/<owner>/<repo>@<tag>` + `commitSha`, and optional SLSA provenance bundle).
3. **Extract trusted asset set**: Read exact asset filenames and SHA-256 digests directly from the verified in-toto `subject[]` array (never guess or synthesize filenames).
4. **Download & verify bytes**: Fetch desired payload assets plus `licenses.json` and declared `localLicense` files from `base` (or fallback `base_proxy`) and reject any byte mismatch against the verified `subject[]` SHA-256 digests.

---

## 4. How to run

```bash
# 1. CI / Source Gate & ORT Adapter self-tests
python3 tools/check-ort.py --selftest

# 2. Local 0.1s pre-publish release gate (R1-R4 + l2.1 L1-L8)
python3 tools/check-release-v2.py --selftest
python3 tools/check-release-v2.py --base path/to/staged-release

# 3. Catalogue deriver (v2.1 R1-R5 Sigstore/TSA offline verification)
python3 scripts/sync-catalogue.py --selftest
```
