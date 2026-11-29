#!/usr/bin/env python3
"""发布契约 v4 · manifest 校验器（V1–V10，fail-closed）

与 v3 校验器的区别：v4 的形状是 `products{}` + `entries[]`，
每条 entry 自足（不靠 blob 间接），所以不变量全部按 entry 重写。

用法:
  python3 tools/check-release-v4.py <manifest.json> [--base DIR]   # 校验（可对盘核对）
  python3 tools/check-release-v4.py --selftest                       # 三类用例自证
"""
import hashlib
import json
import os
import re
import sys

MAX_CHUNK_HARD = 2 ** 25
MAX_NAME_LEN = 255

# ★ 平台容量**不是协议的不变量**（2026-10-31 用户裁定：「gitcode 啥的就各不相同了，
#   反正协议无限就对了」）。协议对 entries / asset 数**没有上限**；各托管平台的上限
#   是分发方的事（GitHub 单 release 1000 个 asset，别家不同）。
#   ⇒ 校验器**不设** asset 额度判据。这里只保留这条说明，防止将来又有人把平台数写回契约。
NAME_RE = re.compile(r"[A-Za-z0-9_-][A-Za-z0-9._-]*")
HEX = set("0123456789abcdef")
EXIT_OK, EXIT_RED, EXIT_USAGE = 0, 1, 2


def name_ok(n):
    if not isinstance(n, str) or not n:
        return False, "空名字"
    if len(n) > MAX_NAME_LEN:
        return False, f"长度 {len(n)} > {MAX_NAME_LEN}"
    if not NAME_RE.fullmatch(n):
        return False, "不符合白名单"
    if ".." in n:
        return False, "含连续点"
    if n.endswith("."):
        return False, "以点结尾"
    return True, ""


def is_hex64(s):
    return isinstance(s, str) and len(s) == 64 and set(s) <= HEX


# ══ v1.1 许可证（V11，**一行字符串**）══════════════════════════════════════════
#
# 设计判据（用户 2026-11-01 纠正后的最终形态）：
#   「人家只想下个包一条链接」 —— 许可**不能**变成下载路径上的闸门。
#
#   字节层：GET <base>/<file>，普通 GET，**不认识许可**
#   manifest：`license` 是一行 SPDX 表达式字符串，**展示用**
#   catalogue：没有 `license` ⇒ 不收录（闸门只在上架时挡一次，不在每个消费者那里挡 N 次）
#
# ⇒ schema 3 的全部许可判据只有一条 V11，且**只查形状，不查语义、不联网、不联网**。
#   三态（declared/unstated/refused）、provenance 见证链、amends 修订锚 ——
#   全部**删掉**：它们把「一行元数据」变成了「一棵要遍历的树」，
#   偏离了「apt 的稳健 + HTTP 的简洁」里的后一半。

SPDX_TOKEN = re.compile(r"[A-Za-z0-9][A-Za-z0-9.+-]*$")
LICENSE_REF = re.compile(r"LicenseRef-[A-Za-z0-9._-]+$")
ROLES = ("payload", "license", "notice")
HTTPS_PREFIX = "https://"
TEST_GPL = "GPL-3.0-or-later"


def _tokenize_spdx(expr):
    if not isinstance(expr, str) or not expr.strip():
        return None
    # 首尾或冗余空白属于写法错误
    if expr != expr.strip() or "  " in expr or "\t" in expr or "\n" in expr:
        return None
    return re.findall(r"[()]|[^() ]+", expr) or None


def _valid_with(toks, idx):
    ops = ("(", ")", "AND", "OR", "WITH")
    if idx < 1 or idx + 1 >= len(toks):
        return False
    if toks[idx - 1] in ops or toks[idx + 1] in ops:
        return False
    return not (idx + 2 < len(toks) and toks[idx + 2] == "WITH")


