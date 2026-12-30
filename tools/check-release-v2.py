#!/usr/bin/env python3
"""Release Contract v2 local pre-publish fast gate (R1-R4, 0.1s pure offline Python).

Zero third-party dependencies, zero network calls, zero JVM/Docker invocation.
ORT runs upstream in CI/source gates (`tools/ort/`, `tools/check-ort.py`); this tool
stays a strict sub-second offline check on the final release `dist/` directory so manual
tampering or CI bypasses cannot ship.
No waivers and no silent downgrade:
  - Requires `licenses.json` with `"schema": "l2.2"` (or backward-compatible `"l2.1"`) passing L1-L8 (SPDX + ORT
    `license-classifications.yml` + OSADL compatibility matrix, ZERO waivers/resolutions).
  - Forbids `rights.json`, `right.json`, `right-dist.json`, `waivers.json`, `.ort.yml`,
    `resolutions.yml`, `SHA256SUMS*`, detached signature artifacts (`*.sig`, `*.minisig`,
    `*.asc`, `*.sigstore.json`), and v4 `manifest.json` inside staged v2 releases.

Usage:
  python3 tools/check-release-v2.py --base <release_dir> [--tag <tag>]
  python3 tools/check-release-v2.py <release_dir>
  python3 tools/check-release-v2.py --selftest
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import sys
import tempfile

NAME_RE = re.compile(r"[A-Za-z0-9_-][A-Za-z0-9._-]*")
MAX_NAME_LEN = 255
LICENSES_NAME = "licenses.json"
MANIFEST_NAME = "manifest.json"
FORBIDDEN_RIGHTS_NAMES = (
    "rights.json", "right.json", "right-dist.json", "waivers.json", ".ort.yml", "resolutions.yml",
)
FORBIDDEN_SIG_SUFFIXES = (".sig", ".minisig", ".asc", ".sigstore.json")
EXIT_OK, EXIT_RED, EXIT_FATAL = 0, 1, 2


def _load_l2():
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "check-license-l2.py")
    spec = importlib.util.spec_from_file_location("check_license_l2", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_L2 = _load_l2()


def is_safe_asset_name(name):
    """R1: return `(ok, why)` for a flat GitHub Release asset filename."""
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


def forbidden_release_asset_reason(name):
    """R1/R4: return rejection reason if `name` is forbidden in a v2 release, else None."""
    if name in FORBIDDEN_RIGHTS_NAMES:
        return "R1 forbidden Einfacht/legacy file (use licenses.json)"
    if name == MANIFEST_NAME:
        return "R4 forbidden v4 chunk manifest.json inside v2.1 release"
    if name.startswith("SHA256SUMS"):
        return "R1 forbidden SHA256SUMS* (replaced by GitHub Immutable Release Attestation)"
    if any(name.endswith(sfx) for sfx in FORBIDDEN_SIG_SUFFIXES):
        return "R1 forbidden detached signature artifact (replaced by Immutable Release Attestation)"
    return None


def _scan_flat_dir(base_dir, ok):
    if not os.path.isdir(base_dir):
        ok("R1 release base directory exists", str(base_dir), False, "missing directory")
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
        if bad_why := forbidden_release_asset_reason(name):
            ok(f"R1 forbidden artifact ({name})", name, False, bad_why)
        size = os.path.getsize(full)
        ok(f"R1 non-empty ({name})", f"{size} B", size > 0, "0-byte asset")
        files.add(name)
    return files


def _collect_license_files(doc, ok):
    meta = {LICENSES_NAME}
    for lf in sorted(_L2.iter_local_license_files(doc)):
        flat, why = is_safe_asset_name(lf)
        ok(f"R2 referenced localLicense is flat root asset ({lf})", lf, flat, why)
        if flat:
            meta.add(lf)
    return meta


_HEX40_RE = re.compile(r"[0-9a-f]{40}")


def _check_tag_alignment(doc, tag, ok):
    if not tag:
        return
    ver = doc.get("version") or ""
    tag_norm = tag[1:] if tag.startswith("v") else tag
    ok("R2 licenses.json version matches --tag", f"{ver!r} vs {tag!r}",
       ver in (tag, tag_norm), "version does not match release tag")
    src = doc.get("source")
    if isinstance(src, str) and src.startswith("https://github.com/"):
        ok("R2 GitHub source URL matches --tag", src,
           tag in src or bool(_HEX40_RE.search(src)),
           f"GitHub source URL does not reference tag {tag!r} or 40-hex commit SHA")


def _check_licenses(base_dir, files, ok, tag=None):
    if LICENSES_NAME not in files:
        ok("R2 licenses.json exists", LICENSES_NAME, False, "missing strict l2.2/l2.1 licenses.json")
        return {LICENSES_NAME}
    try:
        with open(os.path.join(base_dir, LICENSES_NAME), encoding="utf-8") as fh:
            doc = json.load(fh)
    except (OSError, ValueError) as exc:
        ok("R2 licenses.json valid JSON", str(exc), False)
        return {LICENSES_NAME}
    _, l2_probs = _L2.check(doc, base_dir=base_dir)
    ok("R2 strict l2.2/l2.1 L1-L8 compliance", "ok" if not l2_probs else l2_probs[0],
       not l2_probs, "; ".join(l2_probs[:3]))
    _check_tag_alignment(doc, tag, ok)
    return _collect_license_files(doc, ok)


def check_dir(base_dir, tag=None):
    """Validate staged release `base_dir` against v2.1 R1-R4 (zero waivers); return `(results, problems)`."""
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
        ok("R3 non-empty release directory", "0 files", False, "empty release directory")
        return results, problems

    meta = _check_licenses(base_dir, files, ok, tag=tag)
    payloads = sorted(f for f in (files - meta) if forbidden_release_asset_reason(f) is None)
    ok("R3 at least one payload asset", f"{len(payloads)} payload(s)", bool(payloads),
       "release has metadata/license files only and zero deliverables")
    return results, problems


def _write_file(base, name, data):
    raw = data.encode("utf-8") if isinstance(data, str) else data
    with open(os.path.join(base, name), "wb") as fh:
        fh.write(raw)


def _make_valid_release(base, copyleft=True, with_components=True):
    _write_file(base, "LICENSE", "GNU AFFERO GENERAL PUBLIC LICENSE\n" if copyleft else "MIT License\n")
    _write_file(base, "polymath-studio-2.4.0-wasi.wasm", b"\x00asm\x01\x00\x00\x00payload")
    _write_file(base, "polymath-studio-2.4.0-linux-x86_64.tar.gz", b"\x1f\x8b\x08\x00archive")
    if copyleft:
        _write_file(base, "polymath-studio-2.4.0-source.tar.gz", b"\x1f\x8b\x08\x00source")
    doc = _L2._good_polymath_l2()
    if not copyleft:
        doc = {
            "schema": "l2.2", "name": "mit-tool", "version": "1.0.0",
            "license": "MIT", "licenseUrl": "https://spdx.org/licenses/MIT.html",
            "localLicense": "LICENSE",
        }
    elif with_components:
        _write_file(
            base, "THIRD_PARTY_LICENSES.txt",
            "\n".join(c["copyright"] for c in doc["components"].values()) + "\n",
        )
    else:
        doc.pop("components", None)
    _write_file(base, LICENSES_NAME, json.dumps(doc, indent=2) + "\n")


def _run_case(t, mutator, label, want):
    tmp = tempfile.mkdtemp(prefix="v2-selftest-")
    try:
        _make_valid_release(tmp)
        mutator(tmp)
        _, probs = check_dir(tmp)
        t(f"reject ({label}) -> {want}", any(want in p for p in probs))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _selftest_positive(t):
    for label, kw in (
        ("valid strict l2 AGPL+MPL+Apache+MIT+CC-BY-4.0 release -> pass", {}),
        ("valid minimal MIT release -> pass", {"copyleft": False, "with_components": False}),
    ):
        tmp = tempfile.mkdtemp(prefix="v2-ok-")
        try:
            _make_valid_release(tmp, **kw)
            _, probs = check_dir(tmp)
            t(label, not probs)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    tmp = tempfile.mkdtemp(prefix="v2-l21-compat-")
    try:
        _make_valid_release(tmp, copyleft=False, with_components=False)
        lp = os.path.join(tmp, LICENSES_NAME)
        doc = json.load(open(lp, encoding="utf-8"))
        doc["schema"] = "l2.1"
        _write_file(tmp, LICENSES_NAME, json.dumps(doc))
        _, probs = check_dir(tmp)
        t("backward-compatible l2.1 release accepted under v2.1 gate -> pass", not probs)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _selftest_r1(t):
    _run_case(t, lambda d: _write_file(d, "bad name.tar.gz", "x"), "space in asset name", "R1")
    _run_case(t, lambda d: _write_file(d, "a..b.wasm", "x"), "double-dot asset name", "R1")
    _run_case(t, lambda d: _write_file(d, "trailing.", "x"), "trailing-dot asset name", "R1")
    _run_case(t, lambda d: os.makedirs(os.path.join(d, "subdir")), "subdirectory in flat release", "R1")
    _run_case(t, lambda d: _write_file(d, "zero.wasm", b""), "0-byte payload", "R1")
    if hasattr(os, "symlink"):
        _run_case(t, lambda d: os.symlink("/etc/hosts", os.path.join(d, "sym.wasm")), "symlink in release", "R1")
    else:
        t("R1 symlink unsupported on platform (skip-safe)", True)
    for bad in ("SHA256SUMS.txt", "SHA256SUMS.txt.minisig", "foo.sig", "foo.asc",
                "foo.sigstore.json", "rights.json", "right.json", "right-dist.json",
                "waivers.json", "resolutions.yml"):
        _run_case(t, lambda d, fn=bad: _write_file(d, fn, "x"), f"forbidden {bad}", "R1")
    _run_case(t, lambda d: _write_file(d, "manifest.json", "{}"), "forbidden v4 manifest.json", "R4")


def _selftest_r2_r3(t):
    _run_case(t, lambda d: os.unlink(os.path.join(d, LICENSES_NAME)), "missing licenses.json", "R2")
    _run_case(t, lambda d: _write_file(d, LICENSES_NAME, "{bad"), "invalid JSON licenses.json", "R2")
    _run_case(t, lambda d: _write_file(d, LICENSES_NAME, json.dumps({
        "schema": "l2", "name": "x", "version": "1.0.0", "localLicense": "LICENSE",
        "license": "MIT", "licenseUrl": "https://spdx.org/licenses/MIT.html",
    })), "reject l2 inside v2.1 (no silent downgrade)", "R2")
    _run_case(t, lambda d: _write_file(d, LICENSES_NAME, json.dumps({
        "schema": "l1.1", "name": "x", "version": "1.0.0", "localLicense": "LICENSE",
        "license": "MIT", "licenseUrl": "https://spdx.org/licenses/MIT.html",
    })), "reject l1.1 inside v2.1 (no silent downgrade)", "R2")
    _run_case(t, lambda d: _write_file(d, LICENSES_NAME, json.dumps({
        "schema": "l2.2", "name": "x", "version": "1.0.0",
        "license": "MIT", "licenseUrl": "https://spdx.org/licenses/MIT.html",
    })), "omitted localLicense", "R2")
    _run_case(t, lambda d: _write_file(d, LICENSES_NAME, json.dumps({
        "schema": "l2.2", "name": "x", "version": "1.0.0", "localLicense": "sub/LICENSE",
        "license": "MIT", "licenseUrl": "https://spdx.org/licenses/MIT.html",
    })), "nested localLicense path in flat release", "R2")
    _run_case(t, lambda d: _write_file(d, "THIRD_PARTY_LICENSES.txt", "wrong text\n"),
              "L7 copyright missing from notice", "R2")
    _run_case(t, lambda d: (
        doc := json.load(open(os.path.join(d, LICENSES_NAME), encoding="utf-8")),
        doc["components"]["tiny-json"].update(license="Fake-SPDX-1.0"),
        _write_file(d, LICENSES_NAME, json.dumps(doc)),
    ), "L8 FATAL unknown SPDX ID", "FATAL")
    _run_case(t, lambda d: (
        doc := json.load(open(os.path.join(d, LICENSES_NAME), encoding="utf-8")),
        doc["components"]["formula-assets"].update(license="CC-BY-SA-4.0"),
        _write_file(d, LICENSES_NAME, json.dumps(doc)),
    ), "L8 FATAL CC-BY-SA-4.0 incompatible with AGPL-3.0-or-later", "FATAL")
    _run_case(t, lambda d: (
        doc := json.load(open(os.path.join(d, LICENSES_NAME), encoding="utf-8")),
        doc["components"]["tiny-json"].update(
            license="GPL-3.0-or-later", source="https://github.com/example-org/x/tree/v1"),
        _write_file(d, LICENSES_NAME, json.dumps(doc)),
    ), "L8 FATAL OSADL Check dependency rejected without waiver", "FATAL")
    _run_case(t, lambda d: (
        os.unlink(os.path.join(d, "polymath-studio-2.4.0-wasi.wasm")),
        os.unlink(os.path.join(d, "polymath-studio-2.4.0-linux-x86_64.tar.gz")),
        os.unlink(os.path.join(d, "polymath-studio-2.4.0-source.tar.gz")),
    ), "metadata-only release without payload", "R3")


def selftest():
    """Three-tier self-proof: valid / R1-R4 + L1-L8 negative / empty & missing dir."""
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
    _selftest_r1(t)
    _selftest_r2_r3(t)
    _selftest_tag(t)

    empty_dir = tempfile.mkdtemp(prefix="v2-empty-")
    try:
        _, p_empty = check_dir(empty_dir)
        t("empty directory -> R3 fail", any("R3" in p for p in p_empty))
    finally:
        shutil.rmtree(empty_dir, ignore_errors=True)

    _, p_missing = check_dir("/nonexistent-v2-release-dir-check")
    t("missing directory -> R1 fail", any("R1" in p for p in p_missing))

    print(f"\n=== {passed} PASS / {failed} FAIL ===")
    return EXIT_OK if failed == 0 else EXIT_RED


def _selftest_tag(t):
    tmp = tempfile.mkdtemp(prefix="v2-tag-")
    try:
        _make_valid_release(tmp)
        _, p_ok = check_dir(tmp, tag="v2.4.0")
        t("--tag matching version and GitHub source -> pass", not p_ok)
        _, p_ver = check_dir(tmp, tag="v2.5.0")
        t("--tag mismatched version/source -> R2 fail", any("version does not match" in p for p in p_ver))
        doc = json.load(open(os.path.join(tmp, LICENSES_NAME), encoding="utf-8"))
        doc["source"] = "https://github.com/example-org/polymath-studio/tree/v2.3.0"
        _write_file(tmp, LICENSES_NAME, json.dumps(doc))
        _, p_src = check_dir(tmp, tag="v2.4.0")
        t("--tag stale GitHub source URL -> R2 fail", any("source URL does not reference tag" in p for p in p_src))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _parse_cli_args(argv):
    base_dir, tag, pos, i = None, None, [], 0
    while i < len(argv):
        if argv[i] == "--base":
            if i + 1 >= len(argv):
                return None, None
            base_dir = argv[i + 1]
            i += 2
        elif argv[i] == "--tag":
            if i + 1 >= len(argv):
                return None, None
            tag = argv[i + 1]
            i += 2
        else:
            pos.append(argv[i])
            i += 1
    if not base_dir and len(pos) == 1:
        base_dir = pos[0]
    elif pos:
        return None, None
    return base_dir, tag


def main(argv):
    if not argv:
        print(__doc__)
        return EXIT_FATAL
    if "--selftest" in argv:
        return selftest()
    base_dir, tag = _parse_cli_args(argv)
    if not base_dir:
        print("FATAL: provide <release_dir> or --base <release_dir>", file=sys.stderr)
        return EXIT_FATAL
    results, problems = check_dir(base_dir, tag=tag)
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
