# 悬案 09：`l2.1`（通用内容合规层）与 `v2.1`（类 Debian 定义式归档）升级与全量加固

**Status:** ready-for-human

**Raised:** 2026-12-06（响应 `l2`/`v2` 双层定位评审与用户拍板：因涉及 schema/字段与校验语义升级，作为 `l2.1` / `v2.1` 发布并归档 `2026-11-29` 版 `l2` / `v2`；L8 保持严拒策略，`v2.1` 明确 `release/v0.2` 威胁边界并纳入 SLSA 可选校验与 `catalogue.json` 防冻结/生命周期状态）

## 裁定要点

1. **双层解耦与版本演进（`l2.1` / `v2.1`）**：
   - 将原 `2026-11-29` 的 `l2` 与 `v2` 标记 `DEPRECATED` 归档，正式发布 `specs/2026-12-06-license-contract-l2.1.md`（`schema: "l2.1"`）与 `specs/2026-12-06-release-contract-v2.1.md`（`contract: "v2.1"`）。
   - 声明 `l2.1` 为分发方式无关的底层合规契约（`Web / Rolling` 直接消费 `l2.1`，允许安全相对路径与 `--profile rolling`）；`v2.1 = l2.1 + 扁平布局 (R1/R3/R4) + GitHub Immutable Release & Sigstore Attestation (R5) + Catalogue`。
2. **`l2.1` 法律与工程加固**：
   - 扩展 `components.<slug>.kind` 为 `"code" | "data" | "font" | "media"`；`kind: "font"` 允许 `OFL-1.1`（含 `-RFN`/`-no-RFN`）按单纯聚合分发且不受主代码许可证感染，同时强制 `localLicense` 与 `copyright`。
   - 除 ORT `public-domain`（及 `CC0-1.0`/`Unlicense`/`PDDL-1.0`/`0BSD`）外，组件强制填写 `localLicense`（可共用 `THIRD_PARTY_LICENSES.txt`，Apache-2.0 需附上游 `NOTICE`）。
   - L3 由 ORT `license-classifications.yml` 的 `copyleft` / `copyleft-limited` 驱动并按 SPDX AST 语义求值（`OR` 仅在所有兼容分支均需源码时触发；排除 `font` `OFL-1.1*` 与纯 `CC-*` 数据/媒体资产）；`check-ort.py --emit-l2` 优先使用 `concluded` 裁决并生成 `localLicense`。
   - L8 保持对 OSADL `"No"` / `"Check dependency"` 的零豁免严拒策略并在正典明示。
   - 补齐网站/滚动发版 Profile（`--profile rolling` 强制 40-hex commit SHA `source`、`/licenses.json` 与 `Cache-Control` 约定、`.ort.yml` 前端排除与静态资源扫描提示）。
3. **`v2.1` 归档与安全加固**：
   - Step 5 改为原子草稿流（`gh release create --draft` -> 上传扁平资产 -> `gh release edit --draft=false`），明示发布前仓库必须为 `public`。
   - 明确 `release/v0.2`（`SAN == "https://dotcom.releases.github.com"`）仅证明发布后不可变性，推荐/可选叠加 SLSA Build Provenance（`https://slsa.dev/provenance/v1`）与确定性源码归档资产（`<name>-<version>-src.tar.gz`）。
   - `sync-catalogue.py` 分页拉全量 releases、`retracted` 判定前单点确认 `404`（含 `prerelease` 翻转处理）、增加 `l2.1`↔`v2.1` `version`/`commitSha` 交叉校验、支持 `superseded`/`supersededBy` 与 `trusted_root.jsonl` 只增不删归档原则，正典补全 `catalogue.json` 防冻结与 Consumer 零信任校验规程。

## 交付内容

- 正典规范：[specs/2026-12-06-license-contract-l2.1.md](../specs/2026-12-06-license-contract-l2.1.md)、[specs/2026-12-06-release-contract-v2.1.md](../specs/2026-12-06-release-contract-v2.1.md)（[2026-11-29 l2](../specs/2026-11-29-license-contract-l2.md) 与 [2026-11-29 v2](../specs/2026-11-29-release-contract-v2.md) 标 `DEPRECATED`）
- 工具与同步器：[tools/check-license-l2.py](../tools/check-license-l2.py)、[tools/check-ort.py](../tools/check-ort.py)、[tools/check-release-v2.py](../tools/check-release-v2.py)、[scripts/sync-catalogue.py](../scripts/sync-catalogue.py)、[scripts/build-site.py](../scripts/build-site.py)
- 模板与站点配置：[examples/producer/release-v2-ort.yml](../examples/producer/release-v2-ort.yml)、[site/sources.json](../site/sources.json)、[reflect-local/check_site_lang.py](../reflect-local/check_site_lang.py)

**Settling:** `python3 tools/check-license-l2.py --selftest && python3 tools/check-release-v2.py --selftest && python3 tools/check-ort.py --selftest && python3 scripts/sync-catalogue.py --selftest && python3 scripts/build-site.py --selftest` -- rc=0 => l2.1/v2.1 升级与 P0-P2 全量加固规范及工具链自证全绿；rc!=0 => 自证未通过

## 关联

- [specs/2026-12-06-license-contract-l2.1.md](../specs/2026-12-06-license-contract-l2.1.md)
- [specs/2026-12-06-release-contract-v2.1.md](../specs/2026-12-06-release-contract-v2.1.md)
- [questions/07-release-contract-v1.2.md](./07-release-contract-v1.2.md)
- [questions/08-license-contract-l1.1.md](./08-license-contract-l1.1.md)