def _valid_spdx_operand(tok):
    if tok.lower() in ("and", "or", "with"):
        return False
    if tok.startswith("LicenseRef-"):
        return bool(LICENSE_REF.match(tok))
    if not SPDX_TOKEN.match(tok):
        return False
    return not ("-AND-" in tok or "-OR-" in tok or tok.endswith(("-AND", "-OR")))


def _step_spdx(tok, toks, idx, depth, expect_operand):
    if tok == "(":
        return (depth + 1, True) if expect_operand else (None, False)
    if tok == ")":
        return (None, False) if (expect_operand or depth == 0) else (depth - 1, False)
    if tok in ("AND", "OR", "WITH"):
        if expect_operand or (tok == "WITH" and not _valid_with(toks, idx)):
            return None, False
        return depth, True
    if not expect_operand or not _valid_spdx_operand(tok):
        return None, False
    return depth, False


def parse_spdx(expr):
    """SPDX 表达式文法检查。返回 token 列表，非法返回 None。

    只验**合法性**（算符大写、括号配对、token 形状），不做语义求值。
    客户端**不需要**调用它 —— 它只把 `license` 当字符串展示。
    """
    toks = _tokenize_spdx(expr)
    if toks is None:
        return None

    depth = 0
    expect_operand = True
    for i, t in enumerate(toks):
        depth, expect_operand = _step_spdx(t, toks, i, depth, expect_operand)
        if depth is None:
            return None
    return toks if (depth == 0 and not expect_operand) else None


def _check_entry_licenses(man, ok, problems):
    ents = man.get("entries")
    for j, e in enumerate(ents if isinstance(ents, list) else []):
        if not isinstance(e, dict):
            continue
        tag = "[%s/%s] " % (e.get("product"), e.get("name"))
        if "license" in e:
            el = e["license"]
            ok("V11 %sentries[%d].license 是 {id,url}" % (tag, j),
               type(el).__name__, isinstance(el, dict))
            if isinstance(el, dict):
                eid, eurl = el.get("id"), el.get("url")
                ok("V11 %sentries[%d].license.id 非空字符串" % (tag, j),
                   repr(eid)[:30], isinstance(eid, str) and eid.strip() != "")
                ok("V11 %sentries[%d].license.url 是 https" % (tag, j),
                   repr(eurl)[:50], isinstance(eurl, str) and eurl.startswith(HTTPS_PREFIX),
                   "每个产物都要能点回它的许可全文")
        role = e.get("role", "payload")
        ok("V11 %srole ∈ {payload,license,notice}" % tag, repr(role), role in ROLES)
        exc = e.get("excluded")
        if exc is not None:
            ok("V11 %sexcluded 是数组" % tag, type(exc).__name__, isinstance(exc, list))
            for k, x in enumerate(exc if isinstance(exc, list) else []):
                if not isinstance(x, dict):
                    problems.append("V11 %sexcluded[%d] 不是对象" % (tag, k))
                    continue
                ok("V11 %sexcluded[%d].why 非空" % (tag, k), repr(x.get("why"))[:30],
                   isinstance(x.get("why"), str) and x["why"].strip() != "",
                   "「不分发」必须说明原因")


