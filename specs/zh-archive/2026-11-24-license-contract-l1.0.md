# 许可与权利分发契约 l1.0（中文存档）

> **状态**：**试点 / 正典候选**（2026-11-24），独立清单 **`schema: "l1.0"`**。
> 实现：`tools/check-license-l1.py`（不变量 L1–L5，fail-closed，零联网）。
> **校验器自证通过后才算落地**（`python3 tools/check-license-l1.py --selftest`）。
>
> **与 v1.1 的关系**：[`2026-11-01-release-contract-v1.1-license.md`](2026-11-01-release-contract-v1.1-license.md)
> 继续作为 `v4` 分片发行（`schema: 3`）的权威规范，保持不变。
> `l1.0` 将与 `v4` 分片无关的「许可声明与随产物分发证书」协议独立拆分出来，
> 服务不使用 `v4` 分片 `manifest.json` 的静态目录树与站点部署。

---

## 0. 一句话

> **静态分发目录树在其根目录携带一份轻量的 `rights.json`，声明 SPDX 许可表达式、
> `https://` 全文链接，以及同目录树内随产物分发的本地证书全文文件。**

三条设计判据：

1. **与 v4 分片解耦** —— 静态站点构建产物（`dist/`、`deploy` 分支）没有 `chunkSize`、`codecs`、`products` 或 `variants`，`l1.0` 不要求任何分片字段。
2. **证书全文随产物同发（`license.file`）** —— 镜像与离线目录树必须在分发字节旁携带真实证书全文文件，而不仅是远端链接。
3. **零运行时闸门、零 glob** —— 继承 `v1.1` 边界：不做 DEP-5 `Files:` glob 匹配、校验时不联网、也不宣称语法校验能证明许可语义真实性。

---

## 1. 问题陈述（为什么拆出 l1.0）

`v1.1`（`schema: 3`）把 `license: {id, url}` 嵌在 `v4` 的 `manifest.json` 里。但静态站点与单目录树 Web/WASM 部署（如 `isui.ren-heart`、`isui.ren-Bahnhof`）直接分发构建目录，不走分片 GitHub Release：

- 硬套 `v1.1`（`schema: 3`）会逼迫静态站点伪造 `chunkSize`、`codecs`、`products`、`entries`；
- 仅依赖源代码根目录 `LICENSE` 时，部署管线把 `dist/` 推上 `deploy` 分支很容易漏掉 `LICENSE` 与源码入口；
- 在 `AGPL-3.0` 等 copyleft 协议下，在线前端与网络交互程序必须随构建目录分发许可全文与明确的 Corresponding Source 入口。

`l1.0` 把 `v1.1` 中可复用的权利声明核心抽成独立载体 `rights.json`，专门规范静态目录树的证书分发。

---

## 2. 载体与结构（`schema: "l1.0"`）

合规产物树在分发根目录放置 **`rights.json`** 与其引用的证书全文文件（通常为 `LICENSE`）：

```jsonc
{
  "schema": "l1.0",
  "license": {
    "id": "AGPL-3.0-only",
    "url": "https://www.gnu.org/licenses/agpl-3.0.html",
    "file": "LICENSE",
    "verified": {
      "by": "maintainer",
      "at": "2026-11-24",
      "how": "已核对根目录 LICENSE 全文及 Cargo.toml / package.json 声明"
    }
  },
  "source": {
    "url": "https://github.com/ArchivalEra/isui.ren-heart"
  },
  "third_party": [
    {
      "name": "preact",
      "license": {
        "id": "MIT",
        "url": "https://opensource.org/license/mit"
      },
      "notice": "THIRD_PARTY_LICENSES.txt"
    }
  ]
}
```

### 2.1 字段

