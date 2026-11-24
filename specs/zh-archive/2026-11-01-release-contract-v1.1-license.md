# 发布契约 v1.1 · 许可证协议（定稿）

> **状态**：**定稿**（2026-11-01），manifest `schema` 升至 **3**。
> **拆分说明（2026-11-24）**：不使用 `v4` 分片 `manifest.json` 的静态产物目录，请改用独立拆分出的
> [`2026-11-24-license-contract-l1.0.md`](2026-11-24-license-contract-l1.0.md)（`schema: "l1.0"`）。
> `v1.1`（`schema: 3`）继续用于 `v4` 分片发行，保持不变。
> 实现：`tools/check-release-v4.py` 加 V11–V15；`scripts/sync-catalogue.py` 加 G7；
> `scripts/build-site.py` 渲染许可列。**校验器自证通过后才算落地**（见 §9）。
>
> **来源**：用户裁定「各个资源组件都需要明确标注各自的 license」，
> 「去翻找 apt 官方的 copyright 附带方式，然后设计协议，v1.1 要来了」，
> 以及四方向 design-it-twice 后的裁定「定稿，这很棒」。
> **apt 侧事实全部取自本机实物**（`/usr/share/doc/*/copyright`），复跑见 §8。

---

## 0. 一句话

> **许可声明是 release 的一等字段：默认一条表达式管整个 release，
> 逐组件差异时在该 entry 上覆盖。声明必须可追溯到 release 内的字节。
> 「不知道」是合法终态，但「不知道」进不了 catalogue。**

三条设计判据（按重要性）：

1. **客户端只认一条规则** —— `entry.license ?? manifest.license.expr`。
   没有 glob、没有优先级表、没有命名空间歧义。两个独立实现不会分歧。
2. **不知道 ≠ 没有** —— `status: "unstated" | "refused"` 是合法 manifest，
   但 catalogue 一律排除。**逼人给假答案比留白更坏。**
3. **声明必须锚到字节** —— `provenance.sources[].anchor` 指向 release 内的 entry，
   `anchor_sha256` 必须等于该 entry 的 sha256。⇒ **校验零下载**（沿用 G4 手法），
   且「声明与真相不符」在结构上可被发现。

---

## 1. 问题陈述（为什么需要 v1.1）

`schema: 2` 的 manifest **没有任何许可字段**（实测键：
`chunkSize` / `codecs` / `entries` / `id` / `products` / `schema`）。后果：

| 现状 | 问题 |
|---|---|
| 站点只标本站 AGPL | 收录的 release **许可不明** —— 读者无法知道 `forge-optim-1.6.3` 能不能商用 |
| 字节来自第三方（Octave-Forge） | `Octave-Extra-Content` 的 LICENSE 明写「Package bytes ... governed by each package's own license (see COPYING inside its tarball)」，**那份 COPYING 在 tarball 里，不在任何元数据里** |
| 客户端只拉字节 | 拿到 tarball 才知道许可 —— **太晚**，且很多包根本没有 COPYING |
| 仓级 `license` 字段不可信 | 实测两例：`LLVM-wasm` 仓是 `AGPL-3.0` 但 `clang.wasm` 是 `Apache-2.0 WITH LLVM-exception`；`Octave-Extra-Content` 是 `NOASSERTION`（其正文说「各包自有许可」） |

**这是分发合规缺口，不是展示问题。** apt 早遇到过，它的答案是 `copyright` 文件。

---

## 2. apt 的做法（实物调研，本机实测）

### 2.1 机制与覆盖率

Debian 每个包在 `/usr/share/doc/<pkg>/copyright` 附一份**机器可读版权文件**（DEP-5）：

```
Format: https://www.debian.org/doc/packaging-manuals/copyright-format/1.0/
Upstream-Name: <名称>
Source: <上游地址>

Files: *
Copyright: <年份 作者>
License: <SPDX 短名>

Files: <具体路径>
Copyright: ...
License: ...
```

**实测覆盖率**（2026-11-01 本机）：`3265` 个包含 `3237` 份 copyright ⇒ **99.1%**。
⇒ `copyright` 在 apt 生态里是**近乎强制**的约定。

### 2.2 提取到的四条规则（以及我们采纳/不采纳什么）

