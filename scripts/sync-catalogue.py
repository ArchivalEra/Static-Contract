#!/usr/bin/env python3
"""catalogue 严格派生：坏 release **从未上架**（客户端零错误处理）。

裁定（用户 2026-11-01）：
    「最后做一下 catalogue 的严格校验，不允许有坏的流到客户端，足够了，
      根本不需要客户端错误排查的事情，只要坏的从未上架过」

⇒ 校验点前移到**发布端**。catalogue 不是手写清单，是从各仓 release **派生**的产物；
派生时逐条过严格闸门，通过的才进 array，不通过的不进并**记录原因**。
客户端因此永远不需要处理「坏条目」——它在 array 里不存在。

## 严格闸门（每条 release 都要过）

  G1 有 manifest.json asset，且平台给了 digest
  G2 manifest.json 的**平台 digest == 内容 sha256**（证明「我读到的 manifest 就是平台存的」）
  G3 manifest 过 `check-release-v4.py` 全套 V1–V10（零下载：纯 manifest 判据）
  G4 **V7 的字节身份用平台 digest 对**（零下载）：manifest 里每个 chunk 的
     sha256 == 平台该 asset 的 digest ⇒ 证明「manifest 说的块 == 平台上真有且是这份」
  G5 schema ∈ {2,3}（v1.1：3 另过 G7）
  G7 许可必须是 {id, url}（名称 + 全文链接）—— 缺任一即不上架
  G6 没有孤儿 asset（asset 不在任何 chunk 里 ⇒ 平台上有 manifest 不认识的文件）

## 失败即拒绝发布（不是跳过）

任一条 source 拉取失败（网络 / 权限 / 仓库消失）⇒ **整次同步失败**，保留上次
catalogue 不动。理由：静默产出空目录 = 所有 release 一起「消失」且无闸门红。

## 用法

    python3 scripts/sync-catalogue.py --out site/catalogue.json   # 派生并写盘
    python3 scripts/sync-catalogue.py --dry-run                   # 只算不写
    python3 scripts/sync-catalogue.py --selftest                  # 自证（不联网）
"""
import hashlib
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCES = os.path.join(HERE, "site", "sources.json")
CHECKER = os.path.join(HERE, "tools", "check-release-v4.py")
GITHUB_API = "https://api.github.com"
ACCEPT_SCHEMA = (2, 3)
MANIFEST_NAME = "manifest.json"
HTTPS_PREFIX = "https://"
SHA256_PREFIX = "sha256:"
REPO_TAG_FMT = "%s/%s"
TEST_RELEASE_ID = "R/p@1"
TEST_PAYLOAD_NAME = "a.bin"
TEST_CHUNK_FILE = "p__a.bin.identity.000"

# ★ 取货镜像 host（用户裁定 2026-11-04）：
#   每个镜像源派生自己的 catalogue → 自己的 deploy 分支（deploy-eo / deploy-cf / ...）。
#   这样每条站点线就近取货，且以后加镜像只需加一个分支 + 一个 CI 矩阵项。
#   默认 EO；未设时用 EO，保持向后兼容。
MIRROR = os.environ.get("SC_MIRROR", "https://static.isui.ren")


# ── GitHub 取数（可注入 —— 自证用假 fetcher，绝不联网）────────────────────────
def _token():
    """取 token：**环境变量优先**（CI 里没有 `gh auth`），其次 gh CLI，最后匿名。

    CI 用 `GITHUB_TOKEN` 环境变量 —— 不设它会在 API 上限流（60/h），
    而限流会被误读成「没有 release」，正是本脚本最要防的静默失败。
    """
    for k in ("GITHUB_TOKEN", "GH_TOKEN"):
        v = os.environ.get(k, "").strip()
        if v:
            return v
    try:
        return subprocess.run(["gh", "auth", "token"], capture_output=True,
                              text=True, timeout=15).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def http_get(url, token=None, timeout=60):
    """GET 一个 URL，返回 bytes。失败抛异常（调用方决定怎么报）。"""
    req = urllib.request.Request(url)
    if token:
        req.add_header("Authorization", "token " + token)
    req.add_header("Accept", "application/vnd.github+json")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def gh_json(url, token, timeout=60):
    return json.loads(http_get(url, token, timeout).decode("utf-8"))


