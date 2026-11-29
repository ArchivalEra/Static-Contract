#!/usr/bin/env python3
"""License & Rights Distribution Contract l1.0 / l1.1 validator (L1-L7, fail-closed).

Zero external dependencies, zero network calls.
Validates standalone `rights.json` (`schema: "l1.0"` or `"l1.1"`) and, when
`--base DIR` is given, verifies co-distributed license/notice files exist, are
non-empty inside the artifact tree, and satisfy declared copyright notices.

Usage:
  python3 tools/check-license-l1.py <rights.json> [--base DIR]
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
    return isinstance(val, str) and val == val.strip() and val.startswith("https://") and len(val) > len("https://")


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
        ok(f"L5 {label} non-empty", f"{relpath} ({size} B)", size > 0, "co-distributed file must not be empty")
        return target_real if size > 0 else None
    return None


def _check_license_obj(doc, base_dir, ok):
    lic = doc.get("license")
    ok("L2 license is object", type(lic).__name__, isinstance(lic, dict), "must be {id, url, file}")
    if not isinstance(lic, dict):
        return None

    lid = lic.get("id")
    ok("L2 license.id is non-empty str", repr(lid)[:40], isinstance(lid, str) and bool(lid.strip()))
    toks = parse_spdx(lid) if isinstance(lid, str) else None
    ok("L2 license.id valid SPDX", repr(lid)[:40], toks is not None, "invalid SPDX expression")

    lurl = lic.get("url")
    ok("L2 license.url is https://", repr(lurl)[:60], is_https_url(lurl), "must point to https:// license text")

    lfile = lic.get("file")
    safe_file = is_safe_relpath(lfile)
    ok("L2 license.file is safe relative path", repr(lfile)[:60], safe_file, "must be co-distributed relative file")
    if base_dir is not None and safe_file:
        _verify_base_file(base_dir, lfile, "license.file", ok)
    return toks


def _check_source(doc, toks, ok):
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


def _is_trimmed_str(val, no_ws=False):
    if not isinstance(val, str) or not val.strip() or val != val.strip():
        return False
    return not (no_ws and any(ch.isspace() for ch in val))


def _check_identity(doc, schema, ok):
    need = schema == "l1.1"
    for key, no_ws in (("name", False), ("version", True)):
        present = key in doc
        if need or present:
            val = doc.get(key)
            ok(f"L6 {key} valid", repr(val)[:40], _is_trimmed_str(val, no_ws=no_ws),
               f"l1.1 requires valid {key}")
    if "copyright" in doc:
        cp = doc.get("copyright")
        ok("L6 copyright non-empty", repr(cp)[:40], _is_trimmed_str(cp), "copyright must be non-empty str")


def _check_notice_copyright(notice_real, cp, idx, ok):
    try:
        with open(notice_real, encoding="utf-8", errors="replace") as fh:
            text = fh.read()
    except OSError as exc:
        ok(f"L7 third_party[{idx}].notice readable", str(exc), False)
        return
    ok(f"L7 third_party[{idx}] copyright in notice", cp[:40], cp in text,
       "notice text must contain declared copyright")


def _check_tp_meta(item, prefix, ok):
    if "version" in item:
        ver = item.get("version")
        ok(f"L7 {prefix}.version valid", repr(ver)[:40], _is_trimmed_str(ver, no_ws=True),
           "third_party.version must be trimmed str without whitespace")
    cp = None
    if "copyright" in item:
        raw_cp = item.get("copyright")
        valid_cp = _is_trimmed_str(raw_cp)
        ok(f"L7 {prefix}.copyright non-empty", repr(raw_cp)[:40], valid_cp,
           "third_party.copyright must be non-empty str")
        if valid_cp:
            cp = raw_cp
    return cp


def _check_one_third_party(item, i, base_dir, ok):
    prefix = f"third_party[{i}]"
    if not isinstance(item, dict):
        ok(f"L4 {prefix} is object", type(item).__name__, False)
        return
    name = item.get("name")
    ok(f"L4 {prefix}.name non-empty", repr(name)[:40], isinstance(name, str) and bool(name.strip()))
    lic = item.get("license")
    ok(f"L4 {prefix}.license is object", type(lic).__name__, isinstance(lic, dict))
    if isinstance(lic, dict):
        tid = lic.get("id")
        ok(f"L4 {prefix}.license.id valid SPDX", repr(tid)[:40], parse_spdx(tid) is not None)
        if "url" in lic:
            ok(f"L4 {prefix}.license.url is https://", repr(lic.get("url"))[:60], is_https_url(lic.get("url")))
    cp = _check_tp_meta(item, prefix, ok)
    if "notice" in item:
        npath = item.get("notice")
        safe_n = is_safe_relpath(npath)
        ok(f"L4 {prefix}.notice safe relative path", repr(npath)[:60], safe_n)
        if base_dir is not None and safe_n:
            n_real = _verify_base_file(base_dir, npath, f"third_party[{i}].notice", ok)
            if n_real is not None and cp is not None:
                _check_notice_copyright(n_real, cp, i, ok)


def _check_third_party(doc, base_dir, ok):
    tp = doc.get("third_party")
    if tp is None:
        return
    ok("L4 third_party is array", type(tp).__name__, isinstance(tp, list))
    if isinstance(tp, list):
        for i, item in enumerate(tp):
            _check_one_third_party(item, i, base_dir, ok)


def check(doc, base_dir=None):
    """Validate `doc` under l1.0/l1.1 invariants L1-L7; return `(results, problems)`."""
    results = []
    problems = []

    def ok(label, detail, cond, why=None):
        results.append((label, detail, bool(cond)))
        if not cond:
            problems.append(f"{label}: {detail}" + (f" -- {why}" if why else ""))

    if not isinstance(doc, dict):
        ok("L1 root is object", type(doc).__name__, False, "rights.json root must be a JSON object")
        return results, problems

    schema = doc.get("schema")
    ok("L1 schema in ('l1.0', 'l1.1')", repr(schema), schema in SCHEMA_IDS,
       "schema must equal 'l1.0' or 'l1.1'")
    _check_identity(doc, schema, ok)
    toks = _check_license_obj(doc, base_dir, ok)
    _check_source(doc, toks, ok)
    _check_third_party(doc, base_dir, ok)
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
        "license": {
            "id": "AGPL-3.0-only",
            "url": "https://www.gnu.org/licenses/agpl-3.0.html",
            "file": "LICENSE",
        },
        "source": {"url": "https://github.com/ArchivalEra/S26-1_202609"},
        "third_party": [
            {
                "name": "katex",
                "version": "0.16.28",
                "copyright": "Copyright (c) 2013-2020 Khan Academy",
                "license": {"id": "MIT", "url": "https://opensource.org/license/mit"},
                "notice": "NOTICE",
            }
        ],
    }


def _selftest_l11_cases(t):
    _, p_ok = check(_good_l11())
    t("valid l1.1 rights.json -> pass", not p_ok)

    for mut, label, want in (
        (lambda d: d.pop("name"), "l1.1 missing name", "L6"),
        (lambda d: d.update(name="  "), "l1.1 blank name", "L6"),
        (lambda d: d.pop("version"), "l1.1 missing version", "L6"),
        (lambda d: d.update(version="1.0 0"), "l1.1 whitespace in version", "L6"),
        (lambda d: d.update(copyright=""), "l1.1 empty copyright", "L6"),
        (lambda d: d["third_party"][0].update(version="0.16 28"), "bad third_party.version", "L7"),
        (lambda d: d["third_party"][0].update(copyright=""), "empty third_party.copyright", "L7"),
    ):
        d = _good_l11()
        mut(d)
        _, probs = check(d)
        t(f"reject ({label}) -> {want}", any(want in p for p in probs))

    tmp = tempfile.mkdtemp(prefix="l11-disk-")
    try:
        with open(os.path.join(tmp, "LICENSE"), "w", encoding="utf-8") as fh:
            fh.write("GNU AFFERO GENERAL PUBLIC LICENSE\n")
        with open(os.path.join(tmp, "NOTICE"), "w", encoding="utf-8") as fh:
            fh.write("Copyright (c) 2013-2020 Khan Academy\n")
        _, p_disk_ok = check(_good_l11(), base_dir=tmp)
        t("L7 valid l1.1 disk copyright in NOTICE -> pass", not p_disk_ok)

        bad_cp = _good_l11()
        bad_cp["third_party"][0]["copyright"] = "Copyright (c) Wrong Entity"
        _, p_disk_bad = check(bad_cp, base_dir=tmp)
        t("L7 mismatched copyright in NOTICE -> fail", any("L7" in p for p in p_disk_bad))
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
        t("L5 valid base dir with LICENSE + NOTICE -> pass", not p_ok)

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
    t("valid AGPL rights.json -> pass", not p_agpl)
    _, p_mit = check(_good_mit())
    t("valid MIT rights.json without source -> pass", not p_mit)

    bad(lambda d: d.pop("schema"), "missing schema", "L1")
    bad(lambda d: d.update(schema="v1.1"), "wrong schema", "L1")
    bad(lambda d: d.pop("license"), "missing license", "L2")
    bad(lambda d: d.update(license="AGPL-3.0-only"), "string license", "L2")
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


def _parse_cli_args(argv):
    if "--base" not in argv:
        return argv[0], None
    idx = argv.index("--base")
    if idx + 1 >= len(argv):
        return None, None
    return argv[0], argv[idx + 1]


def _load_json_file(path):
    if not os.path.isfile(path):
        print(f"FATAL: missing file {path}", file=sys.stderr)
        return None
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError) as exc:
        print(f"FATAL: invalid JSON in {path}: {exc}", file=sys.stderr)
        return None


def main(argv):
    if not argv:
        print(__doc__)
        return EXIT_USAGE
    if "--selftest" in argv:
        return selftest()

    path, base_dir = _parse_cli_args(argv)
    if path is None:
        print("FATAL: --base requires a directory argument", file=sys.stderr)
        return EXIT_USAGE
    doc = _load_json_file(path)
    if doc is None:
        return EXIT_RED

    results, problems = check(doc, base_dir=base_dir)
    for label, detail, ok_ in results:
        print(f"{'PASS' if ok_ else 'fail'} | {label}" + (f" :: {detail}" if detail else ""))
    if problems:
        print("\nProblems:", file=sys.stderr)
        for p in problems:
            print(f"  - {p}", file=sys.stderr)
    n_ok = sum(1 for _, _, ok_ in results if ok_)
    print(f"\n=== {n_ok} PASS / {len(results) - n_ok} FAIL ===")
    return EXIT_OK if not problems else EXIT_RED


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
