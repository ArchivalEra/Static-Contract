#!/usr/bin/env python3
"""License Distribution Contract l1.0 / l1.1 validator (L1-L7, fail-closed).

Zero external dependencies, zero network calls.
No silent downgrade:
  - `--base DIR` strictly requires `DIR/licenses.json` (never falls back to `rights.json`).
  - `"schema": "l1.1"` validates strictly against the S26 flat `licenses.json` contract
    (explicit `name`, `version`, `license` str, `licenseUrl`, `localLicense`,
    `source` str, optional `components` map). No `l1.0` keys or missing-field defaults.
  - `"schema": "l1.0"` validates strictly against historical `l1.0` (`license` obj,
    `source.url` obj, `third_party` list) only when an explicit `l1.0` file is checked.

Note: `right.json` / `right-dist.json` belongs strictly to Einfacht source gates
(`zreflect/check_right.py`), never inside release / `dist/` manifests.

Usage:
  python3 tools/check-license-l1.py <licenses.json> [--base DIR]
  python3 tools/check-license-l1.py --base DIR
  python3 tools/check-license-l1.py --selftest
"""
from __future__ import annotations

import json
import os
import re
import shutil
import sys
import tempfile

SCHEMA_IDS = ("l1.0", "l1.1")
SCHEMA_ID = "l1.1"
DEFAULT_LICENSE_MANIFEST = "licenses.json"
LEGACY_RIGHTS_MANIFEST = "rights.json"
SPDX_TOKEN = re.compile(r"[A-Za-z0-9][A-Za-z0-9.+-]*$")
LICENSE_REF = re.compile(r"LicenseRef-[A-Za-z0-9._-]{1,}$")
COPYLEFT_FAMILIES = ("AGPL", "GPL", "LGPL")
EXIT_OK, EXIT_RED, EXIT_USAGE = 0, 1, 2


def _tokenize_spdx(expr):
    if not isinstance(expr, str) or not expr.strip():
        return None
    if expr != expr.strip() or any(bad in expr for bad in ("  ", "\t", "\n")):
        return None
    toks = re.findall(r"[()]|[^\s()]+", expr)
    return toks or None


def _valid_with(toks, i):
    if i < 1 or i + 1 >= len(toks):
        return False
    ops = ("(", ")", "AND", "OR", "WITH")
    if toks[i - 1] in ops or toks[i + 1] in ops:
        return False
    return not (i + 2 < len(toks) and toks[i + 2] == "WITH")


def _valid_spdx_operand(tok):
    if tok.lower() in ("and", "or", "with"):
        return False
    if tok.startswith("LicenseRef-"):
        return bool(LICENSE_REF.match(tok))
    if not SPDX_TOKEN.match(tok):
        return False
    return "-AND-" not in tok and "-OR-" not in tok and not tok.endswith(("-AND", "-OR"))


def _step_spdx(toks, i, depth, expect_operand):
    tok = toks[i]
    if tok == "(":
        return (depth + 1, True) if expect_operand else None
    if tok == ")":
        return (depth - 1, False) if not expect_operand and depth > 0 else None
    if tok in ("AND", "OR", "WITH"):
        if expect_operand or (tok == "WITH" and not _valid_with(toks, i)):
            return None
        return (depth, True)
    if not expect_operand or not _valid_spdx_operand(tok):
        return None
    return (depth, False)


def parse_spdx(expr):
    """Validate SPDX expression grammar (aligned with check-release-v4.py V11).

    Returns token list on success, or None on syntax error.
    Does not check the SPDX license list vocabulary.
    """
    toks = _tokenize_spdx(expr)
    if not toks:
        return None
    state = (0, True)
    for i in range(len(toks)):
        state = _step_spdx(toks, i, *state)
        if state is None:
            return None
    depth, expect_operand = state
    return toks if depth == 0 and not expect_operand else None


