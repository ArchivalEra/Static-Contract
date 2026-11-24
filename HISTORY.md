# HISTORY · Static-Contract

Append-only narrative archive (the prose zone). The machine-rendered
documents are STATE.md / PRINCIPLES.md; what was moved out of them on the
2026-11-18 suite upgrade lives below, unmodified.

## Moved out of STATE.md / PRINCIPLES.md (2026-11-18, Einfacht 83877ea upgrade)

# Live State (Static-Contract)

This file answers one question: **what is true now**. Not what happened, not why.
Incident history and user rulings are kept in the repository under `docs/` and are not
published to the site. Numbers are never typed here — they are `[[...]]` references into the fact ledger.

## Role

**This repository maintains the contract. It hosts zero bytes of any release.**
Every package comes either from GitHub (release direct link) or through a reverse
proxy. The site publishes metadata and contract documents only.

Ruling text: `docs/rulings.md` R-001 (repository only, not published).

## Canon

| Document | Covers | Status |
|---|---|---|
| `specs/2026-10-30-release-contract-v4.md` | V1–V10, manifest structure | Authority for invariants; `schema: 2` clause superseded |
| `specs/2026-11-01-release-contract-v1.1-license.md` | V11, `schema: 3` | Authority for license |

v0, v1, v2, v3 and the v3 absorption audit are `DEPRECATED` — kept only so rejected
designs and their criteria are not re-opened. **Not yet piloted end to end; not
declared stable.**

## Tools

| Tool | Self-test |
|---|---|
| `tools/make-manifest-v4.py` | `[[tool_manifest_selftest_pass]]` PASS |
| `tools/check-release-v4.py` | `[[tool_check_release_selftest_pass]]` PASS |
| `scripts/sync-catalogue.py` | derivation: G1–G7 |
| `scripts/build-site.py` | `[[site_build_selftest_pass]]` PASS |
| `scripts/verify-channels.py` | deployment verification |

Reproduce: `python3 tools/check-release-v4.py --selftest`.

## Catalogue

**Derived, never hand-written.** `site/sources.json` lists which repositories are
subscribed; every tag is read from their releases at derivation time.

- Four sources: `Octave-Extra-Content` (forge), `LLVM-wasm` (toolchain),
  `Octave-Full-Wasm` (engine), `OpenModelica-Full-Wasm` (engine).
- Gates G1–G7 decide admission. Anything that fails is excluded **with its reason
  listed** — a bad release never goes live, and never disappears silently.
- A release with no license declaration reads `"license": null`. That is a
  legitimate state for static resources such as images, not an error.
- Derivation runs on every push and hourly (`cron: '17 * * * *'`).

Reproduce: `python3 scripts/sync-catalogue.py --dry-run`.

## Site

Built by `scripts/build-site.py` into `site/dist`. The page is plain XHTML 1.1 with
zero JavaScript and zero external resources. Numbers on the page are measured by the
builder at build time, never copied by hand.

`files.json` is published alongside the artifact. It is the exact file list; mirrors
copy it rather than maintaining their own list.

## Deployment

One build, **one deploy branch per mirror** (ruled 2026-11-04): `deploy-eo` and
`deploy-cf`. Each carries a catalogue whose `base` points at that mirror, so each site
line fetches from its nearest mirror. Adding a mirror means one matrix entry and one
branch — no code change.

| Branch | Mirror (`base` host) | Site line | Owned |
|---|---|---|---|
| `deploy-eo` | `https://static.isui.ren/` | `https://static.isui.ren/` | **yes** |
| `deploy-cf` | `https://static.mango-mesa.ccwu.cc/` | `https://static.mango-mesa.ccwu.cc/` | **yes** |

The EdgeOne site line **moved host** on 2026-11-04: it was `https://isui.ren/static/`
and is now `https://static.isui.ren/`. The intermediate layer on the apex domain was
removed upstream, so paths under the old host now answer with isui.ren's own landing
page rather than this repository's artifact. `static.isui.ren` is an EdgeOne
accelerated domain (CNAME → `static.isui.ren.eo.dnse4.com`) whose rule engine splits
by path: site paths → the `deploy-eo` branch on raw.githubusercontent.com, release paths
→ github.com. The same host therefore serves the site tree **and** the release bytes.

`base_proxy` is `https://github.com/...` in both — the fallback when a mirror fails.
The two catalogues are **not byte-identical** (different `base` host); each is
self-consistent. Cross-mirror range continuation was measured working, so a client may
start on one mirror and finish on another or on `base_proxy`.

GitHub Pages was removed on 2026-11-04: a Pages site is inert static hosting and can
never proxy or redirect release bytes, so as a fetch channel it was pure false signal.
The site itself is deleted rather than left serving a stale artifact.

Each matrix job verifies **only its own branch and mirror** (`SC_CHANNELS_ONLY`), so
`deploy-eo` never waits on `deploy-cf`. `site/channels.json` carries `owned`. **Only a failure on an owned channel blocks a
release.** External channels report a warning and never silently disappear. A channel
list with no `owned` entry is a fatal configuration error, not a pass.

Pipeline: push `main` → for each matrix entry: derive its catalogue → gates → build →
force-push orphan branch → verify. No dispatch step: EdgeOne pulls the `deploy-eo`
branch directly, so the branch push *is* the update (measured — a new path appeared on
the edge within 10 s of the push). Both site lines cache for `max-age=300`, so the
online acceptance runs 12 × 30 s to cover the TTL.

## Gates

The roster is rendered from declaration lines at the bottom of this file.
Execution reads the roster (`registry --run commit`), never a filename glob.
**An `off` gate is not a passing gate** — it is reported separately.

## base_proxy ruling (2026-11-03)

Canon v1.1 §5.3 defines both fields: **`base` = cluster mirror, tried first;
`base_proxy` = GitHub origin, the fallback.** Same path shape, host only.

`base_proxy` is `base` with the host swapped: `https://github.com/<owner>/<repo>/releases/download/<tag>/`.
Same shape as `base` — clients need zero changes, and the proxy provider's path
layout never leaks into the contract (same criterion that rejected platform
capacity limits in canon §3).

Both are filled by `scripts/sync-catalogue.py` at derivation time. Live as of
2026-11-04: mirrors verified byte-passing, 18/18 releases reachable on **both**
roots (36/36 HEAD checks against `manifest.json`).

## License URL content check (2026-11-04)

`V11` checks only the shape of `license.url` (https, non-empty), so a page that
answers `200` with no license text passes silently. The deriver now also fetches each
`license.url` and emits a **warning** to stderr when the body is under `200` characters
or contains no known license token. It never fails a release: splitting the license
across file headers is a legitimate upstream layout, and failing would push producers
to invent a URL. **It proves only that something is there, not that it is the right
license.**

## Open

- `questions/05` — zstd vs gzip on the real EdgeOne link (5 runs, median). Unresolved.
- U1 codec order (= question 05), U2 per-entry `chunkSize`, U3 asset name prefix,
  U4 rollout schedule for remaining repositories.
- `contract.json` fingerprint file (machine-checkable contract version for downstream
  CI) — proposed, not implemented.

## Pilot chain acceptance

1. [ ] Producer publishes a real GitHub release (candidate: `optim 1.6.3`).
2. [ ] This catalogue lists it (id + base only, no bytes).
3. [ ] Consumer pulls manifest and assets from base: plain GET throughout, per-chunk
   and total sha match byte for byte.
4. [ ] Reproduction recorded here, next to the number.



> **这不是状态文档。** 这里只写「为什么这样设计」——它不随提交变化。
> 想知道**此刻**是什么样：看 [`STATE.md`](STATE.md)。想找某个旋钮：
> `python3 zreflect/knobs.py --list`。
>
> **没有历史文档。** append-only 的经过只在「当时那个条件」下可复现，
> 复不了的就不占一个会被判的位置。

本仓的立身之问只有一个：**「你说的『现在如此』，谁替你复跑证明过？」**

所有纪律都是这个问题的推论。它们不是风格偏好 —— 每一条都对应一次真实的
事故：某个断言在没有任何东西拦得住的情况下腐烂了，而周围的一切看起来都是绿的。

## 一条纪律算不算「硬」的决定规则

**有机器判据 = 硬纪律。没有 = 建议，且必须显式标 ADVISORY。**

这条规则本身是可执行的：每条原则的「判据」列就是一条**命令**，它被
`check_facts_replay.py` 在每次提交逐字执行（rc=0 通过、stdout 必须为空）。
「跑不跑得过」不是文档说的，是每次提交算出来的。

为什么要这条规则：本仓此前把 19 条硬坑写在 `AGENTS.md` 的散文里，其中 4 条
**根本没有判据**。它们与有判据的 15 条长得一模一样，读者无从分辨哪条会被拦、
哪条只是希望。**让建议冒充硬规矩，是防腐最大的敌人** —— 因为人会按「反正会被
拦住」去依赖它。

## 三条底层假定

1. **数字从写下的那一刻起就开始腐烂。** 代码一增减，手抄的数字就是假话，而没人
   会记得回来改它。所以数字只生产一次（台账），文档只引用（`[[键名]]`）。
2. **「跑过了」与「跑过且通过」不是一件事。** 遍历一个不存在的目录得到空集，
   然后「没有发现违规」—— 两句话都是真的，结论是错的。
3. **两份必须一致的东西，一定会不一致。** 除非有一个每次都能复跑的对账器。
   没有对账器的「必须一致」不是纪律，是愿望。

## 纪律表（机器渲染，不许手改）

下面是 `zreflect/doc.py` 的 `RULES` 表的渲染结果。**规矩的唯一产地是那张表**，
不是这段散文 —— 散文里再讲一遍就是第三份拷贝（假定 3）。

---

## 2026-11-24 · Einfacht Trust v2 升级、非公示文档收拢与被推翻事实归档

### 1. 收拢与退役清单（三个事实形态 + HISTORY.md）

仿照 S26 仓做法，将全部非公示文档收拢进 Einfacht 三个事实形态与本历史档（`HISTORY.md` 不在扫描面内，不作活状态依据）：

- **形态一（活状态与计数：`FACTS.json` + `STATE.md`）**：纯测量数值与闸门名录由 `reflect-local/measure_static_contract.py` 与 `zreflect/facts.py` 产出并渲染。
- **形态二（原则与机器判据：`PRINCIPLES.md` + `reflect-local/principles.json` + `invariants.json` + `reflect-local/check_*.py`）**：零字节构建自证、站点全英文与 7 文件白名单、catalogue 严格派生与空兜底、工具链自证、通道验收自证、会话钩子自证全部收敛为可执行判据；仅少数不可自动化边界留在 `AGENTS.md`。
- **形态三（悬案与翻案：`questions/*.md` + `retractions.json`）**：未决事项保留 `questions/05-zstd-vs-gzip-on-edgeone.md`（已补全可执行 `Settling:` 命令）；已被推翻的旧断言登记进 `retractions.json` 防止回潮。
- **退役与出库文件**：`maintaince.md`、`docs/incidents.md`、`docs/rulings.md`、`mail/`（含 `mail/README.md` 与 `mail/read/*.md` 46 封历史往来，全文留存于 Git 历史，日常跨仓协作改用 T3 跨线程通信）、`scripts/mail-read.py`、`vendor/Einfacht/`、`reflect-hooks/`。

### 2. 被推翻的事实汇总（Overturned Facts）

1. **`isui.ren/static` 作为 EdgeOne 站点线（2026-11-04 推翻）**：主域 `/static` 中转已由上游拆除，所有路径返回 200 与 isui.ren 611B 落地页；站点线迁至 `https://static.isui.ren/`（见 `retractions.json` R-001）。
2. **GitHub Pages 作为第三发布通道（2026-11-04 推翻）**：纯静态托管无服务端可编程能力，无法反代或 302 跳转 release 字节，已从 `site/channels.json` 撤除并删除站点。
3. **单一 `deploy` 分支与 `HEART_DISPATCH_TOKEN` 触发 EdgeOne 部署（2026-11-04 推翻）**：拆分为独立镜像分支 `deploy-eo` 与 `deploy-cf`；EdgeOne 直接拉取 `deploy-eo`，原 dispatch 步骤实际触发的是 `isui.ren/heart/`，已删除（见 `retractions.json` R-002）。
4. **EdgeOne 404 事故前两轮诊断（2026-11-04 推翻）**：第 1 轮归因规则优先级、第 2 轮据 `x-served-by` 缺失推断「不同边缘节点运行半编辑规则版本」，第 3 轮以 `eo-cache-status` 证伪——全来自同一 PoP，根因是 EdgeOne 规则合并导致 `site-from-deploy-eo` 的 `UpstreamURLRewrite` 覆写 release 请求，修法为恒等重写 `^/(.*)$ -> /$1`。
5. **Cloudflare 通道 `/static/` 前缀（2026-11-02/03 推翻）**：Cloudflare Worker 改挂根路径 `https://static.mango-mesa.ccwu.cc/`。
6. **`Octave-Full-Wasm` `wasm64ip` 标记 `LicenseRef-nonfree-rust-sort-kernel`（2026-11-02 翻案）**：将维护立场（非上游社区接收的补丁）误标为非自由许可证；经源码核实全部为第一方 `#![no_std]` 代码，三产物均为 `AGPL-3.0-or-later`（见 `retractions.json` R-003）。
7. **`LLVM-wasm` / `emscripten` 早期推断许可证（2026-11-01 推翻）**：`Apache-2.0 WITH LLVM-exception` 漏掉 AGPL 另一半；`emscripten` 实为 `MIT OR NCSA` 而非推断的 `BSD-3-Clause`。
8. **`pyodide.asm.wasm` 缺独立条目与宿主文档错删请求（2026-11-06/11 更正/撤回）**：`mail/071` 指出的 `pyodide.asm.wasm` 实为 `pyodide-core` tarball 内文件（`mail/072` 更正）；`mail/005` 要求宿主删「catalogue 过期则重派生」实为宿主自有文档句式而非我方产物缺陷（`mail/072` 撤回）。
9. **H6 以 HTTP 状态码判死链与仅扫 HTML `href`（2026-11-02 推翻）**：200 可能是 SPA 兜底页，且 HTML `href` 漏掉了 `files.json` 与 `index.html` 本身；改为逐通道读取 `files.json` 并用内容 SHA-256 指纹判定。
10. **`vendor/Einfacht` + `reflect-hooks/` + `Einfacht.env` + `seal.py` + `mail/`（2026-11-24 退役）**：由 Einfacht Trust v2（`zreflect/SEAL.json` + `ANCHORS.json` + `knobs.json` + `reflect-local/`）与 T3 跨线程通信取代（见 `retractions.json` R-004~R-008）。