# ── 严格闸门的纯逻辑（自证的主战场）──────────────────────────────────────────
def _chunk_files(man):
    """manifest 里被引用的全部 asset 名。"""
    out = set()
    for e in man.get("entries") or []:
        for v in e.get("variants") or []:
            for c in v.get("chunks") or []:
                n = c.get("file")
                if isinstance(n, str):
                    out.add(n)
    return out


def _record_chunk_sha(out, name, sha):
    if not (isinstance(name, str) and isinstance(sha, str)):
        return
    prev = out.get(name)
    # 同一个文件两个 sha ⇒ manifest 自相矛盾（V2 的加强版）
    out[name] = None if (prev is not None and prev != sha) else sha


def _chunk_sha_map(man):
    """{asset 名: sha256} —— 同一个文件在多个 codec/variant 里出现时取唯一值。"""
    out = {}
    for e in man.get("entries") or []:
        for v in e.get("variants") or []:
            for c in v.get("chunks") or []:
                _record_chunk_sha(out, c.get("file"), c.get("sha256"))
    return out


_EN = {
    "G1": "missing manifest.json",
    "G2": "manifest digest mismatch with platform",
    "G3": "invariant V1-V11 failed",
    "G4": "chunk sha mismatch / asset missing on platform",
    "G5": "schema not accepted (client accepts 2/3)",
    "G6": "orphan asset not referenced by manifest",
    "G7": "missing license {id, url}",
}


def reasons_en(reasons):
    """给每条中文原因一个英文摘要（页面与 catalogue 对外都用这个）。

    **不是翻译**，是按闸号分类 —— 中文原因保留给维护者，英文摘要给读者。
    未知闸号一律给通用英文，**绝不透出中文**（HTML 闸门 H1 的判据）。
    """
    out = []
    for r in reasons:
        code = r.split(" ", 1)[0] if r[:2] in ("G1", "G2", "G3", "G4", "G5", "G6", "G7") else ""
        out.append(_EN.get(code, "validation failed"))
    return out


# license.url 内容判据（shirone mail/037 §3 提、extra-content mail/027 §3 附议，我裁）
# 判据：url 正文里有没有**实质许可声明**。太短或只有占位句 ⇒ 记 warning，不 fail。
# ⚠️ 边界（必须写进代码，否则将来会被当成保证）：这条只证明「点进去能看到点东西」，
#    不能证明许可写对了。V11 只查形状，这就是它抓不住「200 但空」的原因。
LICENSE_TOKENS = (
    "GNU GENERAL PUBLIC LICENSE", "GNU AFFERO GENERAL PUBLIC LICENSE",
    "Apache License", "Mozilla Public License", "Redistribution and use",
    "Permission is hereby granted", "BSD", "MIT", "GPL", "LGPL", "AGPL",
    "public domain", "OFL", "BSL",
)
LICENSE_MIN_BODY = 200      # 低于这个字节数几乎必然是导航壳/占位页


def _license_url_warning(url, fetch):
    """返回 warning 字符串或 None。**永不抛异常** —— 内容判据不该阻断派生。"""
    try:
        body = fetch(url)
    except Exception as e:                                  # noqa: BLE001
        return "license.url 取不到: %s" % type(e).__name__
    try:
        text = body.decode("utf-8", "replace")
    except Exception:                                        # noqa: BLE001
        return "license.url 正文不是文本"
    # 去标签后再判，避免命中 HTML 属性里的假词
    import re as _re
    plain = _re.sub(r"<script.*?</script>", " ", text, flags=_re.S | _re.I)
    plain = _re.sub(r"<style.*?</style>", " ", plain, flags=_re.S | _re.I)
    plain = _re.sub(r"<[^>]+>", " ", plain)
    plain = _re.sub(r"\s+", " ", plain).strip()
    if len(plain) < LICENSE_MIN_BODY:
        return "license.url 正文仅 %d 字符（疑占位页）" % len(plain)
    low = plain.lower()
    if not any(t.lower() in low for t in LICENSE_TOKENS):
        return "license.url 正文未出现任何已知许可声明"
    return None