def is_https_url(val):
    """Return True iff `val` is a non-empty `https://` URL with host/path."""
    return (
        isinstance(val, str)
        and val == val.strip()
        and val.startswith("https://")
        and len(val) > len("https://")
    )


def is_safe_relpath(val):
    """Return True iff `val` is a safe relative path within an artifact tree."""
    if not isinstance(val, str) or not val or val != val.strip():
        return False
    if val.startswith("/") or "\\" in val or "://" in val or "\x00" in val:
        return False
    parts = val.split("/")
    return all(part not in ("", ".", "..") for part in parts)


def requires_source(tokens):
    """Return True iff any license token in `tokens` belongs to AGPL/GPL/LGPL."""
    for i, tok in enumerate(tokens or ()):
        if tok in ("(", ")", "AND", "OR", "WITH"):
            continue
        if i > 0 and tokens[i - 1] == "WITH":
            continue
        up = tok.upper()
        if any(up == fam or up.startswith(fam + "-") for fam in COPYLEFT_FAMILIES):
            return True
    return False


def _is_trimmed_str(val, no_ws=False):
    if not isinstance(val, str) or not val.strip() or val != val.strip():
        return False
    return not (no_ws and any(ch.isspace() for ch in val))


def _verify_base_file(base_dir, relpath, label, ok):
    """L5: verify `relpath` exists inside `base_dir` as a non-empty non-symlink file."""
    base_real = os.path.realpath(base_dir)
    if not os.path.isdir(base_real):
        ok(f"L5 {label} base dir exists", str(base_dir), False, "artifact base directory missing")
        return None
    cur = base_real
    parts = relpath.split("/")
    for idx, seg in enumerate(parts):
        cur = os.path.join(cur, seg)
        if os.path.islink(cur):
            ok(f"L5 {label} no symlink", relpath, False, "symlink escape is forbidden")
            return None
        if idx < len(parts) - 1 and not os.path.isdir(cur):
            ok(f"L5 {label} parent dir exists", relpath, False, "missing file in artifact tree")
            return None
    target_real = os.path.realpath(cur)
    try:
        inside = os.path.commonpath((base_real, target_real)) == base_real
    except ValueError:
        inside = False
    if not inside:
        ok(f"L5 {label} inside base", relpath, False, "path escapes artifact root")
        return None
    is_file = os.path.isfile(target_real)
    ok(f"L5 {label} file exists", relpath, is_file, "co-distributed file missing from artifact tree")
    if is_file:
        size = os.path.getsize(target_real)
        ok(f"L5 {label} non-empty", f"{relpath} ({size} B)", size > 0,
           "co-distributed file must not be empty")
        return target_real if size > 0 else None
    return None


def _reject_forbidden_keys(doc, keys, prefix, ok):
    for key in keys:
        if key in doc:
            ok(f"L1 forbidden {prefix} key", key, False, f"unexpected key {key!r} for {prefix}")


# --- Strict l1.1 (S26 flat canonical schema in licenses.json) ---


def _check_l11_root(doc, base_dir, ok):
    _reject_forbidden_keys(doc, ("third_party",), "l1.1", ok)
    for key, no_ws in (("name", False), ("version", True)):
        val = doc.get(key)
        ok(f"L6 {key} valid", repr(val)[:40], _is_trimmed_str(val, no_ws=no_ws),
           f"l1.1 requires explicit non-empty {key}")
    if "copyright" in doc:
        cp = doc.get("copyright")
        ok("L6 copyright non-empty", repr(cp)[:40], _is_trimmed_str(cp), "copyright must be non-empty str")

    lid = doc.get("license")
    toks = parse_spdx(lid) if isinstance(lid, str) else None
    ok("L2 license is non-empty SPDX str", repr(lid)[:40], isinstance(lid, str) and toks is not None,
       "l1.1 license must be an SPDX string (no nested object)")
    lurl = doc.get("licenseUrl")
    ok("L2 licenseUrl is https://", repr(lurl)[:60], is_https_url(lurl),
       "l1.1 requires https:// licenseUrl")
    lfile = doc.get("localLicense")
    safe_file = is_safe_relpath(lfile)
    ok("L2 localLicense is safe relative path", repr(lfile)[:60], safe_file,
       "l1.1 requires explicit relative localLicense path")
    if base_dir is not None and safe_file:
        _verify_base_file(base_dir, lfile, "localLicense", ok)
    return toks, (lfile if safe_file else None)