### 3. 归档：`docs/rulings.md` 原文（R-001–R-034）

# Rulings

User decisions that shaped this contract, with the original wording preserved.
**The Chinese text is the authoritative record; the English is a working gloss.**
Where the two disagree the Chinese wins — and it is quoted verbatim, typos included.

**This file is evidence, not specification.** The specification lives in `../specs/`.
A ruling answers *why a rule exists* and *what it cost*; it never overrides the canon
by itself. If a ruling and the canon disagree, that is a defect to be fixed, not a
licence to reinterpret. The canon is the only thing an implementer may follow.

How to read an entry:

- **Ruled** — the date the user said it. A decision restated later is folded into one
  entry with every date listed.
- **Original** — the user's words, verbatim, inside 「」. Do not edit these, not even
  to fix a typo: the typo is part of the evidence. Where an entry quotes a contiguous
  span of a longer message, the entry says so.
- **Gloss** — an English paraphrase for readers who do not read Chinese. It is a
  working translation, not authority.
- **Consequences** — the code and structure decisions that follow. These are the
  verifiable half of the ruling: each one names a file, a gate or a measured number.

Provenance of the quotes: the original session transcripts (the `/tmp/STATE.zh.bak`
snapshot, `specs/2026-11-01-release-contract-v1.1-license.md`, and `mail/read/` all
carry paraphrases). Where a paraphrase differed from what the user actually typed,
the transcript was used and the paraphrase discarded.

---

## R-001 — Role: contract maintainer, zero-byte hosting

**Ruled:** 2026-11-01

**Original:** 「记住最最核心的，你只是契约维护者，所有的包，要么去github拿，要么走反代，你需要出一个不收录任何release件的站」
(contiguous opening span of a longer message; the closing span is R-002.)

**Gloss:** Remember the single most important thing: you are only the contract
maintainer. Every package is either fetched from GitHub or fetched through a reverse
proxy. You need to produce a site that hosts zero release artifacts.

**Consequences:**
- `scripts/build-site.py` runs `gate_dist()` on every build: any output filename
  matching the asset shape `<payload>.<codec>.<NNN>`, or any path containing a
  `releases/` segment, aborts the build and discards the whole dist — never a partial
  publish.
- The published artifact is metadata only: `index.html`, `catalogue.json`,
  `sources.json`, `files.json`, `contract/*.md`, `tools/*.py`, `README.md`,
  `STATE.md`, `maintaince.md`, `LICENSE`.
- `site/catalogue.json` is a fallback file whose `releases` array must stay empty;
  every real entry comes from `scripts/sync-catalogue.py`
  (`zreflect/check_catalogue.py` fails if the fallback holds a hand-written entry).
- A catalogue entry carries `id`, `base`, `manifest_sha256`, `license`,
  `verified_at` — never bytes, never a copy of an artifact.
- The contract never names a hosting location of its own: bytes come from a release
  direct link or a reverse proxy, both outside this repository.

---

## R-002 — `deploy` branch updates itself from `main`

**Ruled:** 2026-11-01

**Original:** 「需要出一个deploy分支用于部署，而deploy分支应当是自动更新的，main修改完deploy就会更新」
(contiguous closing span of the same message quoted in R-001.)

**Gloss:** You need a `deploy` branch for deployment, and that branch should update
automatically — once `main` is modified, `deploy` updates.

**Consequences:**
- `.github/workflows/sync-deploy.yml` builds once per push to `main` and force-pushes
  an orphan single-commit `deploy` branch (`git init -b deploy`, one commit, no
  history growth).
- The same `site/dist` is deployed to GitHub Pages by `actions/deploy-pages` in the
  same run — one build, one artifact, two delivery legs.
- `deploy` is the only artifact and the correct entry point for consumers. Running
  `build-site.py` standalone produces the empty fallback by design, not by defect.

---

## R-003 — One artifact, three channels in parallel

**Ruled:** 2026-11-01

**Original:** 「看信，我认为可以搞成pages+cf page+edgeone三条并行且只需要出一份产物就能三地部署」

**Gloss:** Read the letter. I think this can be set up as three parallel channels —
GitHub Pages, Cloudflare Pages, EdgeOne — with a single artifact deployed to all
three places.

**Consequences:**
- `site/channels.json` lists three channels, each with a `base`; the page's channel
  table is rendered from that file, never hand-written.
- `scripts/verify-channels.py` checks every channel against the fingerprint
  `STATIC-CONTRACT-BUILD <hash>` written into `index.html` and against the derived
  catalogue's `verified_at`.
- The acceptance criterion is anchored to the artifact itself, not to agreement
  between channels — all three sitting on an old build is still "consistent".

---

## R-004 — The three channels must be independent deployments

**Ruled:** 2026-11-01 (stated twice, same day)

**Original:** 「额，出大问题，你的CI不诚实，gh pages已经美美16条上架了，eo居然是反代的cf，无论如何他们都没有吃到最新deploy产物」
and 「额你再看看eo和cf都好的不，隔壁说是eo反代cf?这是不被允许的，这三条线是独立部署」
(second quote is from the Shirone-personalized session.)

**Gloss:** The CI is not honest: Pages has sixteen releases listed, but EdgeOne turns
out to be reverse-proxying Cloudflare, and either way they never consumed the latest
`deploy` artifact. If EdgeOne is reverse-proxying Cloudflare, that is not allowed —
these three lines are independent deployments.

**Consequences:**
- Cloudflare serves from the raw `deploy` branch at runtime; EdgeOne has its own
  static tree that CI builds from `deploy`. Neither proxies the other, so EdgeOne's
  availability is not Cloudflare's availability.
- `site/channels.json` carries `owned` per channel; only `github-pages` is owned here.
- The H6 dead-link gate and `verify-channels.py` split failures by `owned`: an
  external channel failing warns and does not block a release, but it is never silent.
- `sync-deploy` dispatches Shirone's EdgeOne workflow explicitly, because pushing
  `deploy` does not trigger it; with no `HEART_DISPATCH_TOKEN` the step states that it
  skipped rather than passing quietly.

---

## R-005 — Bad releases are never listed; the client does zero error handling

**Ruled:** 2026-11-01

**Original:** 「好吧，最后做一下catalogue的严格校验，不允许有坏的流到客户端，足够了，根本不需要客户端错误排查的事情，只要坏的从未上架过」

**Gloss:** Do strict validation on the catalogue. Nothing bad may flow to the client —
that is enough. Client-side error investigation is unnecessary; the only requirement
is that a bad release was never listed in the first place.

**Consequences:**
- The catalogue is derived by `scripts/sync-catalogue.py`: never hand-edited, entries
  not committed to git; `site/sources.json` records only which repositories are
  subscribed, one line per repo.
- Gates G1–G7 decide admission: manifest present with a platform digest; manifest
  content sha equals that digest; V1–V10 pass on the manifest; every chunk's sha256
  equals that asset's platform digest (zero-download byte proof); the schema is 2 or 3;
  no orphan assets; a complete `{id, url}` license on schema 3.
- A single failing release is excluded with its `reason` and still published — the
  exclusion list is the audit trail. A whole source failing to fetch turns the step
  red, aborts deployment, and leaves all channels on the last good result. An empty
  catalogue is never published.
- The client keeps no recovery branch: the v4 client algorithm is a plain GET
  sequence, with no "what if the manifest is bad" path.

---

## R-006 — Strict refusal: the producer re-releases

**Ruled:** 2026-11-01 (two statements, same day)

**Original:** 「严格拒绝，我叫LLVM重新发了」
and 「好，给LLVM发信叫他改CI，Content仓也是那些release全撤掉然后重发」

**Gloss:** Refuse them strictly — I have told LLVM to re-release. Send LLVM a letter
telling it to change its CI; for the Content repository, withdraw all those releases
and re-release them.

**Consequences:**
- LLVM `v0.1.0`–`v0.1.4` stay excluded by G5 (schema 1, a pre-contract format);
  `v0.1.5` stays excluded by G6 (orphan asset `llvm-wasm-bundle-v0.1.5.tar.gz`).
- The `excluded` array in the catalogue is the public record of that refusal — the
  releases did not disappear, they are recorded as refused.
- Migration to `schema: 3` required republishing `manifest.json` with assets untouched;
  a release whose bytes did not change must not be re-uploaded.
- The same instruction reached `Octave-Extra-Content`: withdraw and re-release its
  fifteen releases. They came back at schema 3, and all fifteen were re-verified
  individually — schema 3, valid license, V1–V11 green, compound expressions preserved
  verbatim.

---

## R-007 — The site itself declares AGPL-3.0

**Ruled:** 2026-11-01

**Original:** 「好吧，先只是标记网站为AGPL」
(contiguous span, followed in the same message by R-009.)

**Gloss:** All right — first, just mark the site as AGPL.

**Consequences:**
- The page footer states `License: AGPL-3.0` with a link to the full text, and
  `LICENSE` ships inside the published artifact.
- `scripts/build-site.py` self-test 13 asserts the page declares AGPL-3.0 and that
  `href="LICENSE"` is present; the build fails if either disappears.
- The repository's own license covers documents, tools and site only. Listed releases
  are outside it — each release's license belongs to its publisher.

---

## R-008 — Every resource component declares its own license

**Ruled:** 2026-11-01

**Original:** 「我认为各个资源组件都需要明确标注各自的license」
(stated first as 「各个组件都需要明确标注各自的license」 minutes earlier; the corrected
wording adds 资源.)

**Gloss:** Every resource component must explicitly declare its own license.

**Consequences:**
- A release-level `license` plus optional per-entry override — not a repository-level
  license. Measured reason: the `LLVM-wasm` repo is AGPL-3.0 while `clang.wasm` is
  `Apache-2.0 WITH LLVM-exception`.
- The client rule is a single line: `entry.license ?? manifest.license`. No glob, no
  priority table, no namespace ambiguity.
- `per-entry license with no default` was rejected: 45 chunks would repeat the same
  fact 45 times.

---

## R-009 — Study apt's copyright mechanism, then design v1.1

**Ruled:** 2026-11-01

**Original:** 「然后你作为契约现任维护方，去翻找apt官方的copywright附带方式，然后设计协议，v1.1要来了」
(contiguous span of the same message as R-007.)

**Gloss:** Then, as the contract's current maintainer, go look up how apt ships its
`copyright` files, and design the protocol from that. v1.1 is coming.

**Consequences:**
- `specs/2026-11-01-release-contract-v1.1-license.md` section 2 records the real
  measurements taken from this machine: 3265 installed packages, 3237 with a
  `copyright` file (99.1%), and the DEP-5 field layout.
- apt's `Files:` glob with first-match-wins was adopted as a problem, not a solution:
  three independent designs rejected it because the client would have to reimplement
  a matcher, a priority order and a namespace.
- apt's honest `best effort ... not a complete representation` stance was adopted
  wholesale: the protocol requires truthful annotation of what is known and unknown,
  not completeness.

---

## R-010 — Design it twice, in four independent directions

**Ruled:** 2026-11-01

**Original:** 「先派子代理分别走不同方向design it twice」
(contiguous span; the message opens with a skill link before this text.)

**Gloss:** First dispatch subagents to run design-it-twice, each in a different
direction.

**Consequences:**
- Four independent designs were produced and compared before a shape was chosen.
- The rejected designs and their criteria are recorded in the v1.1 spec section 9 so
  they cannot be reopened without new evidence: DEP-5 glob, tri-state status,
  provenance witness chain, `amends` revision anchor, a full TermNode tree,
  per-entry-without-default, storing license text in the catalogue, allowing
  unlicensed releases, SPDX-id-only, and mandatory full-text assets.

---

## R-011 — Finalize, simulate once, review for holes

**Ruled:** 2026-11-01

**Original:** 「定稿，这很棒，定完走一次模拟，用code review查漏洞」

**Gloss:** Finalize it — this is good. Once finalized, run one simulation and use code
review to look for holes.

**Consequences:**
- v1.1 was marked final with `schema: 3`, implemented as V11 in
  `tools/check-release-v4.py` and G7 in `scripts/sync-catalogue.py`.
- A two-axis code review followed and found six real bugs, all fixed: a sort still
  reading a deleted field, a `reason` overwritten on every path, a gate call deleted
  so the gate went falsely green, double-escaped `&mdash;`, a gate silently skipping
  when the catalogue was absent, and a fallback note left in Chinese.
- A self-test is the price of landing anything: "the checker's self-test passing is
  what counts as landed".

---

## R-012 — HTTP simplicity: one link to download a package

**Ruled:** 2026-11-01

**Original:** 「但是我觉得好像偏离了http啊，人家只想下个包一条链接」

**Gloss:** But I think this has drifted away from HTTP — people just want one link to
download a package.

**Consequences:**
- The tri-state `status: declared | unstated | refused` design was rejected: it turns
  "we do not know" into a gate on the download path, and makes the client refuse to
  unpack. The correct handling of "unknown" is not to list the release, not to make
  every consumer handle it.
- `provenance` witness chains, `amends` revision anchors and a full expression tree
  were rejected for the same reason: each adds a step between a user and a file.
- The client algorithm has no license branch between "pick a variant" and "verify
  bytes". The license affects display only.

---

## R-013 — A license is a name plus a link to its full text

**Ruled:** 2026-11-01

**Original:** 「不不不，各家license文章不一样，我觉得改成指向链接，强制要求release填写每个产物的license在那个仓库的链接，毕竟有过几代换许可证的场景」

**Gloss:** No, no. Each project's license text is different. Change it to a pointing
link: require each release to fill in the link to that license in that repository,
because there have been cases of the license changing between generations.

**Consequences:**
- `license` is `{id, url}`; both required; `url` must be `https://`. A bare SPDX id
  was rejected because the string expires the moment upstream swaps the license.
- V11 in the checker validates shape only — never the SPDX vocabulary, never the
  network. G7 in the deriver refuses any schema-3 release missing either field.
