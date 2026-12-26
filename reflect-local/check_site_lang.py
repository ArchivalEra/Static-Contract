#!/usr/bin/env python3
"""Site language and publish-surface gate (H1-H9)."""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "zreflect"))
from gate import main_selftest_or, meta, repo  # noqa: E402

GATE = meta(
    "站点语言闸门",
    "HTML 产物必须全英文；废弃契约必须在页面与文档里被标出",
    runs_at="commit",
)

CJK = re.compile(r"[\u3000-\u303f\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\uff00-\uffef]")
EMOJI = re.compile(
    r"[\U0001F300-\U0001FAFF\u2600-\u27BF\u2B50\u2714\u2716"
    r"\u26A1\u2705\u274C\u26A0\uFE0F\u267B\u2611\u2612"
    r"\u2B55\u2B1C\u23F0\u231B\u23E9\u2122\u2717\u2718"
    r"\u2764\u2757\u2753\u2755\u203C]"
)
CIRCLED = re.compile(r"[\u2460-\u24FF\u2776-\u2793]")

AUTHORITY = frozenset({
    "2026-12-06-release-contract-v2.1.md",
    "2026-12-06-license-contract-l2.1.md",
})
DEPRECATED_MARK = re.compile(r"(DEPRECATED|SUPERSEDED IN PART)")

EXPECTED_ARTIFACT = frozenset({
    "index.html",
    "files.json",
    "catalogue.json",
    "sources.json",
    "trusted_root.jsonl",
    "LICENSE",
    "contract/2026-12-06-license-contract-l2.1.md",
    "contract/2026-12-06-release-contract-v2.1.md",
})
ATTESTATION_ARTIFACT_RE = re.compile(
    r"^attestations/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/[A-Za-z0-9._-]+/attestation\.sigstore\.json$"
)


def _cat_abs(root):
    derived = os.path.join(root, "site", "catalogue.live.json")
    if os.path.exists(derived):
        return derived
    return os.environ.get("SC_CATALOGUE", "")


def _build_to(root, tmp, cat=None):
    env = dict(os.environ)
    if cat and os.path.exists(cat):
        env["CATALOGUE_DERIVED"] = cat
    else:
        env.pop("CATALOGUE_DERIVED", None)
    r = subprocess.run(
        [sys.executable, os.path.join(root, "scripts", "build-site.py"), "--out", tmp],
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
        cwd=root,
    )
    return r.returncode, r.stdout + r.stderr


def check_html_lang(html):
    """H1: return up to 5 CJK context snippets found in built HTML."""
    if not CJK.findall(html):
        return []
    out = []
    for m in CJK.finditer(html):
        a = max(0, m.start() - 20)
        b = min(len(html), m.end() + 20)
        out.append(html[a:b].replace("\n", " "))
        if len(out) >= 5:
            break
    return out


def check_publish_surface(dist_dir):
    """H9: published site artifact set must match `EXPECTED_ARTIFACT` (plus verified attestation bundles)."""
    actual = set()
    for walk_root, _dirs, files in os.walk(dist_dir):
        for f in files:
            actual.add(os.path.relpath(os.path.join(walk_root, f), dist_dir).replace(os.sep, "/"))
    extra = sorted(f for f in (actual - EXPECTED_ARTIFACT) if not ATTESTATION_ARTIFACT_RE.fullmatch(f))
    missing = sorted(EXPECTED_ARTIFACT - actual)
    probs = []
    if extra:
        probs.append("H9 extra artifact files: " + ", ".join(extra[:8]))
    if missing:
        probs.append("H9 missing artifact files: " + ", ".join(missing))
    return probs


def _strip_auto_blocks(text):
    for begin, end in (
        ("<!-- AUTO:FACTS -->", "<!-- /AUTO:FACTS -->"),
        ("<!-- AUTO:GATES -->", "<!-- /AUTO:GATES -->"),
    ):
        while begin in text and end in text:
            a = text.index(begin)
            b = text.index(end, a) + len(end)
            text = text[:a] + text[b:]
    return text