def _check_l11_source(doc, toks, ok):
    copyleft = requires_source(toks)
    if "sourceUrl" in doc:
        ok("L3 use source instead of sourceUrl", "sourceUrl", False, "use 'source' string in l1.1")
    src = doc.get("source")
    if copyleft:
        ok("L3 copyleft requires https:// source", repr(src)[:60], is_https_url(src),
           "AGPL/GPL/LGPL requires https:// source string")
    elif src is not None:
        ok("L3 source is https:// str", repr(src)[:60], is_https_url(src),
           "l1.1 source must be an https:// string")


def _check_notice_copyright(notice_real, cp, label, ok):
    try:
        with open(notice_real, encoding="utf-8", errors="replace") as fh:
            text = fh.read()
    except OSError as exc:
        ok(f"L7 {label} notice readable", str(exc), False)
        return
    ok(f"L7 {label} copyright in notice", cp[:40], cp in text,
       "localLicense notice text must contain declared copyright")


def _check_l11_comp_meta(item, prefix, ok):
    if "version" in item:
        ver = item.get("version")
        ok(f"L7 {prefix}.version valid", repr(ver)[:40], _is_trimmed_str(ver, no_ws=True),
           "component version must be trimmed str without whitespace")
    if "copyright" not in item:
        return None
    cp = item.get("copyright")
    valid = _is_trimmed_str(cp)
    ok(f"L7 {prefix}.copyright non-empty", repr(cp)[:40], valid, "component copyright must be non-empty str")
    return cp if valid else None


def _check_l11_one_component(slug, item, base_dir, root_lfile, ok):
    prefix = f"components.{slug}"
    if not isinstance(item, dict):
        ok(f"L4 {prefix} is object", type(item).__name__, False)
        return
    _reject_forbidden_keys(item, ("notice",), prefix, ok)
    ok(f"L4 {prefix}.name valid", repr(item.get("name"))[:40], _is_trimmed_str(item.get("name")),
       "l1.1 component requires explicit non-empty name")
    lic = item.get("license")
    ok(f"L4 {prefix}.license valid SPDX", repr(lic)[:40], isinstance(lic, str) and parse_spdx(lic) is not None,
       "l1.1 component license must be an SPDX string")
    if "licenseUrl" in item:
        ok(f"L4 {prefix}.licenseUrl is https://", repr(item.get("licenseUrl"))[:60],
           is_https_url(item.get("licenseUrl")))
    cp = _check_l11_comp_meta(item, prefix, ok)
    if "localLicense" in item:
        lpath = item.get("localLicense")
        safe_l = is_safe_relpath(lpath)
        ok(f"L4 {prefix}.localLicense safe relative path", repr(lpath)[:60], safe_l)
        if base_dir is not None and safe_l:
            n_real = _verify_base_file(base_dir, lpath, f"{prefix}.localLicense", ok)
            if n_real is not None and cp is not None and lpath != root_lfile:
                _check_notice_copyright(n_real, cp, prefix, ok)


def _check_l11_components(doc, base_dir, root_lfile, ok):
    comps = doc.get("components")
    if comps is None:
        return
    if not isinstance(comps, dict):
        ok("L4 components is object map", type(comps).__name__, False,
           "l1.1 components must be a JSON object keyed by slug")
        return
    for slug, item in comps.items():
        if not _is_trimmed_str(slug, no_ws=True):
            ok("L4 component slug valid", repr(slug)[:40], False, "component key must be non-empty trimmed slug")
            continue
        _check_l11_one_component(slug, item, base_dir, root_lfile, ok)