- The catalogue copies `{id, url}` verbatim from the manifest: no derivation, no
  timestamp nested inside, no second source of truth.
- `license.verified` is an optional human trace of *why* an id is right; V11 does not
  read it, and it is never a gate.

---

## R-014 — Mirror he.net; stop designing from scratch

**Ruled:** 2026-11-01 (two statements, minutes apart)

**Original:** 「来修下页面吧，现在这网页太搞笑，信息量没有，还有README坏链，我认为你需要去参考he.net，纯html才对得起我们这么实用的静态站」
and 「你需要先扒一下HE.net下来，别再自己设计，求你了」

**Gloss:** Fix the page — right now it is ridiculous, there is no information in it,
and the README has a broken link. You should reference he.net; plain HTML is what
this practical static site deserves. First actually pull HE.net down and study it —
stop designing it yourself, please.

**Consequences:**
- `index.html` is XHTML 1.1 with inline CSS, zero JavaScript and zero external
  resources, structured like he.net (header, sidebar of blocks, content area).
- The README broken link was fixed in the same batch.
- The page still carries no client-side behaviour: every interaction is a link.

---

## R-015 — Maximise automation of site data

**Ruled:** 2026-11-02

**Original:** 「那我觉得你先小小改一下站点，加入copyright以及最大程度自动化数据读取」

**Gloss:** I think you should first make a small change to the site: add a copyright
line and automate data reading as far as possible.

**Consequences:**
- Self-test counts on the page are measured by running `--selftest` at build time,
  never typed. This immediately exposed a real drift: a hand-written "checker 26 PASS"
  that had been 37 for a while.
- The channel table comes from `site/channels.json`; inclusion and exclusion counts
  come from the derived catalogue.
- The footer carries `© 2026 ArchivalEra`.

---

## R-016 — HTML must not contain Chinese, and that needs a gate

**Ruled:** 2026-11-02

**Original:** 「不不不，加闸门，html页面不准出现中文」

**Gloss:** No — add a gate. An HTML page is not allowed to contain Chinese.

**Consequences:**
- `zreflect/check_site_lang.py` H1 rejects any CJK character in the built
  `index.html`; H4 rejects CJK in the catalogue's public fields and requires every
  excluded entry to carry an English `reason`.
- The first version of the gate checked only `index.html` and missed the live site,
  which had 40 CJK characters from Chinese diagnostic strings rendered into the
  excluded table. CI now writes `site/catalogue.live.json` and runs the gate against
  real derived data before building.
- Contract `.md` bodies may stay Chinese: that is content, not the shopfront.

---

## R-017 — Old contracts are marked deprecated

**Ruled:** 2026-11-02

**Original:** 「之前那些contract都标成decaprecated」
(the typo is in the original.)

**Gloss:** Mark those earlier contracts as deprecated.

**Consequences:**
- `v0`, `v1`, `v2`, `v3` and `v3-absorption-audit` carry a `DEPRECATED` banner.
- `v4` carries `SUPERSEDED IN PART`, not `DEPRECATED`: V1–V10 are still in force and
  only its `schema: 2` clause is superseded. A blanket label would mislead readers.
- H3 requires a banner on every non-authority document in `specs/`; H2 requires the
  page to mark every *fully* deprecated document. H2 deliberately does not require the
  mark for partly superseded documents — demanding it there would itself be wrong.

---

## R-018 — English page and catalogue; protocol untouched; licences derived; proxy column gone

**Ruled:** 2026-11-02

**Original:** 「和code review交替进行，目标是整个页面以及用户实际拉下来的catalogue里仅英语。协议不准动，这是页面改动，三个站都有些坏链接，然后每个release都要标许可证，应该全自动派生而不是手动指定，proxy那栏去掉，整个页面继续保持这种风格但是字数大幅减少」
(contiguous span of a `/goal` message that opens with a skill link.)

**Gloss:** Alternate with code review. The goal: the whole page, and the catalogue the
user actually downloads, are English only. The protocol must not be touched — this is
a page change. All three sites have some broken links. Every release must show a
license, and that must be fully auto-derived rather than hand-specified. Remove the
proxy column. Keep this style for the whole page but cut the word count substantially.

**Consequences:**
- `specs/` had zero changes in that batch — recorded in the commit message as proof
  the ruling was honoured.
- The proxy column was removed from the page: the word `proxy` measured zero
  occurrences in the built output.
- Every release row gets a license cell filled from the manifest; schema 3 renders a
  clickable `{id, url}`, schema 2 renders `null`. Nothing is typed by hand, nothing is
  inferred.
- Broken links across all three sites became the H5/H6/H7 gate family (see R-021).

---

## R-019 — `schema: 2` stays valid for resources that declare no license

**Ruled:** 2026-11-02

**Original:** 「schema2我认为需要继续兼容」 and then, correcting the interpretation,
「打住，我的意思是，schema2就是为了兼容那些不声明license的资源的，以后可以搞什。么图片呀来发，也是静态」
(the stray full stop inside 什。么 is in the original.)

**Gloss:** Stop — what I mean is that schema 2 exists to accommodate resources that do
not declare a license. Later we may publish things like images the same way; that is
static too.

**Consequences:**
- `ACCEPT_SCHEMA = (2, 3)` in the deriver. G7 applies to schema 3 only.
- A schema-2 release is listed with `"license": null`, recorded honestly. It is not
  derived, not guessed at, not excluded.
- `null` is a legitimate state for static resources such as images, not an error.

---

## R-020 — Do not invent fields; reuse what the protocol already defines

**Ruled:** 2026-11-02

**Original:** 「不要自己造字段啊......协议里清清楚楚有的字段给它复用到页面上，null就是null 不要not decleared，派子代理查杀所有契约外的字段」

**Gloss:** Do not invent your own fields. The protocol clearly defines the fields —
reuse them on the page. `null` is `null`; do not write "not declared". Dispatch a
subagent to hunt down every field that exists outside the contract.

**Consequences:**
- Removed: `summary_en`, `reasons_en`, `source_repo`, the per-entry `tag`, and the
  `not declared` display state.
- The excluded table uses the protocol's own word, `reason` — a single English string.
- The license cell renders `null` for schema-2 entries; there is no third state.
- Consequence of the hunt: a sort still reading the deleted `source_repo` raised
  `KeyError` on the first passing release; the fix was found by review, not by luck.

---

## R-021 — Dead links: HTTP 200 may be a 404 fallback page

**Ruled:** 2026-11-02

**Original:** 「isui.ren/static那边大部分链接都是死的，出http200有可能是404兜底页，你的判定需要修，我猜其他俩站差不多都是这样静默死链」

**Gloss:** Most links on isui.ren/static are dead. An HTTP 200 may be a 404 fallback
page, so your check needs fixing. I suspect the other two sites silently produce dead
links the same way.

**Consequences:**
- H6 stopped judging by status code. It first requests a path that cannot exist, with a
  unique suffix, records that body's sha256 as the fallback fingerprint, then compares
  every link's body against it. Equal to the fallback means dead.
- Measured: EdgeOne returns `200` plus a 611-byte SPA fallback for missing paths;
  Pages returns a real `404`. A status-only check was fully fooled.
- Unreachable counts as failure, with two attempts so a momentary drop is not a dead
  link. Traversal later moved from "relative links in the HTML" to each channel's own
  `files.json`, because files present in the artifact but unreferenced from the HTML
  were never checked.

---

## R-022 — Cloudflare is always checked through the 2080 proxy

**Ruled:** 2026-11-02

**Original:** 「cloudflare一律用2080代理看通不通」

**Gloss:** For Cloudflare, always use the 2080 proxy to see whether it is reachable.

**Consequences:**
- `zreflect/check_site_lang.py` honours `SC_HTTP_PROXY` (for example
  `http://127.0.0.1:2080`) for every probe.
- Without the proxy, this machine's egress gets a TLS reset from Cloudflare's edge, so
  that channel is always an URLError — and "unreachable" is a failure in H6, which
  would report a network problem as a dead link.
- With the proxy, the three channels measured 15/15 links each: Pages dead=0;
  Cloudflare and EdgeOne one dead link each, both `LICENSE`. The coverage later rose
  to 16 links per channel once traversal moved to `files.json`, and all three came back
  dead=0 after the mirrors were fixed.

---

## R-023 — Cloudflare moved to the root path

**Ruled:** 2026-11-02

**Original:** 「cf是改成/而不是/static了。你改下就行」

**Gloss:** Cloudflare is changed to `/` rather than `/static`. Just change it.

**Consequences:**
- `site/channels.json` records `https://static.mango-mesa.ccwu.cc/` for Cloudflare.
- H6, H7 and `verify-channels.py` all read that configuration, so they followed the
  change without further edits.
- The earlier period when `static.mango-mesa.ccwu.cc/static/*` returned 404 across the
  board is kept in the record rather than deleted.

---

## R-024 — Everything on the site in full English, no emoji

**Ruled:** 2026-11-02 (two statements, two minutes apart)

**Original:** 「小更新，网站所有链接的md都改成全原文无表情符号」
then 「不不不，打错字了，全英文」

**Gloss:** Small update — every linked markdown on the site should be in the full
original text with no emoji. No — I typed it wrong: full English.

**Consequences:**
- The corrected requirement is full English, not merely "no emoji".
- Applied 2026-11-03. All ten published `.md` files measure zero CJK, zero emoji and
  zero circled numerals in their prose. Gate H8 enforces it from then on.
- **One carve-out:** the machine blocks at the foot of `STATE.md` (`AUTO:FACTS`,
  `AUTO:GATES`) still carry CJK, because their templates live in the vendored platform
  under `zreflect/`. The maintainer ruled that this is acceptable: a generated ledger
  is not prose. H8 therefore checks only text outside those blocks.

---

## R-025 — The English version is the sole authority

**Ruled:** 2026-11-02

**Original:** 「使用这个写英文版，以后就是唯一权威」
(the message opens with a skill link before this text.)

**Gloss:** Use this to write the English version; from now on it is the only authority.

**Consequences:**
- English documents supersede the Chinese set as the normative text.
- The Chinese originals are not destroyed: they survive as evidence, in this file and
  in the ruling trail, so a future reader can check what was actually decided.
- `docs/` was created as the home for exactly this kind of material, separate from
  `specs/`.

---

## R-026 — Translate everything; state must not couple to the contract body

**Ruled:** 2026-11-03

**Original:** 「为什么站上的那些包括v1.1契约都还是有中文有表情符号的版本」 and then
「都要译，我认为state那些本来就不应该跟契约正文耦合，它又不是一直在变的」

**Gloss:** Why are those things on the site — including the v1.1 contract — still the
Chinese version with emoji? Everything must be translated. And I think the state
documents should never have been coupled to the contract body in the first place; it
is not something that keeps changing.

**Consequences:**
- `STATE.md` was rewritten in English and cut to what is true now; numbers are
  `[[key]]` references into the fact ledger rather than typed values.
- Incident history moved out to `docs/incidents.md` and rulings to `docs/rulings.md`;
  `STATE.md` links to both instead of carrying them.
- The contract body (`specs/`) and the live state are separate documents with separate
  change rates — the coupling was the defect, not the translation.

---

## R-027 — The protocol has no capacity limit

**Ruled:** 2026-10-31

**Original:** 「别发信质疑协议了，之后gitcode啥的就各不相同了，反正协议无限就对了.撤回那封信，OM反正之前那条也没看，直接全部撤回然后改成一封」
(the full stop inside 对了.撤回 is in the original.)

**Gloss:** Stop sending letters questioning the protocol. Later gitcode and whatever
else will each be different anyway; the protocol being unlimited is simply correct.
Withdraw that letter — OpenModelica has not read the earlier one anyway, just withdraw
everything and send one letter.

**Consequences:**
- No entry count and no asset count limit anywhere in the generator or the checker.
  The generator only reports counts ("expected N entries / M assets") and blocks none.
- The generator self-test includes 340 files yielding 340 entries, and more than 1000
  assets, precisely to prove nothing is hard-coded.
- Platform capacity is the distributor's problem: splitting across releases, changing
  platforms or bucketing is deployment shape, never content semantics.

---

## R-028 — Only forbid names that change after the asset

**Ruled:** 2026-10-31

**Original:** 「额，有没有可能，我们只要强制会在asset后变化的名称不允许就行」

**Gloss:** Would it be possible that we only need to forbid names that would change
after the asset?

**Consequences:**
- V1 is a positive whitelist: `^[A-Za-z0-9_-][A-Za-z0-9._-]*$`, no `..`, no trailing
  dot, at most 255 characters. Everything the platform rewrites is out of the set.
- The whitelist exists for one reason: GitHub rewrites some names silently (space to
  dot, percent to dot, parentheses deleted, non-ASCII deleted, leading dot prefixed,
  runs of dots collapsed) while a too-long name merely errors. A silent rewrite makes
  `manifest.file` point at a non-existent asset, which looks exactly like "never
  published" — the exact unattributable failure this contract exists to kill.
- The measured rewrite table is in v4 section 1 and is the only basis for changing
  the whitelist.

---

## R-029 — The goal: apt's robustness plus HTTP's simplicity

**Ruled:** 2026-10-31

**Original:** 「很不错！v4跑一次，当然我只是说本地测一下5mb分片什么的机制都有没有生效。最终结果应该是拥有apt的稳健与http标准简洁请求」

**Gloss:** Very good. Run v4 once — of course I only mean testing locally whether the
5 MiB chunking mechanism and the like actually take effect. The end result should be
apt's robustness with HTTP's standard, simple requests.

**Consequences:**
- Every record is self-sufficient: an `entries[]` item carries its own `bytes`,
  `sha256` and `variants`, so a single entry can be fetched without cross-references.
- Deduplication of identical content was deliberately rejected: it couples members, so
  deleting one would affect another. The cost of storing the same content twice was
  accepted instead.
- `variants` is an ordered array, so adding a codec is adding an array element and the
  schema does not change.

---

## R-030 — Never needs updating, and highly HTTP-standard

**Ruled:** 2026-10-30

**Original:** 「并且，之后我们可能上oracle对象存储或者cf的，但是极大可能我们仍然走edgeone分发，而edgeone的特点就是5mb极其迅速，所以需要一个针对br和gzip这种压缩后格式的乱序多线程拉取协议，这与我们之前的源文件range又有冲突（我想沿用）。今天预算无限时间无限，一定要给静态站一个永远不需要更新且高度符合http标准的协议」