def check_published_md(dist_dir):
    """H8: published `.md` files must contain zero CJK, emoji, or circled numerals."""
    probs = []
    mds = sorted(
        os.path.join(walk_root, f)
        for walk_root, _dirs, files in os.walk(dist_dir)
        for f in files
        if f.endswith(".md")
    )
    if not mds:
        return ["H8 no markdown files found in published dist"]
    for p in mds:
        rel = os.path.relpath(p, dist_dir)
        text = _strip_auto_blocks(open(p, encoding="utf-8", errors="replace").read())
        cjk, em, nu = len(CJK.findall(text)), len(EMOJI.findall(text)), len(CIRCLED.findall(text))
        if cjk or em or nu:
            probs.append(f"H8 non-English/symbol characters in {rel}: cjk={cjk} emoji={em} circled={nu}")
    return probs


def _relative_hrefs(html):
    return sorted({
        m for m in re.findall(r'href="([^"#]+)"', html)
        if not m.startswith(("http://", "https://", "mailto:", "#"))
    })


def check_links(html, dist_dir):
    """H5: every relative `href` in `index.html` must resolve inside `dist_dir`."""
    links = _relative_hrefs(html)
    probs = [f"H5 dead relative link: {lnk}" for lnk in links if not os.path.exists(os.path.join(dist_dir, lnk))]
    return probs, len(links)