# --- Strict legacy l1.0 (isolated for explicit l1.0 manifests only) ---


def _check_l10_root(doc, base_dir, ok):
    _reject_forbidden_keys(doc, ("licenseUrl", "localLicense", "components"), "l1.0", ok)
    lic = doc.get("license")
    ok("L2 license is object", type(lic).__name__, isinstance(lic, dict), "must be {id, url, file}")
    if not isinstance(lic, dict):
        return None
    lid = lic.get("id")
    ok("L2 license.id is non-empty str", repr(lid)[:40], isinstance(lid, str) and bool(lid.strip()))
    toks = parse_spdx(lid) if isinstance(lid, str) else None
    ok("L2 license.id valid SPDX", repr(lid)[:40], toks is not None, "invalid SPDX expression")
    ok("L2 license.url is https://", repr(lic.get("url"))[:60], is_https_url(lic.get("url")))
    lfile = lic.get("file")
    safe_file = is_safe_relpath(lfile)
    ok("L2 license.file is safe relative path", repr(lfile)[:60], safe_file)
    if base_dir is not None and safe_file:
        _verify_base_file(base_dir, lfile, "license.file", ok)
    return toks


def _check_l10_source(doc, toks, ok):
    copyleft = requires_source(toks)
    src = doc.get("source")
    if copyleft:
        ok("L3 copyleft requires source object", type(src).__name__, isinstance(src, dict),
           "AGPL/GPL/LGPL requires source.url")
    elif src is not None:
        ok("L3 source is object", type(src).__name__, isinstance(src, dict))
    if isinstance(src, dict):
        surl = src.get("url")
        ok("L3 source.url is https://", repr(surl)[:60], is_https_url(surl),
           "corresponding source url must start with https://")


def _check_l10_one_third_party(i, item, base_dir, ok):
    prefix = f"third_party[{i}]"
    if not isinstance(item, dict):
        ok(f"L4 {prefix} is object", type(item).__name__, False)
        return
    ok(f"L4 {prefix}.name non-empty", repr(item.get("name"))[:40], _is_trimmed_str(item.get("name")))
    lic = item.get("license")
    ok(f"L4 {prefix}.license is object", type(lic).__name__, isinstance(lic, dict))
    if isinstance(lic, dict):
        tid = lic.get("id")
        ok(f"L4 {prefix}.license.id valid SPDX", repr(tid)[:40], parse_spdx(tid) is not None)
        if "url" in lic:
            ok(f"L4 {prefix}.license.url is https://", repr(lic.get("url"))[:60],
               is_https_url(lic.get("url")))
    if "notice" in item:
        npath = item.get("notice")
        safe_n = is_safe_relpath(npath)
        ok(f"L4 {prefix}.notice safe relative path", repr(npath)[:60], safe_n)
        if base_dir is not None and safe_n:
            _verify_base_file(base_dir, npath, f"{prefix}.notice", ok)


def _check_l10_third_party(doc, base_dir, ok):
    tp = doc.get("third_party")
    if tp is None:
        return
    if not isinstance(tp, list):
        ok("L4 third_party is array", type(tp).__name__, False)
        return
    for i, item in enumerate(tp):
        _check_l10_one_third_party(i, item, base_dir, ok)


def iter_local_license_files(doc):
    """Return explicit local license/notice paths declared in `doc`."""
    if not isinstance(doc, dict):
        return set()
    schema = doc.get("schema")
    if schema == "l1.1":
        files = {lf} if isinstance((lf := doc.get("localLicense")), str) else set()
        comps = doc.get("components")
        if isinstance(comps, dict):
            files.update(
                val for item in comps.values()
                if isinstance(item, dict) and isinstance((val := item.get("localLicense")), str)
            )
        return files
    lic = doc.get("license")
    files = {lic["file"]} if isinstance(lic, dict) and isinstance(lic.get("file"), str) else set()
    tp = doc.get("third_party")
    if isinstance(tp, list):
        files.update(
            val for item in tp
            if isinstance(item, dict) and isinstance((val := item.get("notice")), str)
        )
    return files