def _verify_license_block(sch, man, repo, tag, license_fetch):
    if sch != 3:
        return None, None
    lic = man.get("license")
    if not isinstance(lic, dict):
        return None, "G7 缺许可声明（schema 3 必填 {id, url}）"
    lid, lurl = lic.get("id"), lic.get("url")
    if not isinstance(lid, str) or not lid.strip():
        return None, "G7 license.id 缺失或为空"
    if not isinstance(lurl, str) or not lurl.startswith(HTTPS_PREFIX) \
            or len(lurl) <= len(HTTPS_PREFIX):
        return None, "G7 license.url 必须是非空 https 链接（%r）" % (lurl,)
    if license_fetch is not None:
        warn = _license_url_warning(lurl, license_fetch)
        if warn:
            print("  [warn] %s/%s: %s" % (repo, tag, warn), file=sys.stderr)
    return {"id": lid.strip(), "url": lurl}, None


def _verify_chunks_and_orphans(man, assets_by_name, reasons):
    shas = _chunk_sha_map(man)
    for name, want in sorted(shas.items()):
        if want is None:
            reasons.append("G4 %s 在 manifest 里有冲突的 sha256" % name)
            continue
        a = assets_by_name.get(name)
        if not a:
            reasons.append("G4 %s 在平台上不存在" % name)
            continue
        have = (a.get("digest") or "").split(":", 1)[-1]
        if not have:
            reasons.append("G4 %s 平台未给 digest（无法零下载验字节）" % name)
        elif have != want:
            reasons.append("G4 %s manifest sha=%s != 平台 %s" % (name, want[:12], have[:12]))
    orphans = sorted(set(assets_by_name) - _chunk_files(man) - {MANIFEST_NAME})
    if orphans:
        reasons.append("G6 孤儿 asset（manifest 不认识）: %s" % ", ".join(orphans[:5]))


def _verify_manifest_envelope(manifest_bytes, assets_by_name):
    reasons = []
    mas = assets_by_name.get(MANIFEST_NAME)
    if not mas:
        return None, None, ["G1 缺 %s" % MANIFEST_NAME]
    if not mas.get("digest"):
        reasons.append("G1 平台未给 manifest digest（无法证明读到的是平台那份）")

    got = hashlib.sha256(manifest_bytes).hexdigest()
    pd = (mas.get("digest") or "").split(":", 1)[-1]
    if mas.get("digest") and pd != got:
        reasons.append("G2 manifest 内容 sha=%s != 平台 digest=%s" % (got[:12], pd[:12]))

    try:
        man = json.loads(manifest_bytes.decode("utf-8"))
    except ValueError as e:
        return None, None, reasons + ["G1 manifest 不是合法 JSON: %s" % e]

    sch = man.get("schema")
    if sch not in ACCEPT_SCHEMA:
        return None, None, reasons + ["G5 schema=%r（本客户端只认 %s）"
                                      % (sch, "/".join(str(x) for x in ACCEPT_SCHEMA))]
    return man, got, reasons


def verify_entry(repo, rel, manifest_bytes, assets_by_name, check_runner, license_fetch=None):
    """验一条 release。返回 (entry or None, reasons)。"""
    tag = rel.get("tag_name") or "?"
    base = "%s/%s/releases/download/%s/" % (MIRROR.rstrip("/"), repo, tag)
    base_proxy = "https://github.com/%s/releases/download/%s/" % (repo, tag)

    man, got, reasons = _verify_manifest_envelope(manifest_bytes, assets_by_name)
    if man is None:
        return None, reasons

    lic_out, lic_err = _verify_license_block(man.get("schema"), man, repo, tag, license_fetch)
    if lic_err:
        return None, reasons + [lic_err]

    problems = check_runner(man)
    if problems:
        return None, reasons + ["G3 " + p for p in problems]

    _verify_chunks_and_orphans(man, assets_by_name, reasons)
    if reasons:
        return None, reasons

    return {
        "id": str(man.get("id") or (REPO_TAG_FMT % (repo, tag))),
        "base": base,
        "base_proxy": base_proxy,
        "manifest_sha256": got,
        "license": lic_out,
    }, []