def _http(url, timeout=20):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "static-contract-gate/1"})
        proxy = os.environ.get("SC_HTTP_PROXY", "").strip()
        if proxy:
            op = urllib.request.build_opener(urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
            with op.open(req, timeout=timeout) as r:
                return r.status, r.read()
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, b""
    except Exception as e:  # noqa: BLE001
        return type(e).__name__, b""


def probe_fallback(base):
    """Return `(fallback_fingerprint, http_status)` for a channel's nonexistent path."""
    code, body = _http(base.rstrip("/") + "/zzz-nonexistent-" + str(os.getpid()) + ".md")
    if body:
        return "sha:" + hashlib.sha256(body).hexdigest(), code
    if isinstance(code, int) and code >= 400:
        return f"HTTP:{code}", code
    return None, code


def _probe_one_link(base, lnk, fb_sha, attempts):
    last_code: object = None
    last_fp: str | None = None
    for _ in range(attempts):
        code, body = _http(base.rstrip("/") + "/" + lnk)
        if body:
            last_code, last_fp = code, "sha:" + hashlib.sha256(body).hexdigest()
            if last_fp != fb_sha:
                return None, None
        elif isinstance(code, int):
            last_code, last_fp = code, f"HTTP:{code}"
            if last_fp != fb_sha:
                return None, None
        else:
            last_code, last_fp = code, None
    if last_fp is None:
        return "unreachable", f"{lnk}({last_code or 'unknown'})"
    if last_fp == fb_sha:
        return "dead", lnk
    return None, None


def _check_one_channel(ch, links, attempts):
    name, base = ch.get("name", "?"), ch.get("base", "")
    if not base:
        return [f"H6 channel missing base: {name}"], None
    fb_sha, fb_code = probe_fallback(base)
    if fb_sha is None:
        return [f"H6 channel fallback probe unreachable ({name}): {fb_code}"], None
    dead, unreachable = [], []
    for lnk in links:
        kind, detail = _probe_one_link(base, lnk, fb_sha, attempts)
        if kind == "dead":
            dead.append(detail)
        elif kind == "unreachable":
            unreachable.append(detail)
    probs = []
    owned = bool(ch.get("owned"))
    tag = "" if owned else " [external warning]"
    for label, items in (("dead", dead), ("unreachable", unreachable)):
        if not items:
            continue
        msg = f"H6 {name}: {len(items)} {label} link(s): {', '.join(items[:6])}"
        probs.append(msg) if owned else print(f"WARN: {msg}{tag}")
    return probs, (name, {"checked": len(links), "dead": len(dead), "unreachable": len(unreachable)})


def check_channels_online(channels, links, attempts=2):
    """H6: content-fingerprint online probe per channel; owned failures block release."""
    probs = []
    stats = {}
    for ch in channels:
        c_probs, item = _check_one_channel(ch, links, attempts)
        probs += c_probs
        if item is not None:
            stats[item[0]] = item[1]
    return probs, stats


def _probe_base_url(url, attempts):
    code = None
    for _ in range(attempts):
        code, body = _http(url)
        if isinstance(code, int) and code == 200 and body:
            return True, code
    return False, code


def _has_derived_exclusions(d):
    exc = d.get("excluded") or []
    va = d.get("verified_at")
    return bool(exc) and isinstance(va, str) and bool(va.strip())


def check_catalogue_bases(cat_path, attempts=2):
    """H7: every non-retracted listed release `base + manifest/licenses` must return HTTP 200."""
    if not os.path.exists(cat_path):
        return [f"H7 missing catalogue: {cat_path}"]
    try:
        d = json.load(open(cat_path, encoding="utf-8"))
    except ValueError as e:
        return [f"H7 bad catalogue JSON: {e}"]
    rel = d.get("releases") or []
    if not rel:
        return [] if _has_derived_exclusions(d) else ["H7 catalogue has zero releases"]
    dead = []
    for r in rel:
        if r.get("status") == "retracted":
            continue
        probe_name = "licenses.json" if r.get("contract") in ("v2", "v2.1") else "manifest.json"
        ok, code = _probe_base_url((r.get("base") or "") + probe_name, attempts)
        if not ok:
            dead.append((r.get("id", "?"), code))
    if dead:
        sample = ", ".join(f"{x[0]}({x[1]})" for x in dead[:5])
        return [f"H7 {len(dead)}/{len(rel)} release base(s) unreachable: {sample}"]
    return []


def check_specs_marked(specs_dir):
    """H3: every non-authority document in `specs/` must carry a deprecation banner."""
    probs = []
    for name in sorted(os.listdir(specs_dir)):
        if not name.endswith(".md") or name in AUTHORITY:
            continue
        head = open(os.path.join(specs_dir, name), encoding="utf-8").read(800)
        if not DEPRECATED_MARK.search(head):
            probs.append(f"H3 missing deprecation banner in specs/{name}")
    return probs


def check_page_marks_deprecated(html, specs_dir):
    """H2: every link to a fully deprecated spec must carry DEPRECATED on its item line."""
    probs = []
    for m in re.finditer(r'<a href="contract/([^"]+)">([^<]*)</a>', html):
        name = m.group(1)
        path = os.path.join(specs_dir, name)
        if not os.path.exists(path):
            probs.append(f"H2 page links to missing spec: {name}")
            continue
        head = open(path, encoding="utf-8").read(800)
        if "DEPRECATED" not in head:
            continue
        line_end = html.find("</li>", m.start())
        line = html[m.start():line_end if line_end > 0 else len(html)]
        if "DEPRECATED" not in line:
            probs.append(f"H2 deprecated spec unmarked on page: {name}")
    return probs


def _check_excluded_reasons(excluded):
    probs = []
    for x in excluded:
        if not isinstance(x, dict):
            continue
        reason = x.get("reason")
        if not isinstance(reason, str) or not reason.strip():
            probs.append(f"H4 excluded entry missing reason: {x.get('repo')}/{x.get('tag')}")
        elif CJK.search(reason):
            probs.append(f"H4 CJK found in excluded reason: {x.get('repo')}/{x.get('tag')}")
    return probs


def _check_release_en(releases):
    probs = []
    for r in releases:
        if not isinstance(r, dict):
            continue
        if CJK.search(r.get("id") or ""):
            probs.append(f"H4 CJK found in release id: {r.get('id')!r}")
        lic = r.get("license")
        if not isinstance(lic, dict):
            continue
        for k in ("id", "url"):
            if CJK.search(lic.get(k) or ""):
                probs.append(f"H4 CJK found in license.{k} of {r.get('id')!r}")
    return probs


def check_catalogue_en(cat_path):
    """H4: public catalogue fields (`note`, `excluded[].reason`, `id`, `license`) must be English."""
    if not os.path.exists(cat_path):
        return [f"H4 missing catalogue: {cat_path}"]
    try:
        d = json.load(open(cat_path, encoding="utf-8"))
    except ValueError as e:
        return [f"H4 bad catalogue JSON: {e}"]
    probs = []
    if isinstance(d.get("note"), str) and CJK.search(d["note"]):
        probs.append("H4 CJK found in catalogue.note")
    probs += _check_excluded_reasons(d.get("excluded") or [])
    probs += _check_release_en(d.get("releases") or [])
    return probs


def _load_online_channels(root):
    try:
        cdoc = json.load(open(os.path.join(root, "site", "channels.json"), encoding="utf-8"))
        chans = cdoc.get("channels") or []
    except (OSError, ValueError):
        return []
    only = os.environ.get("SC_CHANNELS_ONLY", "").strip().lower()
    if not only:
        return chans
    return [c for c in chans if only in (c.get("name", "") + " " + c.get("note", "")).lower()]


def _collect_channel_files(chans):
    rel_by_chan = {}
    for ch in chans:
        b = (ch.get("base") or "").rstrip("/")
        _code, body = _http(b + "/files.json")
        try:
            doc = json.loads(body.decode("utf-8")) if body else {}
            rel_by_chan[ch.get("name")] = doc.get("files") or []
        except (ValueError, UnicodeDecodeError):
            rel_by_chan[ch.get("name")] = []
    return rel_by_chan


def _run_online(root, cat_abs, html):
    probs = []
    chans = _load_online_channels(root)
    rel_by_chan = _collect_channel_files(chans)
    rel = sorted({x for v in rel_by_chan.values() for x in v})
    if not rel and html:
        rel = _relative_hrefs(html)
        print("H6 note: files.json missing, falling back to HTML links")
    for k, v in rel_by_chan.items():
        print(f"H6 files.json {k}: {len(v)} entries")
    if cat_abs:
        h7 = check_catalogue_bases(cat_abs)
        probs += h7
        print("H7 reachability: " + ("all reachable" if not h7 else h7[0][:80]))
    if not (chans and rel):
        return probs
    stats = {}
    for ch in chans:
        own = rel_by_chan.get(ch.get("name")) or []
        if not own:
            print(f"H6 skip {ch.get('name')}: empty files.json")
            continue
        p_, st_ = check_channels_online([ch], own)
        probs += p_
        stats.update(st_)
    for k, v in stats.items():
        print(f"H6 {k}: checked={v['checked']} dead={v['dead']} unreachable={v['unreachable']}")
    return probs


def _check_offline_build(root, cat_abs):
    probs = []
    html = ""
    tmp = tempfile.mkdtemp(prefix="sc-site-")
    try:
        dist_dir = os.path.join(tmp, "dist")
        rc, log = _build_to(root, dist_dir, cat=cat_abs)
        if rc != 0:
            tail = log.strip().splitlines()[-1:] or ["unknown"]
            return [f"site build failed (rc={rc}): {tail[0]}"], ""
        html = open(os.path.join(dist_dir, "index.html"), encoding="utf-8").read()
        hits = check_html_lang(html)
        if hits:
            probs.append(f"H1 CJK found in index.html ({len(CJK.findall(html))}): {hits[:2]!r}")
        link_probs, n_links = check_links(html, dist_dir)
        probs += link_probs
        print(f"H5 links checked: {n_links}")
        h8 = check_published_md(dist_dir)
        h9 = check_publish_surface(dist_dir)
        probs += h8 + h9
        print(f"H8={len(h8)} H9={len(h9)}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return probs, html


def _check_catalogue_source(root, cat_abs):
    if cat_abs:
        return check_catalogue_en(cat_abs)
    fallback = os.path.join(root, "site", "catalogue.json")
    if os.path.exists(fallback):
        print("H4: checked fallback site/catalogue.json")
        return check_catalogue_en(fallback)
    return ["H4: missing both live and fallback catalogue"]


def run(argv=()):
    """Execute offline site language/surface gates (plus `--online` when requested)."""
    root = repo("")
    specs_dir = os.path.join(root, "specs")
    cat_abs = _cat_abs(root)
    probs, html = _check_offline_build(root, cat_abs)
    probs += check_specs_marked(specs_dir)
    probs += _check_catalogue_source(root, cat_abs)
    if html:
        probs += check_page_marks_deprecated(html, specs_dir)
    if "--online" in argv:
        probs += _run_online(root, cat_abs, html)
    else:
        print("H6 online check: skipped (pass --online to enable)")
    for x in probs:
        print(f"  - {x}", file=sys.stderr)
    if probs:
        print(f"check_site_lang: {len(probs)} problem(s)", file=sys.stderr)
        return 1
    print("check_site_lang: ok")
    return 0


def _cases():
    cjk_sample = chr(0x4E2D) + chr(0x6587)

    def h1_catches_cjk():
        return bool(check_html_lang(f"<p>hello {cjk_sample}</p>"))

    def h9_catches_extra_file():
        with tempfile.TemporaryDirectory() as d:
            for rel in EXPECTED_ARTIFACT:
                full = os.path.join(d, rel)
                os.makedirs(os.path.dirname(full), exist_ok=True)
                open(full, "w", encoding="utf-8").write("ok\n")
            att = os.path.join(d, "attestations/ArchivalEra/LLVM-wasm/v1.0/attestation.sigstore.json")
            os.makedirs(os.path.dirname(att), exist_ok=True)
            open(att, "w", encoding="utf-8").write("{}\n")
            if check_publish_surface(d):
                return False
            bad_att = os.path.join(d, "attestations/ArchivalEra/LLVM-wasm/v1.0/payload.wasm")
            open(bad_att, "w", encoding="utf-8").write("bad\n")
            open(os.path.join(d, "STATE.md"), "w", encoding="utf-8").write("leak\n")
            probs = check_publish_surface(d)
            return len(probs) == 1 and "STATE.md" in probs[0] and "payload.wasm" in probs[0]

    def h4_catches_cjk_reason():
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as fh:
            json.dump({"excluded": [{"repo": "a/b", "tag": "v1", "reason": cjk_sample}]}, fh)
            p = fh.name
        try:
            return len(check_catalogue_en(p)) == 1
        finally:
            os.unlink(p)

    def h7_derived_zero_ok():
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as fh:
            json.dump({"verified_at": "2026-12-06T00:00:00Z", "releases": [],
                       "excluded": [{"repo": "a/b", "tag": "v1", "reason": "missing licenses.json"}]}, fh)
            p = fh.name
        try:
            return check_catalogue_bases(p) == []
        finally:
            os.unlink(p)

    def h7_empty_fallback_rejected():
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as fh:
            json.dump({"releases": []}, fh)
            p = fh.name
        try:
            return check_catalogue_bases(p) == ["H7 catalogue has zero releases"]
        finally:
            os.unlink(p)

    return [
        ("sitelang.h1_clean_html", lambda: check_html_lang("<p>English only</p>") == []),
        ("sitelang.h1_rejects_cjk", h1_catches_cjk),
        ("sitelang.h9_surface_exact", h9_catches_extra_file),
        ("sitelang.h4_rejects_cjk_reason", h4_catches_cjk_reason),
        ("sitelang.h7_derived_zero_with_excluded_passes", h7_derived_zero_ok),
        ("sitelang.h7_empty_fallback_rejected", h7_empty_fallback_rejected),
    ]


if __name__ == "__main__":
    sys.exit(main_selftest_or(sys.argv[1:], "check_site_lang", _cases, run))
