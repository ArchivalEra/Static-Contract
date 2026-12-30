#!/usr/bin/env python3
# build-site.py —— 静态契约站构建（零依赖，确定性输出）
#
# 站点纪律（用户裁定 2026-11-01，最最核心）：**本站不收录任何 release 件（0 字节托管）**。
# 站点只产出：index.html + catalogue.json + 契约文档（specs/*.md）+ 工具（tools/*.py）+ README。
# 包字节一律从 catalogue 条目的 base（GitHub release 直链）获取。
#
# 构建闸门（fail-closed）：产物中出现 release 件形状 ⇒ 构建失败、清场不留半个目录。
#   · 文件名匹配契约 asset 形状 `<载荷>.<codec>.<NNN>`（codec 取开放词表超集）
#   · 路径含 releases/ 段
#
# 用法：
#   python3 scripts/build-site.py --out site/dist   # 构建到指定目录（先建临时目录，成功才替换）
#   python3 scripts/build-site.py --selftest        # 自证（不碰 site/dist）
import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPECS = os.path.join(HERE, "specs")
TOOLS = os.path.join(HERE, "tools")
CATALOGUE_SRC = os.path.join(HERE, "site", "catalogue.json")
SOURCES_SRC = os.path.join(HERE, "site", "sources.json")
CHANNELS_SRC = os.path.join(HERE, "site", "channels.json")

# 发布到站点的现行权威契约文档；历史契约留在仓库追溯，不上站。
PUBLISHED_SPECS = (
    "2026-12-30-license-contract-l2.2.md",
    "2026-12-06-release-contract-v2.1.md",
)
CATALOGUE_NAME = "catalogue.json"
SOURCES_NAME = "sources.json"
TRUSTED_ROOT_NAME = "trusted_root.jsonl"
TRUSTED_ROOT_SRC = os.path.join(HERE, "site", TRUSTED_ROOT_NAME)
INDEX_NAME = "index.html"
FILES_NAME = "files.json"
LICENSE_NAME = "LICENSE"
NULL_HTML = '<span class="m">null</span>'
# 产物根层的文件（除 index.html / files.json 由构建器生成）
PUBLISHED_ROOT = (LICENSE_NAME, CATALOGUE_NAME, SOURCES_NAME, TRUSTED_ROOT_NAME)
ATTESTATION_REL_RE = re.compile(
    r"^attestations/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/[A-Za-z0-9._-]+/attestation\.sigstore\.json$"
)
README = os.path.join(HERE, "README.md")

# 开放词表超集：正典 V9 codecs 是开放词表，闸门按超集匹配宁可误拒不漏放
ASSET_SHAPE = re.compile(r"\.(zstd|gzip|identity|br|xz|deflate|compress)\.\d{1,4}$")
HTTPS = "https://"


# ── catalogue 校验 ────────────────────────────────────────────────────────────
_HEX40 = re.compile(r"^[0-9a-f]{40}$")


def _validate_v2_fields(e):
    if e.get("immutable") is not True:
        raise ValueError("v2 条目必须设 immutable: true: %r" % (e.get("immutable"),))
    csha = e.get("commitSha")
    if not isinstance(csha, str) or not _HEX40.fullmatch(csha):
        raise ValueError("v2 条目缺合法 40 位 commitSha: %r" % (csha,))
    apath = e.get("attestationPath")
    if (not isinstance(apath, str) or not apath.startswith("attestations/")
            or not apath.endswith("/attestation.sigstore.json")
            or ".." in apath.split("/") or "//" in apath):
        raise ValueError("v2 条目 attestationPath 非法（须落 attestations/.../attestation.sigstore.json）: %r" % (apath,))
    status = e.get("status")
    if status is not None and status not in ("retracted", "superseded"):
        raise ValueError("v2 条目 status 非法: %r" % (status,))
    if status == "superseded":
        sby = e.get("supersededBy")
        if not isinstance(sby, str) or not sby.strip() or any(c.isspace() for c in sby):
            raise ValueError("superseded 条目缺合法 supersededBy: %r" % (sby,))


def _validate_base_urls(e):
    for key in ("base", "base_proxy"):
        v = e.get(key)
        if v is None:
            if key == "base_proxy":
                continue
            raise ValueError("缺 base（客户端要用它拼 manifest URL）")
        if not isinstance(v, str) or not v.startswith(HTTPS) or not v.endswith("/"):
            raise ValueError("%s 必须 https:// 开头且以 / 结尾（客户端直接拼 file），got %r" % (key, v))


