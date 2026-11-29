#!/usr/bin/env python3
"""Release Contract v1.2 validator (R1-R6, strictly composing l1.1 L1-L7, fail-closed).

Zero external dependencies, zero network calls.
No silent downgrade:
  - Requires `licenses.json` with exact `"schema": "l1.1"` (rejects `"l1.0"`).
  - Forbids `rights.json`, `right.json`, and `right-dist.json` inside releases.
  - Verifies flat GitHub-safe asset names, `SHA256SUMS.txt` bijection & digests,
    co-distributed `LICENSE`/component notices, and >= 1 payload asset.

Usage:
  python3 tools/check-release-v1.2.py --base <release_dir>
  python3 tools/check-release-v1.2.py <release_dir>
  python3 tools/check-release-v1.2.py --selftest
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import shutil
import sys
import tempfile

NAME_RE = re.compile(r"[A-Za-z0-9_-][A-Za-z0-9._-]*")
SUM_LINE_RE = re.compile(r"^([0-9a-f]{64}) (?:\*| )(\S+)$")
MAX_NAME_LEN = 255
SHA256SUMS_NAME = "SHA256SUMS.txt"
LICENSES_NAME = "licenses.json"
FORBIDDEN_RIGHTS_NAMES = ("rights.json", "right.json", "right-dist.json")
EXIT_OK, EXIT_RED, EXIT_USAGE = 0, 1, 2


def _load_l1():
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "check-license-l1.py")
    spec = importlib.util.spec_from_file_location("check_license_l1", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_L1 = _load_l1()


def is_safe_asset_name(name):
    """R1: return (ok, why) for a flat GitHub Release asset filename."""
    if not isinstance(name, str) or not name:
        return False, "empty name"
    if len(name) > MAX_NAME_LEN:
        return False, f"length {len(name)} > {MAX_NAME_LEN}"
    if "/" in name or "\\" in name or not NAME_RE.fullmatch(name):
        return False, "violates GitHub asset whitelist"
    if ".." in name:
        return False, "contains '..'"
    if name.endswith("."):
        return False, "trailing '.'"
    return True, ""


def _sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _parse_sum_line(lineno, raw, sums):
    m = SUM_LINE_RE.match(raw)
    if not m:
        return f"R2 line {lineno}: invalid sha256sum format"
    digest, fname = m.group(1), m.group(2)
    if fname == SHA256SUMS_NAME:
        return "R2 SHA256SUMS.txt must not list itself"
    ok_name, why = is_safe_asset_name(fname)
    if not ok_name:
        return f"R1 line {lineno} ({fname!r}): {why}"
    if fname in sums:
        return f"R2 duplicate entry for {fname!r}"
    sums[fname] = digest
    return None


def parse_sha256sums(text):
    """R2: parse `SHA256SUMS.txt`; return `(sums_map, problems)`."""
    if not isinstance(text, str) or not text.strip():
        return {}, ["R2 SHA256SUMS.txt is empty"]
    sums = {}
    probs = []
    for lineno, raw in enumerate(text.splitlines(), 1):
        if not raw.strip():
            continue
        err = _parse_sum_line(lineno, raw, sums)
        if err:
            probs.append(err)
    return sums, probs


def _scan_flat_dir(base_dir, ok):
    if not os.path.isdir(base_dir):
        ok("R3 release base directory exists", str(base_dir), False, "missing directory")
        return None
    files = set()
    for name in sorted(os.listdir(base_dir)):
        full = os.path.join(base_dir, name)
        if os.path.islink(full):
            ok("R1 no symlinks in release", name, False, "symlinks forbidden")
            continue
        if os.path.isdir(full):
            ok("R1 flat directory only", name, False, "subdirectories forbidden")
            continue
        if not os.path.isfile(full):
            ok("R1 regular file", name, False, "non-regular entry")
            continue
        valid, why = is_safe_asset_name(name)
        ok(f"R1 asset name ({name})", name, valid, why)
        size = os.path.getsize(full)
        ok(f"R1 non-empty ({name})", f"{size} B", size > 0, "0-byte asset")
        files.add(name)
    return files


def _check_sha256sums_file(base_dir, files, ok):
    if SHA256SUMS_NAME not in files:
        ok("R2 SHA256SUMS.txt exists", SHA256SUMS_NAME, False, "missing checksum manifest")
        return None
    try:
        with open(os.path.join(base_dir, SHA256SUMS_NAME), encoding="utf-8") as fh:
            text = fh.read()
    except (OSError, UnicodeDecodeError) as exc:
        ok("R2 SHA256SUMS.txt readable UTF-8", str(exc), False)
        return None
    sums, s_probs = parse_sha256sums(text)
    ok("R2 SHA256SUMS.txt valid", f"{len(sums)} entries", not s_probs, "; ".join(s_probs))
    return sums


def _verify_checksum_bijection(base_dir, files, sums, ok):
    actual_non_sums = files - {SHA256SUMS_NAME}
    orphans = sorted(actual_non_sums - set(sums))
    missing = sorted(set(sums) - actual_non_sums)
    ok("R3 zero unlisted orphan assets", ", ".join(orphans) or "0", not orphans,
       f"unlisted asset(s): {', '.join(orphans[:5])}")
    ok("R3 zero missing checksummed assets", ", ".join(missing) or "0", not missing,
       f"missing asset(s): {', '.join(missing[:5])}")
    for fname, want in sorted(sums.items()):
        if fname not in actual_non_sums:
            continue
        got = _sha256_file(os.path.join(base_dir, fname))
        ok(f"R3 sha256 match ({fname})", got[:12], got == want,
           f"expected {want[:12]}, got {got[:12]}")


def _collect_license_files(doc, ok):
    meta = {SHA256SUMS_NAME, LICENSES_NAME}
    for lf in sorted(_L1.iter_local_license_files(doc)):
        flat, why = is_safe_asset_name(lf)
        ok(f"R4 referenced license file is flat root asset ({lf})", lf, flat, why)
        if flat:
            meta.add(lf)
    return meta


def _check_licenses(base_dir, files, sums, ok):
    for bad_name in FORBIDDEN_RIGHTS_NAMES:
        if bad_name in files:
            ok("R4 no Einfacht/legacy right(s).json in release", bad_name, False,
               "right*.json belongs to Einfacht source gates; use licenses.json")
    if LICENSES_NAME not in files:
        ok("R4 licenses.json exists", LICENSES_NAME, False, "missing l1.1 licenses.json")
        return {SHA256SUMS_NAME, LICENSES_NAME} | set(FORBIDDEN_RIGHTS_NAMES)
    try:
        with open(os.path.join(base_dir, LICENSES_NAME), encoding="utf-8") as fh:
            doc = json.load(fh)
    except (OSError, ValueError) as exc:
        ok("R4 licenses.json valid JSON", str(exc), False)
        return {SHA256SUMS_NAME, LICENSES_NAME} | set(FORBIDDEN_RIGHTS_NAMES)

    _, l1_probs = _L1.check(doc, base_dir=base_dir, require_schema="l1.1")
    ok("R4 strict l1.1 L1-L7 compliance", "ok" if not l1_probs else l1_probs[0], not l1_probs,
       "; ".join(l1_probs[:3]))
    meta = _collect_license_files(doc, ok)
    if sums is not None:
        uncovered = sorted((meta - {SHA256SUMS_NAME}) - set(sums))
        ok("R4 licenses/notices in SHA256SUMS.txt", ", ".join(uncovered) or "all",
           not uncovered, f"missing from SHA256SUMS.txt: {', '.join(uncovered)}")
    return meta | set(FORBIDDEN_RIGHTS_NAMES)


def check_dir(base_dir):
    """Validate `base_dir` against v1.2 invariants R1-R6; return `(results, problems)`."""
    results = []
    problems = []

    def ok(label, detail, cond, why=None):
        results.append((label, detail, bool(cond)))
        if not cond:
            problems.append(f"{label}: {detail}" + (f" -- {why}" if why else ""))

    files = _scan_flat_dir(base_dir, ok)
    if files is None:
        return results, problems
    if not files:
        ok("R5 non-empty release directory", "0 files", False, "empty release directory")
        return results, problems

    sums = _check_sha256sums_file(base_dir, files, ok)
    if sums is not None:
        _verify_checksum_bijection(base_dir, files, sums, ok)
    meta = _check_licenses(base_dir, files, sums, ok)
    payloads = sorted(files - meta)
    ok("R5 at least one payload asset", f"{len(payloads)} payload(s)", bool(payloads),
       "release has metadata/license files only and zero deliverables")
    return results, problems


def _write_file(base, name, data):
    raw = data.encode("utf-8") if isinstance(data, str) else data
    with open(os.path.join(base, name), "wb") as fh:
        fh.write(raw)


def _regen_sums(base, exclude=()):
    lines = []
    for name in sorted(os.listdir(base)):
        if name == SHA256SUMS_NAME or name in exclude:
            continue
        p = os.path.join(base, name)
        if os.path.isfile(p) and not os.path.islink(p):
            lines.append(f"{_sha256_file(p)}  {name}")
    _write_file(base, SHA256SUMS_NAME, "\n".join(lines) + ("\n" if lines else ""))


def _build_l11_manifest(copyleft, with_notice):
    doc = {
        "schema": "l1.1",
        "name": "octave-full-wasm",
        "version": "0.1.0",
        "copyright": "Copyright (c) ArchivalEra",
        "license": "AGPL-3.0-or-later" if copyleft else "MIT",
        "licenseUrl": (
            "https://www.gnu.org/licenses/agpl-3.0.html"
            if copyleft
            else "https://opensource.org/license/mit"
        ),
        "localLicense": "LICENSE",
    }
    if copyleft:
        doc["source"] = "https://github.com/ArchivalEra/Octave-Full-Wasm"
    if with_notice:
        doc["components"] = {
            "zlib": {
                "name": "zlib",
                "version": "1.3.1",
                "copyright": "Copyright (c) zlib authors",
                "license": "Zlib",
                "licenseUrl": "https://opensource.org/license/zlib",
                "localLicense": "THIRD_PARTY_LICENSES.txt",
            }
        }
    return doc


def _make_valid_release(base, copyleft=True, with_notice=True):
    _write_file(base, "LICENSE", "GNU AFFERO GENERAL PUBLIC LICENSE\n" if copyleft else "MIT License\n")
    _write_file(base, "octave-wasi.wasm", b"\x00asm\x01\x00\x00\x00payload")
    _write_file(base, "octave-linux-x86_64.tar.gz", b"\x1f\x8b\x08\x00archive")
    if with_notice:
        _write_file(base, "THIRD_PARTY_LICENSES.txt", "Copyright (c) zlib authors\nzlib Zlib notice\n")
    doc = _build_l11_manifest(copyleft, with_notice)
    _write_file(base, LICENSES_NAME, json.dumps(doc, indent=2) + "\n")
    _regen_sums(base)


def _run_case(t, mutator, label, want):
    tmp = tempfile.mkdtemp(prefix="v12-selftest-")
    try:
        _make_valid_release(tmp)
        mutator(tmp)
        _, probs = check_dir(tmp)
        t(f"reject ({label}) -> {want}", any(want in p for p in probs))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _selftest_positive(t):
    for label, copyleft, with_notice in (
        ("valid strict l1.1 AGPL multi-asset + notice release -> pass", True, True),
        ("valid strict l1.1 MIT release without source/notice -> pass", False, False),
    ):
        tmp = tempfile.mkdtemp(prefix="v12-ok-")
        try:
            _make_valid_release(tmp, copyleft=copyleft, with_notice=with_notice)
            _, probs = check_dir(tmp)
            t(label, not probs)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    tmp = tempfile.mkdtemp(prefix="v12-bin-")
    try:
        _make_valid_release(tmp, copyleft=False, with_notice=False)
        with open(os.path.join(tmp, SHA256SUMS_NAME), encoding="utf-8") as fh:
            bin_txt = fh.read().replace("  ", " *")
        _write_file(tmp, SHA256SUMS_NAME, bin_txt)
        _, probs = check_dir(tmp)
        t("valid binary '*' sha256sum format -> pass", not probs)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _selftest_r1_r2(t):
    _run_case(t, lambda d: (_write_file(d, "bad name.tar.gz", "x"), _regen_sums(d)), "space in asset name", "R1")
    _run_case(t, lambda d: (_write_file(d, "a..b.wasm", "x"), _regen_sums(d)), "double-dot asset name", "R1")
    _run_case(t, lambda d: (_write_file(d, "trailing.", "x"), _regen_sums(d)), "trailing-dot asset name", "R1")
    _run_case(t, lambda d: os.makedirs(os.path.join(d, "subdir")), "subdirectory in flat release", "R1")
    _run_case(t, lambda d: (_write_file(d, "zero.wasm", b""), _regen_sums(d)), "0-byte payload", "R1")
    if hasattr(os, "symlink"):
        _run_case(t, lambda d: os.symlink("/etc/hosts", os.path.join(d, "sym.wasm")), "symlink in release", "R1")
    else:
        t("R1 symlink unsupported on platform (skip-safe)", True)
    _run_case(t, lambda d: os.unlink(os.path.join(d, SHA256SUMS_NAME)), "missing SHA256SUMS.txt", "R2")
    _run_case(t, lambda d: _write_file(d, SHA256SUMS_NAME, ""), "empty SHA256SUMS.txt", "R2")
    _run_case(t, lambda d: _write_file(d, SHA256SUMS_NAME, "badhash  octave-wasi.wasm\n"), "malformed sha256sum", "R2")
    _run_case(t, lambda d: _write_file(
        d, SHA256SUMS_NAME, open(os.path.join(d, SHA256SUMS_NAME), encoding="utf-8").read()
        + ("a" * 64) + "  octave-wasi.wasm\n"), "duplicate filename in SHA256SUMS.txt", "R2")
    _run_case(t, lambda d: _write_file(
        d, SHA256SUMS_NAME, open(os.path.join(d, SHA256SUMS_NAME), encoding="utf-8").read()
        + ("a" * 64) + "  SHA256SUMS.txt\n"), "self-listed SHA256SUMS.txt", "R2")


def _selftest_r3_r5(t):
    _run_case(t, lambda d: _write_file(d, "orphan.wasm", "extra"), "unlisted orphan asset", "R3")
    _run_case(t, lambda d: os.unlink(os.path.join(d, "octave-wasi.wasm")), "missing checksummed asset", "R3")
    _run_case(t, lambda d: _write_file(d, "octave-wasi.wasm", "tampered"), "sha256 mismatch on disk", "R3")
    _run_case(t, lambda d: (os.unlink(os.path.join(d, LICENSES_NAME)), _regen_sums(d)), "missing licenses.json", "R4")
    _run_case(t, lambda d: (_write_file(d, "rights.json", "{}"), _regen_sums(d)),
              "forbidden deprecated rights.json alongside licenses.json", "R4")
    _run_case(t, lambda d: (_write_file(d, "right.json", "{}"), _regen_sums(d)),
              "forbidden Einfacht right.json in release", "R4")
    _run_case(t, lambda d: (_write_file(d, LICENSES_NAME, "{bad"), _regen_sums(d)), "invalid JSON licenses.json", "R4")
    _run_case(t, lambda d: (_write_file(d, LICENSES_NAME, json.dumps({
        "schema": "l1.0",
        "license": {"id": "MIT", "url": "https://opensource.org/license/mit", "file": "LICENSE"},
    })), _regen_sums(d)), "reject l1.0 inside v1.2 (no silent downgrade)", "R4")
    _run_case(t, lambda d: (_write_file(d, LICENSES_NAME, json.dumps({
        "schema": "l1.1", "name": "x", "version": "1.0.0",
        "license": "AGPL-3.0-only", "licenseUrl": "https://gnu.org/agpl", "localLicense": "LICENSE",
    })), _regen_sums(d)), "copyleft missing source (L3)", "R4")
    _run_case(t, lambda d: (_write_file(d, LICENSES_NAME, json.dumps({
        "schema": "l1.1", "license": "MIT", "licenseUrl": "https://opensource.org/license/mit",
        "localLicense": "LICENSE",
    })), _regen_sums(d)), "l1.1 missing name/version (L6)", "R4")
    _run_case(t, lambda d: (_write_file(d, LICENSES_NAME, json.dumps({
        "schema": "l1.1", "name": "x", "version": "1.0.0",
        "license": "MIT", "licenseUrl": "https://opensource.org/license/mit",
    })), _regen_sums(d)), "l1.1 omitted localLicense (no silent default)", "R4")
    _run_case(t, lambda d: (_write_file(d, "THIRD_PARTY_LICENSES.txt", "wrong text\n"), _regen_sums(d)),
              "l1.1 component copyright missing from notice (L7)", "R4")
    _run_case(t, lambda d: _regen_sums(d, exclude=(LICENSES_NAME,)), "licenses.json omitted from SHA256SUMS", "R4")
    _run_case(t, lambda d: (_write_file(d, LICENSES_NAME, json.dumps({
        "schema": "l1.1", "name": "x", "version": "1.0.0",
        "license": "MIT", "licenseUrl": "https://opensource.org/license/mit", "localLicense": "sub/LICENSE",
    })), _regen_sums(d)), "nested localLicense in flat release", "R4")
    _run_case(t, lambda d: (
        os.unlink(os.path.join(d, "octave-wasi.wasm")),
        os.unlink(os.path.join(d, "octave-linux-x86_64.tar.gz")),
        _regen_sums(d),
    ), "metadata-only release without payload", "R5")


def selftest():
    """Three-tier self-proof: valid / R1-R5 negative / empty & missing dir."""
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

    _selftest_positive(t)
    _selftest_r1_r2(t)
    _selftest_r3_r5(t)

    empty_dir = tempfile.mkdtemp(prefix="v12-empty-")
    try:
        _, p_empty = check_dir(empty_dir)
        t("empty directory -> R5 fail", any("R5" in p for p in p_empty))
    finally:
        shutil.rmtree(empty_dir, ignore_errors=True)

    _, p_missing = check_dir("/nonexistent-v12-release-dir-check")
    t("missing directory -> R3 fail", any("R3" in p for p in p_missing))

    print(f"\n=== {passed} PASS / {failed} FAIL ===")
    return EXIT_OK if failed == 0 else EXIT_RED


def _parse_base_arg(argv):
    if "--base" in argv:
        idx = argv.index("--base")
        if idx + 1 >= len(argv):
            return None
        return argv[idx + 1]
    return argv[0]


def main(argv):
    if not argv:
        print(__doc__)
        return EXIT_USAGE
    if "--selftest" in argv:
        return selftest()
    base_dir = _parse_base_arg(argv)
    if not base_dir:
        print("FATAL: --base requires a directory argument", file=sys.stderr)
        return EXIT_USAGE
    results, problems = check_dir(base_dir)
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