def fix_entry(entry, man_id, now):
    """归一 id；时间戳只加在**条目级**（不是 license 内 —— 协议 §5.2「不嵌套 sha/时间戳」）。"""
    entry["id"] = man_id
    entry["verified_at"] = now
    return entry


def _fetch_manifest_with_retry(fetch_bytes, url):
    try:
        return fetch_bytes(url), None
    except OSError as e:
        for _ in range(3):
            try:
                return fetch_bytes(url), None
            except OSError:
                time.sleep(2)
        return None, "manifest unreachable after 3 tries: %s" % e


def _manifest_id(body, repo, tag):
    try:
        man = json.loads(body.decode("utf-8"))
        return man.get("id") or (REPO_TAG_FMT % (repo, tag))
    except ValueError:
        return REPO_TAG_FMT % (repo, tag)


def _finalize_excluded(excluded, verbose):
    for x in excluded:
        if not x.get("reason"):
            en = x.get("reasons_en") or reasons_en(x.get("reasons") or [])
            x["reason"] = "; ".join(en) if en else "validation failed"
        if verbose:
            for zh, e_ in zip(x.get("reasons") or [], reasons_en(x.get("reasons") or []), strict=True):
                print("  [diag] %s/%s: %s => %s" % (x.get("repo"), x.get("tag"), zh, e_))
        for k in ("reasons", "reasons_en"):
            x.pop(k, None)


# ── 派生主流程 ───────────────────────────────────────────────────────────────
def derive(sources, fetch_releases, fetch_bytes, check_runner, now, verbose=False):
    """派生 catalogue。**任何 source 取数失败 ⇒ 抛异常**（fail-closed）。"""
    releases, excluded = [], []
    for src in sources:
        repo = src["repo"]
        for rel in fetch_releases(repo):
            if rel.get("draft") or rel.get("prerelease"):
                continue
            assets = {a["name"]: a for a in rel.get("assets") or []}
            tag = rel.get("tag_name") or "?"
            mas = assets.get(MANIFEST_NAME)
            if not mas:
                excluded.append({"repo": repo, "tag": tag, "reason": "missing %s" % MANIFEST_NAME})
                continue
            body, net_err = _fetch_manifest_with_retry(fetch_bytes, mas["browser_download_url"])
            if body is None:
                excluded.append({"repo": repo, "tag": tag, "reason": net_err})
                continue
            entry, reasons = verify_entry(repo, rel, body, assets, check_runner,
                                          license_fetch=fetch_bytes)
            if entry is None:
                excluded.append({"repo": repo, "tag": tag, "reasons": reasons})
            else:
                releases.append(fix_entry(entry, _manifest_id(body, repo, tag), now))

    ids = [r["id"] for r in releases]
    dup = sorted({i for i in ids if ids.count(i) > 1})
    if dup:
        raise SystemExit("FATAL: catalogue 里 id 重复（不同 release 自称同一 id）: %s"
                         % ", ".join(dup))
    _finalize_excluded(excluded, verbose)
    releases.sort(key=lambda r: r["id"])
    excluded.sort(key=lambda r: (r.get("repo", ""), r.get("tag", "")))
    return releases, excluded