def check(doc, base_dir=None, require_schema=None):
    """Validate `doc` strictly against `"l1.1"` or `"l1.0"` (no silent downgrade)."""
    results = []
    problems = []

    def ok(label, detail, cond, why=None):
        results.append((label, detail, bool(cond)))
        if not cond:
            problems.append(f"{label}: {detail}" + (f" -- {why}" if why else ""))

    if not isinstance(doc, dict):
        ok("L1 root is object", type(doc).__name__, False, "manifest root must be a JSON object")
        return results, problems

    schema = doc.get("schema")
    allowed = (require_schema,) if require_schema is not None else SCHEMA_IDS
    ok(f"L1 schema in {allowed}", repr(schema), schema in allowed,
       f"schema must equal {' or '.join(allowed)}")
    if schema == "l1.1":
        toks, root_lfile = _check_l11_root(doc, base_dir, ok)
        _check_l11_source(doc, toks, ok)
        _check_l11_components(doc, base_dir, root_lfile, ok)
    elif schema == "l1.0":
        toks = _check_l10_root(doc, base_dir, ok)
        _check_l10_source(doc, toks, ok)
        _check_l10_third_party(doc, base_dir, ok)
    else:
        ok("L2 schema required before license validation", repr(schema), False)
    return results, problems


def _good_agpl():
    return {
        "schema": "l1.0",
        "license": {
            "id": "AGPL-3.0-only",
            "url": "https://www.gnu.org/licenses/agpl-3.0.html",
            "file": "LICENSE",
        },
        "source": {"url": "https://github.com/ArchivalEra/isui.ren-heart"},
    }


def _good_mit():
    return {
        "schema": "l1.0",
        "license": {
            "id": "MIT",
            "url": "https://opensource.org/license/mit",
            "file": "LICENSE",
        },
    }


def _good_l11():
    return {
        "schema": "l1.1",
        "name": "s26-site",
        "version": "1.0.0",
        "copyright": "Copyright (c) ArchivalEra",
        "license": "AGPL-3.0-only",
        "licenseUrl": "https://www.gnu.org/licenses/agpl-3.0.html",
        "localLicense": "LICENSE",
        "source": "https://github.com/ArchivalEra/S26-1_202609",
        "components": {
            "site_code": {
                "name": "S26-1 Site",
                "version": "1.0.0",
                "license": "AGPL-3.0-only",
                "licenseUrl": "https://www.gnu.org/licenses/agpl-3.0.html",
                "localLicense": "LICENSE",
                "copyright": "Copyright (c) ArchivalEra",
            },
            "katex": {
                "name": "KaTeX",
                "version": "0.16.28",
                "license": "MIT",
                "licenseUrl": "https://github.com/KaTeX/KaTeX/blob/main/LICENSE",
                "localLicense": "THIRD_PARTY_LICENSES.txt",
                "copyright": "Copyright (c) 2013-2020 Khan Academy",
            },
        },
    }


