# 悬案 06：从 v1.1 拆分独立证书分发契约 `l1.0`

**Status:** ready-for-human

**Raised:** 2026-11-24（响应 `isui.ren-heart` 悬案 `05-agpl-license-compliance.md` 与跨仓讨论）

## 背景与问题

现行许可协议 [2026-11-01-release-contract-v1.1-license.md](../specs/2026-11-01-release-contract-v1.1-license.md)（`schema: 3`）绑定在 `v4` 分片 `manifest.json`（`chunkSize`、`codecs`、`products`、`entries`、`variants`、`chunks`）之上。

`isui.ren-heart`、`isui.ren-Bahnhof` 等直接部署静态目录树（`dist/` / `deploy` 分支）的主站并不使用 `v4` 分片 `manifest.json`，但同样需要：
1. 随产物同目录分发可读、可验证的许可声明（`rights.json`）与证书全文文件（如 `LICENSE`、`THIRD_PARTY_LICENSES.txt`）；
2. 对 `AGPL` / `GPL` / `LGPL` 等 copyleft 产物显式给出 Corresponding Source 入口。

## 跨仓分工边界（已与 Einfacht 对齐）

- **Static-Contract（本仓）**：定义独立契约 **`l1.0`**（[2026-11-24-license-contract-l1.0.md](../specs/2026-11-24-license-contract-l1.0.md)）及其独立校验器 [check-license-l1.py](../tools/check-license-l1.py)（L1–L5，`--selftest` 全绿）；保持原有 `v1.1`（`schema: 3`）对 `v4` 分片发行的向后兼容。
- **Einfacht（上游套件）**：反哺仓库无关的通用一致性闸门 `check_right.py`（仅提供 `declarations` 与 `copies` 两种通用原语，零硬编码 `l1.0`）。
- **isui.ren-heart（消费侧）**：本仓只发跨线程通知，不直接修改其仓库文件。

**Settling:** `python3 tools/check-license-l1.py --selftest` -- rc=0 => l1.0 独立契约规范与校验器自证全绿，待用户确认定稿后转为 resolved；rc!=0 => 契约校验自证未通过

## 关联

- [specs/2026-11-24-license-contract-l1.0.md](../specs/2026-11-24-license-contract-l1.0.md)
- [tools/check-license-l1.py](../tools/check-license-l1.py)
- [specs/2026-11-01-release-contract-v1.1-license.md](../specs/2026-11-01-release-contract-v1.1-license.md)