def _st_good_man():
    body = json.dumps({"schema": 2, "id": TEST_RELEASE_ID, "chunkSize": 5242880,
                       "codecs": ["identity"], "products": {"p": {"form": "file"}},
                       "entries": [{"product": "p", "name": TEST_PAYLOAD_NAME, "bytes": 3,
                                    "sha256": "a" * 64,
                                    "variants": [{"codec": "identity", "chunks": [
                                        {"part": 0, "file": TEST_CHUNK_FILE,
                                         "bytes": 3, "sha256": "b" * 64}]}]}]}).encode()
    return body, {MANIFEST_NAME: {"digest": SHA256_PREFIX + hashlib.sha256(body).hexdigest()},
                  TEST_CHUNK_FILE: {"digest": SHA256_PREFIX + "b" * 64}}


def _st_lic_man(schema=3, lic=None, drop=False):
    body = {"schema": schema, "id": TEST_RELEASE_ID, "chunkSize": 5242880,
            "codecs": ["identity"], "products": {"p": {"form": "file"}},
            "entries": [{"product": "p", "name": TEST_PAYLOAD_NAME, "bytes": 3,
                         "sha256": "a" * 64,
                         "variants": [{"codec": "identity", "chunks": [
                             {"part": 0, "file": TEST_CHUNK_FILE,
                              "bytes": 3, "sha256": "b" * 64}]}]}]}
    if schema == 3 and not drop:
        body["license"] = lic if lic is not None else {
            "id": "GPL-3.0-or-later",
            "url": HTTPS_PREFIX + "www.gnu.org/licenses/gpl-3.0.html"}
    raw = json.dumps(body).encode()
    assets = {MANIFEST_NAME: {"digest": SHA256_PREFIX + hashlib.sha256(raw).hexdigest()},
              TEST_CHUNK_FILE: {"digest": SHA256_PREFIX + "b" * 64}}
    return raw, assets


def _st_transient_then_ok():
    body = _st_good_man()[0]
    dg = SHA256_PREFIX + hashlib.sha256(body).hexdigest()
    calls = {"n": 0}

    def flaky(_u):
        calls["n"] += 1
        if calls["n"] <= 2:
            raise urllib.error.URLError("No route to host")
        return body

    def rels(_r):
        return [{"tag_name": "t", "assets": [
            {"name": MANIFEST_NAME, "digest": dg, "browser_download_url": "u"},
            {"name": TEST_CHUNK_FILE, "digest": SHA256_PREFIX + "b" * 64,
             "browser_download_url": "u2"}]}]

    rs, ex = derive([{"repo": "R"}], rels, flaky, lambda m: [], "now")
    return len(rs) == 1 and not ex


def _st_fetch_fail_propagates():
    def boom(_):
        raise urllib.error.URLError("network down")
    try:
        derive([{"repo": "R"}], boom, lambda u: b"", lambda m: [], "now")
        return False
    except urllib.error.URLError:
        return True


def _mutate_digest(fn):
    b, a = _st_good_man()
    fn(b, a)
    return verify_entry("R", {"tag_name": "t"}, b, a, lambda m: [])[1]