def _selftest_l11_cases(t):
    _, p_ok = check(_good_l11())
    t("valid strict l1.1 licenses.json -> pass", not p_ok)

    for mut, label, want in (
        (lambda d: d.pop("name"), "l1.1 missing name", "L6"),
        (lambda d: d.update(name="  "), "l1.1 blank name", "L6"),
        (lambda d: d.pop("version"), "l1.1 missing version", "L6"),
        (lambda d: d.update(version="1.0 0"), "l1.1 whitespace in version", "L6"),
        (lambda d: d.update(copyright=""), "l1.1 empty copyright", "L6"),
        (lambda d: d.pop("localLicense"), "l1.1 omitted localLicense (no silent default)", "L2"),
        (lambda d: d.pop("licenseUrl"), "l1.1 missing licenseUrl", "L2"),
        (lambda d: d.update(license={"id": "MIT", "url": "https://x.y/m", "file": "LICENSE"}),
         "l1.1 object license (no mixed l1.0 dialect)", "L2"),
        (lambda d: d.pop("source"), "l1.1 AGPL missing source", "L3"),
        (lambda d: d.update(source={"url": "https://github.com/a/b"}),
         "l1.1 object source (no mixed l1.0 dialect)", "L3"),
        (lambda d: d.update(third_party=[]), "l1.1 forbidden third_party key", "L1"),
        (lambda d: d["components"].update(katex=[]), "l1.1 non-object component", "L4"),
        (lambda d: d["components"]["katex"].pop("name"), "l1.1 component missing name", "L4"),
        (lambda d: d["components"]["katex"].update(notice="THIRD_PARTY_LICENSES.txt"),
         "l1.1 component forbidden notice alias", "katex"),
        (lambda d: d["components"]["katex"].update(version="0.16 28"), "bad components.version", "L7"),
        (lambda d: d["components"]["katex"].update(copyright=""), "empty components.copyright", "L7"),
    ):
        d = _good_l11()
        mut(d)
        _, probs = check(d)
        t(f"reject ({label}) -> {want}", any(want in p for p in probs))

    _, p_req = check(_good_agpl(), require_schema="l1.1")
    t("require_schema='l1.1' rejects l1.0 (no silent downgrade)", any("L1" in p for p in p_req))

    tmp = tempfile.mkdtemp(prefix="l11-disk-")
    try:
        with open(os.path.join(tmp, "LICENSE"), "w", encoding="utf-8") as fh:
            fh.write("GNU AFFERO GENERAL PUBLIC LICENSE\nCopyright (C) 2007 FSF\n")
        with open(os.path.join(tmp, "THIRD_PARTY_LICENSES.txt"), "w", encoding="utf-8") as fh:
            fh.write("Copyright (c) 2013-2020 Khan Academy\n")
        _, p_disk_ok = check(_good_l11(), base_dir=tmp)
        t("L7 valid l1.1 disk copyright in notice + FSF root LICENSE -> pass", not p_disk_ok)

        bad_cp = _good_l11()
        bad_cp["components"]["katex"]["copyright"] = "Copyright (c) Wrong Entity"
        _, p_disk_bad = check(bad_cp, base_dir=tmp)
        t("L7 mismatched copyright in notice -> fail", any("L7" in p for p in p_disk_bad))

        with open(os.path.join(tmp, "rights.json"), "w", encoding="utf-8") as fh:
            fh.write(json.dumps(_good_agpl()))
        _, p_err = _resolve_manifest_path(None, tmp)
        t("--base DIR rejects missing licenses.json without rights.json fallback", bool(p_err))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _selftest_disk_cases(t):
    tmp = tempfile.mkdtemp(prefix="l1-selftest-")
    try:
        with open(os.path.join(tmp, "LICENSE"), "w", encoding="utf-8") as fh:
            fh.write("GNU AFFERO GENERAL PUBLIC LICENSE\n")
        with open(os.path.join(tmp, "NOTICE"), "w", encoding="utf-8") as fh:
            fh.write("Third-party notices\n")
        doc_tp = _good_agpl()
        doc_tp["third_party"] = [
            {"name": "preact", "license": {"id": "MIT", "url": "https://opensource.org/license/mit"}, "notice": "NOTICE"}
        ]
        _, p_ok = check(doc_tp, base_dir=tmp)
        t("L5 valid l1.0 base dir with LICENSE + NOTICE -> pass", not p_ok)

        missing_doc = _good_mit()
        missing_doc["license"]["file"] = "MISSING_LICENSE"
        _, p_miss = check(missing_doc, base_dir=tmp)
        t("L5 missing license.file under --base -> fail", any("L5" in x for x in p_miss))

        with open(os.path.join(tmp, "EMPTY"), "w", encoding="utf-8") as fh:
            fh.write("")
        empty_doc = _good_mit()
        empty_doc["license"]["file"] = "EMPTY"
        _, p_emp = check(empty_doc, base_dir=tmp)
        t("L5 0-byte license.file under --base -> fail", any("L5" in x for x in p_emp))

        os.makedirs(os.path.join(tmp, "adir"), exist_ok=True)
        dir_doc = _good_mit()
        dir_doc["license"]["file"] = "adir"
        _, p_dir = check(dir_doc, base_dir=tmp)
        t("L5 directory as license.file under --base -> fail", any("L5" in x for x in p_dir))

        if hasattr(os, "symlink"):
            outside = os.path.join(os.path.dirname(tmp), "outside-secret.txt")
            sym = os.path.join(tmp, "SYM_LICENSE")
            os.symlink(outside, sym)
            sym_doc = _good_mit()
            sym_doc["license"]["file"] = "SYM_LICENSE"
            _, p_sym = check(sym_doc, base_dir=tmp)
            t("L5 symlink license.file under --base -> fail", any("L5" in x for x in p_sym))
        else:
            t("L5 symlink unsupported on platform (skip-safe)", True)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def selftest():
    """Three-tier self-proof: passes when valid / fails on violations / fails on empty."""
    passed = 0
    failed = 0

    def t(label, cond):
        nonlocal passed, failed
        if cond:
            print(f"PASS | {label}")
            passed += 1
        else:
            print(f"fail | {label}")
            failed += 1

    def bad(mut, label, want):
        d = _good_agpl()
        mut(d)
        _, probs = check(d)
        t(f"reject ({label}) -> {want}", any(want in p for p in probs))

    for expr in ("MIT", "Apache-2.0 WITH LLVM-exception", "GPL-3.0-or-later AND LicenseRef-custom"):
        t(f"SPDX accept: {expr}", parse_spdx(expr) is not None)
    for expr in ("", "MIT OR", "GPL-3.0-OR-later", "A WITH B WITH C", "LicenseRef-"):
        t(f"SPDX reject: {expr!r}", parse_spdx(expr) is None)

    _, p_agpl = check(_good_agpl())
    t("valid l1.0 AGPL manifest -> pass", not p_agpl)
    _, p_mit = check(_good_mit())
    t("valid l1.0 MIT manifest without source -> pass", not p_mit)

    bad(lambda d: d.pop("schema"), "missing schema", "L1")
    bad(lambda d: d.update(schema="v1.1"), "wrong schema", "L1")
    bad(lambda d: d.pop("license"), "missing license", "L2")
    bad(lambda d: d.update(license="AGPL-3.0-only"), "l1.0 string license", "L2")
    bad(lambda d: d["license"].update(id="GPL-3.0-OR-later"), "hyphen OR trap", "L2")
    bad(lambda d: d["license"].update(url="http://gnu.org/agpl"), "plain http license.url", "L2")
    bad(lambda d: d["license"].update(url="https://"), "bare https:// license.url", "L2")
    bad(lambda d: d["license"].update(file="../LICENSE"), "parent traversal in file", "L2")
    bad(lambda d: d["license"].update(file="/etc/passwd"), "absolute license.file", "L2")
    bad(lambda d: d.pop("source"), "copyleft missing source", "L3")
    bad(lambda d: d["source"].update(url="http://github.com/x/y"), "plain http source.url", "L3")
    bad(lambda d: d.update(third_party="bad"), "non-list third_party", "L4")
    bad(lambda d: d.update(third_party=[{"name": "", "license": {"id": "MIT"}}]), "empty third_party name", "L4")
    bad(lambda d: d.update(third_party=[{"name": "x", "license": {"id": "MIT", "url": "http://x"}}]),
        "third_party plain http", "L4")
    bad(lambda d: d.update(third_party=[{"name": "x", "license": {"id": "MIT"}, "notice": "../n"}]),
        "third_party unsafe notice path", "L4")

    _selftest_disk_cases(t)
    _selftest_l11_cases(t)

    _, p_list = check([])
    t("empty/non-object root [] -> L1", any("L1" in p for p in p_list))
    _, p_empty = check({})
    t("empty object {} -> L1+L2", any("L1" in p for p in p_empty) and any("L2" in p for p in p_empty))

    print(f"\n=== {passed} PASS / {failed} FAIL ===")
    return EXIT_OK if failed == 0 else EXIT_RED