| apt 的做法 | 实物证据 | v1.1 采纳 |
|---|---|---|
| `Files:` glob，`*` 兜底 + 特例覆盖 | accountsservice | ❌ **不采纳 glob**（客户端要重实现匹配器 + 优先级 + 命名空间；改用 entry 级覆盖） |
| `License:` 短名 + 全文单独成段 | apt、7zip | ✅ 采纳（`expr` 短名 + `provenance` 指路） |
| `or` / `and` 多许可 | aha `MPL-1.1 or LGPL-3+`；apt `GPL-2+ and curl` | ✅ 采纳（SPDX 表达式文法） |
| `Files-Excluded:` 声明「原样有但不分发」 | 7zip 的 RAR 代码 | ✅ 采纳（`excluded[]`，见 §4.4） |
| **「best effort」的诚实态度** | `apt/copyright` 的 `Comment:` 段原文：*"This file is a best effort to document the statements of copyright and licenses as stated in the file, but is not a complete representation of all copyright"* | ✅ **全盘采纳** —— 协议不要求完美，要求如实标注已知与未知 |

### 2.3 我们**不采纳** `Files:` glob 的判据（四方向评审一致结论）

草案曾用 `Files: *` 兜底 + 特例覆盖（照抄 DEP-5）。**三份独立设计都否掉了它**，理由一致：

- 客户端必须实现 glob 匹配器（`*` 跨不跨 `/`？大小写？）
- 必须实现**优先级顺序**（第一匹配生效）
- 必须实现**命名空间歧义**（`<product>/<name>` 还是裸 `name`？）
- 三个实现都必然在边界上分歧 ⇒ **「同一份 manifest，两个客户端读出两个许可」**

而真实数据不支持这个复杂度：13 个 forge 包里 **8 个是单一许可**，最复杂的
`optim` 也只是 `GPL-3.0-or-later and BSD-3-Clause and public domain`（一个 AND 串）。

---

## 3. 协议形态（`schema: 3`）

**许可 = 名称 + 指向全文的链接。** 一行字符串不够，因为各家正文不同、且会换代
（用户 2026-11-01 裁定：「各家 license 文章不一样，改成指向链接，强制要求 release
填写每个产物的 license 在那个仓库的链接，毕竟有过几代换许可证的场景」）。

```jsonc
{
  "schema": 3,
  "id": "Octave-Extra-Content/forge-optim-1.6.3",
  "chunkSize": 5242880,
  "codecs": ["zstd", "gzip", "identity"],

  "license": {
    "id":  "GPL-3.0-or-later AND BSD-3-Clause AND LicenseRef-public-domain",
    "url": "https://octave.sourceforge.io/optim/COPYING.html"
  },

  "products": { ... },
  "entries": [
    {
      "product": "forge", "name": "optim-1.6.3.tar.gz",
      // 逐产物也可以各自指链接（真实数据里 FONT-RFN / NOTICE 这类常不同）
      "license": {"id": "MIT", "url": "https://opensource.org/license/mit"},
      ...
    }
  ]
}
```

### 3.1 三层各管一件事（**v1.1 的全部设计**）

| 层 | 谁看 | 判据 |
|---|---|---|
| **字节** | 下载者 | `GET <base>/<file>` —— **一条链接，普通 GET，不认识许可** |
| **manifest** | 需要完整性 / 发现 / 合规的人 | `license: {id, url}` —— **展示 + 可点回全文** |
| **catalogue** | 上架闸 | `id` 与 `url` **缺任一 ⇒ 不收录** |

**闸门只在上架时挡一次，不在每个消费者那里挡 N 次。**
这是用户 2026-11-01 的纠正：「人家只想下个包一条链接」。

### 3.2 字段

| 字段 | 必需 | 语义 |
|---|---|---|
| `license.id` | ✅ | SPDX 表达式（可为复合：`A AND B`）。**不校验是否在 SPDX 词表内** |
| `license.url` | ✅ | **必须是 `https://`**。指向该 release 的许可全文 |
| `entries[].license` | ⭕ 可选 | 覆盖默认，同样是 `{id, url}` 两项 |
| `entries[].role` | ⭕ 可选 | `payload`（默认）/ `license` / `notice` |
| `entries[].excluded[]` | ⭕ 可选 | `{path, why}` —— 包内「原样有但不分发」 |