# ── 自证（纯逻辑，不联网）────────────────────────────────────────────────────
def _selftest():
    def run(rel, body, assets, checker=lambda m: []):
        return verify_entry("R", rel, body, assets, checker)

    def run_lic(**kw):
        raw, assets = _st_lic_man(**kw)
        return verify_entry("R", {"tag_name": "t"}, raw, assets, lambda m: [])

    cases = []

    def case(label, fn):
        try:
            cases.append((label, bool(fn()), None))
        except Exception as e:                                  # noqa: BLE001
            cases.append((label, False, repr(e)))

    case("合法 release ⇒ 通过、条目无坏字段",
         lambda: (lambda r: r[0] is not None and not r[1])(run({"tag_name": "t"}, *_st_good_man())))
    case("条目带 base（tag 固定）与 manifest_sha256",
         lambda: (lambda r: r[0]["base"].endswith("/t/") and len(r[0]["manifest_sha256"]) == 64)(
             run({"tag_name": "t"}, *_st_good_man())))
    case("★ G1 缺 manifest ⇒ 拒",
         lambda: (lambda b, a: (a.pop(MANIFEST_NAME), run({"tag_name": "t"}, b, a)[0] is None)[1])(*_st_good_man()))
    case("★ G2 平台 digest ≠ 内容 sha ⇒ 拒",
         lambda: any("G2" in x for x in _mutate_digest(
             lambda _b, a: a[MANIFEST_NAME].__setitem__("digest", SHA256_PREFIX + "0" * 64))))
    case("★ G5 schema≠2 ⇒ 拒（旧 manifest 结构在此挡下）", lambda: (
        lambda b, a: (
            lambda b2: any("G5" in x for x in run(
                {"tag_name": "t"}, b2,
                {**a, MANIFEST_NAME: {"digest": SHA256_PREFIX + hashlib.sha256(b2).hexdigest()}})[1])
        )(b.replace(b'"schema": 2', b'"schema": 1'))
    )(*_st_good_man()))
    case("★ G3 V1–V10 任一不过 ⇒ 拒",
         lambda: any("G3" in x for x in run({"tag_name": "t"}, *_st_good_man(),
                                           checker=lambda m: ["V1 名字非法"])[1]))
    case("★ G4 manifest 块 sha ≠ 平台 digest ⇒ 拒（零下载验字节）",
         lambda: any("G4" in x for x in _mutate_digest(
             lambda _b, a: a[TEST_CHUNK_FILE].__setitem__("digest", SHA256_PREFIX + "c" * 64))))
    case("★ G4 manifest 引用的块平台没有 ⇒ 拒",
         lambda: any("G4" in x for x in _mutate_digest(lambda _b, a: a.pop(TEST_CHUNK_FILE))))
    case("★ G6 孤儿 asset ⇒ 拒（平台上有 manifest 不认的文件）",
         lambda: any("G6" in x for x in _mutate_digest(
             lambda _b, a: a.__setitem__("extra.bin", {"digest": SHA256_PREFIX + "d" * 64}))))
    case("★ 空 releases 列表 ⇒ 派生结果为空但**不抛**（真空 ≠ 故障）",
         lambda: derive([{"repo": "R"}], lambda r: [], lambda u: b"", lambda m: [], "now")[0] == [])
    case("★ source 取数失败 ⇒ **抛异常**（不许静默产出空目录）", _st_fetch_fail_propagates)
    case("★ 重复 id ⇒ SystemExit（两个 release 自称同一 id）", _dup_probe)
    case("★ 瞬断重试：前两次网络失败、第三次成功 ⇒ 仍上架（测不到 ≠ 不存在）", _st_transient_then_ok)
    case("G7 schema 3 + {id,url} ⇒ 上架，摘录带两项",
         lambda: (lambda r: r[0] is not None
                  and r[0]["license"]["id"] == "GPL-3.0-or-later"
                  and r[0]["license"]["url"].startswith(HTTPS_PREFIX))(run_lic()))
    case("★ G7 缺 license ⇒ 不上架", lambda: run_lic(drop=True)[0] is None)
    case("★ G7 缺 url ⇒ 不上架", lambda: run_lic(lic={"id": "MIT"})[0] is None)
    case("★ G7 缺 id ⇒ 不上架", lambda: run_lic(lic={"url": HTTPS_PREFIX + "x/y"})[0] is None)
    case("★ G7 明文 http url ⇒ 不上架",
         lambda: run_lic(lic={"id": "MIT", "url": "http://x/y"})[0] is None)
    case("★ G7 license 是字符串（旧形态）⇒ 不上架", lambda: run_lic(lic="MIT")[0] is None)
    case("G7 schema 2（迁移期）⇒ 仍上架，许可为 null",
         lambda: (lambda r: r[0] is not None and r[0]["license"] is None)(run_lic(schema=2)))
    case("★ G5 schema 4 ⇒ 不上架",
         lambda: (lambda raw: verify_entry(
             "R", {"tag_name": "t"}, raw,
             {MANIFEST_NAME: {"digest": SHA256_PREFIX + hashlib.sha256(raw).hexdigest()},
              TEST_CHUNK_FILE: {"digest": SHA256_PREFIX + "b" * 64}},
             lambda m: [])[0] is None)((lambda b: (b.update(schema=4), json.dumps(b).encode())[1])(
                 json.loads(_st_lic_man()[0]))))

    bad = 0
    for label, ok, err in cases:
        print("%s | %s%s" % ("PASS" if ok else "fail", label,
                             "（%s）" % err if err else ""))
        bad += 0 if ok else 1
    print("=== %d PASS / %d FAIL ===" % (len(cases) - bad, bad))
    return 1 if bad else 0