def _resolve_manifest_path(manifest_path, base_dir):
    if manifest_path is not None:
        return manifest_path, None
    if base_dir is None:
        return None, "missing manifest path"
    cand = os.path.join(base_dir, DEFAULT_LICENSE_MANIFEST)
    legacy = os.path.join(base_dir, LEGACY_RIGHTS_MANIFEST)
    if os.path.isfile(legacy):
        return None, "deprecated rights.json found in directory; remove rights.json and use licenses.json"
    if not os.path.isfile(cand):
        return None, f"missing {DEFAULT_LICENSE_MANIFEST} in {base_dir}"
    return cand, None


def _parse_cli_args(argv):
    base_dir = None
    pos = []
    i = 0
    while i < len(argv):
        if argv[i] == "--base":
            if i + 1 >= len(argv):
                return None, None
            base_dir = argv[i + 1]
            i += 2
        else:
            pos.append(argv[i])
            i += 1
    if len(pos) > 1 or (not pos and base_dir is None):
        return None, None
    return (pos[0] if pos else None), base_dir


def _load_json_file(path):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh), None
    except (OSError, ValueError) as exc:
        return None, str(exc)


def _print_report(results, problems):
    for label, detail, ok_ in results:
        print(f"{'PASS' if ok_ else 'fail'} | {label}" + (f" :: {detail}" if detail else ""))
    if problems:
        print("\nProblems:", file=sys.stderr)
        for p in problems:
            print(f"  - {p}", file=sys.stderr)
    n_ok = sum(1 for _, _, ok_ in results if ok_)
    print(f"\n=== {n_ok} PASS / {len(results) - n_ok} FAIL ===")