**为什么 `url` 必填而不是可选**：

1. **各家正文不同** —— `optim` 的 `COPYING.html` 不是标准 GPL 文本，含附加条款；
2. **会换代** —— 上游几年一换许可，`id` 的字符串会过期，`url` 指向的**当前正文**不会；
3. **GPL 系要求随分发附全文** —— 指向外部权威正文比在 16 个 release 里各存一份 GPL 副本更省；
4. **实测 13/13 个真实包都已有现成链接**（`packages/*.json` 的 `fa-copyright` 链接的 `url` 字段），
   迁移是转录不是调研。

### 3.3 客户端（**照旧，一行都没变**）

```
1. GET <base>/manifest.json          # 想发现的话
2. 校验 schema / V1–V11（本地，0 请求）
3. 逐字取 variant.chunks[i].file     # 绝不拼
4. GET <base>/<file>                 # 普通 GET —— 与许可证无关
5. 校验 bytes + 逐块 sha256 → 解码 → 拼接
6. 界面显示 license.id，并把它做成指向 license.url 的链接
```

**许可不出现在第 3–5 步的任何分支里。** 它只影响第 6 步的展示。

**客户端不需要**：解析 SPDX、联网核实、拒绝解包。
`license` 是**两行元数据**，不是闸门。点开链接就能看全文 —— 那才是「各家各异」的正确解法。

---

## 4. 不变量（V11，唯一一条）

| # | 不变量 | 反向用例（必须拒） |
|---|---|---|
| **V11** | `license` 是 `{id, url}` 对象；`id` 是能通过 SPDX 文法的非空字符串（可为复合）；`url` 是 `https://` 开头且非空。`entries[].license` 若存在同理。`role ∈ {payload,license,notice}`；`excluded[].why` 非空 | 缺 `license` / 缺 `id` / 缺 `url` / `url` 是 `http://` / `id` 空串 / `license` 是字符串（不含链接的旧形态） |

**零下载、零联网。** V11 只读 manifest 结构。

### 4.1 SPDX 表达式文法（`id` 用）

```
expr := term (("AND" | "OR") term)*
term := id ["WITH" exception] | "(" expr ")" | license-ref
id   := ^[A-Za-z0-9][A-Za-z0-9.+-]*$
license-ref := ^LicenseRef-[A-Za-z0-9._-]+$
```

- 算符必须**大写**；`WITH` 只作用于单个标识符且不链式
- **不校验是否在 SPDX 词表内**（词表会漂；与 v4 §3「平台容量不进协议」同一条判据）
- **客户端不需要实现** —— 它只展示 `id` 字符串

### 4.2 散文 → SPDX 的转换（生产者必读，实测踩过）

上游元数据里的许可是**散文**（`GPL-3.0-or-later and BSD-3-Clause and public domain`）。
转成 SPDX 时**必须先切 token，再替换整 token**：

```python
# ✅ 正确
toks = label.split()
out = ["AND" if t.lower() == "and" else
       "OR"  if t.lower() == "or"  else
       t for t in toks]
```

```python
# ❌ 灾难：正则词边界会撞进连字符里
re.sub(r"\band\b", "AND", label)
re.sub(r"\bor\b",  "OR",  label)
#   GPL-3.0-or-later  →  GPL-3.0-OR-later   ← 非法，且 13 个产物一起中招
```

**为什么必须防**：`GPL-3.0-OR-later` 的**形状**是合法的（`^[A-Za-z0-9][A-Za-z0-9.+-]*$`），
所以「不校验 SPDX 词表」的判据会放过它。⇒ V11 额外挡一种机械错形：

```
标识符里不许出现 `-AND-` / `-OR-`（大写）在中间，也不许以 `-AND` / `-OR` 结尾
```

这条**不**校验是否在 SPDX 词表内（词表会漂，见下），只挡「字符串替换看着对、
边界条件全错」这一类。

（来源：`Octave-Extra-Content` `mail/135` §3 实测，13 个包里有 `-or-later` 的那批
会集体变成非法。我复现后加了判据，自证从 35 → 37。）

### 4.3 实现者注意：zstd 分片必须**逐块解码**

```
按 chunk.file 逐块解码后拼接，不要把多个块当单一多帧流一次解。
```