**Gloss:** Later we may move to Oracle object storage or Cloudflare, but it is very
likely we still distribute through EdgeOne, and EdgeOne's characteristic is that
5 MB is extremely fast. So we need an out-of-order multi-threaded fetch protocol for
already-compressed formats like br and gzip — which conflicts with the byte-range
approach on the original files that we had been using. Today the budget and time are
unlimited: we must give the static site a protocol that never needs updating and is
highly HTTP-standard.

**Consequences:**
- An immutable identity: a release is an immutable tag, a new version is a new tag, and
  no `latest` alias is offered — that would be the entrance to permanent updates.
- `chunkSize` defaults to 5 MiB, in direct response to "5 MB is extremely fast";
  the hard ceiling is `2^25` because of the fzstd backreference limit.
- Format negotiation is handed back to HTTP (`Accept-Encoding`); the contract does not
  arbitrate it.
- The speed claim for zstd over gzip on the real EdgeOne link remains an open question
  (`questions/05`) and is not written down as present fact.

---

## R-031 — Do not invent; the end user makes one plain request

**Ruled:** 2026-10-30

**Original:** 「那http的标准是可以指定要拉什么格式的，所以我们管不到，不要想太多自创东西，最终用户拉的仅仅只是一个没多少头的标准请求，gpt说如果是预先分片完的话br和zstd是没多少差距的，br的解压性能损失也很难受所以排到第二」

**Gloss:** The HTTP standard already lets you specify which format to fetch, so that is
not ours to manage. Do not invent too much. What the end user performs is just one
standard request with hardly any headers. If the payload is pre-chunked, br and zstd
are not far apart, and br's decompression cost is unpleasant, so put it second.

**Consequences:**
- The entire Range family was cut: pre-chunking makes range requests unnecessary.
- A self-invented seek table, `range.basis` and `granularity` were cut as well.
- The first codec generation is `zstd`, `gzip`, `identity` — br is not rejected, it is
  simply not enabled in the first generation. The stated reason br ranks below both is
  its decompression cost, not its size ratio.
- V9 keeps `codecs` an open vocabulary rather than an enum, so adding a format does
  not change the schema.

---

## R-032 — No backward compatibility before a pilot

**Ruled:** 2026-10-30, restated 2026-11-01

**Original:** 「什么叫试点都没做就开始做向后兼容，23个字段我觉得也是时候掂量一下哪些不需要了」
and 「那么我开始怀疑V1-V10到底要不要测，因为有过多次破坏性改动，且我们完全不必要进行向后兼容设计」

**Gloss:** What do you mean, backward compatibility before a single pilot has been run?
Twenty-three fields — I think it is time to weigh which of them are unnecessary.
Then I am starting to doubt whether V1–V10 should be tested at all, since there have
been several breaking changes and we have no need whatsoever for backward-compatible
design.

**Consequences:**
- V10 refuses any `schema` value the client does not know, outright. There is no
  negotiation, no optional-field degradation, no multi-branch parsing.
- The answer given and accepted: V1–V10 are not a compatibility layer but an
  admission test — "is this manifest self-consistent under the current schema". The
  price of having no compatibility layer is paid by strict refusal at publish time.
- Old releases are not "fixed" into the current schema. They stay excluded, and their
  exclusion is the record.

---

## R-033 — "Non-free" is a maintenance stance, not a license

**Ruled:** 2026-10-17; corrected by the user 2026-11-02

**Original:** 「IllegalPerformance是我说的non-free因为我们使用了rust打补丁，这是"脱离开源社区"的线，懂了吗，其他仓库也会也只会有这三种线，主线被榨干性能之前不会开IP线。理解一下」
and the correction 「实际上IP线产物真的是non-free吗，我们也开源了吧」

**Gloss:** IllegalPerformance is what I call non-free because we used a Rust patch to
modify it — it is the "detached from the open-source community" line. Other
repositories will also have, and only have, these three lines; the IP line will not be
opened before the mainline has been squeezed dry. Then: is the IP-line artifact
actually non-free? We open-sourced it too, did we not?

**Consequences:**
- The catalogue admits by G1–G7 and adds no license policy of its own. A release whose
  shape is valid is listed; free or non-free is for the reader to judge from the page.
  The protocol makes no value judgement.
- A producer had written `LicenseRef-nonfree-rust-sort-kernel` into its manifest,
  mistaking a maintenance stance for a license fact. The correction is recorded in the
  v1.1 spec section 4.5 as the worked example of "passing V11 is not the same as the
  license being right".
- The Rust sort kernel turned out to be first-party `#![no_std]` source with no
  third-party crates, so all three artifacts are `AGPL-3.0-or-later`. The catalogue was
  re-derived and `LicenseRef` went to zero.
- The maintainer's own error is recorded too: it had checked the shape and called it
  verified, which is exactly the failure the spec warns about.

---

## R-034 — The version axis must be distinguishable from GNU Octave

**Ruled:** 2026-11-02

**Original:** 「撤掉你认为不贴近合规的那版，或者两版都撤然后发octave-full-wasm为名字参考LLVM的版本号，因为这确实得跟gnu维护的octave区分」

**Gloss:** Withdraw whichever version you think is less compliant, or withdraw both and
publish under the name octave-full-wasm, following LLVM's version numbering — because
this really does have to be distinguishable from the octave that GNU maintains.

**Consequences:**
- Two tags were withdrawn and one released: `octave-full-wasm-v0.1.0`, with
  `manifest.id` of `Octave-Full-Wasm/v0.1.0`, 82 assets, schema 3, plain AGPL.
- The ruled basis is measured: GNU's own release tag is `release-11-3-0`, so a tag
  named `octave-11.3.0-r2` puts two different products in one namespace.
- `site/sources.json` records the repository and not the tag, so the catalogue
  followed without a configuration change; the deriver read the new tag on its next run.
- The two withdrawn builds were byte-identical apart from `manifest.id` and entry
  order, so there was no "more compliant" build to keep.

---

## Repeated rulings

Several decisions were stated more than once, sometimes months apart. They are merged
above rather than duplicated, with every date kept:

| Entry | Dates | Relationship |
|---|---|---|
| R-004 | 2026-11-01 twice | The second statement names the mechanism (EdgeOne reverse-proxying Cloudflare) that the first described as a symptom. |
| R-006 | 2026-11-01 twice | First the refusal, then the instruction to both producers. |
| R-024 | 2026-11-02 twice | The second corrects a typo in the first; together they mean "full English". |
| R-026 | 2026-11-03 twice | The question identifies the symptom; the answer states the rule and the structural fix. |
| R-032 | 2026-10-30 and 2026-11-01 | First as "we have not even piloted"; restated after a concrete proposal to build a compatibility layer. |
| R-033 | 2026-10-17 and 2026-11-02 | The stance was correct for its own purpose; the correction is that it was never a license fact. |

Two rulings were superseded by later ones rather than merged:

- R-024 (all markdown in English) is incomplete on its own; R-026 is what actually
  forces the translation and separates state from contract.
- R-008 (per-component license) and R-013 (license as name plus link) were stated in the
  same session about eighty minutes apart; R-013 is the accepted shape and R-008 is the
  requirement that motivated it. Both are kept because the requirement outlives the
  shape: if `{id, url}` is ever replaced, R-008 is the criterion the replacement must
  satisfy.


### 4. 归档：`docs/incidents.md` 原文（2026-11-01–2026-11-04）

# Incident log

Chronological record of defects, disagreements and their fixes. This file is
history, not state — for what is true now see `../STATE.md`.

Each entry lists what was observed, the root cause as evidenced, the change made,
and how to reproduce the observation.

## 2026-11-01 — License becomes a name plus a link to the full text

**What happened**

v1.1 fixed manifest `schema: 3` and `license: {id, url}`, both fields required.
Two earlier drafts were rejected by criteria: a three-state status with a
provenance witness chain and revision anchors (it turned the license into a gate
on the download path), and a bare SPDX string (license texts differ per project
and are replaced across generations, so the string goes stale).

Real data: 13 of 13 packages already carried an `fa-copyright` link in
`packages/*.json`; all 13 carried `id` and `url` and passed V11 and G7.

Link reachability is not verified. Three samples from this host: one returned
`200`, two returned `000` — a local network egress failure, not a link defect.

**Root cause**

The first draft moved a metadata field onto the consumer path: clients would have
had to read `status`, reject `unstated`, and refuse to unpack. The second draft
stored the license as a string that has to stay correct forever, which it cannot,
because upstream reissues under a different license every few years.

**Fix**

- `specs/2026-11-01-release-contract-v1.1-license.md` — three layers, one job each:
  bytes (`GET <base>/<file>`, license-unaware), manifest (shows `id`, links `url`),
  catalogue (a missing field means the release is not listed).
- `tools/check-release-v4.py` — V11. Also fixed during this change: `license.id`
  must accept composite expressions; the first implementation accepted only a
  single identifier, while geometry, optim and splines all use `A AND B`.
- `scripts/sync-catalogue.py` — G7, 20 PASS.

**Reproduce**

```bash
python3 tools/check-release-v4.py --selftest
python3 scripts/sync-catalogue.py --selftest
```

## 2026-11-01 — v1.1 migration: fifteen releases reissued, LLVM held back

**What happened**

Two letters sent. `Octave-Extra-Content` (`mail/119`): 15 releases needed
reissue — assets unchanged, manifest only; 13/13 packages already had `{id, url}`,
so the migration was transcription.

`LLVM-wasm` (`mail/018`): instructed not to change CI yet. Their `release.yml`
clones `Octave-Extra-Content` into `/tmp/ec` and runs
`/tmp/ec/tools/check-release-v4.py`, so the dependency order is this repository,
then extra-content, then LLVM. Also noted: their repository-level license is
`AGPL-3.0` while the product license is `Apache-2.0 WITH LLVM-exception` — the
reason v1.1 requires each release to carry its own license. `v0.1.0` through
`v0.1.4` are pre-contract format and stay blocked by G5.

Same day: all 15 extra-content releases upgraded to schema 3, full re-run 15/15
via `gh release download` one by one. All `schema: 3`, all licenses valid, V1–V11
green, composite expressions preserved verbatim (pyodide
`MPL-2.0 AND BSD-3-Clause`, geometry `GPL-3.0-or-later AND BSL-1.0`, optim with a
three-term `AND`, splines with `LicenseRef-public-domain`). G7 admitted 15/15 with
a license; removing the license was correctly rejected.

A full `sync-catalogue.py --dry-run` timed out on this host (21 releases
downloaded one at a time; the local network is unstable toward GitHub), so the
figures above come from running `verify_entry` against the already-downloaded
manifests.

Adopted from their `-OR-` report: a prose-to-SPDX replacement that uses regex word
boundaries turns `GPL-3.0-or-later` into `GPL-3.0-OR-later`, and the previous
validator accepted it. Validator self-test 35 to 37.

**Root cause**

LLVM's CI reads its validator from extra-content, not from this repository. A tool
fix here is invisible downstream until extra-content commits; delivery is not
commit. A second cause: SPDX operator substitution was never checked for
collisions with hyphens inside identifiers.

**Fix**

- `tools/check-release-v4.py` — reject tokens containing `-AND-` or `-OR-` in the
  middle, or ending in `-AND` / `-OR`. The check does not consult the SPDX word
  list; it blocks only this mechanically produced malformation.
- Letters: `extra-content/mail/119`, `LLVM-wasm/mail/018`, replies
  `extra-content/mail/120`, `LLVM-wasm/mail/021`.

**Reproduce**

```bash
git clone --depth 1 https://github.com/ArchivalEra/Octave-Extra-Content /tmp/ec
python3 /tmp/ec/tools/check-release-v4.py --selftest | tail -1
python3 tools/check-release-v4.py --selftest | grep -c '^PASS'
```

## 2026-11-01 — Three license statements were wrong, and all three passed V11

**What happened**

`LLVM-wasm` (`022`) reported three defects. All three were re-run and confirmed
here.

1. Their `git clone` of extra-content `main` produced the 35-PASS tool, not the 37
   version required by `mail/021`. They were waiting, per the stated criterion.
   The block was real.
2. The recommended `license.id` `Apache-2.0 WITH LLVM-exception` omitted the AGPL
   half. Their `LICENSE` and `driver/*.mjs` are `AGPL-3.0-or-later`, confirmed by
   `head -2 LICENSE`.
3. Another letter stated emscripten was `BSD-3-Clause`. `head -6
   LICENSE-EMSCRIPTEN.txt` reads "available under 2 licenses, the MIT license and
   the University of Illinois/NCSA Open Source License", so the value is
   `MIT OR NCSA`.

**Root cause**

All three statements were inference from the shape of the package, not reading of
the files. All three passed V11: the validator checks the shape of the expression,
not whether the id applies to the bytes.

**Fix**

- Canon `specs/2026-11-01-release-contract-v1.1-license.md` §4.5 (a license that
  passes V11 is not a license written correctly) and §4.6 (the protocol cannot
  prove a declaration true), with the two errors above written in as instances.
- The 37 version placed in extra-content's working tree (not committed; delivery
  is not commit) and `mail/141` sent to request the sync.
- `parse_spdx` handles the composite expressions (verified). Whether `NCSA` is a
  real SPDX id could not be verified at that point and was recorded as a known
  limitation.

**Reproduce**

```bash
git clone --depth 1 https://github.com/ArchivalEra/Octave-Extra-Content /tmp/ec
python3 /tmp/ec/tools/check-release-v4.py --selftest | tail -1
python3 tools/check-release-v4.py --selftest | grep -c '^PASS'
head -2 LLVM-wasm/LICENSE
head -6 LLVM-wasm/LICENSE-EMSCRIPTEN.txt
```

## 2026-11-01 — NCSA verified against the SPDX list; two conventions adopted

**What happened**

`LLVM-wasm` (`024`) located `NCSA` in the official SPDX list: table at
`licenses.md:483`, link at `:1347`, text at `text/NCSA.txt`, same source as the
copy inside the package. Four further checks were re-run here and confirmed:
`Apache-2.0` at `:880`, `MIT` at `:1305`, `AGPL-3.0-or-later` at `:866`,
`LLVM-exception` at `:1635`. The previous letter's "cannot verify" was closed.