def _check_legacy_filename_mismatch(manifest_path, doc):
    if (
        os.path.basename(manifest_path) == LEGACY_RIGHTS_MANIFEST
        and isinstance(doc, dict)
        and doc.get("schema") != "l1.0"
    ):
        return "rights.json only supports legacy schema 'l1.0'; l1.1 must use licenses.json"
    return None


def main(argv):
    if not argv:
        print(__doc__)
        return EXIT_USAGE
    if "--selftest" in argv:
        return selftest()
    raw_path, base_dir = _parse_cli_args(argv)
    if raw_path is None and base_dir is None:
        print("FATAL: provide <licenses.json> or --base DIR", file=sys.stderr)
        return EXIT_USAGE
    manifest_path, path_err = _resolve_manifest_path(raw_path, base_dir)
    if path_err:
        print(f"FATAL: {path_err}", file=sys.stderr)
        return EXIT_RED
    doc, err = _load_json_file(manifest_path)
    if err is not None:
        print(f"FATAL: cannot read {manifest_path}: {err}", file=sys.stderr)
        return EXIT_RED
    fname_err = _check_legacy_filename_mismatch(manifest_path, doc)
    if fname_err:
        print(f"FATAL: {fname_err}", file=sys.stderr)
        return EXIT_RED
    results, problems = check(doc, base_dir=base_dir)
    _print_report(results, problems)
    return EXIT_OK if not problems else EXIT_RED


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
