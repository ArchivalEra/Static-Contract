# 许可与权利分发契约 l1.1（中文存档）

> **状态**：**试点 / 正典候选**（2026-11-29），清单 **`schema: "l1.1"`**（100% 向后兼容 `"l1.0"`）。
> 实现：`tools/check-license-l1.py`（不变量 L1–L7，fail-closed，零联网）。
> **校验器自证通过后才算落地**（`python3 tools/check-license-l1.py --selftest`）。
>
> **与 l1.0 / v1.1 的关系**：
> - [`2026-11-24-license-contract-l1.0.md`](../2026-11-24-license-contract-l1.0.md)（`schema: "l1.0"`）继续合法有效，并被 `tools/check-license-l1.py` 原生接受。
> - `l1.1` 吸收 `S26-1_202609`（`licenses.json` + `right-dist.json` + 锁文件对账）实测精细化成果：补齐发行物 `name` / `version`、可选根级 `copyright`、`third_party[].version`，以及 `third_party[].copyright` 与随包 `notice` 原文互证。

---

## 0. 一句话

> **`l1.1` 的 `rights.json` 在 `l1.0` 基础上补齐发行身份（`name`、`version`、可选 `copyright`）与依赖可追溯性（`third_party[].version`、`third_party[].copyright` 并对盘核验 `notice` 原文），同时保持对 `l1.0` 的完全向后兼容。**

---

## 1. 新增不变量（L6–L7，在 L1–L5 基础上扩展）

- **L1–L5**：与 `l1.0` 完全一致，L1 接受 `schema ∈ {"l1.0", "l1.1"}`。
- **L6（包身份与版本）**：
  - `schema == "l1.1"` 时，根级 `name`（非空去空白字符串）与 `version`（非空无空白字符串）必填；可选根级 `copyright` 若存在须为非空字符串。
  - `schema == "l1.0"` 时上述字段仍可选；若填写则按同口径校验形状。
- **L7（第三方版本与版权文本互证）**：
  - `third_party[i].version` 若存在须为非空无空白字符串；`third_party[i].copyright` 若存在须为非空字符串。
  - 在 `--base DIR` 对盘校验时，只要 `third_party[i]` 同时声明了 `copyright` 与 `notice`，该 `notice` 文件文本中必须原样包含 `copyright` 子串（对应 S26 `contains_from` / `adapters.test.mjs` 互证）。
- **跨文件锁文件对齐归通用闸门**：`version` 与 `package.json` / `package-lock.json` / `Cargo.lock` 的跨文件一致性继续交由仓内 `check_right.py`（`equals_from`）负责，不硬编码进 `check-license-l1.py`。

---

## 2. 复跑命令

```bash
python3 tools/check-license-l1.py --selftest
python3 tools/check-license-l1.py path/to/dist/rights.json --base path/to/dist
```