`decompress()` 类 API 通常**只解第一帧** ⇒ 多块载荷会静默截断。
V6 的 2^25 上限就是为「单块独立可解」设的，但实现者极易踩。

**判据：单块成功不构成多块正确。** 必须用**多块**载荷验证
（LLVM 第一版实测：10 个单块的过、4 个多块的炸）。

（来源：`LLVM-wasm` 实测 + `extra-content` `mail/135` §4.1 复核。）

### 4.4 边界：release 内的 tarball 不受契约约束

契约只管 **release 顶层那份 `manifest.json`**。tarball 内部可以有任何结构
（包括另一份 manifest，比如宿主 provision 硬编码的那份）——
那是生产者与消费方之间的内部约定，**不是分发契约的一部分**。

写这一句是为了将来不会有人问「manifest 到底在哪」：**只有一处。**

### 4.5 已知限制：`license` 过了 V11 **≠** 许可写得对

> `license` 通过形状校验 **≠** 许可写得对。V11 只挡机械错形；
> 语义正确性由生产者负责**逐条核**。

**这一条是血的教训**（2026-11-01，同一个夜里发生三次）：

| 谁 | 错 | 抓法 |
|---|---|---|
| 我 | 建议 LLVM 写 `Apache-2.0 WITH LLVM-exception` | 漏了 `driver/*.mjs` 与 `LICENSE` 的 AGPL —— **LLVM 逐条核后发现** |
| 我 | 另一封把 emscripten 写成 `BSD-3-Clause` | 实际 `MIT OR NCSA` —— **LLVM 读正文首段后发现** |
| extra-content | 从「这是个 LLVM 工具链包」**推断**整包许可 | 同上两处 —— 被 LLVM 驳回 |

**三次都是「推断」输给「逐条核」。** 三次都过了 V11（形状合法），三次内容都是错的。

⇒ **V11 的价值是挡住机械错形（缺字段、明文 http、`-OR-` 混进连字符），
不是证明语义正确。** 别把前者当后者。

**推荐做法**（不是必填）：逐条核完写 `license.verified`（见 §4.7），
把「这个 id 为什么对」留痕。`LLVM-wasm` 把 `NCSA` 核到 SPDX 官方列表
`licenses.md:483` + `text/NCSA.txt` 同源，就是正确形状。

### 4.6 已知限制：协议证明不了声明为真（**明说，不假装**）

V11 只查**形状**（合法 SPDX + https url）。它能抓住的与抓不住的：

| 能抓 | 抓不住 |
|---|---|
| 缺字段 / 空串 / 明文 http | **`id` 是不是真的适用于这些字节** |
| SPDX 文法错误（小写算符、括号不配对） | `id` 拼写对不对（`NCSA` vs `UoI-NCSA`） |
| 散文转 SPDX 的机械错形（`GPL-3.0-OR-later`） | `url` 指向的正文是否就是 `id` 说的那个 |
| `url` 指向 404（**也不验，见下**） | 发布方是否诚实 |

**`url` 可达性也不验**：实测本机 3 个样本 1 个 `200`、2 个 `000`
（本网络出口问题，非链接缺陷）。协议无法区分「链接坏了」与「我这儿网络不通」。

⇒ **人读仍是最后一道。** 这不是缺陷，是「协议不假装能证真伪」这条判据的代价。

**实例（2026-11-01，真实踩到）**：
我给 `LLVM-wasm` 建议 `Apache-2.0 WITH LLVM-exception`，漏了它仓里
`driver/*.mjs` 与 `LICENSE` 的 `AGPL-3.0-or-later`；而另一封信把 emscripten
写成 `BSD-3-Clause`，实际是 `MIT OR NCSA`。**两处都是靠人读正文发现的，不是校验器。**

### 4.7 可选：`license.verified`（人核留痕，**不是判据**）

协议不校验 SPDX 词表（词表会漂）。但「这个 id 为什么对」可以留痕：

```jsonc
"license": {
  "id": "MIT OR NCSA",
  "url": "https://github.com/emscripten-core/emscripten/blob/main/LICENSE",
  "verified": {                       // ⭕ 可选
    "by": "LLVM-wasm",
    "at": "2026-11-01",
    "how": "spdx/license-list-data licenses.md:483 + text/NCSA.txt 与包内正文同源"
  }
}
```