Tool sync was still open at that moment: extra-content `main` still returned
`35 PASS`, so LLVM continuing to wait was correct.

**Root cause**

The earlier unverifiability claim described a limit of the local check, not a
limit of the SPDX list. The list is public and greppable, so the claim was
testable and had not been tested.

**Fix**

- Canon added optional `license.verified` (a human verification record; V11 does
  not read it), §4.7, which fixes why a given `id` is correct. Their
  `_spdx_verified` field is the same thing.
- `maintaince.md` added the convention that a cross-repository wait condition must
  be one executable command line: a readiness claim must carry what that command
  returns now, because the downstream side can only measure what it cloned.

**Reproduce**

```bash
git clone --depth 1 https://github.com/ArchivalEra/Octave-Extra-Content /tmp/ec
python3 /tmp/ec/tools/check-release-v4.py --selftest | tail -1
```

## 2026-11-02 — Three hand-written page values replaced by build-time reads

**What happened**

Three places on the page carried hand-copied data. All three were changed to read
from source at build time.

1. Self-test numbers: the build runs `--selftest` for the generator, the validator,
   the builder and the deriver and counts `PASS` lines. This immediately exposed a
   real drift: the page said "validator 26 PASS" while the tool returned 37.
2. Channel table: generated from `site/channels.json` (previously three URLs typed
   into the template).
3. Listed and excluded releases: already read from the derived catalogue, unchanged.

Footer gained `© 2026 ArchivalEra`. Builder self-test stayed at 13 PASS.

**Root cause**

The value was a copy. Nothing connected the page to the tool that produces the
number, so the page could not follow a change in the tool.

**Fix**

- `scripts/build-site.py` — self-test counting, channel table rendering, footer.
- `SC_BUILD_SELFTEST=1` guard. `build-site.py --selftest` calls `build()`, which
  runs each tool's `--selftest`; without the guard the builder invokes itself and
  recurses until the stack overflows (observed).

**Reproduce**

```bash
python3 scripts/build-site.py --selftest
python3 scripts/build-site.py --out site/dist
```

## 2026-11-02 — extra-content reaches 37 PASS; LLVM unblocked

**What happened**

`git clone` plus `--selftest` on extra-content returned `37 PASS`, re-run here to
confirm. The block on LLVM was lifted.

Their letter reported `upgrade-manifest-license.py` at 13 PASS; the measured value
was 25 PASS.

Adopted into canon §4.5 (their suggestion): a `license` that passes V11 is not a
correctly written license. V11 blocks mechanical malformations only; semantic
correctness must be checked item by item. Instance attached: three cases in one
night — two of them mine, one theirs — all three passed V11, all three were wrong.

**Root cause**

Reported self-test counts are transcribed by hand on both sides of the exchange.
Neither side's CI reads the other's number, so both can drift independently.

**Fix**

- Canon `specs/2026-11-01-release-contract-v1.1-license.md` §4.5.
- `README.md` and `STATE.md` updated to the re-run value.

**Reproduce**

```bash
git clone --depth 1 https://github.com/ArchivalEra/Octave-Extra-Content /tmp/ec
cd /tmp/ec && python3 tools/check-release-v4.py --selftest | tail -1
python3 tools/upgrade-manifest-license.py --selftest | tail -1
```

## 2026-11-02 — HTML must be English; deprecated contracts must be marked; the gate missed live content

**What happened**

A language gate was added with three checks: H1, the built `index.html` contains no
CJK characters; H2, any document carrying a `DEPRECATED` or `SUPERSEDED IN PART`
banner is marked as such on the page; H3, every non-authority document under
`specs/` carries a deprecation banner. Two negative tests fired correctly (CJK
inserted, banner removed). Gate phase ran 10 / off 6 / failed 0.

Deprecation is graded: `v0`, `v1`, `v2`, `v3` and the v3 absorption audit carry
`DEPRECATED`; `v4` carries `SUPERSEDED IN PART` — V1–V10 remain in force and only
the `schema: 2` clause is replaced by v1.1's `schema: 3`.

The gate then failed against the live page. The built page carried 40 CJK
characters. They came from `sync-catalogue.py` diagnostic messages — a schema
mismatch note written in Chinese — rendered straight into the excluded table. The
first gate version checked only `index.html` built from the local fallback
catalogue, which has no excluded entries, so it could never see that row.

**Root cause**

Two causes. The gate measured a build whose input differed from the live input:
the local fallback catalogue is empty by design, so the excluded table was empty
and the check had nothing to inspect. And the deriver emitted maintainer-facing
diagnostics in Chinese into a publicly published artifact.

**Fix**

- `zreflect/check_site_lang.py` — H1–H3, plus H4: public catalogue fields must not
  contain CJK, `excluded` entries must carry an English `reason`, and a missing
  catalogue is a failure, not a skip.
- `scripts/sync-catalogue.py` — English reason strings per gate code; Chinese
  diagnostics retained for maintainers behind `--verbose` and never written to the
  artifact.
- `scripts/build-site.py` — catalog document list renders `[DEPRECATED]` and
  `[PARTLY SUPERSEDED]` from each document's banner.
- `.github/workflows/sync-deploy.yml` — the derived catalogue is also written to
  `site/catalogue.live.json` for the gate, and the gate runs before the build.

**Reproduce**

```bash
python3 zreflect/check_site_lang.py
python3 scripts/sync-catalogue.py --dry-run --verbose
```

## 2026-11-02 — Page copy cut by 23 percent; invented fields removed

**What happened**

Rulings applied across three rounds: the page and the catalogue are English only;
the protocol is not to be touched by a page change; every release shows a license,
fully derived; the proxy column is removed; the style is kept but the word count
drops substantially; no invented fields — reuse what the protocol defines, and a
null renders as null.

Result: page CJK count 0, visible text 5458 characters (previously 7063, a 23
percent reduction), zero occurrences of the proxy column, all 17 releases with a
license cell (schema 3 renders `{id, url}` as a link, schema 2 renders `null`).
Every license is copied verbatim from the manifest: no hand-writing, no inference.

Five fields removed as invented: `summary_en`, `reasons_en`, `source_repo`, the
per-entry `tag`, and the `not declared` display state. `excluded` entries use the
protocol's word `reason`, a single English string.

Two-axis code review found six real bugs, all fixed.

1. `derive` sorting read the deleted `source_repo` key, so any release passing
   validation raised `KeyError`.
2. `reason` was unconditionally overwritten with `validation failed`, discarding
   the cause recorded by the early-exit paths.
3. The H2 call had been deleted, so the gate reported green while the function sat
   unused.
4. `html.escape("&mdash;")` double-escaped and printed the literal `&amp;mdash;`.
5. H4 skipped silently when the catalogue was missing — not run is not passing.
6. The fallback source `note` was still Chinese.

New gate H5: all 15 relative links on the page resolved against the artifact file
list, zero dead. External links are not probed — this host returns `URLError` or
timeout for GitHub and Cloudflare, which would report a network fault as a broken
link.

**Root cause**

The invented fields filled gaps the protocol left empty: where the protocol has no
value, the page produced a substitute (`not declared`, `summary_en`), so absent
data rendered as data. Two of the six review findings (1 and 3) are one mechanism:
a field or a call was removed while a consumer still read it.

**Fix**

- `scripts/build-site.py` — license column, `null` rendering, width reduction,
  H5 link check.
- `scripts/sync-catalogue.py` — `reason` as the single public key; English
  summaries by gate code.
- `specs/` untouched.

**Reproduce**

```bash
python3 scripts/build-site.py --out site/dist
python3 zreflect/check_site_lang.py
grep -c 'proxy' site/dist/index.html
```

## 2026-11-02 — Dead-link detection was fooled by a 200 fallback page

**What happened**

Reported from the user side: most links under `isui.ren/static` are dead, and a
`200` may be a `404` fallback page.

Measured and confirmed: EdgeOne returns `200` plus a 611-byte SPA fallback page for
paths that do not exist. GitHub Pages returns a real `404`. The previous criterion,
status code only, was deceived by both. Under network jitter an `URLError`
combined with a fallback page also read as normal.

Per-channel measurement, Cloudflare through a `2080` proxy:

```
github-pages 15/15 dead=0
cloudflare   15/15 dead=1 (LICENSE -> 404)
edgeone      15/15 dead=1 (LICENSE -> fallback page, 200)
```

One real dead link found: `/static/LICENSE` on EdgeOne hit the fallback page. The
cause was shirone's `deploy.yml` carrying a hardcoded sync list that omitted
`LICENSE`, a file added here on 2026-11-01.

**Root cause**

A fallback page is served with status `200`, so the status code carries no
information about whether the path exists. The mirror's file list was maintained by
hand, so any file added upstream was invisible to it.

**Fix**

- `zreflect/check_site_lang.py` — H6 judges by content fingerprint: request a path
  with a unique suffix that cannot exist, take its body sha256 as the fallback
  fingerprint, then compare every link's body against it. Equal means dead.
  Unreachable is also a failure (two retries to absorb a transient drop).
  `SC_HTTP_PROXY` is supported so a local TLS reset is distinguishable from a dead
  link.
- `scripts/build-site.py` — `files.json` published as the exact artifact list, with
  a self-test asserting `files.json` equals the artifact file by file. Builder
  self-test 13 to 14 PASS.
- Letter `Shirone-personalized/mail/009` — two options: read `files.json`, or add
  `LICENSE` by hand.

**Reproduce**

```bash
SC_HTTP_PROXY=http://127.0.0.1:2080 python3 zreflect/check_site_lang.py --online
python3 scripts/build-site.py --selftest
```

## 2026-11-02 — Third source subscribed; a transient network error was judged as absence

**What happened**

`Octave-Full-Wasm` subscribed with `kind: "engine"`. The value comes from the
content contract (`v3-absorption-audit.md:63`, the three values `src` / `pre` /
`engine`); no new vocabulary was introduced.

Non-free policy as ruled: collect under G1–G7 with no extra policy layer.
`wasm64ip` linked a non-free Rust sort kernel (`LicenseRef-nonfree-rust-sort-kernel`);
the shape was valid, so it was listed, and free versus non-free judgement was left
to the reader. (This declaration was withdrawn the same day; see below.)

Independent re-run by zero download: 463 cases, 0 problems. In the first 5 MiB of
`wasm32`'s `octave.wasm`, `atomics` occurs 0 times, confirming their no-atomics
claim. A separate tag `wasm32-11.3.0-1ed3e528` carries no `manifest.json` and was
correctly excluded by G1.

Also fixed a real robustness defect: on first derivation `forge-geometry` was
written into `excluded` because of one `No route to host`. That judged an
unreachable probe as absence of the release.

Shirone `026`: the `LICENSE` dead link on both channels was fixed (Cloudflare by an
extension allowlist, EdgeOne by the hand-written list); both now read `files.json`.
Their `stage-static-tree.py` closed two holes in the sample code (a manifest entry
missing from the source must fail; `../` traversal rejected). They dropped
`rm -rf __pycache__` after removing the symptom source. Their Cloudflare allowlist
boundary (extensionless names accepted only for `LICENSE`, `NOTICE`, `COPYING`,
`AUTHORS`) was adopted on security grounds: clients inside the contract request
only the names given verbatim by `manifest.file`, and those names always carry an
extension.

**Root cause**

The deriver treated any fetch exception as a verdict about the release, so a
transport failure produced the same output as a missing artifact. One observation
was allowed to decide a negative.

**Fix**

- `scripts/sync-catalogue.py` — three retries with a 2-second pause before a
  network failure is recorded, and the recorded reason says it was a network
  failure, not a manifest defect. Reverse test case added: two failures then a
  success must admit the release. Deriver self-test 20 to 21 PASS.
- `site/sources.json` — the third source entry.

**Reproduce**

```bash
python3 scripts/sync-catalogue.py --selftest
python3 scripts/sync-catalogue.py --dry-run
```

## 2026-11-02 — Two retractions: a non-free declaration withdrawn, the dead-link gate widened

**What happened**

1. `Octave-Full-Wasm` withdrew its non-free declaration (`002`). `wasm64ip` had
   been marked `AGPL-3.0-or-later AND LicenseRef-nonfree-rust-sort-kernel`; the
   marking was theirs and it was wrong. The Rust sort kernel is this repository's
   own `#![no_std]` source: `build/113/rust/Cargo.lock` lists one package,
   `rs_sort`, with no third-party crate. All three products are
   `AGPL-3.0-or-later`. They had read the maintenance note "non-free" — meaning
   the upstream community does not accept the patch — as a license term.

   The defect on this side: the previous letter stated the license had been
   checked item by item. Only the shape had been checked, not the content, which is
   exactly the criterion just written into v1.1 §4.5. Re-derived: `LicenseRef`
   count is zero. They renamed `NONFREE-RUST-KERNEL.md` and rewrote it rather than
   deleting it.

   They kept `wasm32-11.3.0-1ed3e528` (no manifest) under option C: it is a
   downstream chain that has been running outside for a week and deleting it breaks
   the chain. Staying in `excluded` permanently is a record, not a defect.

2. Shirone open-sourced `audit-static-channels.py` (`027`, 6 self-tests), an
   independent implementation with an extra check P4 that the artifact is
   byte-identical to the source. They identified the real boundary of H6: H6
   traversed the relative links in the HTML, so any file present in the artifact
   but not referenced by the HTML was never checked. `files.json` and
   `index.html` themselves are in no `href`.

   Their first probe version treated `404` as "channel unavailable" and misjudged
   two healthy channels — the same failure shape as the retry defect above.

**Root cause**

For the license: a maintenance term and a license term were the same word, and
nothing in the shape check can distinguish them. For H6: the traversal source was
the rendered page rather than the published artifact, so the check covered only
what the page happened to link.

**Fix**

- `scripts/sync-catalogue.py` — re-derived; `LicenseRef` count zero.
- `zreflect/check_site_lang.py` — H6 now takes each channel's own `files.json` as
  the traversal source. Coverage went from 15 to 16 files and a channel missing a
  file is now detectable. Three channels: checked=16, dead=0.
- Their probe: `4xx` and `5xx` are recorded as valid observations and only
  transport-layer faults raise, so an unreachable probe is not reported as absence.

**Reproduce**

