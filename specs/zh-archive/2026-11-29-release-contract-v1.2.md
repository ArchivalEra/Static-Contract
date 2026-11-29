# 发布契约 v1.2 · 无分片标准单文件发布（中文存档）

> **状态**：**试点 / 正典候选**（2026-11-29）。
> 实现：`tools/check-release-v1.2.py`（不变量 R1–R6，严格复用 `l1.1` L1–L7，fail-closed，零联网，**禁止静默降级**）。
> **校验器自证通过后才算落地**（`python3 tools/check-release-v1.2.py --selftest`）。
>
> **与 v4 / v1.1 / l1.1 / Einfacht 的边界**：
> - `v4` / `v1.1`（`schema: 2/3`）继续作为分片发行的权威规范，保持不变。
> - `v1.2` 严格要求 [`2026-11-29-license-contract-l1.1.md`](../2026-11-29-license-contract-l1.1.md) 定义的 `schema: "l1.1"` `licenses.json` 与根 `LICENSE`，**绝不静默降级为 `"l1.0"` 或 `rights.json`**。
> - **严禁混入 Einfacht 产物**：`right.json` / `right-dist.json` / `rights.json` 出现在 release 中直接拒收。

---

## 0. 一句话

> **一次 v1.2 发布 = 一个不可变 GitHub Release tag，内含扁平单文件产物、一份 `SHA256SUMS.txt`、根目录 `LICENSE`（及可选组件 notice）与严格 `schema: "l1.1"` `licenses.json`（禁止向 `l1.0` 或 `right(s).json` 静默降级）；下载加速镜像由消费端自行适配并按 `SHA256SUMS.txt` 逐字节验真。**

---

## 1. 不变量摘要（R1–R6）

- **R1**：扁平普通文件且文件名满足 GitHub 安全白名单，长度 1..255，大小 > 0 字节，禁止子目录与符号链接。
- **R2**：`SHA256SUMS.txt` 存在、合法 UTF-8、每行匹配标准 `sha256sum` 格式、去重且不含自身。
- **R3**：目录内除 `SHA256SUMS.txt` 外的全部文件与 `SHA256SUMS.txt` 一一双射且实际 SHA-256 逐字节一致。
- **R4**：严禁出现 `rights.json`、`right.json`、`right-dist.json`；`licenses.json` 存在且严格通过 `require_schema="l1.1"` 的 `check-license-l1.py` L1–L7（拒收 `l1.0` 与缺省值），且 `licenses.json` 与全部 `localLicense` 文件均为扁平根资产并被 `SHA256SUMS.txt` 覆盖。
- **R5**：扣除元信息与证书文件后，至少剩余 1 个有效载荷产物。
- **R6**：全程零联网，零 `v4` 分片字段与 EdgeOne 反代耦合。

---

## 2. 复跑命令

```bash
python3 tools/check-release-v1.2.py --selftest
python3 tools/check-release-v1.2.py --base path/to/dist
```