def _check_license(man, ok, problems):
    """V11：`license` 是 `{id, url}` —— **名称 + 指向许可全文的链接**。

    为什么不是一个字符串（用户 2026-11-01 裁定）：
        「各家 license 文章不一样，改成指向链接，强制要求 release 填写每个产物的
          license 在那个仓库的链接，毕竟有过几代换许可证的场景」

    判据：
      · `id` 是 SPDX 标识符形状（给人快速判读；**不校验是否在 SPDX 词表内**——词表会漂）
      · `url` 必须 `https://` 且非空（**全文的权威出处**；换许可证时这里会变）
      · 两者**都必填**：只有 id = 指向"标准文本"，但各家常有附加条款、改写过、
        或根本不在 SPDX 词表里；只有 url = 程序没法判读。

    **不查语义、不查来源、不联网、不读盘。** 只查形状。
    """
    lic = man.get("license")
    ok("V11 license 是 {id,url} 对象", type(lic).__name__, isinstance(lic, dict),
       "schema 3 的许可必须是 {id, url} —— 名称 + 全文链接")
    if not isinstance(lic, dict):
        if lic is None:
            problems.append("V11 缺 license（schema 3 必填）—— {id, url} 两项")
        return

    lid = lic.get("id")
    ok("V11 license.id 是字符串", type(lid).__name__, isinstance(lid, str))
    if isinstance(lid, str):
        ok("V11 license.id 非空", repr(lid)[:40], lid.strip() != "")
        ok("V11 license.id 是合法 SPDX 表达式", repr(lid)[:40],
           parse_spdx(lid.strip()) is not None,
           "形如 MIT / GPL-3.0-or-later / A AND B（不校验是否在 SPDX 词表内）")

    lu = lic.get("url")
    ok("V11 license.url 存在（必填）", repr(lu)[:60], lu is not None,
       "必须有指向许可全文的链接 —— 各家正文不同，且会随世代更换")
    if isinstance(lu, str):
        ok("V11 license.url 以 https:// 开头", repr(lu)[:60],
           lu.startswith(HTTPS_PREFIX), "明文 http 的许可声明不可信")
        ok("V11 license.url 非空路径", repr(lu)[:60], len(lu) > len(HTTPS_PREFIX))
    elif lu is not None:
        ok("V11 license.url 是字符串", type(lu).__name__, False)

    _check_entry_licenses(man, ok, problems)


def _check_header(man, ok, problems):
    schema = man.get("schema")
    ok("V10 schema ∈ {2,3}", str(schema), schema in (2, 3),
       "旧客户端必须 fail-loud，不许静默少一半")
    if schema == 3:
        _check_license(man, ok, problems)
    ok("V0 id 非空字符串", repr(man.get("id"))[:40],
       isinstance(man.get("id"), str) and man["id"] != "")

    cs = man.get("chunkSize")
    ok("V6 chunkSize 是正整数", str(cs), isinstance(cs, int) and cs > 0)
    if isinstance(cs, int) and cs > 0:
        ok("V6 chunkSize ≤ 2^25", f"{cs} vs {MAX_CHUNK_HARD}", cs <= MAX_CHUNK_HARD)

    codecs = man.get("codecs")
    ok("V9 codecs 是非空字符串数组", f"{type(codecs).__name__}",
       isinstance(codecs, list) and len(codecs) > 0
       and all(isinstance(c, str) and c for c in codecs))
    if isinstance(codecs, list) and codecs:
        ok("V4 codecs 末位是 identity", repr(codecs[-1]), codecs[-1] == "identity",
           "没有零依赖兜底 ⇒ 解不开就无路可走")
        ok("V9 codecs 无重复", repr(codecs), len(set(codecs)) == len(codecs))
    return cs, codecs


def _check_products(prods, ok, problems):
    for pid, p in prods.items():
        ok(f"V1 product id {pid!r} 过白名单", "", name_ok(pid)[0],
           "product id 会进文件名前缀")
        if isinstance(p, dict):
            ok(f"V0 product {pid} 有 form", repr(p.get("form")),
               isinstance(p.get("form"), str) and p["form"] != "")
    for pid, p in prods.items():
        if not isinstance(p, dict):
            continue
        has_src = "src" in p
        has_arch = bool(p.get("arch"))
        if has_src and p["src"] is not None:
            s = p["src"]
            ok(f"V8 {pid}.src 可解析", repr(s), s in prods, "src 悬空")
            ok(f"V8 {pid}.src 不自指", repr(s), s != pid)
            if has_arch:
                tgt = prods.get(s) if isinstance(s, str) else None
                ok(f"V8 {pid}.src 指向无 arch 的源码 product",
                   repr(tgt.get("arch") if isinstance(tgt, dict) else None),
                   isinstance(tgt, dict) and not tgt.get("arch"))
        if has_src and not has_arch and p["src"] is not None:
            problems.append(f"V8 无 arch 的 product {pid} 不许带 src")


