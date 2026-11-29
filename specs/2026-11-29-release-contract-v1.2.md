# Release Contract v1.2 · Un-chunked Standard Release

> **Status**: **Pilot / Authority Candidate** (2026-11-29).
> Implementation: `tools/check-release-v1.2.py` (invariants R1-R6, strictly composing `l1.1` L1-L7, fail-closed, zero network, no silent downgrade).
> **Nothing counts as landed until the validator self-proves** (`python3 tools/check-release-v1.2.py --selftest`).
>
> **Relationship to v4 / v1.1 / l1.1 / Einfacht**:
> - [`2026-10-30-release-contract-v4.md`](2026-10-30-release-contract-v4.md) (`schema: 2`) and [`2026-11-01-release-contract-v1.1-license.md`](2026-11-01-release-contract-v1.1-license.md) (`schema: 3`) remain unchanged and authoritative for chunked releases.
> - [`2026-11-29-license-contract-l1.1.md`](2026-11-29-license-contract-l1.1.md) (`licenses.json`, exact `schema: "l1.1"`) provides the single license & links contract required by `v1.2`. **`v1.2` never silently downgrades to `"l1.0"` or `rights.json`.**
> - Einfacht's `right.json` / `right-dist.json` (and legacy `rights.json`) MUST NOT appear inside `v1.2` releases.

---

## 0. One sentence

> **One v1.2 release = one immutable GitHub Release tag carrying flat single-file assets, one `SHA256SUMS.txt`, root `LICENSE` (plus optional component notices), and one strict `schema: "l1.1"` `licenses.json` (no `l1.0` downgrade, no `right(s).json`); consumer-side mirrors remain untrusted transport verified against `SHA256SUMS.txt`.**

Four design criteria:

1. **Zero-byte hosting stays intact** -- Static-Contract maintains specifications, validators, and optional metadata only; it never hosts release bytes or operates a mandatory reverse proxy.
2. **No chunking, no EdgeOne coupling** -- Standard GitHub Release artifacts (`.tar.gz`, `.zip`, `.wasm`, `.a`, etc.) ship whole without 5 MiB slicing, multi-codec re-encoding, or `manifest.json` chunk tables.
3. **Consumer-side acceleration, end-to-end verification** -- Consumers in bandwidth-constrained regions apply mirror URL rewrites (such as `ghproxy`-style prefixes) with direct GitHub Release fallback, treating every mirror as untrusted transport verified against `SHA256SUMS.txt`.
4. **Strict `l1.1` `licenses.json` with zero silent downgrade** -- Release/repo root carries `LICENSE`, `licenses.json` strictly follows `schema: "l1.1"` (L1-L7, rejecting `"l1.0"` and `rights.json`), and Einfacht `right*.json` never enters a release.

---

## 1. Problem statement (why v1.2 exists)

`v4` (`schema: 2`) and `v1.1` (`schema: 3`) were shaped around an EdgeOne edge proxy bottleneck (>20 MB throughput degradation), requiring every artifact to be sliced into <=5 MiB chunks (`<product>__<payload>.<codec>.<NNN>`), re-encoded across codecs, and indexed in a `manifest.json`.

For standard GitHub Release pipelines (such as WASI `.wasm` + native C-ABI `.tar.gz`/`.zip` matrices or OCI-backed toolchains):

- Slicing standard release archives into numbered chunks prevents direct `curl` / `gh release download` / standard package manager consumption.
- Maintaining custom edge proxies shifts 99% of operational complexity onto the contract site when consumer-side GitHub release mirroring (`ghproxy` or regional mirrors) already solves download speed.
- Dropping chunking must **not** weaken integrity or contract discipline: every release enforces strict SHA-256 bijection, flat GitHub-safe asset names, and strict `l1.1` `licenses.json` without fallback or `right*.json` pollution.

---

## 2. Release layout

A compliant v1.2 release is a **flat** GitHub Release asset set (directory when verified locally with `--base`):

```text
<release-root>/
  SHA256SUMS.txt
  licenses.json                 # strict l1.1 (schema: "l1.1")
  LICENSE                       # referenced explicitly by licenses.json localLicense
  THIRD_PARTY_LICENSES.txt      # optional, referenced by components.<slug>.localLicense
  octave-wasi-wasm32-wasip1.wasm
  octave-native-x86_64-linux-gnu.tar.gz
  octave-native-x86_64-windows-msvc.zip
```

### 2.1 Asset rules

| Asset | Required | Format & Contract |
|---|---|---|
| `SHA256SUMS.txt` | yes | Standard GNU `sha256sum` UTF-8 text: `<64-hex-sha256>  <filename>` (or `*<filename>`), covering every other asset in the release |
| `licenses.json` | yes | Strict `l1.1` (`schema: "l1.1"`, S26 flat `name`/`version`/`license`/`licenseUrl`/`localLicense`/`source`/`components`) passing `tools/check-license-l1.py` with `require_schema="l1.1"` (`"l1.0"` rejected) |
| Root `LICENSE` / `localLicense` | yes | Explicit flat file named by `licenses.json` `localLicense` (`LICENSE` by convention), non-empty, listed in `SHA256SUMS.txt` |
| Component notices | conditional | Flat file in the release root referenced by `components.<slug>.localLicense`, non-empty, listed in `SHA256SUMS.txt` |
| `rights.json` / `right.json` / `right-dist.json` | **forbidden** | Rejected unconditionally (`right*.json` belongs strictly to Einfacht source repo gates) |
| Payload assets | yes (>= 1) | Standard single-file artifacts (`.tar.gz`, `.zip`, `.wasm`, etc.) with GitHub-safe names, non-empty, listed in `SHA256SUMS.txt` |

