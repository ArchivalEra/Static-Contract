# 悬案 08：吸收 S26 实测精细化升级证书契约 `l1.1`（向后兼容 `l1.0`）

**Status:** ready-for-human

**Raised:** 2026-11-29（响应用户对 `S26-1_202609/licenses.json` 与 `l1.0` 差距的复核裁定）

## 背景与问题

[`2026-11-24-license-contract-l1.0.md`](../specs/2026-11-24-license-contract-l1.0.md) 落地后，在 `S26-1_202609`（`licenses.json` + `right.json` + `站点/right-dist.json` + `adapters.test.mjs`）的真实站点实践中暴露出 `l1.0` 缺少的三项关键精细化约束：

1. **发行物自身身份与版本缺失**：`l1.0` 的 `rights.json` 仅有 `schema` / `license` / `source` / `third_party`，没有包/站点的 `name` 与 `version`（S26 通过 `right.json` 将 `licenses.json` 的 `version` 与 `package.json` 双向锁死）。
2. **第三方依赖版本号缺失**：`l1.0` 的 `third_party[]` 只有 `name` / `license` / `notice`，没有 `version`（S26 要求 `katex`、`marked`、`js-yaml` 的 `version` 与 `package-lock.json` 精确对齐）。
3. **版权声明与随包文本互证缺失**：`l1.0` 的 L5 只检查随包 `LICENSE` / `notice` 非空，未登记 `copyright` 也未核对 `notice` 原文是否真实包含声明的 `copyright` 字符串（S26 通过 `right-dist.json` `notices[].contains_from` 与 `adapters.test.mjs` 强制互证）。

## 升级与兼容方案（`l1.1` 兼容 `l1.0`）

- 新增正典候选规范 [specs/2026-11-29-license-contract-l1.1.md](../specs/2026-11-29-license-contract-l1.1.md)（`schema: "l1.1"`），在保留 `l1.0` L1–L5 全部约束的前提下新增：
  - **L6（包身份与版本）**：`schema == "l1.1"` 时要求非空 `name` 与 `version`（不含空白），支持可选根级 `copyright`；`schema == "l1.0"` 保持全量向后兼容（若填则校验形状，不填不拒）。
  - **L7（第三方版本与版权文本互证）**：支持 `third_party[].version`（非空无空白）与 `third_party[].copyright`（非空字符串）；在 `--base DIR` 校验且同时存在 `copyright` 与 `notice` 时，核验 `notice` 文件文本确实包含该 `copyright` 子串。
- 升级 [tools/check-license-l1.py](../tools/check-license-l1.py) 同时接受 `"l1.0"` 与 `"l1.1"`（L1–L7，`--selftest` 全绿），随后由 `v1.2` 引用 `l1.1` 并兼容 `l1.0`。

**Settling:** `python3 tools/check-license-l1.py --selftest` -- rc=0 => l1.1（兼容 l1.0）契约规范与 L1-L7 校验器自证全绿，待用户确认定稿后转为 resolved；rc!=0 => 契约校验自证未通过

## 关联

- [specs/2026-11-29-license-contract-l1.1.md](../specs/2026-11-29-license-contract-l1.1.md)
- [specs/2026-11-24-license-contract-l1.0.md](../specs/2026-11-24-license-contract-l1.0.md)
- [tools/check-license-l1.py](../tools/check-license-l1.py)
- [questions/07-release-contract-v1.2.md](./07-release-contract-v1.2.md)