def validate_release(e, seen_ids):
    """单条 release 校验，违规抛异常（fail-closed）。"""
    if not isinstance(e, dict):
        raise TypeError("release 条目必须是对象: %r" % (e,))
    rid = e.get("id")
    if not isinstance(rid, str) or not rid.strip() or any(c.isspace() for c in rid):
        raise ValueError("id 必须是非空且无空白的字符串，got %r" % (rid,))
    if rid in seen_ids:
        raise ValueError("id 重复: %r" % rid)
    seen_ids.add(rid)
    _validate_base_urls(e)
    if e.get("contract") in ("v2", "v2.1"):
        _validate_v2_fields(e)


def load_catalogue(path):
    with open(path, encoding="utf-8") as f:
        cat = json.load(f)
    if not isinstance(cat, dict) or cat.get("schema") != 1:
        raise ValueError("catalogue schema 必须是 1")
    releases = cat.get("releases")
    if not isinstance(releases, list):
        raise TypeError("releases 必须是数组")
    seen = set()
    for i, e in enumerate(releases):
        try:
            validate_release(e, seen)
        except (TypeError, ValueError) as ex:
            raise ValueError("releases[%d]: %s" % (i, ex)) from None
    return cat


# ── 闸门 ─────────────────────────────────────────────────────────────────────
def _find_bad_dist_files(dist):
    bad = []
    for root, _dirs, files in os.walk(dist):
        for name in files:
            rel = os.path.relpath(os.path.join(root, name), dist)
            parts = rel.split(os.sep)
            if ASSET_SHAPE.search(name) or "releases" in parts:
                bad.append(rel)
    return sorted(bad)


def gate_dist(dist):
    """产物禁含 release 件；违例收集后一次性报全（fail-closed）。"""
    bad = _find_bad_dist_files(dist)
    if bad:
        raise SystemExit("构建闸门：产物含 release 件形状（0 字节托管裁定）⇒ 拒绝发布：\n  "
                         + "\n  ".join(bad))