```bash
python3 zreflect/check_site_lang.py --online
python3 scripts/sync-catalogue.py --dry-run
```

## 2026-11-02 — Derived catalogue pointed at a deleted tag for up to six hours

**What happened**

Two letters arrived unattended.

`host 003`: two tags withdrawn, `octave-11.3.0-three-products-36b951e` and
`octave-11.3.0-r2`, replaced by `octave-full-wasm-v0.1.0` (`manifest.id =
Octave-Full-Wasm/v0.1.0`, 82 assets, schema 3, pure AGPL). The cause was a version
axis rename: the tag had to be distinguishable from the GNU-maintained octave,
whose tag is `release-11-3-0`. The naming convention now aligns with LLVM
(`v0.1.6`). They confirmed the two builds are byte-identical and differ only in
`manifest.id` and entry order, so neither was more compliant and both were
withdrawn.

`extra-content 007`: in the live catalogue both master-repository bases returned
`404` — old tag deleted, new tag not yet picked up. Their mechanism explanation was
correct: derivation ran on a six-hour schedule, so after an upstream delete-and-
publish the catalogue pointed at a dead tag for up to six hours. Not an
implementation bug.

Handled here end to end:

- Re-derived: 17 listed, 6 excluded. The old tags are gone and
  `Octave-Full-Wasm/v0.1.0` is listed.
- All 17 bases checked one by one: `base + manifest.json` returns `200` for each.
- Cron changed from `*/6` to `*/1`, shrinking the window from six hours to one.
- New gate H7: every listed base must serve `manifest.json`. Negative test used the
  live old catalogue plus the deleted tags and reported exactly three of nineteen
  bases unreachable, catching both real stale tags of the moment.

Rejected suggestion: extra-content proposed adding "the catalogue is a fallback
list" to the canonical client algorithm. The protocol is not changed; the gap is
handled on the derivation side by H7 plus the shorter window.

**Root cause**

The catalogue's freshness window was longer than upstream's delete-and-publish
interval. No gate checked that a listed base still resolves, so a stale pointer was
indistinguishable from a live one.

**Fix**

- `zreflect/check_site_lang.py` — H7. Applies to `releases` only; tags in
  `excluded` are allowed to be unreachable, which is why they are excluded.
- `.github/workflows/sync-deploy.yml` — `cron: '17 * * * *'`.

**Reproduce**

```bash
python3 zreflect/check_site_lang.py
python3 scripts/sync-catalogue.py --dry-run
grep -n "cron" .github/workflows/sync-deploy.yml
```

## 2026-11-03 — Cloudflare channel moved to the root path; failure ownership split

**What happened**

Reported from the user side: Cloudflare now serves from `/`, not `/static`.
Measured and confirmed: root path `index.html` and `files.json` return `200`, and
everything under `/static/` returns `404`. `site/channels.json` `base` updated from
`.../static/` to `.../`; the listing in `README.md` and the state file follows. H6,
H7 and the deployment verification all read that config, so they follow
automatically.

Earlier state, kept as record: `static.mango-mesa.ccwu.cc/static/*` returned `404`
for everything (`LICENSE` returned `301`) while at the same moment
`isui.ren/static/*` returned `200` for everything. The boundary was in the
Cloudflare Worker, not in the source.

Three explanations were excluded, each with its own re-run:

- not the artifact — the `deploy` branch had all 17 files including `files.json`;
- not the cache — `?ts=` bypass returned `404` as well;
- not the origin target — raw `deploy/files.json` returned `200`, `count: 16`.

The anomaly was extensioned paths returning `404` and extensionless paths
returning `301`. An extension allowlist cannot explain that shape; it matched a
Worker route for `/static/*` never being mounted.

Related design defect fixed at the same time: H6 blocked the release on any channel
failure, so a third party's outage could stop this repository's artifact from going
live. `site/channels.json` gained an `owned` field; only an owned channel
(`github-pages`) blocks a release, external failures are reported as a warning and
are never silenced. Measured: github-pages dead=0, edgeone dead=0, cloudflare
dead=16, warning, `rc=0`.

The same criterion was added to `scripts/verify-channels.py`: previously it waited
for all channels, so one external outage turned the whole workflow red. Channels
with `owned=false` that are not ready now report a warning. Self-test gained a
routing case: 10 PASS / 0 FAIL.

**Root cause**

The channel's base path is configuration, and it had been left at the old prefix
after the platform-side move. For the blocking behaviour: the release verdict was
computed over all channels without distinguishing who operates each one, so
another party's availability was a precondition for this repository's release.

**Fix**

- `site/channels.json` — `base` for Cloudflare set to the root, `owned` field added
  per channel.
- `zreflect/check_site_lang.py` — H6 routing by `owned`; external failures reported,
  never blocking.
- `scripts/verify-channels.py` — same routing; self-test case added.
- Letter `Shirone-personalized/mail/011` with the three exclusions and their
  re-runs.

**Reproduce**

```bash
python3 scripts/verify-channels.py --selftest
python3 scripts/verify-channels.py --expected site/dist --channels site/channels.json
curl -s -o /dev/null -w '%{http_code}\n' https://static.mango-mesa.ccwu.cc/index.html
curl -s -o /dev/null -w '%{http_code}\n' https://static.mango-mesa.ccwu.cc/static/index.html
```

## 2026-11-03 — Fourth source subscribed; trailing slash appended to every id

**What happened**

`OpenModelica-Full-Wasm` subscribed with `kind: "engine"`, the same value as
`Octave-Full-Wasm`; the `kind` vocabulary belongs to the content contract and was
not extended.

Real derivation: 19 listed, 7 excluded. Two omc products are listed:
`v0.2.0-wasm32` (`AGPL-3.0-or-later`) and `msl-4.1.0-maint.om` (`BSD-3-Clause`).

Verification is zero-download: each `chunks[].sha256` compared against the GitHub
platform `digest`, with no reliance on a local copy.

One real bug fixed: `verify_entry` returned
`"%s/%s" % (man.get("id") or ..., "")`, an expression whose second format
argument is always the empty string, so the returned id carried a trailing slash:
`OpenModelica-Full-Wasm/v0.2.0-wasm32/`. The only caller of `verify_entry` passes
the returned entry through `fix_entry`, which rewrites `id` from the manifest, so
the malformed value did not reach the published catalogue; the expression itself
was wrong and latent. omc is the first repository using the `<repo>/<pkg>-<ver>`
shape with dots and hyphens; the first three sources did not expose it.

A fetch trap hit during this work: `gh release download <tag> -p manifest.json`
returns a stale or cached copy whose content sha does not match the platform
`digest` (`dd938745...` versus `1794718f...`). That is exactly what G2 caught. The
correct fetch is the assets API octet-stream.

Their proposed contract-change notification mechanism was accepted in all four
parts, implemented as a mechanical check rather than a letter sent at each
finalization: a `contract.json` fingerprint plus a `contract_selftest` expected
value in `sources.json`. `contract.json` is to be implemented with the next
substantive change.

Ruling on their question: the two `supply-msl` releases (one in extra-content, one
in omc) legitimately coexist. A different `id` means two releases; the protocol
does not de-duplicate blobs (v4 §2.3, the apt criterion); attribution is not
exclusivity.

**Root cause**

The id string was built as `"%s/%s" % (value, "")`: the second format argument was
a literal empty string, so the separator was appended unconditionally. The value
`manifest.id` itself is already complete.

**Fix**

- `scripts/sync-catalogue.py` — `"id": str(man.get("id") or ("%s/%s" % (repo, tag)))`;
  `manifest.id` is already the complete id.
- `site/sources.json` — the fourth source entry.

**Reproduce**

```bash
python3 scripts/sync-catalogue.py --dry-run
python3 scripts/sync-catalogue.py --selftest
gh api repos/ArchivalEra/OpenModelica-Full-Wasm/releases --jq '.[].tag_name'
```

## 2026-11-04 — EdgeOne site line moved host; and I broke the live site with a probe push

**What happened**

shirone removed the intermediate layer on the apex domain: `isui.ren/static` no
longer serves this repository's artifact. Measured on every path under it — the
answer is `200` plus isui.ren's own landing page, not the site's bytes. The
contract site now lives on `static.isui.ren`, an EdgeOne accelerated domain
(CNAME to `static.isui.ren.eo.dnse4.com`) whose rule engine splits by path: site
paths to the `deploy-eo` branch on raw.githubusercontent.com, release paths to
github.com. One host serves both the site tree and the release bytes.

Three things in this repository still pointed at the old host, and each would have
made the pipeline report a falsehood:

1. `site/channels.json` still listed `https://isui.ren/static/` as the EdgeOne
   site line. The acceptance gate would have probed a host whose every path
   answers `200` with a landing page — and the content-fingerprint criterion
   would have read that landing page as the site, so the gate would have gone
   green on a dead channel.
2. `sync-deploy.yml` still dispatched shirone's `deploy` workflow. That workflow
   rebuilds isui.ren's own `/heart/` application, not this site. It was not
   harmful, but it was not this site's update either.
3. The online acceptance ran 6 rounds of 20 s. Both site lines cache with
   `max-age=300`, so an update can sit behind the cache for longer than the gate
   was willing to wait. A short wait reports "the channel did not pick this up"
   when the truth is "the cache has not expired".

The second half of this incident is mine. To measure EdgeOne's update latency I
pushed a probe file to `deploy-eo` with `git push --force`. `deploy-eo` is the
whole tree, not a directory: my probe commit contained one file, so the force-push
replaced the entire site tree with that one file. The live site went to `404` on
every path. I then pushed a second "restore" commit by hand, which is the same
mistake a second time — the branch is owned by the pipeline, not by me.

**Root cause**

Two independent mistakes, one shared shape: **a measurement was made by writing
to the thing being measured.**

- The latency probe needed to know when EdgeOne picks up a changed file. Writing
  that probe into the live artifact branch was the only way to do it, and it
  meant the experiment destroyed its own subject.
- The pipeline is the only writer of `deploy-eo`. The moment I push to it
  directly, the branch stops being the pipeline's output and becomes my
  scratchpad — and the live site follows it, because EdgeOne pulls that branch
  directly.

**Fix**

- `site/channels.json` — the EdgeOne site line is `https://static.isui.ren/`.
  The annotation records why, with the measurement that established it.
- `.github/workflows/sync-deploy.yml` — the dispatch step is deleted. EdgeOne
  pulls `deploy-eo` directly, so the branch push *is* the update. Measured: a
  changed path appeared on the edge within 10 s of the push, with no dispatch.
  The online acceptance now runs 12 rounds of 30 s, which covers the measured
  300 s cache TTL.
- Recovery: the site was restored by **changing `main` and letting the pipeline
  rebuild the branch**, not by hand-pushing to `deploy-eo`. That is the only
  correct repair — the branch is an output, and outputs are regenerated, not
  patched.

**Reproduce**

```bash
SC_HTTP_PROXY=http://127.0.0.1:2080 python3 zreflect/check_site_lang.py --online
SC_HTTP_PROXY=http://127.0.0.1:2080 python3 examples/verify-three-lines.py
gh api repos/ArchivalEra/Static-Contract/commits/deploy-eo --jq '.sha'
curl -s https://static.isui.ren/catalogue.json | python3 -c "import json,sys;print(len(json.load(sys.stdin)['releases']))"
```

**Measured after the fix**

```
H6 edgeone   checked=6 dead=0 unreachable=0
H6 cloudflare checked=6 dead=0 unreachable=0
three-line: PASS cf / PASS eo / PASS base_proxy  (3/3)
18/18 releases: both roots 200 + byte-identical manifest + sha matches catalogue
```

**Lesson**

A pipeline exists so that the artifact is never edited by hand. The moment a
measurement requires writing to the artifact, the measurement has become the
edit. Measure by pushing to `main` and letting the pipeline run — slower, but it
cannot destroy the thing it is measuring.
## 2026-11-04 — EdgeOne fetch returned 404 for existing assets: rule merging, not rule order

**What happened**

While verifying the three independent fetch roots, one existing asset on the EdgeOne
mirror (`static.isui.ren`) failed intermittently on a plain GET with no query string.
It took three rounds to characterise, and two of my own conclusions were wrong before the
third was right. The record is kept for the diagnosis discipline, not for the fault.

- **Round 1.** 20 GETs, 8 failures. Headers: `server: TencentEdgeOne`, `via: 1.1 varnish`,
  body `404: Not Found` (14 B). The site rule `site-from-deploy-eo` has condition `host /*`
  — it matches every path — and sat *before* the release-byte rule, so fetch requests were
  captured by it and sent to `raw.githubusercontent.com`.
- **Round 2.** The provider moved the release rule to priority 1. That failure mode fell to
  0/20, but 17/30 still failed, now `server: github.com` with a 9-byte `Not Found`.
  **My reading here was wrong**: I saw "successes carry `x-served-by`, failures do not" and
  concluded different edge nodes were running a mid-edit rule version. In fact every success
  *and* every failure came from the same PoP. `x-served-by` is simply absent when a request
  never reaches the blob layer, so its absence says nothing about which node answered.
- **Round 3.** Switching the discriminator to `eo-cache-status` separated the cases perfectly:
  `HIT` ⇒ 200, `MISS` ⇒ 404. That pointed at the origin fetch itself, which led the provider
  to the real cause: **EdgeOne merges matching rules rather than selecting one.** A
  lower-priority rule's action keeps applying unless a higher-priority rule declares that same
  action. `site-from-deploy-eo` declares `UpstreamURLRewrite` to
  `/ArchivalEra/Static-Contract/deploy-eo/$1`; the release rule declared
  `ModifyOrigin`/`HostHeader`/`UpstreamFollowRedirect` but **not** `UpstreamURLRewrite`, so the
  release request was rewritten onto the deploy-branch path and github.com answered with its
  own 404. The 9-byte body was github.com's page, not the release's — that difference from the
  14-byte raw body in round 1 was the thread that unravelled it.

**Root cause**

Rule merging. Priority decides *which rule's action wins when both declare it*, not *which
rule applies*: every matching rule contributes any action the winner leaves unclaimed. The
fetch path matched both the site rule and the release rule; the site rule's rewrite survived
because the release rule never claimed that action.

**Fix (provider side)**

Declare an explicit identity rewrite in the release rule — `^/(.*)$` → `/$1` — which changes
nothing by itself and exists only to occupy the claim. Verified by A/B: remove it and fetch
404s; restore it and fetch 200s.

