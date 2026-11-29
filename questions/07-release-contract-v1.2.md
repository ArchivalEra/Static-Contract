# 悬案 07：无分片 GitHub Immutable Release 契约 `v2`（废除自制豁免 + ORT CI + Sigstore 离线验签）

**Status:** ready-for-human

**Raised:** 2026-11-29（经用户裁定将 `v1.2`/`l1.1` 升级为 `v2`/`l2`，撤掉手搓 `SHA256SUMS.txt`/Minisign 与自制 `waivers.json`，直接引入 ORT）

## 核心收口（R1–R5 + ORT 源码/构建门禁分层 + 4 KB 离线验真）

1. **构建/源码门禁层（ORT + 展开补丁源码树 + 根目录 `.ort.yml`）**：ORT（`tools/ort/evaluator.rules.kts`、`tools/ort/license-classifications.yml`、`tools/check-ort.py`）运行在 CI / 源码阶段，针对打完 `patches/` 展开的 `third_party/` 完整源码树做真实扫描与合规评估，并尊重 ORT 原生的 `.ort.yml` 排除/修正与 `resolutions.yml` 裁定机制（废除自制 `waivers.json`），随后由 `check-ort.py --emit-l2` 适配器生成合规 `licenses.json`。
2. **0.1 秒纯离线 `dist/` 快检（R1–R4）**：[tools/check-release-v2.py](../tools/check-release-v2.py) 不引入 JVM/Docker，保持零外部依赖快速校验最终打包目录（防手工篡改或绕过 CI），禁收 `rights.json`、`waivers.json`、`.ort.yml`、`resolutions.yml`、`SHA256SUMS*` 与旁路签名文件。
3. **GitHub Immutable Releases + 离线 Sigstore Bundle v0.3 验签（R5）**：要求 `immutable: true` 与 `in-toto.io/attestation/release/v0.2`；[scripts/sync-catalogue.py](../scripts/sync-catalogue.py) 直接通过 Python `cryptography` 离线核验 RFC 3161 TSA、CA 链、`SAN URI == "https://dotcom.releases.github.com"` 与 `pkg:github/<owner>/<repo>@<tag>` 双射（不依赖宿主机旧版 `gh 2.46.0`），并仅落盘 `attestations/<owner>/<repo>/<tag>/attestation.sigstore.json`（避开 `gate_dist` 禁令 `releases/`）。

## 交付内容

- 正典规范：[specs/2026-11-29-release-contract-v2.md](../specs/2026-11-29-release-contract-v2.md)
- 工具与 CI 模板：[tools/check-release-v2.py](../tools/check-release-v2.py)、[tools/check-ort.py](../tools/check-ort.py)、[scripts/sync-catalogue.py](../scripts/sync-catalogue.py)、[examples/producer/release-v2-ort.yml](../examples/producer/release-v2-ort.yml)

**Settling:** `python3 tools/check-release-v2.py --selftest && python3 tools/check-ort.py --selftest` -- rc=0 => v2（0.1s R1-R4 离线闸门、ORT 规则与 SPDX-2.2/l2 适配器）自证全绿；rc!=0 => 自证未通过

## 关联

- [specs/2026-11-29-release-contract-v2.md](../specs/2026-11-29-release-contract-v2.md)
- [tools/check-release-v2.py](../tools/check-release-v2.py)
- [tools/check-ort.py](../tools/check-ort.py)
- [scripts/sync-catalogue.py](../scripts/sync-catalogue.py)
- [questions/08-license-contract-l1.1.md](./08-license-contract-l1.1.md)
