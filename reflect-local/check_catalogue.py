#!/usr/bin/env python3
"""Catalogue derivation gate: verify deriver selftest, empty fallback, and valid sources."""
from __future__ import annotations

import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "zreflect"))
from gate import main_selftest_or, meta, module_meta, repo  # noqa: E402

GATE = meta(
    "catalogue 派生闸门",
    "派生器自证全绿 + 兜底源文件不得含手写条目（条目只由派生产出）",
    runs_at="commit",
)

MODULE = module_meta(
    "catalogue 派生闸门",
    "派生器自证 + 兜底源必须空 + 订阅清单非空",
    selftest=True,
)


def check_fallback(doc):
    """Validate fallback catalogue shape and ensure `releases` is empty."""
    probs = []
    if not isinstance(doc, dict):
        return ["catalogue fallback must be a JSON object"]
    if doc.get("schema") != 1:
        probs.append(f"catalogue fallback schema must be 1, got {doc.get('schema')!r}")
    rels = doc.get("releases")
    if not isinstance(rels, list):
        probs.append("catalogue fallback `releases` must be a list")
    elif rels:
        probs.append(f"catalogue fallback must be empty, found {len(rels)} handwritten entries")
    return probs


def check_sources(sdoc):
    """Validate subscription list shape and require at least one `owner/repo` entry."""
    if not isinstance(sdoc, dict):
        return ["sources.json must be a JSON object"]
    srcs = sdoc.get("sources")
    if not isinstance(srcs, list) or not srcs:
        return ["sources.json `sources` must be a non-empty list"]
    probs = []
    for s in srcs:
        if not isinstance(s, dict) or not isinstance(s.get("repo"), str) or "/" not in s.get("repo", ""):
            probs.append(f"invalid source entry: {s!r}")
    return probs


def _load_json(path, label):
    if not os.path.exists(path):
        return None, [f"missing {label}: {path}"]
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh), []
    except (OSError, ValueError) as exc:
        return None, [f"unreadable {label}: {exc}"]


def run(_argv=()):
    """Run sync-catalogue selftest and validate fallback catalogue and sources."""
    root = repo("")
    probs = []
    p = subprocess.run(
        [sys.executable, "scripts/sync-catalogue.py", "--selftest"],
        cwd=root,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    if p.returncode != 0:
        tail = (p.stdout or p.stderr or "").strip().splitlines()[-1:] or ["no output"]
        probs.append(f"sync-catalogue.py --selftest failed: {tail[0]}")

    cat_doc, cat_err = _load_json(os.path.join(root, "site", "catalogue.json"), "site/catalogue.json")
    probs.extend(cat_err)
    if cat_doc is not None:
        probs.extend(check_fallback(cat_doc))

    src_doc, src_err = _load_json(os.path.join(root, "site", "sources.json"), "site/sources.json")
    probs.extend(src_err)
    if src_doc is not None:
        probs.extend(check_sources(src_doc))

    for x in probs:
        print(f"  - {x}", file=sys.stderr)
    if probs:
        print(f"check_catalogue: {len(probs)} problem(s)", file=sys.stderr)
        return 1
    print("check_catalogue: ok")
    return 0


def _cases():
    return [
        ("catalogue.empty_fallback_passes", lambda: check_fallback({"schema": 1, "releases": []}) == []),
        ("catalogue.handwritten_entry_rejected", lambda: len(check_fallback({"schema": 1, "releases": [{"id": "x"}]})) == 1),
        ("catalogue.valid_sources_passes", lambda: check_sources({"sources": [{"repo": "ArchivalEra/LLVM-wasm"}]}) == []),
        ("catalogue.empty_sources_rejected", lambda: len(check_sources({"sources": []})) == 1),
    ]


if __name__ == "__main__":
    sys.exit(main_selftest_or(sys.argv[1:], "check_catalogue", _cases, run))