def _check_variant_chunks(chs, codec, tag, ok, problems, all_files):
    added = 0
    ok(f"V5 {tag}/{codec} chunks 非空数组", f"{type(chs).__name__}",
       isinstance(chs, list) and len(chs) > 0)
    if not isinstance(chs, list) or not chs:
        return None, added
    parts = [c.get("part") for c in chs if isinstance(c, dict)]
    ok(f"V5 {tag}/{codec} part 恰是 0..N-1", f"N={len(chs)}", parts == list(range(len(chs))))
    for c in chs:
        if not isinstance(c, dict):
            continue
        fn = c.get("file")
        tok, why = name_ok(fn)
        ok(f"V1 {tag} file 过白名单", repr(fn)[:50], tok, why)
        ok(f"V7 {tag} chunk bytes 是正整数", str(c.get("bytes")),
           isinstance(c.get("bytes"), int) and c["bytes"] >= 0)
        ok(f"V7 {tag} chunk sha256 是 64hex", str(c.get("sha256"))[:8], is_hex64(c.get("sha256")))
        if isinstance(fn, str):
            if fn in all_files:
                problems.append(f"V2 file 名撞车 {fn!r}: {all_files[fn]} vs {tag}")
            all_files[fn] = tag
            added += 1
    return len(chs), added


def _verify_variant_disk(v, tag, base_dir, ok):
    codec = v.get("codec")
    bad = []
    for c in v["chunks"]:
        if not isinstance(c, dict):
            continue
        fp = os.path.join(base_dir, c.get("file", ""))
        try:
            with open(fp, "rb") as fh:
                b = fh.read()
        except OSError as ex:
            bad.append(f"缺件 {c.get('file')}: {ex}")
            continue
        if len(b) != c.get("bytes"):
            bad.append(f"{c.get('file')} 长度 {len(b)} != {c.get('bytes')}")
        elif hashlib.sha256(b).hexdigest() != c.get("sha256"):
            bad.append(f"{c.get('file')} sha 不符")
    ok(f"V7 {tag}/{codec} 盘上逐块 bytes+sha 一致",
       f"{len(v['chunks'])} 块" + (f"，坏 {len(bad)}" if bad else ""),
       not bad, "; ".join(bad[:3]))


def _check_entry_disk(vs, idv, e, tag, base_dir, ok, problems):
    for v in vs:
        if isinstance(v, dict) and isinstance(v.get("chunks"), list):
            _verify_variant_disk(v, tag, base_dir, ok)
    if idv and isinstance(idv.get("chunks"), list):
        try:
            buf = b"".join(open(os.path.join(base_dir, c["file"]), "rb").read()
                           for c in idv["chunks"])
            ok(f"V7 {tag} 盘上 identity 拼接 sha 一致",
               hashlib.sha256(buf).hexdigest()[:8],
               hashlib.sha256(buf).hexdigest() == e.get("sha256") and len(buf) == e.get("bytes"))
        except OSError as ex:
            problems.append(f"V7 {tag} 盘上缺件: {ex}")


def _check_entry_variants(vs, codecs, cs, e, tag, ok, problems, all_files):
    vcodecs = [v.get("codec") for v in vs if isinstance(v, dict)]
    ok(f"V4 {tag} variants 末位是 identity", repr(vcodecs[-1:]), vcodecs and vcodecs[-1] == "identity")
    ok(f"V4 {tag} 无重复 codec", repr(vcodecs), len(set(vcodecs)) == len(vcodecs))
    ok(f"V4 {tag} 每个 codec 都在 codecs[] 里声明",
       repr([c for c in vcodecs if c not in (codecs or [])]),
       all(c in (codecs or []) for c in vcodecs))

    counts, n_assets = [], 0
    for v in vs:
        if not isinstance(v, dict):
            continue
        cnt, added = _check_variant_chunks(v.get("chunks"), v.get("codec"), tag, ok, problems, all_files)
        if cnt is not None:
            counts.append(cnt)
        n_assets += added
    if counts:
        ok(f"V5 {tag} 所有 codec 块数一致", repr(counts), len(set(counts)) == 1)

    idv = next((v for v in vs if isinstance(v, dict) and v.get("codec") == "identity"), None)
    _check_identity_sizes(idv, cs, e, tag, ok)
    return idv, n_assets