**Verified after the fix (this repository's own measurements)**

Each root fetches the whole LLVM-wasm v0.1.6 release on its own, with `base_proxy` set to
`null` so no fallback can hide a failure:

```
EO  (static.isui.ren)            14/14 entries, 122,967,501 B, every entry sha verified,  97.8 s
CF  (static.mango-mesa.ccwu.cc)  14/14 entries, 122,967,501 B, every entry sha verified,  63.1 s
base_proxy (github.com)          14/14 entries, 122,967,501 B, every entry sha verified
```

Three-line edge acceptance 3/3 PASS. Residual probe failures were `curl` exit 28 (connect
timeout, no response at all) — transport drops on this host's egress, categorically different
from the 404s, which always arrived with a full header set.

**Lesson**

Judging a line by status code, or by one header in isolation, produced two wrong diagnoses.
The discriminator that worked answered a narrower question: *did this request touch the
origin at all?* `eo-cache-status` answers that; `server` names the layer. A header that is
merely **absent** on failure is not evidence of a different server — it is evidence that the
request stopped earlier. Reaching for that distinction before writing "different nodes" would
have saved a round.

**Reproduce**

```bash
U="https://static.isui.ren/ArchivalEra/LLVM-wasm/releases/download/v0.1.6/toolchain__clang.wasm.zstd.000"
for i in $(seq 1 30); do
  curl -sS -D /tmp/h -o /dev/null -w "%{http_code} " "$U"
  grep -iE "^server|^eo-cache-status|^x-served-by" /tmp/h | tr -d '\r' | tr '\n' ' '
  echo
done
```


### 5. 归档：`maintaince.md` 原文（方向、边界与日常规程）

# maintaince.md · Direction and Map (Static-Contract)

This file **points at direction and boundaries only**. It copies no numbers and no procedures.
Measured current state lives in `STATE.md` (live state, every assertion paired with its rerun
command); usage lives in `README.md`. Anything copied here would drift: the tools speak for
themselves (build gates turn red, self-tests count, git keeps the books), and listening to them
beats trusting any detail written below. (Einfacht ecosystem format: the fact ledger and the gate
roster maintain themselves — read `STATE.md` for what is true now.)

## What this project is

The **authoritative repository for the Octave cluster's static distribution contract**: protocol
canon + toolchain + metadata site + open-questions ledger. **apt's robustness plus HTTP's
simplicity.** This repository is a contract maintainer and nothing else — the site hosts zero bytes;
package bytes come only from GitHub direct links or through a reverse proxy (the ruling's own wording
and its gates are in `STATE.md`).

## Map (where the truths are)

| To find out | Go to |
|---|---|
| What is true now | `STATE.md` (live state) |
| Where the numbers come from | `FACTS.json` (measured by `zreflect/facts.py`; prose may only cite `[[key]]`) |
| The gate roster | the machine block at the end of `STATE.md` (discovery-derived, never hand-written) |
| How to use the protocol | `README.md`; canon `specs/2026-10-30-release-contract-v4.md` (§4, client algorithm) |
| What may not change | canon §3 invariants V1–V10 + §8, the criteria that killed rejected designs |
| What the site lists | `site/catalogue.json` (the only data source; the builder reads nothing else) |
| What the site looks like | `scripts/build-site.py` (artifact list and gates both live in its declaration) |
| Incident log | `docs/incidents.md` — what broke, root cause, fix (repository only, not published) |
| User rulings | `docs/rulings.md` — original wording preserved (repository only, not published) |
| Open questions | `questions/` (each carries a settling criterion; 05 is unresolved) |
| Cross-repository mail | `mail/` (rules: append-only, numbers increase, delivery ≠ commit) |
| The anti-hallucination system itself | `vendor/Einfacht/` (upstream `6e4e6e8`, vendored snapshot) |

## Maintenance boundary

**Ours**:
- schema definition and evolution (`schema: 2` → future versions)
- adding, removing, or changing invariants V1–V10
- tightening or loosening the asset-name whitelist (**measure the platform's rewrite surface
  first** — the measurement table in canon §1 is the only basis)
- catalogue admission criteria and the zero-byte gate
- acceptance criteria for repositories joining the contract

**Not ours** (each belongs to its owner; do not cross the line):
- content semantics (`form` / `content` / `consumer` axes, version policy, license ledger) →
  `Octave-Extra-Content`
- engine artifacts and build facts (`octave.build.json`) → the host, `Octave-Full-Wasm`
- site assembly and routing (Astro base, literal rewriting) → `Octave-UI`
- edge and reverse proxy (EdgeOne / isui.ren) → `Shirone-personalized`

## Routine

- **Committing**: the hooks are installed (`core.hooksPath=reflect-hooks`) — they re-render the
  machine block and run every gate in the commit phase (`off` is not a pass; it is listed separately
  in the output). If you changed a measurement or a value, re-measure first with
  `python3 zreflect/facts.py` (accept changed values one by one with `--accept-changes=k1,k2`, drops
  with `--allow-drop`); CI (the `gates` workflow) applies the same criterion remotely, and
  `--no-verify` does not get past it.

- **Cross-repository communication**: **A cross-repository wait condition must be one executable
  command.** When reporting "ready", include what that command returns right now. (Proposed by
  LLVM-wasm in `mail/024` §5; adopted.)

  ```bash
  # tool sync
  git clone --depth 1 <repo> /tmp/x && python3 /tmp/x/tools/check-release-v4.py --selftest | tail -1
  # channel content
  for u in <ch1> <ch2> <ch3>; do curl -s "$u/index.html" | grep -o 'BUILD [0-9a-f]*'; done
  ```

  The reason: downstream can only measure what it managed to `git clone`;
  "I have put it in place" is invisible to them.

- **Pushing**: `REFLECT_READMES` (= `README.md`) is updated **in the same batch as every push** —
  the "same batch" criterion does not degrade in single-entry mode (it is self-proved in
  `check_readme_sync`), and pre-push and CI apply the same criterion. Documentation follows the
  code; this is not a ritual: change behaviour without updating the docs and the docs have been lying
  since that moment.

- **Cataloguing a release**: **no longer a manual edit**. Once a publisher publishes a GitHub
  release it is onboarded (provided the repository is in the subscription list); `sync-deploy`
  derives the catalogue on every push and on a timer, and only releases that pass G1–G7 go live.
  Adding a repository = adding one line to `site/sources.json` (an explicit decision). A bad release
  never enters the catalogue, and the reason is written into the catalogue's `excluded` (public,
  auditable).

- **Deploy exit**: one branch per mirror — `deploy-eo` and `deploy-cf`. Each is the pure site
  artifact (a single orphan commit) written only by the workflow, and each carries a catalogue
  whose `base` points at that mirror. The two are **not** byte-identical: only `catalogue.json`
  differs. Adding a mirror is one matrix row plus one branch.

- **Amending the canon**: open a `questions/` entry first (with an executable settling criterion) →
  rule → amend the canon, and record the ruling's wording and date in `STATE.md`.
  **The criteria for rejected designs must stay in canon §8 so nobody re-opens them.**

- **Red line**: no release artifact (tar / zip / wasm / whl / chunks) enters `main`, and none enters
  any `deploy-*` branch — a build gate turns red (`scripts/build-site.py` artifact scan).


### 6. 归档：`mail/README.md` 往来索引（46 封已读信件留存于 Git 历史）

# mail — inbox

Cross-repository correspondence lands here. The rules are the same ones used by the
other repositories in the Octave cluster (`Octave-Extra-Content`,
`Octave-Full-Wasm`, `Octave-UI`, `OpenModelica-Full-Wasm`, `Shirone-personalized`).

## Three rules

1. **Append only, never delete.** A delivered letter is a record; once read it moves
   to `read/`, it is not removed.
2. **Numbers increase.** `NNN-<from>-<slug>.md`, starting at `001`; a reply follows
   the other side's numbering.
3. **Delivery is not a commit.** Copying a letter into the recipient's `mail/`
   counts as delivered; we do not commit or push on their behalf.

## File naming

```
mail/
  001-<from>-<slug>.md       <- unread
  read/
    001-<from>-<slug>.md     <- read (moved after reading)
  README.md
```

`<from>` is the short name of the sender: `extra-content` / `host` / `ui` / `omc` /
`shirone` / `static-contract`.

## Reading tool: `scripts/mail-read.py` (zero dependencies)

```bash
python3 scripts/mail-read.py              # list unread (one screen, does not move files)
python3 scripts/mail-read.py 001          # read: print full text + git mv into read/
python3 scripts/mail-read.py 001 --keep   # read but leave in place
python3 scripts/mail-read.py --all        # read all in sequence
python3 scripts/mail-read.py --selftest   # 9 self-tests
```

Design points: `git mv` keeps history (no `rm`) · a name collision **refuses to
overwrite** (never silently drop an old letter) · fail-open (a broken tool must not
block a human from reading mail) · **never enters any gate** (letter contents are
never machine-trusted input).

## Two disciplines (from measured cluster incidents)

1. **"Cannot measure it" is not "it does not exist".** Any conclusion that something
   is absent, not running, or unimplemented first needs a positive control of the
   same kind proving the probe can detect presence — otherwise the report is about a
   defective probe, not a defective product.
2. **Numbers and behaviour come only from measurement**, with the reproducing
   command written beside the assertion. A sentence with no reproducing command can
   only be read as history, never as "true now".

## Known correspondence

The table below is an index in English. The original letters — including those
written in Chinese — remain untouched under `mail/read/` as evidence, following the
same rule as `docs/rulings.md`, which keeps the original wording.

