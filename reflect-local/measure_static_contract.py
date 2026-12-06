#!/usr/bin/env python3
"""Static-Contract data layer: measure canon specs, tool self-tests, and catalogue count."""
from __future__ import annotations

import glob
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "zreflect"))
from facts import fact  # noqa: E402
from gate import module_meta  # noqa: E402

MODULE = module_meta(
    "Static-Contract measure",
    "Measure canon specs, tool selftests, catalogue count, and retractions",
    selftest=False,
)

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _one(cmd):
    """Run one bare-value shell command; return stripped stdout or None on failure."""
    try:
        p = subprocess.run(
            cmd,
            shell=True,
            capture_output=True,
            text=True,
            encoding="utf-8",
            cwd=REPO,
            timeout=60,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if p.returncode != 0:
        return None
    return p.stdout.strip()


def measure():
    """Measure all live disk facts for Static-Contract."""
    facts = {}

    n_specs = len(glob.glob(os.path.join(REPO, "specs", "*.md")))
    if n_specs:
        facts["specs_md"] = fact(
            n_specs,
            "test -d specs && ls specs/*.md | wc -l",
            "specs/",
            "contract canon + evolution history document count (canon = v4)",
        )

    for key, tool, what in (
        (
            "tool_check_license_selftest_pass",
            "tools/check-license-l2.py",
            "license contract l2 validator selftest pass count (L1-L8 + OSADL + ORT classifications)",
        ),
        (
            "tool_check_release_v2_selftest_pass",
            "tools/check-release-v2.py",
            "un-chunked Immutable Release contract v2 0.1s validator selftest pass count (R1-R4 + l2)",
        ),
        (
            "tool_check_ort_selftest_pass",
            "tools/check-ort.py",
            "ORT CI policy + SPDX-2.2 bridge + l2 adapter selftest pass count",
        ),
        (
            "site_build_selftest_pass",
            "scripts/build-site.py",
            "site builder selftest pass count (catalogue + zero-byte gate + determinism)",
        ),
        (
            "sync_catalogue_selftest_pass",
            "scripts/sync-catalogue.py",
            "catalogue deriver selftest pass count (v2 R1-R5 Sigstore/TSA)",
        ),
        (
            "verify_channels_selftest_pass",
            "scripts/verify-channels.py",
            "channel verifier selftest pass count (fingerprint + owned routing)",
        ),
    ):
        cmd = f"test -f {tool} && python3 {tool} --selftest 2>/dev/null | grep -c '^PASS'"
        n = _one(cmd)
        if n is not None and n.isdigit():
            facts[key] = fact(int(n), cmd, tool, what)

    cat_path = os.path.join(REPO, "site", "catalogue.json")
    if os.path.isfile(cat_path):
        cmd = "python3 -c \"import json;print(len(json.load(open('site/catalogue.json'))['releases']))\""
        n_rel = _one(cmd)
        if n_rel is not None and n_rel.isdigit():
            facts["catalogue_releases"] = fact(
                int(n_rel),
                cmd,
                "site/catalogue.json",
                "release entries in the fallback catalogue (must stay 0)",
            )

    ret_path = os.path.join(REPO, "retractions.json")
    if os.path.isfile(ret_path):
        cmd = "python3 -c \"import json;print(len(json.load(open('retractions.json'))['retractions']))\""
        n_ret = _one(cmd)
        if n_ret is not None and n_ret.isdigit():
            facts["retractions_count"] = fact(
                int(n_ret),
                cmd,
                "retractions.json",
                "retracted assertions guarded against resurfacing",
            )

    return facts


if __name__ == "__main__":
    from gate import activate_or_fatal

    _rc = activate_or_fatal()
    if _rc:
        sys.exit(_rc)
    print(json.dumps(measure(), ensure_ascii=False, indent=1))
