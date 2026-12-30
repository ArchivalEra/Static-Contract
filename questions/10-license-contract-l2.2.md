# 悬案 10：`l2.2` 正典发布（`--profile rolling` 支持 Git SHA-256 64-hex commit SHA，完全向后兼容 `l2.1`）

**Status:** ready-for-human

**Raised:** 2026-12-30（响应 Git SHA-256 仓库如 `ArchivalEra/isui.ren-tool` 的 64 位 commit SHA 在 `check-license-l2.py --profile rolling` 下被 `[0-9a-f]{40}` 误拒问题，用户拍板发布完全向后兼容 `l2.1` 的 `l2.2` 正典）

## 裁定要点

1. **发布 `l2.2` 正典并归档 `l2.1`**：
   - 新增 [specs/2026-12-30-license-contract-l2.2.md](../specs/2026-12-30-license-contract-l2.2.md)，并将 [specs/2026-12-06-license-contract-l2.1.md](../specs/2026-12-06-license-contract-l2.1.md) 标记 `DEPRECATED` 归档。
   - **单一增量变更**：`--profile rolling` 的 L3 commit-SHA `source` 校验同时接受 **40-hex（SHA-1）** 与 **64-hex（SHA-256）** commit hash（路径与 `rev=`/`commit=` 查询参数），继续拒绝可变标签、可变分支及非 40/64 位长度。
2. **完全向后兼容 `l2.1`**：
   - `tools/check-license-l2.py` 的 `VALID_SCHEMAS` 设为 `("l2.1", "l2.2")`（`SCHEMA_ID = "l2.2"`），继续拒收历史 `"l2"` / `"l1.1"` / `"l1.0"`。
   - `tools/check-ort.py --emit-l2` 产出 `"schema": "l2.2"`，`l2_to_spdx22` 同时接受 `("l2", "l2.1", "l2.2")`。
   - `v2.1`（`specs/2026-12-06-release-contract-v2.1.md`）保持不变，自动兼容 `l2.2` 与 `l2.1` 清单。

## 交付内容

- 正典规范：[specs/2026-12-30-license-contract-l2.2.md](../specs/2026-12-30-license-contract-l2.2.md)（[2026-12-06 l2.1](../specs/2026-12-06-license-contract-l2.1.md) 标 `DEPRECATED`）
- 工具链与站点：[tools/check-license-l2.py](../tools/check-license-l2.py)、[tools/check-ort.py](../tools/check-ort.py)、[tools/check-release-v2.py](../tools/check-release-v2.py)、[scripts/build-site.py](../scripts/build-site.py)、[reflect-local/check_site_lang.py](../reflect-local/check_site_lang.py)、[examples/producer/release-v2-ort.yml](../examples/producer/release-v2-ort.yml)、[README.md](../README.md)

**Settling:** `python3 tools/check-license-l2.py --selftest && python3 tools/check-release-v2.py --selftest && python3 tools/check-ort.py --selftest && python3 scripts/build-site.py --selftest && python3 reflect-local/check_site_lang.py --selftest` -- rc=0 => l2.2 正典、SHA-256 rolling 校验与 l2.1 向后兼容工具链自证全绿；rc!=0 => 自证未通过

## 关联

- [specs/2026-12-30-license-contract-l2.2.md](../specs/2026-12-30-license-contract-l2.2.md)
- [specs/2026-12-06-license-contract-l2.1.md](../specs/2026-12-06-license-contract-l2.1.md)
- [questions/09-l2-v2-hardening-and-web-profile.md](./09-l2-v2-hardening-and-web-profile.md)