def _check_identity_sizes(idv, cs, e, tag, ok):
    if not (idv and isinstance(idv.get("chunks"), list)):
        return
    chs0 = idv["chunks"]
    if chs0 and isinstance(cs, int) and cs > 0 and isinstance(e.get("bytes"), int):
        import math
        want = max(1, math.ceil(e["bytes"] / cs))
        ok(f"V6 {tag} 块数 == ceil(bytes/chunkSize)", f"{len(chs0)} vs {want}",
           len(chs0) == want, "chunkSize 声明与实际切块不一致（会撒谎）")
        full = [c.get("bytes") for c in chs0[:-1]]
        ok(f"V6 {tag} 除末块外每块 == chunkSize", f"{set(full)} vs {cs}",
           all(x == cs for x in full), "块大小与声明的 chunkSize 不符")
    tot = sum(c.get("bytes", 0) for c in chs0 if isinstance(c, dict))
    ok(f"V7 {tag} Σ(identity.chunks.bytes) == bytes", f"{tot} vs {e.get('bytes')}",
       tot == e.get("bytes"))


def _check_entry(i, e, prods, codecs, cs, seen_member, all_files, base_dir, ok, problems):
    if not isinstance(e, dict):
        problems.append(f"V0 entries[{i}] 不是对象")
        return 0
    pid, nm = e.get("product"), e.get("name")
    tag = f"[{pid}/{nm}]"
    ok(f"V5 {tag} product 可解析", repr(pid), pid in prods, "悬空 product")
    ok(f"V3 {tag} name 非空", repr(nm), isinstance(nm, str) and nm != "")

    key = (pid, nm)
    if key in seen_member:
        problems.append(f"V3 ({pid}, {nm}) 重复")
    seen_member[key] = i

    ok(f"V7 {tag} bytes 是正整数", str(e.get("bytes")),
       isinstance(e.get("bytes"), int) and e["bytes"] >= 0)
    ok(f"V7 {tag} sha256 是 64hex", str(e.get("sha256"))[:8], is_hex64(e.get("sha256")))

    vs = e.get("variants")
    ok(f"V4 {tag} variants 非空", f"{type(vs).__name__}", isinstance(vs, list) and len(vs) > 0)
    if not isinstance(vs, list) or not vs:
        return 0

    idv, n_assets = _check_entry_variants(vs, codecs, cs, e, tag, ok, problems, all_files)
    if base_dir:
        _check_entry_disk(vs, idv, e, tag, base_dir, ok, problems)
    return n_assets


def check(man, base_dir=None):
    """返回 (results, problems)。results = [(label, detail, ok)]"""
    results, problems = [], []

    def ok(label, detail, cond, why=None):
        results.append((label, detail, cond))
        if not cond:
            problems.append(f"{label}: {detail}" + (f" —— {why}" if why else ""))

    if not isinstance(man, dict):
        problems.append("V0: manifest 必须是对象")
        return results, problems

    cs, codecs = _check_header(man, ok, problems)

    prods = man.get("products")
    ok("V0 products 是非空 map", f"{type(prods).__name__}",
       isinstance(prods, dict) and len(prods) > 0)
    if not isinstance(prods, dict) or not prods:
        return results, problems
    _check_products(prods, ok, problems)

    entries = man.get("entries")
    ok("V0 entries 是非空数组", f"{type(entries).__name__}",
       isinstance(entries, list) and len(entries) > 0)
    if not isinstance(entries, list) or not entries:
        return results, problems

    seen_member, all_files, n_assets = {}, {}, 1
    for i, e in enumerate(entries):
        n_assets += _check_entry(i, e, prods, codecs, cs, seen_member, all_files, base_dir, ok, problems)

    if n_assets > 1000:
        print(f"提示（非违规）：本 release 共 {n_assets} 个 asset。若目标托管平台"
              f"的单 release 上限更低，拆法由分发方决定 —— 不影响 manifest 合法性。",
              file=sys.stderr)
    return results, problems