# ── 构建 ─────────────────────────────────────────────────────────────────────
def _selftest_count(script):
    """跑某个工具的自证，数 PASS 行。**失败返回 None，不编数字**。"""
    try:
        r = subprocess.run([sys.executable, os.path.join(HERE, script), "--selftest"],
                           capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode != 0:
        return None
    return sum(1 for ln in r.stdout.splitlines() if ln.startswith("PASS"))


def _publishable(src_dir, suffixes):
    """该目录里**可以发布**的文件名（排序）。目录一律不收。

    缺陷（2026-11-01，shirone `mail/005` §4 / `mail/006` §7 两次报告）：
    此前是裸 `sorted(os.listdir(...))` —— `--selftest` 在真仓里跑过一次后，
    Python 生成的 `tools/__pycache__/` 目录会被当成条目渲染成链接并发出去。
    `.gitignore` 有 `__pycache__/`，但**构建器不读 gitignore**。
    ⇒ 判据：只收**普通文件**且后缀在白名单内；点开头的一律排除。
    """
    out = []
    for name in sorted(os.listdir(src_dir)):
        if name.startswith(".") or name == "__pycache__":
            continue
        p = os.path.join(src_dir, name)
        if os.path.isfile(p) and name.endswith(suffixes):
            out.append(name)
    return out


def _write_files_manifest(dist):
    manifest = []
    for root, _dirs, files in os.walk(dist):
        for f in sorted(files):
            manifest.append(os.path.relpath(os.path.join(root, f), dist))
    with open(os.path.join(dist, FILES_NAME), "w", encoding="utf-8") as fh:
        json.dump({"note": ("Exact artifact file list. Mirrors MUST copy exactly these "
                           "paths -- do not hand-maintain a file list."),
                   "count": len(manifest), "files": sorted(manifest)}, fh,
                  ensure_ascii=False, indent=1)


def _read_build_meta():
    if os.environ.get("SC_BUILD_SELFTEST") == "1":
        return {}, []
    counts = {k: _selftest_count(v) for k, v in (
        ("l2", "tools/check-license-l2.py"),
        ("v2", "tools/check-release-v2.py"),
        ("ort", "tools/check-ort.py"),
        ("build", "scripts/build-site.py"),
        ("cat", "scripts/sync-catalogue.py"))}
    try:
        with open(CHANNELS_SRC, encoding="utf-8") as fh:
            cdoc = json.load(fh)
        chans = cdoc.get("channels") or []
    except (OSError, ValueError):
        chans = []
    return counts, chans


def _copy_attestations(dist_dir, cat, att_dir):
    if not att_dir:
        return
    base_abs = os.path.abspath(att_dir)
    for e in cat.get("releases") or []:
        if e.get("contract") not in ("v2", "v2.1"):
            continue
        rel = e.get("attestationPath") or ""
        if not ATTESTATION_REL_RE.fullmatch(rel):
            raise ValueError("refusing unsafe attestationPath: %r" % (rel,))
        src_p = os.path.abspath(os.path.join(base_abs, rel))
        if not src_p.startswith(base_abs + os.sep):
            raise ValueError("attestationPath escaped source dir: %r" % (rel,))
        if not os.path.isfile(src_p) or os.path.islink(src_p):
            if e.get("status") == "retracted":
                continue
            raise FileNotFoundError("missing attestation bundle for %s: %s" % (e.get("id"), src_p))
        with open(src_p, encoding="utf-8") as fh:
            json.load(fh)
        dst_p = os.path.join(dist_dir, rel)
        os.makedirs(os.path.dirname(dst_p), exist_ok=True)
        shutil.copy2(src_p, dst_p)


def build(out, attestations_dir=None):
    # catalogue 是**派生产物**（scripts/sync-catalogue.py 从各仓 release 严格派生）。
    # 源文件 site/catalogue.json 只作兜底：派生件不在时用它，并**明说**是兜底，
    # 不许静默把「没派生」伪装成「派生结果为空」。
    derived = os.environ.get("CATALOGUE_DERIVED", "").strip()
    src = derived if derived and os.path.exists(derived) else CATALOGUE_SRC
    cat = load_catalogue(src)
    if attestations_dir is None:
        attestations_dir = os.environ.get("ATTESTATIONS_DIR", "").strip() or None
    if os.path.abspath(src) == os.path.abspath(CATALOGUE_SRC):
        print("⚠ catalogue 用的是源文件兜底（未派生）—— 发布前应先跑 "
              "scripts/sync-catalogue.py", file=sys.stderr)
    # 构建指纹：线上验收闸门（verify-channels.py）靠它在各通道的 index.html 里
    # 认出「这是本次产物」。没有它，验收只能比通道之间是否一致 —— 而在所有通道
    # 都停在旧产物时，一致性同样成立（2026-11-01 真实事故）。
    fp_input = (cat.get("verified_at") or "no-verified-at") + "|" + str(len(cat.get("releases") or []))
    fingerprint = "STATIC-CONTRACT-BUILD " + hashlib.sha256(fp_input.encode()).hexdigest()[:16]
    tmp = tempfile.mkdtemp(prefix="build-site-")
    try:
        d = os.path.join(tmp, "dist")
        os.makedirs(os.path.join(d, "contract"))
        for rel in PUBLISHED_SPECS:
            shutil.copy2(os.path.join(SPECS, rel), os.path.join(d, "contract", rel))
        shutil.copy2(src, os.path.join(d, CATALOGUE_NAME))
        shutil.copy2(SOURCES_SRC, os.path.join(d, SOURCES_NAME))
        shutil.copy2(TRUSTED_ROOT_SRC, os.path.join(d, TRUSTED_ROOT_NAME))
        shutil.copy2(os.path.join(HERE, LICENSE_NAME), os.path.join(d, LICENSE_NAME))
        _copy_attestations(d, cat, attestations_dir)
        counts, chans = _read_build_meta()
        with open(os.path.join(d, INDEX_NAME), "w", encoding="utf-8") as f:
            f.write(render_index(cat, fingerprint, counts, chans))
        _write_files_manifest(d)
        gate_dist(d)
        if os.path.exists(out):
            shutil.rmtree(out)
        shutil.move(d, out)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return out


def _cnt(counts, k):
    v = counts.get(k)
    return ("%d PASS" % v) if isinstance(v, int) else "not measured"


def _render_channels(channels):
    if not channels:
        return '<tr><td colspan="3">(channels.json not configured)</td></tr>'
    return "\n".join(
        '<tr><td>%s</td><td class="mono"><a href="%s">%s</a></td></tr>'
        % (html.escape(c.get("name", "?")), html.escape(c.get("base", "#")),
           html.escape(c.get("base", "?").rstrip("/").split("//")[-1]))
        for c in channels)


def _lic_cell(e):
    """许可列：**自动取自 catalogue**（派生器从 manifest 抄，页面不手写）。"""
    lic = e.get("license")
    if not isinstance(lic, dict):
        return NULL_HTML
    lid = lic.get("id")
    url = lic.get("url")
    if not isinstance(lid, str) or not lid:
        return NULL_HTML
    txt = html.escape(lid)
    if isinstance(url, str) and url.startswith(HTTPS):
        return '<a href="%s" title="%s">%s</a>' % (html.escape(url), txt, txt)
    return txt


def _release_badges(e):
    parts = []
    if e.get("contract") in ("v2", "v2.1"):
        parts.append("[attestation]")
    if e.get("slsaVerified"):
        parts.append("[SLSA]")
    st = e.get("status")
    if st == "retracted":
        parts.append("[retracted]")
    elif st == "superseded":
        parts.append("[superseded by %s]" % html.escape(str(e.get("supersededBy") or "?")))
    return (" " + " ".join('<span class="m">%s</span>' % p for p in parts)) if parts else ""


def _render_releases(releases):
    if not releases:
        return '<tr><td colspan="2">(no releases yet)</td></tr>'
    rows = []
    for e in releases:
        target = "licenses.json" if e.get("contract") in ("v2", "v2.1") else "manifest.json"
        seal = _release_badges(e)
        rows.append(
            '<tr><td><a href="%s%s"><code>%s</code></a>%s</td><td>%s</td></tr>'
            % (html.escape(e["base"]), target, html.escape(e["id"]), seal, _lic_cell(e))
        )
    return "\n".join(rows)


def _render_excluded(excluded):
    if not excluded:
        return '<tr><td colspan="3">(none)</td></tr>'
    return "\n".join(
        '<tr><td><code>%s</code></td><td><code>%s</code></td><td class="mono">%s</td></tr>'
        % (html.escape(x.get("repo", "?")), html.escape(x.get("tag", "?")),
           html.escape(str(x.get("reason") or "")[:150]))
        for x in excluded)


def render_index(cat, fingerprint="", counts=None, channels=None):
    """页面形态照 **he.net**（2026-11-01 用户裁定：纯 HTML 实用静态站）。"""
    releases = cat.get("releases") or []
    excluded = cat.get("excluded") or []
    n_rel, n_exc = len(releases), len(excluded)
    verified = cat.get("verified_at") or ""
    counts = counts or {}
    ch_rows = _render_channels(channels or [])
    rows = _render_releases(releases)
    ex_rows = _render_excluded(excluded)

    return """<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE html PUBLIC "-//W3C//DTD XHTML 1.1//EN" "http://www.w3.org/TR/xhtml11/DTD/xhtml11.dtd">
<html xmlns="http://www.w3.org/1999/xhtml" xml:lang="en">
<head>
<meta http-equiv="content-type" content="application/xhtml+xml; charset=utf-8" />
<meta name="viewport" content="initial-scale=1" />
<title>Static-Contract</title>
<style>
body { background:#fff; color:#000; font-family:arial,sans-serif; font-size:13px;
       padding:0; margin:0; }
a { color:#000066; text-decoration:underline; font-weight:bold; }
code, .mono { font-family:monospace; }
td code { font-size:92%; word-break:break-all; }
.m { color:#555; }
#page_center { max-width:1240px; margin:0 auto; padding:0 8px; }
#header { text-align:center; padding-top:8px; margin-bottom:13px; }
#header span { font-size:160%; font-weight:bold; }
#header div { font-weight:normal; font-size:100%; margin-top:.2em; }
.sidebar { float:left; width:170px; margin-top:1px; }
#content { float:left; width:1000px; margin:1px 10px 0 10px; padding-bottom:1px; }
.block { margin-bottom:9px; border:1px solid #000066; }
.block .caption { padding:.2em 0; font-size:130%; font-weight:bold; text-align:center;
                  background:#000066; color:#fff; }
.block .content { font-size:110%; padding:4px 12px; }
.menu, .submenu { padding:0; margin:0; }
.menu li, .submenu li { list-style:none; margin-left:12px; }
.submenu li { margin-left:8px; font-size:95%; }
.menu a, .submenu a { text-decoration:none; }
.menu a:hover, .submenu a:hover { text-decoration:underline; }
table { border-collapse:collapse; width:100%; margin:.3em 0; }
th, td { border:1px solid #000066; padding:.2em .4em; text-align:left;
         vertical-align:top; font-size:92%; }
th { background:#e8e8f0; }
.dep { color:#8b0000; font-weight:bold; font-size:90%; margin-left:.4em; }
ul.doclist { padding-left:1.4em; margin:.2em 0; }
ul.doclist li { font-family:monospace; font-size:112%; }
address { font-style:normal; font-size:95%; color:#333; }
pre { font-family:monospace; background:#f4f4f8; border:1px solid #999;
      padding:.5em; overflow-x:auto; margin:.4em 0; }
@media (max-width:1180px) {
  .sidebar, #content { float:none; width:auto; max-width:100%; margin:0 10px; }
}
</style>
</head>
<body>
<div id="page_center">
  <div id="header">
    <span>Static-Contract</span>
    <div>Octave cluster &middot; static distribution contract &middot; metadata site</div>
    <div>License: <a href="https://www.gnu.org/licenses/agpl-3.0.html">AGPL-3.0</a>
         &middot; <a href="LICENSE">full text</a></div>
  </div>

  <div class="sidebar">
    <div class="block">
      <div class="caption">Site</div>
      <div class="content"><ul class="menu">
        <li><a href="#what">What</a></li>
        <li><a href="#catalogue">Catalogue</a>
          <ul class="submenu"><li><a href="#excluded">Excluded</a></li></ul></li>
        <li><a href="#consume">Consume</a></li>
        <li><a href="#channels">Channels</a></li>
      </ul></div>
    </div>
    <div class="block">
      <div class="caption">Contract</div>
      <div class="content"><ul class="menu">
        <li><a href="contract/2026-12-30-license-contract-l2.2.md">l2.2 &mdash; L1&ndash;L8</a></li>
        <li><a href="contract/2026-12-06-release-contract-v2.1.md">v2.1 &mdash; R1&ndash;R5</a></li>
      </ul></div>
    </div>
    <div class="block">
      <div class="caption">Data</div>
      <div class="content"><ul class="menu">
        <li><a href="catalogue.json">catalogue.json</a></li>
        <li><a href="sources.json">sources.json</a></li>
        <li><a href="trusted_root.jsonl">trusted_root.jsonl</a></li>
        <li><a href="LICENSE">LICENSE</a></li>
        <li><a href="https://github.com/ArchivalEra/Static-Contract">source</a></li>
      </ul></div>
    </div>
  </div>

  <div id="content">

    <div class="block">
      <div class="caption"><a name="what" style="color:#fff">What</a></div>
      <div class="content">
        <p><b>One release = one GitHub Immutable Release = <code>licenses.json</code> (<code>l2.2</code>/<code>l2.1</code>) + N flat assets.</b>
           Platform-sealed Sigstore Bundle v0.3 release attestations bind every asset SHA-256
           and the git commit SHA-1; zero detached checksums, signatures, or waivers.<br />
           <b>Zero-byte hosting:</b> metadata, <code>trusted_root.jsonl</code>, and cached
           <code>attestation.sigstore.json</code> bundles only;<br />
           <span class="m">failures stay out of the catalogue with the reason listed.</span></p>
      </div>
    </div>

    <div class="block">
      <div class="caption"><a name="catalogue" style="color:#fff">Catalogue (@@NREL@@)</a>
        &middot; <a name="excluded" style="color:#fff">excluded @@NEXC@@</a></div>
      <div class="content">
        <p class="m">Click an id for its <code>licenses.json</code>.
           <a href="catalogue.json">catalogue.json</a> &mdash; machine-readable.</p>
        <table>
          <tr><th>id</th><th>license</th></tr>
@@ROWS@@
        </table>
        <table>
          <tr><th>excluded: repo</th><th>tag</th><th>reason</th></tr>
@@EXROWS@@
        </table>
      </div>
    </div>

    <div class="block">
      <div class="caption"><a name="docs" style="color:#fff">Contract</a></div>
      <div class="content">
        <p><b>Two documents.</b>
           <a href="contract/2026-12-30-license-contract-l2.2.md">l2.2</a> defines the
           distribution-agnostic, closed-schema <code>licenses.json</code>
           (<code>schema: "l2.2"</code>, backward-compatible with <code>"l2.1"</code>) contract paired with root <code>LICENSE</code>
           (banning custom <code>waivers.json</code>, delegating governance to ORT
           ScanCode-backed <code>license-classifications.yml</code>,
           <code>evaluator.rules.kts</code>, OSADL compatibility, ORT-driven copyleft
           <code>source</code> pinning including SHA-1/SHA-256 commits under <code>--profile rolling</code>, mandatory component <code>localLicense</code>, and
           <code>code</code>/<code>data</code>/<code>font</code>/<code>media</code> kinds;
           L1&ndash;L8, zero silent downgrade).
           <a href="contract/2026-12-06-release-contract-v2.1.md">v2.1</a> defines the
           un-chunked GitHub Immutable Release + offline Sigstore Bundle v0.3 release
           attestation + ORT-gated <code>l2.2</code>/<code>l2.1</code> contract (R1&ndash;R5, catalogue-cached
           <code>attestation.sigstore.json</code> and append-only <code>trusted_root.jsonl</code>,
           zero detached checksum/signature/waiver files), delegating download acceleration to
           consumer mirrors.</p>
      </div>
    </div>

    <div class="block">
      <div class="caption"><a name="consume" style="color:#fff">Consume</a></div>
      <div class="content">
<pre>GET &lt;site&gt;/catalogue.json                  # check verified_at, expires_at, status
GET &lt;site&gt;/trusted_root.jsonl              # append-only Sigstore/GitHub trust roots
GET &lt;site&gt;/&lt;entry.attestationPath&gt;         # verify Sigstore Bundle v0.3 offline
GET &lt;base&gt;/&lt;subject.name&gt;                  # fetch flat asset &amp; match subject sha256</pre>
        <p class="m">Read filenames and SHA-256 digests strictly from the verified in-toto <code>subject[]</code> list.</p>
      </div>
    </div>

    <div class="block">
      <div class="caption"><a name="channels" style="color:#fff">Channels (same artifact)</a></div>
      <div class="content">
        <table>
          <tr><th>channel</th><th>URL</th></tr>
@@CHANNELS@@
        </table>
        <p class="m">Same bytes, verifiable by the fingerprint below.</p>
      </div>
    </div>

    <div class="block">
      <div class="caption">Info</div>
      <div class="content">
        <address>
          <b>&copy; 2026 ArchivalEra. All rights reserved.</b><br />
          This site is <a href="https://www.gnu.org/licenses/agpl-3.0.html">AGPL-3.0</a>
          &mdash; releases are not; each follows its publisher's terms
          (<a href="catalogue.json">catalogue.json</a>).<br />
          <b>Design homage:</b> this page's layout and colour scheme
          (<span class="mono">#000066</span> on white, the boxed caption headings,
          the fine-ruled tables, the XHTML&nbsp;1.1 skeleton) are modelled on
          <a href="https://he.net/">Hurricane Electric Internet Services</a>
          &mdash; a deliberate tribute to a site that has kept the same plain,
          legible shape for decades. All content here is ours; only the look is borrowed.<br />
          verified_at: <span class="mono">@@VERIFIED@@</span> &middot; @@FP@@
        </address>
      </div>
    </div>

  </div>
</div>
</body>
</html>
""".replace("@@ROWS@@", rows).replace("@@EXROWS@@", ex_rows) \
   .replace("@@NREL@@", str(n_rel)).replace("@@NEXC@@", str(n_exc)) \
   .replace("@@CNT_GEN@@", _cnt(counts, "gen")) \
   .replace("@@CNT_CHK@@", _cnt(counts, "chk")) \
   .replace("@@CNT_BUILD@@", _cnt(counts, "build")) \
   .replace("@@CNT_CAT@@", _cnt(counts, "cat")) \
   .replace("@@CHANNELS@@", ch_rows) \
   .replace("@@VERIFIED@@", html.escape(verified)) \
   .replace("@@FP@@", html.escape(fingerprint))

# ── 自证 ─────────────────────────────────────────────────────────────────────
def _check_real_build(need):
    d = tempfile.mkdtemp()
    try:
        dist = os.path.join(d, "dist")
        build(dist)
        names = set()
        for root, _dirs, files in os.walk(dist):
            for n in files:
                names.add(os.path.relpath(os.path.join(root, n), dist))
        return need <= names and all(not ASSET_SHAPE.search(n) for n in names)
    finally:
        shutil.rmtree(d, ignore_errors=True)


def _dir_hash(root):
    items = []
    for dp, _dn, fs in os.walk(root):
        for f in fs:
            p = os.path.join(dp, f)
            with open(p, "rb") as fh:
                items.append((os.path.relpath(p, root),
                              hashlib.sha256(fh.read()).hexdigest()))
    return hashlib.sha256(repr(sorted(items)).encode()).hexdigest()


def _check_deterministic():
    d1 = tempfile.mkdtemp()
    d2 = tempfile.mkdtemp()
    try:
        build(os.path.join(d1, "a"))
        build(os.path.join(d2, "b"))
        return _dir_hash(os.path.join(d1, "a")) == _dir_hash(os.path.join(d2, "b"))
    finally:
        shutil.rmtree(d1, ignore_errors=True)
        shutil.rmtree(d2, ignore_errors=True)


def _check_publishable_filter():
    d = tempfile.mkdtemp()
    try:
        for fn in ("good.py", ".hidden.py", "note.txt"):
            open(os.path.join(d, fn), "w").close()
        os.makedirs(os.path.join(d, "__pycache__"))
        os.makedirs(os.path.join(d, "subdir"))
        return _publishable(d, (".py",)) == ["good.py"]
    finally:
        shutil.rmtree(d, ignore_errors=True)


def _check_no_pycache_in_dist():
    d = tempfile.mkdtemp()
    try:
        os.makedirs(os.path.join(TOOLS, "__pycache__"), exist_ok=True)
        dist = os.path.join(d, "dist")
        build(dist)
        with open(os.path.join(dist, INDEX_NAME), encoding="utf-8") as fh:
            idx = fh.read()
        bad = [n for _dp, dn, fn in os.walk(dist)
               for n in dn + fn if n == "__pycache__"]
        return "__pycache__" not in idx and not bad
    finally:
        shutil.rmtree(d, ignore_errors=True)
        shutil.rmtree(os.path.join(TOOLS, "__pycache__"), ignore_errors=True)


def _check_license_marked():
    d = tempfile.mkdtemp()
    try:
        dist = os.path.join(d, "dist")
        build(dist)
        with open(os.path.join(dist, INDEX_NAME), encoding="utf-8") as fh:
            idx = fh.read()
        has_lic = os.path.exists(os.path.join(dist, LICENSE_NAME))
        return has_lic and "AGPL-3.0" in idx and f'href="{LICENSE_NAME}"' in idx
    finally:
        shutil.rmtree(d, ignore_errors=True)


def _check_files_manifest_accurate():
    d = tempfile.mkdtemp()
    try:
        dist = os.path.join(d, "dist")
        build(dist)
        with open(os.path.join(dist, FILES_NAME), encoding="utf-8") as fh:
            doc = json.load(fh)
        actual = sorted(os.path.relpath(os.path.join(r, f), dist)
                        for r, _dn, fs in os.walk(dist) for f in fs
                        if f != FILES_NAME)
        return sorted(doc["files"]) == actual
    finally:
        shutil.rmtree(d, ignore_errors=True)


def selftest():
    os.environ["SC_BUILD_SELFTEST"] = "1"
    cases = []
    seen = set()

    def ok(label, fn):
        try:
            cases.append((label, bool(fn()), None))
        except Exception as e:                                    # noqa: BLE001
            cases.append((label, False, repr(e)))

    def must_raise(label, fn, exc=ValueError):
        try:
            fn()
            cases.append((label, False, "未抛异常"))
        except exc:
            cases.append((label, True, None))
        except Exception as e:                                    # noqa: BLE001
            cases.append((label, False, "抛错类型不符 %r" % (e,)))

    ok("校验：合法条目通过", lambda: (validate_release(
        {"id": "a/b@1.0", "base": HTTPS + "x/y/releases/download/t/"}, seen), True)[1])
    ok("校验：合法 v2.1 Immutable + attestation 条目通过", lambda: (validate_release(
        {"id": "a/v2@1.0", "contract": "v2.1", "base": HTTPS + "x/y/releases/download/t/",
         "immutable": True, "commitSha": "a" * 40,
         "attestationPath": "attestations/a/v2/v1.0/attestation.sigstore.json"}, set()), True)[1])
    ok("校验：合法 v2.1 superseded 条目通过 + 渲染英文徽标", lambda: (validate_release(
        {"id": "a/v2@1.0", "contract": "v2.1", "base": HTTPS + "x/y/releases/download/t/",
         "immutable": True, "commitSha": "a" * 40, "status": "superseded", "supersededBy": "v1.1",
         "attestationPath": "attestations/a/v2/v1.0/attestation.sigstore.json"}, set()),
        "[superseded by v1.1]" in _render_releases([{
            "id": "a/v2@1.0", "contract": "v2.1", "base": HTTPS + "x/",
            "status": "superseded", "supersededBy": "v1.1",
        }]))[1])
    must_raise("校验：v2 superseded 缺 supersededBy 拒", lambda: validate_release(
        {"id": "a/v2sup@1.0", "contract": "v2", "base": HTTPS + "x/",
         "immutable": True, "commitSha": "a" * 40, "status": "superseded",
         "attestationPath": "attestations/a/v2sup/v1.0/attestation.sigstore.json"}, set()))
    must_raise("校验：v2 immutable!=True 拒", lambda: validate_release(
        {"id": "a/v2bad@1.0", "contract": "v2", "base": HTTPS + "x/",
         "immutable": False, "commitSha": "a" * 40,
         "attestationPath": "attestations/a/v2bad/v1.0/attestation.sigstore.json"}, set()))
    must_raise("校验：v2 非法 attestationPath（releases/ 撞车）拒", lambda: validate_release(
        {"id": "a/v2rel@1.0", "contract": "v2", "base": HTTPS + "x/",
         "immutable": True, "commitSha": "a" * 40,
         "attestationPath": "releases/a/v2rel/v1.0/attestation.sigstore.json"}, set()))
    must_raise("校验：http base 拒", lambda: validate_release(
        {"id": "a/c@1.0", "base": "http://x/"}, set()))
    must_raise("校验：base 无尾斜杠拒", lambda: validate_release(
        {"id": "a/d@1.0", "base": HTTPS + "x/y"}, set()))
    must_raise("校验：id 重复拒", lambda: validate_release(
        {"id": "a/b@1.0", "base": HTTPS + "x/"}, seen))
    must_raise("校验：id 带空白拒", lambda: validate_release(
        {"id": "a b", "base": HTTPS + "x/"}, set()))
    ok("闸门：asset 形状文件名拒", lambda: _gate_flag("x.oct.zstd.000"))
    ok("闸门：releases/ 路径拒", lambda: _gate_flag("sub/x.md", subdir="releases"))
    ok("闸门：attestations/ 路径放行",
       lambda: not _gate_flag("attestation.sigstore.json", subdir="attestations/o/r/v1"))
    ok("闸门：普通文档放行", lambda: not _gate_flag("contract/v4.md"))

    need = {INDEX_NAME, CATALOGUE_NAME, LICENSE_NAME, SOURCES_NAME, TRUSTED_ROOT_NAME,
            *(f"contract/{rel}" for rel in PUBLISHED_SPECS)}
    ok("真构建：产物齐全 + 无 asset 形状", lambda: _check_real_build(need))
    ok("真构建：attestation.sigstore.json 随站发布且禁越界", _check_attestation_copy)
    ok("确定性：两次构建逐字节一致", _check_deterministic)
    ok("★ 发布过滤：目录 / 点开头 / 非白名单后缀一律不收（__pycache__ 缺陷）",
       _check_publishable_filter)
    ok("★ 真构建：tools/__pycache__ 存在时产物也不含它（端到端）",
       _check_no_pycache_in_dist)
    ok("★ 许可证：页面声明 AGPL-3.0 且 LICENSE 随站发布", _check_license_marked)
    ok("★ files.json 与实际产物逐条相等（同步方照抄，不手写列表）",
       _check_files_manifest_accurate)

    bad = 0
    for label, passed, err in cases:
        print("%s | %s%s" % ("PASS" if passed else "fail", label,
                             "（%s）" % err.splitlines()[0] if err else ""))
        bad += 0 if passed else 1
    print("=== %d PASS / %d FAIL ===" % (len(cases) - bad, bad))
    return 1 if bad else 0


def _gate_flag(name, subdir="."):
    """在临时目录里造一个文件，跑闸门检查；放行返回 False，命中禁行返回 True。"""
    d = tempfile.mkdtemp()
    try:
        p = os.path.join(d, subdir, name)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "w").close()
        return bool(_find_bad_dist_files(d))
    finally:
        shutil.rmtree(d, ignore_errors=True)


