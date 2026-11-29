# 悬案 08：统一 `licenses.json`、不可变 Copyleft `source` 与 ORT+OSADL `l2`

**Status:** ready-for-human

**Raised:** 2026-11-29（经用户裁定升级为 `l2`，彻底移除自制 `waivers.json` 豁免机制并直接引入 ORT）

## 背景与收口原则

1. **命名与边界彻底隔离**：`right.json` / `right-dist.json` 仅为 Einfacht 源仓门禁配置；发行物根目录放 `LICENSE` 与 `licenses.json`（`schema: "l2"`，完全废止 `rights.json` 与自制 `waivers.json`）。
2. **引入 ORT 统一裁决（L8）**：在源码/CI 阶段通过 [tools/ort/evaluator.rules.kts](../tools/ort/evaluator.rules.kts) + 2,000+ 条目 ScanCode 背书分类表 [tools/ort/license-classifications.yml](../tools/ort/license-classifications.yml) + OSADL `CompatibilityMatrix` 与 ORT 原生 `.ort.yml`/`resolutions.yml` 裁定并由适配器产出 `licenses.json`；发行端 [tools/check-license-l2.py](../tools/check-license-l2.py) 离线拒收 `LicenseRef-*`、未处理冲突、非商业/限制性/未分类协议及私自 `waivers.json`。
3. **闭集字段与不可变 Copyleft `source`**：`l2` 仅允许闭集键，禁止把补丁列表塞进 JSON；`AGPL`/`GPL`/`LGPL`/`MPL` 必填不可变 tag/commit/归档 `source` URL。

## 交付内容

- 正典规范：[specs/2026-11-29-license-contract-l2.md](../specs/2026-11-29-license-contract-l2.md)
- 校验器与 ORT 策略：[tools/check-license-l2.py](../tools/check-license-l2.py)、[tools/check-ort.py](../tools/check-ort.py)、[tools/ort/evaluator.rules.kts](../tools/ort/evaluator.rules.kts)

**Settling:** `python3 tools/check-license-l2.py --selftest` -- rc=0 => 闭集 schema=l2、不可变 Copyleft source、废除自制 waivers.json 与 ORT+OSADL L1-L8 校验器全绿；rc!=0 => 自证未通过

## 关联

- [specs/2026-11-29-license-contract-l2.md](../specs/2026-11-29-license-contract-l2.md)
- [tools/check-license-l2.py](../tools/check-license-l2.py)
- [tools/check-ort.py](../tools/check-ort.py)
- [questions/07-release-contract-v1.2.md](./07-release-contract-v1.2.md)