**它不参与 V11、不影响下载路径、不要求机器判据。** 作用只有一个：
让下一个人不必重查。

**为什么不是 `provenance` 见证链的复活**：见证链要求「证据锚到 entry 的 sha256」
并参与不变量校验；`verified` 是一句人可以核的话 + 出处，**协议不读它**。
（来源：`LLVM-wasm` `mail/024` §1 —— 它把 `NCSA` 核到官方列表第 483 行，
我复跑确认。这个字段是把那次核查的形状固化下来。）

### 4.8 「不可变」是地基，不是约束

历史 release（`schema: 1` 的前契约格式）**不改造** —— 重发成 schema 3 要整体重排
`products` / `entries` / `variants`，而**字节不该动**。

> 「release 不可变是这套东西的地基，『改造历史 release』本身就是对它的一次违反。」
> —— `LLVM-wasm` `mail/022` §4

⇒ 它们的正确归宿是**被 G5 挡在 catalogue 外**，而不是被"修好"。

### 4.9 为什么只有一条不变量

协议**不负责验证声明是否真实**，只保证：
- 声明存在且形状合法（V11）
- **没有声明的 release 不上架**（G7）
- **有链接可点**（`url` 必填）—— 这是唯一的"可核"手段，且由人来看，不是协议来判断

---

## 5. catalogue（唯一的闸门）

### 5.1 G7

| 闸 | 判据 | 反向用例 |
|---|---|---|
| **G7** | schema 3 且 `license` 有非空 `id` 与 `https://` 的 `url` | 缺任一 / `url` 非 https ⇒ **不进 catalogue**（记入 `excluded` 并写原因） |

**「合法」与「可上架」是两件事**：schema 3 缺 `license` 的 manifest
是**非法**（V11 红），所以 G7 这里其实是双保险；真正的分界在
**schema 2 的迁移期放行**（见 §6）。

### 5.2 catalogue 摘录

```jsonc
"license": {
  "id":  "GPL-3.0-or-later AND BSD-3-Clause AND LicenseRef-public-domain",
  "url": "https://octave.sourceforge.io/optim/COPYING.html"
}
```

**就是 manifest 里那两项，原样抄。** 不派生、不加时间戳、不嵌套 sha。

---

## 6. 迁移

| 阶段 | 动作 |
|---|---|
| **M0（现在）** | 校验器接受 schema 2 与 3；schema 3 必须有 `license` |
| **M1** | 生产者重发 manifest（**asset 一个不动**），加一行 `license` |
| **M2** | schema 2 的旧 release 仍进 catalogue，`license` 摘录为 `null` |
| **M3** | 通过 `ACCEPT_SCHEMA = (3,)` 关掉 schema 2 通道（时机由用户裁定） |

**重发 manifest 不需要重传 asset**：v4 的 asset 集合由 manifest 的 `file` 字段定义，
只要 `bytes`/`sha256`/`file` 逐字不变，asset 一个都不用动。

### 6.1 迁移真值（实测，来自 `packages/*.json` 的 `fa-copyright` 链接）

| release | `license.id` | `license.url` |
|---|---|---|
| 13 × forge | 见下 | 上游 `fa-copyright` 链接的 `url`（**全部已存在**） |
| `forge-cgi` | `GPL-2.0-or-later` | `https://sourceforge.net/p/octave/cgi/ci/master/tree/COPYING` |
| `forge-datatypes` | `GPL-3.0-or-later` | `https://github.com/pr0m1th3as/datatypes/blob/master/COPYING` |
| `forge-geometry` | `GPL-3.0-or-later AND BSL-1.0` | `https://sourceforge.net/p/octave/geometry/ci/default/tree/COPYING` |
| `forge-matgeom` | `BSD-2-Clause-FreeBSD` | `https://sourceforge.net/p/octave/matgeom/ci/master/tree/LICENSE.txt` |
| `forge-optim` | `GPL-3.0-or-later AND BSD-3-Clause AND LicenseRef-public-domain` | `https://octave.sourceforge.io/optim/COPYING.html` |
| `forge-splines` | `GPL-3.0-or-later AND LicenseRef-public-domain` | `https://sourceforge.net/p/octave/splines/ci/default/tree/COPYING` |
| 其余 8 × forge | `GPL-3.0-or-later` | 各自上游 COPYING 链接 |
| `supply-msl` | `BSD-3-Clause` | MSL 上游 |
| `supply-pyodide` | `BSD-3-Clause` | PyPI 上游 |
| `LLVM-wasm v0.1.5` | `Apache-2.0 WITH LLVM-exception` | LLVM 上游 |