def _check_attestation_copy():
    with tempfile.TemporaryDirectory() as td:
        att_root = os.path.join(td, "att")
        rel = "attestations/ArchivalEra/demo/v1.0/attestation.sigstore.json"
        src_p = os.path.join(att_root, rel)
        os.makedirs(os.path.dirname(src_p), exist_ok=True)
        open(src_p, "w", encoding="utf-8").write('{"mediaType":"ok"}\n')
        cat_p = os.path.join(td, "cat.json")
        json.dump({
            "schema": 1, "verified_at": "2026-12-26T00:00:00Z", "excluded": [],
            "releases": [{
                "id": "ArchivalEra/demo@v1.0", "contract": "v2.1", "immutable": True,
                "commitSha": "a" * 40, "attestationPath": rel,
                "base": "https://static.isui.ren/ArchivalEra/demo/releases/download/v1.0/",
            }],
        }, open(cat_p, "w", encoding="utf-8"))
        dist = os.path.join(td, "dist")
        old_env = os.environ.get("CATALOGUE_DERIVED")
        os.environ["CATALOGUE_DERIVED"] = cat_p
        try:
            build(dist, attestations_dir=att_root)
        finally:
            if old_env is None:
                os.environ.pop("CATALOGUE_DERIVED", None)
            else:
                os.environ["CATALOGUE_DERIVED"] = old_env
        return os.path.isfile(os.path.join(dist, rel)) and os.path.isfile(os.path.join(dist, TRUSTED_ROOT_NAME))


def main(argv):
    if "--selftest" in argv:
        return selftest()
    if "--out" not in argv:
        print("用法：build-site.py --out <dir> [--attestations-dir <dir>] | --selftest", file=sys.stderr)
        return 2
    out = argv[argv.index("--out") + 1]
    att_dir = argv[argv.index("--attestations-dir") + 1] if "--attestations-dir" in argv else None
    build(out, attestations_dir=att_dir)
    print("built → %s" % out)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