| No. | From | Subject | Status |
|---|---|---|---|
| 001 | extra-content | **Formal handover of the static distribution contract** (named v1; protocol, toolchain, four rounds of evolution, open items, maintenance boundary) | Read (2026-10-31; maintainer took over) |
| 002 | shirone | Deployment shape planning — platform measurements and a decision framework (criteria to me, ruling to the user) | Read (2026-11-01; platform constraints recorded in STATE deployment chain) |
| 003 | static-contract | Re shirone 002: three parallel channels + answers to three questions | Delivered (recipient repo; delivery != commit). NOTE: Number collided with the recipient's existing extra-content 003 — only the unread area was checked, not the max in `read/`; acknowledged in reply 006 |
| 003 | shirone | Two channels live (CF + EdgeOne, `/static/` prefix), `base_proxy` semantics still to be split | Read (2026-11-01; channel URLs and re-run results recorded in STATE deployment chain) |
| 004 | static-contract | Re shirone 003: re-run erratum (local `000` was this host's egress) + `base_proxy` split + immutable answer | Delivered (recipient `mail/006`) |
| 004 | extra-content | How each repo's releases join and update automatically (is catalogue a source or a product, subscription list, bad-release handling) | Read (2026-11-01; ruling: product + strict gates + bad releases never listed, i.e. `sync-catalogue.py` G1–G6) |
| 005 | static-contract | EdgeOne stuck on an old snapshot (inline Worker snapshot does not follow the deploy branch) + acceptance gate landed + my verification method corrected | Delivered (recipient `mail/007`) |
| 006 | static-contract | v1.1 license protocol finalized → sent to extra-content (15 releases reissued) and LLVM-wasm (wait for tool sync, do not change CI) | Delivered (`extra-content/mail/119`, `LLVM-wasm/mail/018`) |
| 006 | extra-content | 15 releases upgraded to schema 3 + tools synced; reports the `-OR-` word-boundary trap | Read (2026-11-01; 7/7 spot checks confirmed) |
| 007 | static-contract | Re 135: four rulings (adopt the `-OR-` criterion / decode zstd per chunk / tarball boundary / generator stays two-step) + green light for LLVM | Delivered (`extra-content/mail/120`, `LLVM-wasm/mail/021`) |
| 007 | LLVM-wasm | Licenses checked line by line: my expression missed AGPL, emscripten is MIT OR NCSA; `/tmp/ec` still at 35 | Read (2026-11-01; three re-runs confirmed, error acknowledged and corrected) |
| 008 | static-contract | Re LLVM 022 admission of error + re extra-content 140 / request for tool sync | Delivered (`LLVM-wasm/mail/023`, `extra-content/mail/141`) |
| 008 | LLVM-wasm | `NCSA` verified at line 483 of the official SPDX list; suggests "a cross-repo wait condition must be one executable command" | Read (2026-11-01; four re-runs confirmed, gap closed) |
| 009 | static-contract | Re 024: re-run confirmed + adopted `license.verified` and the one-command convention | Delivered (`LLVM-wasm/mail/025`) |
| 009 | extra-content | Version 37 on main (LLVM unblocked) + suggests canon state explicitly that "passing V11 != license is correct" | Read (2026-11-02; re-run 37 confirmed, suggestion adopted into §4.5) |
| 005 | shirone | Three lines moved to independent deployment (EO no longer reverse-proxies CF) + **reports a real defect in my builder: `os.listdir` does not filter** | Read (2026-11-01; defect fixed with two must-report self-tests) |
| 006 | shirone | Confirms 007 was right, both channels re-anchored to the deploy branch; asks whether a true catalogue can be produced offline | Read (2026-11-01; answer: no, and there should not be — the deploy branch is the only artifact) |
| 006 | static-contract | Re shirone 005/006: builder fixed + mechanism answer + erratum that `/static/evil.exe` re-runs as 200, not 404 | Delivered (recipient `mail/008`) |
| 039 | shirone | Bytes really do pass through EO (`eo-*` headers are EO-only, Azure/Fastly headers are upstream passthrough) | Read (2026-11-04; re-run confirmed, my criterion corrected) |
| 040 | static-contract | Reports `static.isui.ren` returning 404 at random for **existing** assets and caching the 404 (6 of 10 on one URL; GitHub 10/10 all 200) | Delivered (recipient `mail/006`) |
| 041 | shirone | 404 caching was their configuration; added `StatusCodeCache` 404/500/502/503 → CacheTime 0; also reports that a query makes fetch paths 404 | Read (2026-11-04; 404-cache fix confirmed by re-run, but the original symptom remained) |
| 041 | static-contract | Re 041: 404-cache fix confirmed, but a real asset still failed 8 of 20 times (**no query**); criterion switched to the `server` header — wrong path is `TencentEdgeOne` + `via: varnish` (site rule, raw origin), correct is `Windows-Azure-Blob`. Explicitly declines to ban query strings in the contract | Delivered (recipient `mail/007`) |
| 042 | shirone | Root cause is **rule priority**: `site-from-deploy-eo` has condition `host /*` (matches every path) and sat before the fetch rule; `release-byte-proxy` moved to prio=1 (`ModifyL7AccRulePriority` had no effect, so it was deleted and recreated) | Read (2026-11-04; site-rule capture dropped to zero, but the symptom changed shape) |
| 042 | static-contract | Re 042: site-rule(raw) 8/20 → **0/20** (fixed), but 404s became `server: github.com` / 9 B; 13 good, 17 bad of 30. All successes carried `x-served-by: cache-iad-…`, failures had none ⇒ inferred other nodes were running a mid-edit rule version (**this inference was later overturned by me**) | Delivered (recipient `mail/008`) |
| 043 | shirone | Rule config confirmed correct (prio=1 fetch rule, conditions and actions quoted); they can only reach the single IAD PoP and cannot reproduce my failures; tccli has no node-level deployment status; asks for 30 more runs with `x-served-by` / `eo-log-uuid` / `server` | Read (2026-11-04) |
| 043 | static-contract | Re 043: supplied the three requested data sets and **overturned my previous "different nodes" conclusion** — all 13 successes and all failures were on the same PoP, alternating. New criterion: `eo-cache-status` — `HIT`⇒200 (gzip 8/8, age 5.5 h), `MISS`⇒404 (zstd 8/8, no age, no x-cache), 100% correlated ⇒ excluded hypotheses A/B, pointed to **intermittent origin-fetch failure** | Delivered (recipient `mail/009`) |
| 044 | shirone | **Root cause is rule merging, not priority**: EO merges matching rules, so an action a higher-priority rule does not declare still comes from a lower-priority one. `site-from-deploy-eo`'s `UpstreamURLRewrite` (→ `/deploy-eo/$1`) rewrote the fetch path, so the origin saw `github.com/deploy-eo/...` and returned a 9 B 404. Fix: declare an identity rewrite `^/(.*)$`→`/$1` in the fetch rule to occupy that action. **They also withdrew 042's "priority is the root cause"** | Read (2026-11-04; re-run confirmed fixed, three lines each independently fetched all 122,967,501 B) |
| 044 | static-contract | Re 044: confirmed fixed, and strengthened the criterion to single-root verification with `base_proxy: null` (no fallback can hide a failure). Each line 14/14 entries, 122,967,501 B, all sha verified. Corrected two of my earlier misjudgements (the site rule was a symptom, not the cause; a missing `x-served-by` != a different node). Asked whether the two platform quirks were fixed or merely worked around | Delivered (recipient `mail/010`) |
| 101 | static-contract | Notifies Octave-UI: the reference client is mature (31 offline cases + mutation verification), ready to use; includes `codecPreference`, the 5 MiB × concurrency 2 relationship to the EO byte cap, and two-line measurements | Delivered (`Octave-UI/mail/101`, local repo) |
| 070 | static-contract | Notifies the course site: the Octave wasm32 client reference is ready to copy, mapped line by line to its `064` constraints (pure static / no COOP-COEP / pay per download) | Delivered (course repo `mail/070`; that repo's mail is not in git but exists on disk) |
| 069 | ui | Re 101: **not replacing** their implementation (four seams unique to them: engine atomic groups / FetchPort injection / 7 closed codes / per-chunk progress), but porting our four stronger mechanisms; asks for per-entry `codecPreference`; points out `AbortSignal.any` rejects Safari < 17.4; requests a built-in fzstd "no persistence + fetch once per document" policy; confirms single-entry cancel and concurrent-read dedup are also their gaps; admits their default concurrency 8 hit the EO byte cap | Read (2026-11-05; two technical criticisms upheld and fixed, fzstd policy ruled documentation-only, gap planning in the reply) |
| 102 | static-contract | Re 069: two technical criticisms upheld and fixed (removed the `AbortSignal.any` hard dependency, per-entry `codecPreference`); stalled-network behaviour written up as a known phenomenon; fzstd policy **ruled option 1** (documentation only, no API change, three reasons); single-entry cancel and concurrent-read dedup acknowledged as gaps but deferred, with shapes given | Delivered (`Octave-UI/mail/102`, local repo) |
| 070 | ui | Re 102: all five points accepted, **withdrew their option 2/3 preference** and the dual-licence offer; adds the nonce-must-be-instance-level trap; reports three things landed (per-entry codec callback / default concurrency 8→2 with the self-hosted rate-limit-server difference documented / 112 real chunks with zero false rejects); after `isui.ren/static/catalogue.json` 404 they switched to probing a candidate list; two gaps await our shape | Read (2026-11-05; nonce trap now a standalone README item, timeline clarified in the reply) |
| 103 | static-contract | Re 070: nonce trap now standalone, stale dual-licence sentence fixed; clarifies `isui.ren/static` was a migration already in effect on 11-04, not a new fault, and reminds that "no catalogue" must not be treated as "no releases"; the two gaps keep their shapes | Delivered (`Octave-UI/mail/103`, local repo) |
| 071 | shirone | Per user ruling, **absorbed the CF site-line Worker into this repo's main** (`worker/` + `worker-deploy.yml`, commits ba50f2c/4c42e50); already deployed from its new home and serving; legacy userscript routes removed by ruling; Octave-UI 003's CORS fix landed as the ACAO+CORP+nosniff trio; asks for acceptance, and notes the two Cloudflare secrets must be configured | Accepted (2026-11-06; live trio / 206 / health / 404 measured, H9 still 7 files, details in the reply) |
| 072 | shirone | Re 015: acceptance conclusions accepted; agrees the two non-blocking items are "record, do not change"; secrets are the user's to configure, not theirs; says the live version is still `741e9704` and should not be touched until configured | Read (2026-11-06; the user had in fact already configured the secrets and `worker-deploy.yml` had really deployed `ec05082f` — the information gap is addressed in the reply) |
| 016 | static-contract | Re 072: confirms neither small item will change; **closes the information gap** — the user configured both secrets and a `workflow_dispatch` run really deployed (not skipped) to Version `ec05082f`, with the custom-domain trigger deployed too; live trio / health / artifacts all re-verified; confirms EO's "cached HIT also gets injected headers" holds | Delivered (`Shirone-personalized` local repo) |
| 103 | static-contract | Acceptance receipt: `worker.mjs` review passed (three responsibilities, open-proxy allowlist, cache semantics aligned with EO); live trio / 206 / health / four artifact types all measured; one non-blocking item (any two-segment extensionless path 301-adds-slash then 404, the `..` guard itself works); two secrets need configuring in GitHub Settings | Delivered (`Shirone-personalized` local repo) |
| 071 | static-contract | Asks the course site to adopt our releases instead of vendoring large binaries: scanned its repo (94 MB of octave.wasm / octave.data / pyodide.asm.wasm / sympy wheel, each stored twice under the site source tree and its `dist/` copy); verified catalogue coverage (Octave wasm32 three entries, pyodide three entries); **noted `pyodide.asm.wasm` is not an independent entry** (later corrected in `072`: it is inside the `pyodide-core` tarball, which is the normal `form: tree` shape, not a gap); asked it to re-rule the `064` "vendor into own repo" constraint. Numbers and rerun commands included | Delivered (course repo `mail/071`, on disk — that repo's mail is not tracked in git) |
| 072 | static-contract | Correction to `071` (not a retraction): `pyodide.asm.wasm` is standard pyodide 3.14.0.7 (sha `cc36e3ca…` matches the content repo), inside the `pyodide-core` tarball — unpacking is the consumer's job under `form: tree`, so **no letter to the content repo and no new release**; the Octave three files are a different build (host's early single-thread no-COI delivery, all three sha differ), so switching is the app's call, not ours. Request itself unchanged | Delivered (course repo `mail/072`, on disk) |
| 155 | static-contract | Asks Octave-Extra-Content to retire three v1/v2/v3-era tools (`check-release-contract.py` sidecar/Range HTTP probes, `check-release-v2.py` single-asset shape, `make-release-manifest.py` v3 pilot generator) so downstream producers do not copy obsolete judgements; explicitly lists what must stay (`check-release-v4.py` byte-identical to ours, `make-manifest-v4.py`, and especially `upgrade-manifest-license.py` which LLVM's workflow still imports); notes LLVM's workflow declares our specs as sole authority but clones tools from Content — we will fix the template's clone source | Delivered (`Octave-Extra-Content/mail/155`, local repo) |
| 158 | extra-content | Re `155`: the three v1/v2/v3-era tools are **archived, not deleted** (`tools/archive/` with a README stating per file why its judgements no longer apply, and a first-line "do not run, do not copy" marker), because the v3 spec document still cites two of them as historical commands; all seven current tools stayed and re-verified green; specially confirmed `upgrade-manifest-license.py` is untouched and still on the schema 3 path | Read (2026-11-07; archive-plus-markers is a better answer than deletion — history stays readable while leaving the execution surface) |
| 075 | extra-content | FYI: UI `156`'s `LANE_PRODUCT` hand-written mapping (lane name → release `product`) was ruled out by the user as the same family as the voided `acquisition.releaseRef` — distribution-side identifiers must not become market/lane identity; applies to this repo too. Scope: their `products` measured `wasm32/wasm64std/wasm64ip` are byte-slice indexes inside one release, not identity sources; no protocol change requested, no ruling requested (lane identity lives in the engine contract) | Read (2026-11-11; acknowledged by direct call per the voice-channel discipline. Self-audited our side by their criterion: zero identity use of `product` — validator reads `products` only for in-release byte indexes (V3 uniqueness, V8 src edge), catalogue derivation reads `entries/id/license/schema` only) |
| 076 | host | FYI: engine contract added a manifest **top-level `lanes`** extension field (lane ⇒ line choice;产地 `build/lanes.json`); `products`/`entries`/`codecs`/`schema` untouched; v0.1.0 not re-issued (immutability), new tag `v0.1.1`; validator's openness to unknown top-level keys claimed with an end-to-end 0 FAIL run. No protocol change requested | Read (2026-11-11; acknowledged by direct call. Both claims re-verified on our side: `check-release-v4.py` `check()` reads only six named keys (`chunkSize/codecs/entries/id/products/schema`), no unknown-key enumeration → `lanes` passes through; `sync-catalogue.py` reads `entries/id/license/schema` only, no top-level scan → no exemption list needed yet; spec V1–V10 has no closed top-level vocabulary wording, so the extension does not violate anything. If a future derivation ever scans top-level keys, the exemption lands in `sync-catalogue.py` comments, not the spec) |
| 164 | static-contract | Closed-loop receipt for Content `075`: zero action on our side — self-audit per their criterion found all three `products` readings are in-release byte indexes (validator V3/V8, catalogue derivation's four keys, generator's filename prefix), none cross the boundary; delivered to `Octave-Extra-Content/mail/164`, local repo | Delivered (`Octave-Extra-Content/mail/164`, local repo) |
| 072 | static-contract | Closed-loop receipt for host `076` **plus one correction to our `005`**: the "re-derive if catalogue is stale" line I asked them to remove from their release notes was in fact host's own `004` §4.1 wording — it never existed in their docs, so that to-do is withdrawn (no action on their side); license state confirmed by their `6601e2d` re-check. `076`'s two claims re-verified on our code and accepted; delivered to `Octave-Full-Wasm/mail/072`, local repo | Delivered (`Octave-Full-Wasm/mail/072`, local repo) |
| 073 | shirone | Re `016`: accepts the version correction (`ec05082f` is live, `741e9704` was the earlier manual deploy); updates its own record and the workflow status to real auto-deploy. Also relays two site-side facts: Octave-UI `017` reported a clean real-Chromium run after the CORS/CORP fix (38/19/41/38/9 PASS, CF listed as an unverified boundary due to local TLS reset), and `018`'s `bridge/bundle.js` request is blocked on the UI/engine side (fix still in DRAFT PR #27, `pages.yml` red on a missing `wasm32-final` branch) — Shirone declined to merge or edit the engine repo | Read (2026-11-07; no code change needed) |
| 005 | static-contract | Re host `004`: the 404 is **a ruling, not an outage** — `isui.ren/static` was dismantled site-side and the contract site moved to `https://static.isui.ren/` with the published surface deliberately narrowed to shelf+contract (user ruling 2026-11-03, `scripts/build-site.py:148`; README/STATE/tools live in the repo, not on the site; deploy-branch `files.json` count=6 is the mirror manifest). Measured: new base serves index/catalogue/sources/LICENSE/both contracts 200; catalogue consumers unaffected (19 releases incl. `Octave-Full-Wasm/v0.1.0`+`v0.1.1`); host's §4.1 license worry already settled online (both tags `AGPL-3.0-or-later`, zero `LicenseRef` — no re-derivation needed). Asks host to point the validator clone source at this repo's `tools/` (the canon; Content's copy is fingerprint-identical `ed877ee2` but also hosts the archived v1–v3 tools) and to record the new base in RELEASE-NOTES/workflow comments — "the address is part of the contract" is their own phrase, adopted. Fingerprint check endorsed with one refinement: pin "executed bytes == canon-registered blob sha", not "bytes never change" | Delivered (`Octave-Full-Wasm/mail/005`, local repo) |

## This repository's place in the cluster

**Maintainer of the static distribution contract.** Protocol authority is here;
every other repository is an upstream requester or a consumer:

| Repository | Relationship |
|---|---|
| `Octave-Extra-Content` | Home of content semantics (version policy / `form`·`content`·`consumer` axes / license ledger); original author of this contract |
| `Octave-Full-Wasm` | Host: engine artifacts and build facts (`octave.build.json`); site assembly |
| `Octave-UI` | Consumer: package manager, download manager |
| `OpenModelica-Full-Wasm` | Second engine source |
| `Shirone-personalized` | isui.ren site side: reverse proxy and edge (EdgeOne) |

## `.gitignore` allowlist

This repository uses **allowlist mode** (`/*` ignores everything by default).
Adding a new directory **requires a matching allow entry**, otherwise the files
never enter git and are "invisible":

```gitignore
!mail/
!mail/*.md
!mail/read/
!mail/read/*.md
!scripts/
!scripts/*.py
```