### 2.2 Canonical URLs & consumer-side mirrors

- **Canonical origin**: `https://github.com/<owner>/<repo>/releases/download/<tag>/<asset>`
- **Consumer acceleration**: A consumer may fetch any `<asset>` via one or more mirror rewrites (for example, `https://<mirror>/https://github.com/<owner>/<repo>/releases/download/<tag>/<asset>`) before falling back to the canonical origin.
- **Zero trust in mirrors**: A mirror is strictly a byte transport. The consumer MUST verify the SHA-256 of every downloaded file (including `licenses.json` and `LICENSE`) against `SHA256SUMS.txt` before unpacking or executing it.
- **Optional OCI secondary channel**: Producers may additionally push WASI or container artifacts to GHCR (`oras push ghcr.io/...:<tag>`), while the GitHub Release remains the self-contained canonical v1.2 unit.

---

## 3. Invariants (R1-R6, fail-closed)

| # | Invariant | Counter-case (must reject) |
|---|---|---|
| **R1** | **Flat GitHub-safe asset names**: Every file in the release and every name in `SHA256SUMS.txt` is a regular flat file (no subdirectories, no symlinks) matching `^[A-Za-z0-9_-][A-Za-z0-9._-]*$` with no `..`, no trailing `.`, length 1..255, and size > 0 bytes | Spaces, `%`, parentheses, non-ASCII, leading/trailing `.`, `..`, subdirectories, symlinks, 0-byte files |
| **R2** | **`SHA256SUMS.txt` format & uniqueness**: `SHA256SUMS.txt` exists as non-empty UTF-8 text; every non-empty line matches `^([0-9a-f]{64}) (?:\*| )(\S+)$`; at least 1 entry; filenames are unique and never include `SHA256SUMS.txt` itself | Missing or empty `SHA256SUMS.txt`, uppercase/short hash, malformed separator, duplicate filename, self-entry `SHA256SUMS.txt` |
| **R3** | **Complete coverage & disk SHA-256 match**: The set of files in the release minus `SHA256SUMS.txt` equals the exact filename set in `SHA256SUMS.txt` (zero unlisted orphans, zero dangling entries), and every file's SHA-256 matches its recorded digest byte-for-byte | Unlisted asset in release, missing asset referenced by `SHA256SUMS.txt`, corrupted byte / digest mismatch |
| **R4** | **Strict `l1.1` `licenses.json`, zero `right(s).json`, and checksummed notices**: Neither `rights.json`, `right.json`, nor `right-dist.json` appears; `licenses.json` exists and passes strict `require_schema="l1.1"` (`"l1.0"` rejected; `name`, `version`, `license`, `licenseUrl`, explicit `localLicense`, `source` for copyleft, `components` + L7 notice copyright check), AND `licenses.json` plus all referenced `localLicense` files are flat root assets listed in `SHA256SUMS.txt` | Missing or invalid `licenses.json`, `schema: "l1.0"`, presence of `rights.json`/`right.json`, omitted `localLicense`, missing `name`/`version`, copyleft without `https://` `source`, component `copyright` missing from notice, file omitted from `SHA256SUMS.txt`, nested `sub/LICENSE` path |
| **R5** | **At least one payload asset**: Removing metadata/license files (`SHA256SUMS.txt`, `licenses.json`, referenced `localLicense` files) leaves >= 1 payload asset | Metadata-only release carrying zero deliverable payloads |
| **R6** | **No chunk/proxy coupling**: Validation requires zero network calls, zero `chunkSize` / `codecs` / `manifest.json` fields, and no EdgeOne proxy host | Validator reaching out over HTTP or demanding v4 chunk fields |

---

## 4. Relationship to v4 / v1.1 and known limits

1. **`v4` / `v1.1` stay intact**: Existing chunked releases (`schema: 2` / `schema: 3`) continue unchanged with `tools/check-release-v4.py` and `scripts/sync-catalogue.py`.
2. **Known limit (stated plainly)**: Passing R1-R6 proves release flatness, checksum integrity against `SHA256SUMS.txt`, and strict `l1.1` shape + co-distributed file presence. Like `v1.1`, it does not verify over the network that `licenseUrl` or `source` resolves or that the publisher picked the legally accurate SPDX identifier.

---

## 5. Rejected designs (do not reopen)

| Design | Rejection criterion |
|---|---|
| Mandatory 5 MiB chunking for all releases | Unnecessary when consumers use direct/mirrored GitHub Releases; breaks standard single-file tooling (`curl`, `tar`, `wasmtime`, `gh`) |
| Contract-operated CDN/EdgeOne proxy for every repo | Violates zero-byte hosting and pushes 99% of operational burden onto the contract site |
| Shipping `rights.json` / `right.json` alongside `LICENSE` in releases | Mixes Einfacht source-gate config (`right*.json`) with release license metadata; `licenses.json` is the single unified manifest |
| Silent schema downgrade (`l1.1` -> `l1.0`, or missing `licenses.json` -> `rights.json`, or implicit `localLicense`) | Breaks fail-closed contract guarantees; consumers cannot rely on deterministic invariants if validators silently accept older/guessed schemas |
| Allowing unlisted assets alongside `SHA256SUMS.txt` | Creates unverified orphan files in the release |
| Network-probing `licenseUrl` / `source` in release CI validator | Breaks offline verification and turns transient HTTP errors into false contract failures |

---

## 6. How to re-run

```bash
# 1. Self-proof (passes valid / fails R1-R5 violations / fails empty dir)
python3 tools/check-release-v1.2.py --selftest

# 2. Verify a staged release directory before upload
python3 tools/check-release-v1.2.py --base path/to/dist
```
