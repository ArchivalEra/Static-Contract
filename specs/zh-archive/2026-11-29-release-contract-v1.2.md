# 发布契约 v1.2 · 无分片标准单文件发布（中文存档）

> **状态**：**试点 / 正典候选**（2026-11-29）。
> 实现：`tools/check-release-v1.2.py`（不变量 R1–R6，复用 `l1.1`/`l1.0` L1–L7，fail-closed，零联网）。
> **校验器自证通过后才算落地**（`python3 tools/check-release-v1.2.py --selftest`）。
>
> **与 v4 / v1.1 / l1.0 / l1.1 的关系**：
> - [`2026-10-30-release-contract-v4.md`](../2026-10-30-release-contract-v4.md)（`schema: 2`）与 [`2026-11-01-release-contract-v1.1-license.md`](../2026-11-01-release-contract-v1.1-license.md)（`schema: 3`）继续作为分片发行的权威规范，保持不变。
> - [`2026-11-29-license-contract-l1.1.md`](../2026-11-29-license-contract-l1.1.md)（`schema: "l1.1"`，向后兼容 [`2026-11-24-license-contract-l1.0.md`](../2026-11-24-license-contract-l1.0.md) `schema: "l1.0"`）定义的独立许可、版本与证书协议（`rights.json`）被 `v1.2` 直接复用。

---

## 0. 一句话

> **一次 v1.2 发布 = 一个不可变 GitHub Release tag，内含扁平单文件产物、一份 `SHA256SUMS.txt`、以及一份 `l1.1`（或向后兼容 `l1.0`）`rights.json` 与随包分发的 `LICENSE`（及可选第三方声明）；下载加速镜像由消费端自行适配，且任何镜像下载都必须按 `SHA256SUMS.txt` 逐字节验真。**

四条设计判据：

1. **零字节托管立身之本不变** —— Static-Contract 只维护契约、校验器与元数据，永不托管 release 字节，也不强绑自建反代。
2. **去分片、去 EdgeOne 耦合** —— 标准 GitHub Release 单包（`.tar.gz`、`.zip`、`.wasm`、`.a` 等）直接完整发布，不再要求 <=5 MiB 切分、多编码重压缩或分片 `manifest.json`。
3. **大陆加速下放消费端 + 本地验真** —— 消费端可对 GitHub Release 直链叠加镜像前缀（如 `ghproxy` 等）并保留直连回退，镜像仅作无信任传输通道，下载后必须用 `SHA256SUMS.txt` 校验 SHA-256。
4. **直接复用 `l1.1` 并兼容 `l1.0`（`rights.json`），绝不另起炉灶** —— 发行 `name`/`version`、SPDX 许可、copyleft `source.url`、`third_party[].version/copyright` 与随包证书文件检查完整复用 `l1.1`/`l1.0`（L1–L7）。

---

## 1. 不变量（R1–R6，fail-closed）

| 编号 | 不变量 | 反例（必须拒） |
|---|---|---|
| **R1** | **扁平且 GitHub 安全的资产名**：release 根目录内每个条目及 `SHA256SUMS.txt` 中的每个名字都必须是扁平普通文件（无子目录、无符号链接），符合 `^[A-Za-z0-9_-][A-Za-z0-9._-]*$`，无 `..`、不以 `.` 结尾、长度 1..255、大小 > 0 | 空格、`%`、括号、非 ASCII、前导/尾随点、`..`、子目录、符号链接、0 字节文件 |
| **R2** | **`SHA256SUMS.txt` 格式与唯一性**：存在且为非空 UTF-8 文本；每个非空行匹配 `^([0-9a-f]{64}) (?:\*| )(\S+)$`；至少 1 条；文件名唯一且不得包含 `SHA256SUMS.txt` 自身 | 缺失或空文件、大写/短摘要、非法分隔符、重名、列出 `SHA256SUMS.txt` 自身 |
| **R3** | **全量覆盖与落盘 SHA-256 逐字节一致**：目录内文件集合减去 `SHA256SUMS.txt` 恰好等于 `SHA256SUMS.txt` 记录集合（零孤儿资产、零悬空记录），且每个文件实际 SHA-256 与记录一致 | 目录多出未登记文件、缺文件、字节被篡改或摘要不匹配 |
| **R4** | **`l1.1`/`l1.0` 合规与证书进摘要**：`rights.json` 存在且通过 `tools/check-license-l1.py` L1–L7（`schema` ∈ `{"l1.1", "l1.0"}`、`l1.1` 必填 `name`/`version`、合法 SPDX `license.id`、`https://` `license.url`、copyleft 必填 `https://` `source.url`、合法 `third_party[]` 与 `copyright` 原文互证、随包文件非空），且 `rights.json`、`license.file` 与所有 `third_party[].notice` 均为扁平根资产并被 `SHA256SUMS.txt` 覆盖 | 缺或非法 `rights.json`、`l1.1` 缺 `name`/`version`、copyleft 缺 `source.url`、缺 `LICENSE`、`copyright` 未在 `notice` 出现、证书文件未进 `SHA256SUMS.txt`、嵌套 `sub/LICENSE` 路径 |
| **R5** | **至少包含一个有效载荷资产**：扣除元信息/证书文件（`SHA256SUMS.txt`、`rights.json`、`license.file`、`third_party[].notice`）后，至少剩余 1 个载荷产物 | 只有证书和校验清单、没有实际产物的空发版 |
| **R6** | **无分片/反代耦合**：校验全程零联网，不要求 `chunkSize`、`codecs`、`manifest.json` 或 EdgeOne 反代域名 | 校验器联网或强求 v4 分片字段 |

---

## 2. 复跑命令

```bash
python3 tools/check-release-v1.2.py --selftest
python3 tools/check-release-v1.2.py --base path/to/dist
```