def _st_good_man():
    """一个最小合法 manifest（两块 identity）。"""
    return {
        "schema": 2, "id": "t/x", "chunkSize": 5242880,
        "codecs": ["zstd", "gzip", "identity"],
        "products": {"src": {"form": "pkg"},
                     "w": {"form": "octdir", "arch": "wasm32", "src": "src"}},
        "entries": [
            {"product": "src", "name": "a.tar.gz", "bytes": 6, "sha256": "a" * 64,
             "variants": [{"codec": "identity", "chunks": [
                 {"part": 0, "file": "src__a.tar.gz.identity.000", "bytes": 6,
                  "sha256": "a" * 64}]}]},
            {"product": "w", "name": "b.oct", "bytes": 6, "sha256": "b" * 64,
             "variants": [
                 {"codec": "zstd", "chunks": [
                     {"part": 0, "file": "w__b.oct.zstd.000", "bytes": 4, "sha256": "c" * 64}]},
                 {"codec": "gzip", "chunks": [
                     {"part": 0, "file": "w__b.oct.gzip.000", "bytes": 5, "sha256": "d" * 64}]},
                 {"codec": "identity", "chunks": [
                     {"part": 0, "file": "w__b.oct.identity.000", "bytes": 6, "sha256": "b" * 64}]}]},
        ]}


def _st_good3_man():
    m = _st_good_man()
    m["schema"] = 3
    m["license"] = {"id": TEST_GPL, "url": HTTPS_PREFIX + "www.gnu.org/licenses/gpl-3.0.html"}
    return m


def _st_test_spdx(t):
    for expr in ("LicenseRef-", "MIT OR", "", "MIT AND (", "A WITH B WITH C",
                 "(A OR B) WITH X", "LicenseRef- AND MIT"):
        t("标识符/表达式形状拒：%r" % expr, parse_spdx(expr) is None)
    for expr in ("MIT", "LicenseRef-public-domain", "Apache-2.0 WITH LLVM-exception",
                 "GPL-3.0-or-later AND BSD-3-Clause AND LicenseRef-public-domain",
                 TEST_GPL, "Apache-2.0 WITH LLVM-exception"):
        t("标识符/表达式形状收：%r" % expr, parse_spdx(expr) is not None)


def _st_test_schema3(t, bad3):
    m = _st_good3_man()
    m["entries"][1]["license"] = {"id": "MIT", "url": "https://opensource.org/license/mit"}
    _, problems = check(m)
    t("正常（entry 级覆盖 {id,url}）⇒ 不报", not problems)

    bad3(lambda m: m["entries"][1].update(license="MIT"), "entry license 是字符串", "V11")
    bad3(lambda m: m["entries"][1].update(license={"id": "MIT"}), "entry 缺 url", "V11")
    bad3(lambda m: m["entries"][1].update(license={"id": "MIT", "url": "ftp://x"}),
         "entry url 非 https", "V11")
    bad3(lambda m: m["entries"][1].update(role="docs"), "role 非法", "V11")
    bad3(lambda m: m["entries"][0].update(excluded=[{"path": "x"}]), "excluded 缺 why", "V11")

    m = _st_good3_man()
    m["entries"][0]["excluded"] = [{"path": "subprojects/*", "why": "未 vendored"}]
    _, problems = check(m)
    t("正常（excluded 带 why）⇒ 不报", not problems)

    res0, _ = check(_st_good3_man())
    t("许可声明不改变任何字节判据（V1–V10 用例照常出现）",
      any(lab.startswith("V7") for lab, _d, _o in res0))