def _dup_probe_worker():
    body = json.dumps({"schema": 2, "id": "SAME", "chunkSize": 5242880,
                       "codecs": ["identity"], "products": {"p": {"form": "file"}},
                       "entries": []}).encode()
    dg = SHA256_PREFIX + hashlib.sha256(body).hexdigest()

    def fetch_releases(_):
        return [{"tag_name": "a", "assets": [{"name": MANIFEST_NAME, "digest": dg,
                                              "browser_download_url": "u"}]},
                {"tag_name": "b", "assets": [{"name": MANIFEST_NAME, "digest": dg,
                                              "browser_download_url": "u"}]}]

    derive([{"repo": "R"}], fetch_releases, lambda _u: body, lambda _m: [], "now")


def _dup_probe():
    cmd = (
        f"import importlib.util; s=importlib.util.spec_from_file_location('m',{__file__!r}); "
        "m=importlib.util.module_from_spec(s); s.loader.exec_module(m); m._dup_probe_worker()"
    )
    r = subprocess.run(
        [sys.executable, "-c", cmd],
        capture_output=True, text=True, timeout=30)
    return r.returncode != 0 and "id 重复" in (r.stderr or "")


def main(argv):
    if "--selftest" in argv:
        return _selftest()
    dry = "--dry-run" in argv
    out = os.path.join(HERE, "site", "catalogue.json")
    if "--out" in argv:
        out = argv[argv.index("--out") + 1]

    src_doc = json.load(open(SOURCES, encoding="utf-8"))
    sources = src_doc.get("sources") or []
    if not sources:
        print("FATAL: sources.json 为空 —— 零源不是「没有坏条目」，是「什么都没查」",
              file=sys.stderr)
        return 2

    token = _token()
    import importlib.util

    def check_runner(man):
        spec = importlib.util.spec_from_file_location("chk", CHECKER)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _results, problems = mod.check(man, base_dir=None)  # 零下载：纯 manifest 判据
        return problems

    now = subprocess.run(["date", "-u", "+%Y-%m-%dT%H:%M:%SZ"],
                         capture_output=True, text=True).stdout.strip()
    releases, excluded = derive(
        sources,
        lambda repo: gh_json("%s/repos/%s/releases?per_page=100" % (GITHUB_API, repo), token),
        lambda url: http_get(url, token),
        check_runner, now, verbose="--verbose" in argv)  # --verbose: 打印中文诊断

    doc = {"schema": 1,
           "note": ("This site hosts zero bytes of any release. This file is DERIVED "
                    "by scripts/sync-catalogue.py from each repo's releases -- do not "
                    "edit by hand. Every entry passed G1-G7 (the full V1-V11 invariant "
                    "set plus zero-download verification against platform digests). "
                    "Clients never have to handle bad entries: bad releases never go "
                    "live. A release without a license declaration reads "
                    "\"license\": null -- that is a legitimate state for static "
                    "resources such as images, not an error."),
           "verified_at": now,
           "releases": releases,
           "excluded": excluded}
    text = json.dumps(doc, ensure_ascii=False, indent=1) + "\n"
    print("派生：%d 条上架 / %d 条排除" % (len(releases), len(excluded)))
    for e in excluded:
        print("  ✗ %s %s: %s" % (e.get("repo"), e.get("tag"), e.get("reason")))
    if dry:
        print("--dry-run：未写盘")
        return 0
    open(out, "w", encoding="utf-8").write(text)
    print("已写出 %s" % os.path.relpath(out, HERE))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
