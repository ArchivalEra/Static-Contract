# 许可分发契约 l1.1（中文存档）

> **状态**：**试点 / 正典候选**（2026-11-29），唯一正典清单 **`licenses.json`**（`schema: "l1.1"`）。
> 实现：`tools/check-license-l1.py`（不变量 L1–L7，fail-closed，零联网，**禁止静默降级**）。
> **校验器自证通过后才算落地**（`python3 tools/check-license-l1.py --selftest`）。
>
> **边界与零降级原则**：
> - **源仓门禁 vs 分发清单彻底分离**：`right.json` / `right-dist.json` 仅为 Einfacht 源码门禁产物（`zreflect/check_right.py`），绝不进入 release 或 `dist/`；发行物根目录放 `LICENSE`，链接与声明统一进 `licenses.json`。
> - **禁止任何静默降级或方言混写**：`check-license-l1.py --base DIR` 严格只认 `DIR/licenses.json`（不回退 `rights.json`，存在 `rights.json` 直接报错）；`schema: "l1.1"` 严格采用 S26 平铺契约（必填显式 `localLicense` / `licenseUrl` / `license` 字符串 / `source` 字符串 / `components` 映射，拒收 `{id, url, file}` / `third_party` / `notice` 及缺失字段默认推测）。历史 `l1.0` 仅限显式传入 `l1.0` 文件路径时隔离校验。

---

## 0. 一句话

> **发行物与分发目录根放 `LICENSE` 代表项目许可，并配唯一一份严格遵守 S26 平铺结构的 `l1.1` `licenses.json`；禁止在 release 中混入 `right(s).json`，也禁止任何向 `l1.0` 或缺失字段的静默降级。**

---

## 1. 不变量摘要（L1–L7）

- **L1**：根为 JSON 对象且显式 `schema`；`l1.1` 拒收 `third_party`，`l1.0` 拒收 `l1.1` 字段；`--base DIR` 缺 `licenses.json` 或存在 `rights.json` 直接失败。
- **L2**：合法 SPDX 字符串 `license`、`https://` `licenseUrl` 与显式安全相对路径 `localLicense`（省略必拒）。
- **L3**：`AGPL*`/`GPL*`/`LGPL*` 必须提供 `https://` `source` 字符串（拒收 `sourceUrl` 或 `{url}` 对象）。
- **L4**：可选 `components` 对象映射（key 为 slug），每项须含显式非空 `name`、SPDX 字符串 `license`、可选 `https://` `licenseUrl` 与可选安全相对路径 `localLicense`。
- **L5**：在 `--base DIR` 对盘校验时，根 `localLicense` 与组件 `localLicense` 均须在 `DIR` 内存在且为非空普通文件（禁止符号链接逃逸）。
- **L6**：`schema == "l1.1"` 必填非空去空白 `name` 与无空白 `version`；可选 `copyright` 非空。
- **L7**：支持组件 `version`（无空白）与 `copyright`；在 `--base DIR` 下，凡第三方组件同时声明 `copyright` 与非根 `localLicense` 文件时，原文必须包含该 `copyright` 子串。

---

## 2. 复跑命令

```bash
python3 tools/check-license-l1.py --selftest
python3 tools/check-license-l1.py --base path/to/dist
python3 tools/check-license-l1.py path/to/dist/licenses.json --base path/to/dist
```