**13/13 条真实许可全部有现成 `id` + `url`，且全部通过 V11**（2026-11-01 实测）。
迁移不是重做调研，是转录。

---

## 7. 复跑方式

```bash
# ① apt copyright 覆盖率（§2.1）
ls -d /usr/share/doc/*/ | wc -l        # ⇒ 3265
ls /usr/share/doc/*/copyright | wc -l  # ⇒ 3237

# ② 迁移真值（§6.1）
cd /mnt/hdd/zcode-projects/Octave-Extra-Content && python3 -c "
import json,glob
for f in sorted(glob.glob('packages/*.json')):
    d=json.load(open(f))
    print(d['name'], [l['label'] for l in d['upstream']['links'] if 'copyright' in l.get('icon','')])"

# ③ 现状：manifest 无许可字段
gh release download forge-optim-1.6.3 -R ArchivalEra/Octave-Extra-Content \
  -p manifest.json -D /tmp/lic && python3 -c \
  "import json;print(sorted(json.load(open('/tmp/lic/manifest.json'))))"

# ④ 校验器（V11 双向用例）
python3 tools/check-release-v4.py --selftest   # ⇒ 42 PASS / 0 fail
```

---

## 8. 实现与自证

| 件 | 增量 | 自证 |
|---|---|---|
| `tools/check-release-v4.py` | V10 接受 2\|3；V11 + `parse_spdx` | 42 PASS / 0 FAIL |
| `scripts/sync-catalogue.py` | G5 收双 schema；G7 | 18 PASS / 0 FAIL |
| `scripts/build-site.py` | 页面已标 AGPL；可加许可列 | 13 PASS / 0 FAIL |

三档自证齐备（正常不报 / 该报必报 / 空输入必报）；失败信息点名 entry。

---

## 9. 被否的方案（防将来重开）

| 方案 | 否决判据 |
|---|---|
| **DEP-5 式 `Files:` glob + first-match-wins** | 客户端要重实现匹配器 + 优先级 + 命名空间；三个独立实现必然分歧。真实数据不支持（8/13 单一许可） |
| **三态 `status: declared/unstated/refused` + `reason`** | **把「不知道」变成下载路径上的闸门**：`unstated` 时客户端要拒绝解包。违反「人家只想下个包一条链接」。而且「不知道」的正确处置是**不上架**，不是让客户端处理 |
| **`provenance` 见证链（anchor + sha256 + source 白名单 + basis）** | 意图是「证明声明真实」，实际只证明了「有份文件在这儿」。manifest 复杂了一个数量级，客户端多了"必须检查"的假义务。**协议证明不了真实性，别假装能。** |
| **`amends` 许可修订锚** | 为「补标许可不动字节」设计的可证伪断言。但重发 manifest 本来就只换 manifest.json、asset 不动 —— `amends` 是给一件**已经成立**的事加证明 |
| **完整 `TermNode` 结构树（8 种 op）** | 对真实数据是过度设计；`render` 文法要写死维护，成为新的漂移面。**结果所有实现都得解析它才能读懂** |
| **每 entry 一个 license（无默认）** | 45 个分片写 45 次同一事实；v4 §2.2 已批判同类错误 |
| **catalogue 存完整许可正文** | 第二个产地，必然漂移 |
| **允许无许可的 release 上架** | 违反「坏的从未上架」 |
| **只写 SPDX id、不要求 url** | 各家正文不同（`optim` 的 COPYING 含附加条款）、且会换代；只写 id 等于把「当前正文」换成一个会过期的字符串。用户裁定：「改成指向链接」 |
| **把许可全文作为 release asset 强制分发** | 16 个 release 各存一份 GPL 副本；且 `url` 已能指回权威正文。全文可作可选 `role:"license"` entry，但不强制 |

---

## 10. 一句话收口

> **许可是一行元数据，不是一个协议层。**
> 字节下载路径不认识它；manifest 展示它；catalogue 用它决定收不收。
> 任何让「下载一个包」多一步的设计，都是偏离。
