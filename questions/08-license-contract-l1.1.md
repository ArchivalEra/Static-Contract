# 悬案 08：统一 `licenses.json` 与严格无降级 S26 结构 `l1.1`

**Status:** ready-for-human

**Raised:** 2026-11-29（响应用户对 `S26-1_202609/licenses.json`、`rights`/`licenses` 分离与禁止静默降级的裁定）

## 背景与问题

1. **命名与边界混乱**：`right.json` / `right-dist.json` 是 Einfacht（`zreflect/check_right.py`）的源仓门禁配置，不应流入 release 或 `dist/`；`l1.0` 将分发清单命名为 `rights.json`，导致同一发行物内同时存在 `LICENSE` / `THIRD_PARTY_LICENSES.txt` 与 `rights.json`。
2. **禁止静默降级或方言混写**：契约不能“什么都兼容/缺省就猜”，否则消费方无法依赖确定性不变量。`l1.1` 必须严格采用单一确定的 S26 平铺格式，拒绝缺失必填字段默认推测、拒绝混写 `l1.0` 键名、拒绝 `--base DIR` 回退 `rights.json`。

## 严格契约方案（`l1.1`，零静默降级）

- 正典文件与中文存档：[specs/2026-11-29-license-contract-l1.1.md](../specs/2026-11-29-license-contract-l1.1.md)、[specs/zh-archive/2026-11-29-license-contract-l1.1.md](../specs/zh-archive/2026-11-29-license-contract-l1.1.md)：
  - **正典文件名统一为 `licenses.json`**（`right*.json` 严格归 Einfacht 源仓）；
  - **`schema == "l1.1"` 唯一严格结构**：必填 `name`、`version`、SPDX 字符串 `license`、`https://` `licenseUrl`、显式安全相对路径 `localLicense`（绝不省略默认），copyleft 必填 `https://` `source` 字符串，可选 `copyright` 与 `components` 对象映射；
  - **L1–L7**：隔离校验历史显式 `l1.0` 文件路径，`--base DIR` 严格要求 `DIR/licenses.json` 且禁止出现 `rights.json`；组件同时声明 `copyright` 与非根 `localLicense` 时对盘互证。
- 校验器：[tools/check-license-l1.py](../tools/check-license-l1.py)（L1–L7，`--selftest` 全绿）。

**Settling:** `python3 tools/check-license-l1.py --selftest` -- rc=0 => 严格零静默降级 l1.1 校验器自证全绿；rc!=0 => 自证未通过

## 关联

- [specs/2026-11-29-license-contract-l1.1.md](../specs/2026-11-29-license-contract-l1.1.md)
- [specs/2026-11-24-license-contract-l1.0.md](../specs/2026-11-24-license-contract-l1.0.md)
- [tools/check-license-l1.py](../tools/check-license-l1.py)
- [questions/07-release-contract-v1.2.md](./07-release-contract-v1.2.md)