def selftest():
    n = f = 0

    def t(label, cond):
        nonlocal n, f
        if cond:
            n += 1
            print(f"PASS | {label}")
        else:
            f += 1
            print(f"fail | {label}")

    _, problems = check(_st_good_man())
    t("正常（合法 v4 manifest）⇒ 不报", not problems)

    def bad(mut, label, want):
        m = _st_good_man()
        mut(m)
        _, probs = check(m)
        t(f"该报（{label}）⇒ 必报 {want}", any(want in x for x in probs))

    bad(lambda m: m.update(schema=1), "schema=1", "V10")
    bad(lambda m: m.update(schema=4), "schema=4", "V10")
    _st_test_spdx(t)

    _, problems3 = check(_st_good3_man())
    t("正常（schema 3 + {id,url}）⇒ 不报", not problems3)

    def bad3(mut, label, want):
        m = _st_good3_man()
        mut(m)
        _, probs = check(m)
        t("该报（%s）⇒ 必报 %s" % (label, want), any(want in x for x in probs))

    bad3(lambda m: m.pop("license"), "缺 license", "V11")
    bad3(lambda m: m.update(license=TEST_GPL), "license 是字符串（旧形态）", "V11")
    bad3(lambda m: m["license"].pop("url"), "缺 url", "V11")
    bad3(lambda m: m["license"].pop("id"), "缺 id", "V11")
    bad3(lambda m: m["license"].update(id=""), "id 空串", "V11")
    bad3(lambda m: m["license"].update(url=""), "url 空串", "V11")
    bad3(lambda m: m["license"].update(url="http://gnu.org/gpl"), "url 明文 http", "V11")
    bad3(lambda m: m["license"].update(url="https://"), "url 只有协议头", "V11")
    bad3(lambda m: m["license"].update(url=123), "url 不是字符串", "V11")
    bad3(lambda m: m["license"].update(id="GPL 3.0"), "id 含空格", "V11")
    _st_test_schema3(t, bad3)

    _, p_arr = check([])
    t("空输入（根非对象）⇒ 必报 V0", any("V0" in x for x in p_arr))
    _, p_obj = check({})
    t("空输入（空对象）⇒ 必报 V10+V0", any("V10" in x for x in p_obj))

    print(f"\n=== {n} PASS / {f} fail ===")
    return 0 if f == 0 else 1


def _load_cli_manifest(argv):
    path = argv[0]
    base = argv[argv.index("--base") + 1] if "--base" in argv else None
    if not os.path.exists(path):
        print(f"FATAL: 不存在 {path}")
        return None, None
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh), base or os.path.dirname(os.path.abspath(path))
    except Exception as e:
        print(f"FATAL: 非法 JSON: {e}")
        return None, None


def main():
    a = sys.argv[1:]
    if not a:
        print(__doc__)
        return EXIT_USAGE
    if "--selftest" in a:
        return selftest()
    man, base_dir = _load_cli_manifest(a)
    if man is None:
        return EXIT_RED

    results, problems = check(man, base_dir=base_dir)
    for label, detail, good_ in results:
        print(f"{'PASS' if good_ else 'fail'} | {label}"
              + (f" :: {detail}" if detail else ""))
    if problems:
        print("\n问题:")
        for x in problems:
            print("  ·", x)
    fails = sum(1 for _, _, g in results if not g) + len(problems)
    print(f"\n=== {sum(1 for _, _, g in results if g)} PASS / {fails} FAIL ===")
    return EXIT_OK if fails == 0 else EXIT_RED


if __name__ == "__main__":
    sys.exit(main())