| 字段 | 必填 | 含义 |
|---|---|---|
| `schema` | 是 | 固定字符串 `"l1.0"` |
| `license.id` | 是 | 非空且通过 `parse_spdx` 的 SPDX 表达式（可复合如 `A AND B`；不校验 SPDX 官方词表） |
| `license.url` | 是 | 必须以 `https://` 开头且含非空路径/主机，指向权威许可全文 |
| `license.file` | 是 | 指向随产物同发的本地证书全文的安全相对路径 |
| `license.verified` | 否 | 可选人工核对痕迹（`{by, at, how}`），同 `v1.1` §4.7；校验器不读取 |
| `source.url` | 条件必填 | 当 `license.id` 含 `AGPL` / `GPL` / `LGPL` 族标识符时必填且必须 `https://`；若任意许可填写了 `source`，则 `source.url` 必须 `https://` |
| `third_party` | 否 | 第三方组件声明数组（`{name, license: {id, url?}, notice?}`） |

---

## 3. 不变量（L1–L5）

| 编号 | 不变量 | 反例（必须拒） |
|---|---|---|
| **L1** | 根为 JSON 对象且 `schema == "l1.0"` | 非对象根（`[]`、`null`）、缺 `schema` 或版本不符 |
| **L2** | `license` 为 `{id, url, file}`；`id` 通过 `parse_spdx`（与 `v1.1` §4.1–4.2 同源含 `-AND-`/`-OR-` 守卫）；`url` 为合法 `https://`；`file` 为安全相对路径 | 缺 `license`、字符串 `license`、非法 SPDX（`MIT OR`、`GPL-3.0-OR-later`）、明文 `http://`、空 `https://`、越界 `file`（`../LICENSE`、`/etc/passwd`） |
| **L3** | Copyleft 许可（`AGPL*`/`GPL*`/`LGPL*`）要求 `source.url` 存在且 `https://`；任意 `source` 出现时 `source.url` 必须 `https://` | `AGPL-3.0-only` 缺 `source` 或 `source.url`、`http://` 源码链接 |
| **L4** | 可选 `third_party` 为对象数组，每项含非空 `name`、通过 `parse_spdx` 的 `license.id`、可选 `https://` `license.url`、可选安全相对路径 `notice` | 非数组 `third_party`、空 `name`、非法第三方 SPDX、`http://` 链接、越界 `notice` |
| **L5** | 指定 `--base DIR` 对盘校验时（零联网），`license.file` 与所有 `third_party[].notice` 必须严格解析到 `DIR` 内的非空普通文件（禁止符号链接越界） | `dist/` 缺 `LICENSE`、0 字节空文件、目录冒充文件、符号链接逃逸出 `DIR` |

---

## 4. 与 v1.1 及 Einfacht 的边界

1. **`v1.1` 保持不变**：`v4` 分片发行继续走 `schema: 3` 与 `tools/check-release-v4.py`（V1–V11）+ `scripts/sync-catalogue.py`（G1–G7）。
2. **跨文件一致性归通用闸门**：`Cargo.toml` / `package.json` / 根 `LICENSE` 与构建产物 `dist/LICENSE` / `dist/rights.json` 是否一致，由 Einfacht 的通用原语闸门（如 `check_right` 的 `declarations` + `copies`）负责，不写死进 `l1.0`。
3. **已知边界（如实声明）**：通过 L1–L5 仅证明声明格式合法与随包文件确实存在且非空，不证明 `url` 网络可达，也不证明发布者选对了法律意义上的许可证；人工审校仍是最终防线。

---

## 5. 否决的设计（防复辟）

| 设计 | 否决判据 |
|---|---|
| 静态站直接套用 `v1.1`（`schema: 3`） | 逼迫非分片站点伪造 `chunkSize`、`codecs`、`products`、`entries` |
| DEP-5 `Files:` glob + 优先级表 | 迫使每个消费端重实现 glob 匹配与优先级，边缘必然分歧 |
| 把证书全文内嵌进 `rights.json` | 把几 KB 转义散文塞进 JSON，不如保留标准 `LICENSE` 文件 |
| 校验器联网探测 `license.url` / `source.url` | 破坏离线 CI 与内网镜像构建，把出口网络故障误报为协议红 |
| 把 `l1.0` schema 硬编码进 Einfacht 核心 | 让通用套件与单仓契约耦合，`zreflect/` 必须保持契约无关 |

---

## 6. 复跑命令

```bash
python3 tools/check-license-l1.py --selftest
python3 tools/check-license-l1.py path/to/dist/rights.json --base path/to/dist
```
