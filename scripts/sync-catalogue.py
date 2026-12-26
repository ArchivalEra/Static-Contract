#!/usr/bin/env python3
"""catalogue 严格派生：坏 release **从未上架**（客户端零错误处理）。

支持 `contract: "v2.1"`（R1-R5）：基于 GitHub Immutable Releases (`immutable: true`) +
`in-toto.io/attestation/release/v0.2` Sigstore Bundle v0.3 离线验签（含 GitHub
RFC 3161 TSA 时间戳、CA 链、`SAN URI == "https://dotcom.releases.github.com"`
与 `pkg:github/<owner>/<repo>@<tag>` 精确字面绑定、asset 全量双射及 `l2` L1-L8），
在 `catalogue` 只落 `attestations/<owner>/<repo>/<tag>/attestation.sigstore.json`（约 4 KB）与 `trusted_root.jsonl`。

失败即拒绝发布（fail-closed）：任一条 source 拉取失败（网络/权限/配置非法）⇒ 整次同步失败。

用法：
    python3 scripts/sync-catalogue.py --out site/catalogue.json
    python3 scripts/sync-catalogue.py --dry-run
    python3 scripts/sync-catalogue.py --selftest
"""
import base64
import datetime
import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCES = os.path.join(HERE, "site", "sources.json")
CHECKER_V2 = os.path.join(HERE, "tools", "check-release-v2.py")
CHECKER_L2 = os.path.join(HERE, "tools", "check-license-l2.py")
DEFAULT_TRUSTED_ROOT = os.path.join(HERE, "site", "trusted_root.jsonl")
GITHUB_API = "https://api.github.com"
LICENSES_NAME = "licenses.json"
BUNDLE_MEDIA_TYPE = "application/vnd.dev.sigstore.bundle.v0.3+json"
INTOTO_STATEMENT_TYPE = "https://in-toto.io/Statement/v1"
RELEASE_PREDICATE_TYPE = "https://in-toto.io/attestation/release/v0.2"
SLSA_PREDICATE_TYPE = "https://slsa.dev/provenance/v1"
GITHUB_RELEASE_SAN_URI = "https://dotcom.releases.github.com"
HTTPS_PREFIX = "https://"
SHA256_PREFIX = "sha256:"
MIRROR = os.environ.get("SC_MIRROR", "https://static.isui.ren")
EXPIRES_DAYS = 7


def _load_tool(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_V2 = _load_tool("sync_cat_v2", CHECKER_V2)
_L2 = _load_tool("sync_cat_l2", CHECKER_L2)


# ── GitHub 取数（可注入 —— 自证用假 fetcher，绝不联网）────────────────────────
def _token():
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
    req = urllib.request.Request(url)
    if token:
        req.add_header("Authorization", "token " + token)
    req.add_header("Accept", "application/vnd.github+json")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def gh_json(url, token, timeout=60):
    return json.loads(http_get(url, token, timeout).decode("utf-8"))


_EN = {
    "R1": "invalid flat asset name or forbidden file",
    "R2": "invalid l2 licenses.json or OSADL+ORT compatibility check failed",
    "R3": "release has zero deliverable payload assets",
    "R5": "immutable release attestation verification failed",
}


def reasons_en(reasons):
    """按闸号映射英文原因摘要（HTML/catalogue 对外绝不透出中文）。"""
    out = []
    for r in reasons:
        code = r.split(" ", 1)[0] if len(r) >= 2 and r[0] == "R" and r[1].isdigit() else ""
        out.append(_EN.get(code, "validation failed"))
    return out


LICENSE_TOKENS = (
    "GNU GENERAL PUBLIC LICENSE", "GNU AFFERO GENERAL PUBLIC LICENSE",
    "Apache License", "Mozilla Public License", "Redistribution and use",
    "Permission is hereby granted", "BSD", "MIT", "GPL", "LGPL", "AGPL",
    "public domain", "OFL", "BSL",
)
LICENSE_MIN_BODY = 200


def _license_url_warning(url, fetch):
    try:
        body = fetch(url)
    except Exception as e:                                  # noqa: BLE001
        return "license.url 取不到: %s" % type(e).__name__
    try:
        text = body.decode("utf-8", "replace")
    except Exception:                                        # noqa: BLE001
        return "license.url 正文不是文本"
    plain = re.sub(r"<script.*?</script>", " ", text, flags=re.S | re.I)
    plain = re.sub(r"<style.*?</style>", " ", plain, flags=re.S | re.I)
    plain = re.sub(r"<[^>]+>", " ", plain)
    plain = re.sub(r"\s+", " ", plain).strip()
    if len(plain) < LICENSE_MIN_BODY:
        return "license.url 正文仅 %d 字符（疑占位页）" % len(plain)
    low = plain.lower()
    if not any(t.lower() in low for t in LICENSE_TOKENS):
        return "license.url 正文未出现任何已知许可声明"
    return None


# ── v2 离线 Sigstore Bundle v0.3 + GitHub RFC 3161 TSA 验签 (R5) ────────────
_OID_NAMES = {
    (2, 16, 840, 1, 101, 3, 4, 2, 1): "sha256",
    (2, 16, 840, 1, 101, 3, 4, 2, 2): "sha384",
    (2, 16, 840, 1, 101, 3, 4, 2, 3): "sha512",
    (1, 2, 840, 113549, 1, 9, 16, 1, 4): "tstInfo",
    (1, 2, 840, 113549, 1, 9, 4): "messageDigest",
    (1, 2, 840, 113549, 1, 7, 2): "signedData",
}


def _der_read_tlv(data, pos=0):
    start = pos
    if pos >= len(data):
        raise ValueError("unexpected end of DER")
    tag = data[pos]
    pos += 1
    if pos >= len(data):
        raise ValueError("DER missing length")
    first = data[pos]
    pos += 1
    if first < 0x80:
        length = first
    else:
        nlen = first & 0x7F
        if nlen == 0 or pos + nlen > len(data):
            raise ValueError("invalid DER length")
        length = int.from_bytes(data[pos:pos + nlen], "big")
        pos += nlen
    end = pos + length
    if end > len(data):
        raise ValueError("DER truncated value")
    return tag, data[pos:end], data[start:end], end


_SNAPPY_MAX_BYTES = 32 * 1024 * 1024


def _snappy_read_varint(data, pos):
    val, shift = 0, 0
    while pos < len(data):
        b = data[pos]
        pos += 1
        val |= (b & 0x7F) << shift
        if not (b & 0x80):
            return val, pos
        shift += 7
        if shift > 35:
            raise ValueError("snappy varint overflow")
    raise ValueError("snappy truncated varint")


def _snappy_literal_len(data, pos, tag):
    lit_len = (tag >> 2) + 1
    if lit_len <= 60:
        return lit_len, pos
    extra = lit_len - 60
    if pos + extra > len(data):
        raise ValueError("snappy truncated literal length")
    return int.from_bytes(data[pos:pos + extra], "little") + 1, pos + extra


def _snappy_copy(out, data, pos, tag):
    kind = tag & 0x03
    if kind == 1:
        if pos >= len(data):
            raise ValueError("snappy truncated copy-1")
        length = ((tag >> 2) & 0x07) + 4
        offset = ((tag & 0xE0) << 3) | data[pos]
        pos += 1
    else:
        width = 2 if kind == 2 else 4
        if pos + width > len(data):
            raise ValueError("snappy truncated copy")
        length = (tag >> 2) + 1
        offset = int.from_bytes(data[pos:pos + width], "little")
        pos += width
    if offset == 0 or offset > len(out):
        raise ValueError(f"snappy invalid copy offset {offset}")
    for _ in range(length):
        out.append(out[-offset])
    return pos


def snappy_decompress(data, max_bytes=_SNAPPY_MAX_BYTES):
    """Pure-Python Snappy raw block decoder (zero extra deps, bounds-checked)."""
    expected, pos = _snappy_read_varint(data, 0)
    if expected > max_bytes:
        raise ValueError(f"snappy output too large: {expected}")
    out = bytearray()
    n = len(data)
    while pos < n:
        tag = data[pos]
        pos += 1
        if (tag & 0x03) == 0:
            lit_len, pos = _snappy_literal_len(data, pos, tag)
            if pos + lit_len > n or len(out) + lit_len > expected:
                raise ValueError("snappy invalid literal bounds")
            out.extend(data[pos:pos + lit_len])
            pos += lit_len
        else:
            pos = _snappy_copy(out, data, pos, tag)
            if len(out) > expected:
                raise ValueError("snappy copy exceeds declared length")
    if len(out) != expected:
        raise ValueError(f"snappy length mismatch: {len(out)} != {expected}")
    return bytes(out)


def _der_children(val):
    items = []
    pos = 0
    while pos < len(val):
        t, v, _, nxt = _der_read_tlv(val, pos)
        raw_tlv = val[pos:nxt]
        items.append((t, v, raw_tlv))
        pos = nxt
    return items


def _der_oid(val):
    if not val:
        return ()
    out = [val[0] // 40, val[0] % 40]
    acc = 0
    for b in val[1:]:
        acc = (acc << 7) | (b & 0x7F)
        if not (b & 0x80):
            out.append(acc)
            acc = 0
    return tuple(out)


def _der_time(val):
    s = val.decode("ascii")
    fmt = "%Y%m%d%H%M%SZ" if "." not in s else "%Y%m%d%H%M%S.%fZ"
    return datetime.datetime.strptime(s, fmt).replace(tzinfo=datetime.timezone.utc)


def _der_encode_set(inner_bytes):
    n = len(inner_bytes)
    if n < 0x80:
        hdr = bytes([0x31, n])
    elif n < 0x100:
        hdr = bytes([0x31, 0x81, n])
    else:
        hdr = b"\x31\x82" + n.to_bytes(2, "big")
    return hdr + inner_bytes


def _hash_with_alg(alg_name, data):
    return getattr(hashlib, alg_name)(data).digest()


def _parse_iso_utc(s):
    if not s:
        return None
    return datetime.datetime.fromisoformat(s.replace("Z", "+00:00"))


def _verify_key_sig(pub_key, sig, msg, hash_name="sha256"):
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import ec, ed25519, padding, rsa

    h_alg = {"sha256": hashes.SHA256(), "sha384": hashes.SHA384(), "sha512": hashes.SHA512()}[hash_name]
    if isinstance(pub_key, ec.EllipticCurvePublicKey):
        pub_key.verify(sig, msg, ec.ECDSA(h_alg))
    elif isinstance(pub_key, ed25519.Ed25519PublicKey):
        pub_key.verify(sig, msg)
    elif isinstance(pub_key, rsa.RSAPublicKey):
        pub_key.verify(sig, msg, padding.PKCS1v15(), h_alg)
    else:
        raise TypeError(f"unsupported public key type: {type(pub_key).__name__}")


def _parse_tlogs(doc, target):
    for tl in doc.get("tlogs") or []:
        key_id = ((tl.get("logId") or {}).get("keyId") or "").strip()
        raw_pub = ((tl.get("publicKey") or {}).get("rawBytes") or "").strip()
        if not key_id or not raw_pub:
            continue
        vf = (tl.get("publicKey") or {}).get("validFor") or tl.get("validFor") or {}
        target.append({
            "key_id": key_id,
            "pub_der": base64.b64decode(raw_pub),
            "hash_alg": "sha256",
            "start": _parse_iso_utc(vf.get("start")),
            "end": _parse_iso_utc(vf.get("end")),
        })


def load_trusted_roots(raw_text):
    """Parse Sigstore `trusted_root.jsonl` (or single JSON) into Fulcio CAs, TSAs & Rekor tlogs."""
    from cryptography import x509

    ca_entries, tsa_entries, tlog_entries = [], [], []
    for raw in raw_text.splitlines():
        line = raw.strip()
        if not line:
            continue
        doc = json.loads(line)
        for kind, target in (("certificateAuthorities", ca_entries), ("timestampAuthorities", tsa_entries)):
            for auth in doc.get(kind) or []:
                certs = [
                    x509.load_der_x509_certificate(base64.b64decode(c["rawBytes"]))
                    for c in (auth.get("certChain") or {}).get("certificates") or []
                ]
                vf = auth.get("validFor") or {}
                if certs:
                    target.append({"certs": certs, "start": _parse_iso_utc(vf.get("start")),
                                   "end": _parse_iso_utc(vf.get("end"))})
        _parse_tlogs(doc, tlog_entries)
    return {"cas": ca_entries, "tsas": tsa_entries, "tlogs": tlog_entries}


def _in_valid_for(ts, entry):
    if entry["start"] and ts < entry["start"]:
        return False
    return not (entry["end"] and ts > entry["end"])


def _verify_x509_at(leaf, intermediates, roots, at_time, required_eku_oid):
    from cryptography import x509
    from cryptography.x509.verification import Criticality, ExtensionPolicy, PolicyBuilder, Store

    store = Store(roots)
    ca_policy = ExtensionPolicy.permit_all().require_present(
        x509.BasicConstraints, Criticality.AGNOSTIC, None
    )
    builder = (
        PolicyBuilder()
        .store(store)
        .time(at_time)
        .extension_policies(
            ca_policy=ca_policy,
            ee_policy=ExtensionPolicy.permit_all(),
        )
    )
    verifier = builder.build_client_verifier()
    result = verifier.verify(leaf, intermediates)
    for ca_cert in list(result.chain)[1:]:
        bc = ca_cert.extensions.get_extension_for_class(x509.BasicConstraints).value
        if not bc.ca:
            raise ValueError(f"intermediate/root cert missing CA BasicConstraints: {ca_cert.subject}")
    if required_eku_oid is not None:
        ekus = leaf.extensions.get_extension_for_class(x509.ExtendedKeyUsage).value
        if required_eku_oid not in ekus:
            raise ValueError(f"missing required EKU {required_eku_oid.dotted_string}")
    return result


def _extract_signed_attrs_payload(s_children, tst_der, digest_alg):
    for t, v, _ in s_children:
        if t != 0xA0:
            continue
        md_val = None
        for _, attr_v, _ in _der_children(v):
            ac = _der_children(attr_v)
            if _OID_NAMES.get(_der_oid(ac[0][1])) == "messageDigest":
                md_val = _der_children(ac[1][1])[0][1]
        if md_val != _hash_with_alg(digest_alg, tst_der):
            raise ValueError("TSA messageDigest mismatch")
        return _der_encode_set(v)
    return tst_der


def _match_tsa_cert(certs, sid_bytes):
    from cryptography import x509

    t, v, _ = _der_read_tlv(sid_bytes)[:3]
    if t == 0x30:
        sn = _der_children(v)[1][1]
        target_sn = int.from_bytes(sn, "big")
        for c in certs:
            if c.serial_number == target_sn:
                return c
        return None
    if t == 0x80:
        for c in certs:
            try:
                ski = c.extensions.get_extension_for_class(x509.SubjectKeyIdentifier).value.digest
            except x509.ExtensionNotFound:
                continue
            if ski == v:
                return c
        return None
    return certs[0] if certs else None


def _parse_tst_info(tst_der, target_sig_bytes):
    tst_ch = _der_children(_der_read_tlv(tst_der)[1])
    mi_ch = _der_children(tst_ch[2][1])
    mi_alg_oid = _der_oid(_der_children(mi_ch[0][1])[0][1])
    mi_alg = _OID_NAMES.get(mi_alg_oid)
    if not mi_alg or mi_ch[1][1] != _hash_with_alg(mi_alg, target_sig_bytes):
        raise ValueError("RFC3161 TSTInfo messageImprint does not match DSSE signature")
    return _der_time(tst_ch[4][1])


def _verify_tsa_signer(sd_ch, tst_der, gen_time, tsa_entries):
    from cryptography import x509
    from cryptography.x509.oid import ExtendedKeyUsageOID

    tsa_certs = []
    for t, v, _ in sd_ch:
        if t == 0xA0 and v:
            tsa_certs = [x509.load_der_x509_certificate(raw) for _, _, raw in _der_children(v)]
    si_list = [v for t, v, _ in sd_ch if t == 0x31]
    if not si_list:
        raise ValueError("RFC3161 token missing SignerInfo")
    valid_entries = [e for e in tsa_entries if _in_valid_for(gen_time, e)]
    if not valid_entries:
        raise ValueError("no trusted TSA root valid at timestamp time")
    candidates = tsa_certs or [c for e in valid_entries for c in e["certs"]]
    if not candidates:
        raise ValueError("RFC3161 token missing SignerInfo or TSA certificate")
    si_ch = _der_children(_der_children(si_list[-1])[0][1])
    digest_alg = _OID_NAMES.get(_der_oid(_der_children(si_ch[2][1])[0][1]), "sha256")
    payload = _extract_signed_attrs_payload(si_ch, tst_der, digest_alg)
    tsa_sig = si_ch[-1][1]
    leaf_tsa = _match_tsa_cert(candidates, si_ch[1][2])
    if leaf_tsa is None:
        raise ValueError("RFC3161 TSA signer certificate not found in token or trusted_root")
    _verify_key_sig(leaf_tsa.public_key(), tsa_sig, payload, hash_name=digest_alg)
    roots = [e["certs"][-1] for e in valid_entries]
    inters = [c for e in valid_entries for c in e["certs"][:-1] if c != leaf_tsa]
    inters.extend(c for c in tsa_certs if c != leaf_tsa and c not in inters)
    _verify_x509_at(leaf_tsa, inters, roots, gen_time, ExtendedKeyUsageOID.TIME_STAMPING)


def verify_rfc3161_timestamp(ts_der, dsse_sig_bytes, tsa_entries):
    """Verify RFC 3161 DER `TimeStampResp` over `dsse_sig_bytes`; return UTC `genTime`."""
    resp_ch = _der_children(_der_read_tlv(ts_der)[1])
    status_int = int.from_bytes(_der_children(resp_ch[0][1])[0][1], "big")
    if status_int not in (0, 1):
        raise ValueError(f"RFC3161 PKIStatus failed: {status_int}")
    ci_ch = _der_children(resp_ch[1][1])
    if _OID_NAMES.get(_der_oid(ci_ch[0][1])) != "signedData":
        raise ValueError("RFC3161 token is not CMS SignedData")
    sd_ch = _der_children(_der_children(ci_ch[1][1])[0][1])
    encap_ch = _der_children(sd_ch[2][1])
    if _OID_NAMES.get(_der_oid(encap_ch[0][1])) != "tstInfo":
        raise ValueError("RFC3161 encapContentInfo is not TSTInfo")
    tst_der = _der_children(encap_ch[1][1])[0][1]
    gen_time = _parse_tst_info(tst_der, dsse_sig_bytes)
    _verify_tsa_signer(sd_ch, tst_der, gen_time, tsa_entries)
    return gen_time


def _check_san_uri_match(leaf_cert, expected_uri=None, pattern=None):
    from cryptography import x509

    san = leaf_cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
    uris = san.get_values_for_type(x509.UniformResourceIdentifier)
    if expected_uri is not None and expected_uri not in uris:
        raise ValueError(f"certificate SAN URI missing exact literal {expected_uri!r}: got {uris!r}")
    if pattern is not None and not any(pattern.fullmatch(u) for u in uris):
        raise ValueError(f"certificate SAN URI failed workflow pattern {pattern.pattern!r}: got {uris!r}")


def _record_asset_subject(asset_digests, name, sha2):
    if not isinstance(sha2, str) or not re.fullmatch(r"[0-9a-f]{64}", sha2):
        raise ValueError(f"invalid sha256 digest in subject {name!r}")
    if name in asset_digests and asset_digests[name] != sha2:
        raise ValueError(f"conflicting sha256 digest for {name!r}")
    asset_digests[name] = sha2


def _parse_purl_sha1(dig):
    sha1 = dig.get("sha1")
    if not isinstance(sha1, str) or not re.fullmatch(r"[0-9a-f]{40}", sha1):
        raise ValueError(f"purl subject missing 40-hex sha1: {sha1!r}")
    return sha1


def _extract_bundle_subjects(stmt, repo, tag, expected_commit_sha):
    if stmt.get("_type") != INTOTO_STATEMENT_TYPE:
        raise ValueError(f"unexpected in-toto _type: {stmt.get('_type')!r}")
    if stmt.get("predicateType") != RELEASE_PREDICATE_TYPE:
        raise ValueError(f"unexpected predicateType: {stmt.get('predicateType')!r}")
    want_purl = f"pkg:github/{repo}@{tag}"
    commit_sha, asset_digests = None, {}
    for s in stmt.get("subject") or []:
        name, uri, dig = s.get("name"), s.get("uri"), s.get("digest") or {}
        if uri == want_purl or name == want_purl:
            commit_sha = _parse_purl_sha1(dig)
        elif isinstance(name, str) and "sha256" in dig:
            _record_asset_subject(asset_digests, name, dig["sha256"])
    if not commit_sha:
        raise ValueError(f"attestation missing exact purl subject {want_purl!r}")
    if expected_commit_sha and commit_sha != expected_commit_sha:
        raise ValueError(f"commit sha mismatch: attested {commit_sha[:12]} != {expected_commit_sha[:12]}")
    return asset_digests, commit_sha


def _verify_rekor_tlog(tlog_entry, payload_bytes, sig_b64, tlog_roots):
    from cryptography.hazmat.primitives import serialization

    key_id = ((tlog_entry.get("logId") or {}).get("keyId") or "").strip()
    int_time = int(tlog_entry["integratedTime"])
    gen_time = datetime.datetime.fromtimestamp(int_time, tz=datetime.timezone.utc)
    matches = [tl for tl in tlog_roots if tl["key_id"] == key_id and _in_valid_for(gen_time, tl)]
    if not matches:
        raise ValueError(f"untrusted Rekor tlog keyId {key_id!r}")
    set_b64 = ((tlog_entry.get("inclusionPromise") or {}).get("signedEntryTimestamp") or "").strip()
    if not set_b64:
        raise ValueError("Rekor tlog entry missing signedEntryTimestamp")
    signed_obj = {
        "body": tlog_entry["canonicalizedBody"],
        "integratedTime": int_time,
        "logID": base64.b64decode(key_id).hex(),
        "logIndex": int(tlog_entry["logIndex"]),
    }
    msg = json.dumps(signed_obj, sort_keys=True, separators=(",", ":")).encode("utf-8")
    pub = serialization.load_der_public_key(matches[0]["pub_der"])
    _verify_key_sig(pub, base64.b64decode(set_b64), msg, hash_name=matches[0]["hash_alg"])
    cb = json.loads(base64.b64decode(tlog_entry["canonicalizedBody"]).decode("utf-8"))
    spec = cb.get("spec") or {}
    if (spec.get("payloadHash") or {}).get("value") != hashlib.sha256(payload_bytes).hexdigest():
        raise ValueError("Rekor entry payloadHash mismatch")
    cb_sigs = spec.get("signatures") or []
    if not cb_sigs or cb_sigs[0].get("signature") != sig_b64:
        raise ValueError("Rekor entry signature mismatch")
    return gen_time


def _bundle_timestamp(vm, sig_bytes, sig_b64, payload_bytes, roots, *, allow_tlog=False):
    tss = (vm.get("timestampVerificationData") or {}).get("rfc3161Timestamps") or []
    if tss:
        return verify_rfc3161_timestamp(base64.b64decode(tss[0]["signedTimestamp"]), sig_bytes, roots["tsas"])
    tlogs = vm.get("tlogEntries") or []
    if allow_tlog and tlogs:
        return _verify_rekor_tlog(tlogs[0], payload_bytes, sig_b64, roots.get("tlogs") or [])
    raise ValueError("missing GitHub RFC3161 timestamp in bundle")


def _verify_bundle_crypto(bundle, roots, expected_san=None, san_pattern=None, *, allow_tlog=False):
    from cryptography import x509
    from cryptography.x509.oid import ExtendedKeyUsageOID

    if bundle.get("mediaType") != BUNDLE_MEDIA_TYPE:
        raise ValueError(f"invalid bundle mediaType: {bundle.get('mediaType')!r}")
    dsse = bundle.get("dsseEnvelope") or {}
    sigs = dsse.get("signatures") or []
    if dsse.get("payloadType") != "application/vnd.in-toto+json" or not sigs:
        raise ValueError("invalid dsseEnvelope payloadType or empty signatures")
    payload_bytes = base64.b64decode(dsse["payload"])
    sig_b64 = sigs[0]["sig"]
    sig_bytes = base64.b64decode(sig_b64)
    vm = bundle.get("verificationMaterial") or {}
    gen_time = _bundle_timestamp(vm, sig_bytes, sig_b64, payload_bytes, roots, allow_tlog=allow_tlog)
    leaf = x509.load_der_x509_certificate(base64.b64decode(vm["certificate"]["rawBytes"]))
    ca_entries = [e for e in roots["cas"] if _in_valid_for(gen_time, e)]
    if not ca_entries:
        raise ValueError("no trusted Fulcio/GitHub CA root valid at timestamp")
    ca_roots = [e["certs"][-1] for e in ca_entries]
    ca_inters = [c for e in ca_entries for c in e["certs"][:-1]]
    chain_raw = ((vm.get("x509CertificateChain") or {}).get("certificates")) or []
    ca_inters.extend(x509.load_der_x509_certificate(base64.b64decode(c["rawBytes"])) for c in chain_raw)
    _verify_x509_at(leaf, [c for c in ca_inters if c != leaf], ca_roots, gen_time, ExtendedKeyUsageOID.CODE_SIGNING)
    _check_san_uri_match(leaf, expected_uri=expected_san, pattern=san_pattern)
    ptype = dsse["payloadType"].encode("ascii")
    pae = (b"DSSEv1 " + str(len(ptype)).encode("ascii") + b" " + ptype + b" "
           + str(len(payload_bytes)).encode("ascii") + b" " + payload_bytes)
    _verify_key_sig(leaf.public_key(), sig_bytes, pae, hash_name="sha256")
    return json.loads(payload_bytes.decode("utf-8"))


def verify_sigstore_release_bundle(bundle, roots, repo, tag, expected_commit_sha=None):
    """R5: offline verify GitHub Release Attestation bundle; return `(asset_digests, commit_sha, err)`."""
    try:
        stmt = _verify_bundle_crypto(bundle, roots, expected_san=GITHUB_RELEASE_SAN_URI, allow_tlog=False)
        digests, commit_sha = _extract_bundle_subjects(stmt, repo, tag, expected_commit_sha)
        return digests, commit_sha, None
    except Exception as exc:                                    # noqa: BLE001
        return None, None, f"{type(exc).__name__}: {exc}"


def verify_slsa_provenance_bundle(bundle, roots, repo, tag, attested_assets, *, workflow_ref=None):
    """R5 optional SLSA v1: verify workflow SAN (TSA or Rekor tlog) + subject digests match `attested_assets`."""
    try:
        want_ref = workflow_ref or f"refs/tags/{tag}"
        san_pat = re.compile(
            rf"^https://github\.com/{re.escape(repo)}/\.github/workflows/[^@]+@{re.escape(want_ref)}$"
        )
        stmt = _verify_bundle_crypto(bundle, roots, san_pattern=san_pat, allow_tlog=True)
        if stmt.get("_type") != INTOTO_STATEMENT_TYPE:
            return f"unexpected SLSA _type: {stmt.get('_type')!r}"
        if stmt.get("predicateType") != SLSA_PREDICATE_TYPE:
            return f"unexpected SLSA predicateType: {stmt.get('predicateType')!r}"
        slsa_digests = {}
        for s in stmt.get("subject") or []:
            if isinstance((n := s.get("name")), str) and "sha256" in (dig := s.get("digest") or {}):
                _record_asset_subject(slsa_digests, n, dig["sha256"])
        missing = [n for n, h in attested_assets.items() if slsa_digests.get(n) != h]
        return f"SLSA subjects mismatch: {', '.join(missing[:4])}" if missing else None
    except Exception as exc:                                    # noqa: BLE001
        return f"{type(exc).__name__}: {exc}"


# ── v2 发布验签 + L1-L8 (R5) ──────────────────────────────────────────────────
def _v2_check_bijection(assets_by_name, attested_digests, reasons):
    for name, asset in sorted(assets_by_name.items()):
        ok_n, why = _V2.is_safe_asset_name(name)
        if not ok_n:
            reasons.append(f"R1 非法资产名 {name}: {why}")
        if bad := _V2.forbidden_release_asset_reason(name):
            reasons.append(bad)
        if "size" in asset and asset["size"] <= 0:
            reasons.append(f"R1 零字节资产: {name}")
    orphans = sorted(set(assets_by_name) - set(attested_digests))
    missing = sorted(set(attested_digests) - set(assets_by_name))
    if orphans:
        reasons.append("R5 release 多出未进 attestation 的孤儿资产: " + ", ".join(orphans[:5]))
    if missing:
        reasons.append("R5 attestation 声明的资产缺失于 release: " + ", ".join(missing[:5]))


def _v2_check_licenses(lic_bytes, attested, reasons):
    if LICENSES_NAME not in attested or lic_bytes is None:
        return None, reasons + ["R2 缺 licenses.json"]
    if hashlib.sha256(lic_bytes).hexdigest() != attested[LICENSES_NAME]:
        reasons.append("R5 licenses.json sha256 与 attestation 不一致")
    try:
        lic_doc = json.loads(lic_bytes.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        return None, reasons + [f"R2 licenses.json 非法 JSON: {exc}"]
    _, l2_probs = _L2.check(lic_doc, base_dir=None)
    reasons.extend("R2 " + p for p in l2_probs)
    lic_files = _L2.iter_local_license_files(lic_doc)
    reasons.extend(f"R2 证书文件缺失于 attestation: {lf}" for lf in sorted(lic_files) if lf not in attested)
    if not (set(attested) - ({LICENSES_NAME} | lic_files)):
        reasons.append("R3 缺少有效载荷资产")
    return lic_doc, reasons


def _check_l2_tag_alignment(repo, tag, commit_sha, lic_doc, reasons):
    ver = lic_doc.get("version") or ""
    tag_norm = tag[1:] if tag.startswith("v") else tag
    if ver not in (tag, tag_norm):
        reasons.append(f"R5 licenses.json version {ver!r} does not match tag {tag!r}")
    src = lic_doc.get("source")
    if (isinstance(src, str) and src.startswith(f"{HTTPS_PREFIX}github.com/{repo}/")
            and tag not in src and commit_sha not in src):
        reasons.append(f"R5 root source {src!r} does not reference tag {tag!r} or commit")


def _check_optional_slsa(slsa_bundle, require_slsa, roots, repo, tag, attested, reasons):
    if slsa_bundle is None:
        if require_slsa:
            reasons.append("R5 缺少 SLSA Build Provenance attestation")
        return False
    if slsa_err := verify_slsa_provenance_bundle(slsa_bundle, roots, repo, tag, attested):
        reasons.append(f"R5 SLSA provenance 验签失败: {slsa_err}")
        return False
    return True


def verify_v2_entry(repo, rel, lic_bytes, bundle, roots, assets_by_name, expected_commit=None,
                    license_fetch=None, slsa_bundle=None, require_slsa=False):
    """验一条 v2 Immutable Release（R1-R5 + L1-L8 + 可选 SLSA）。"""
    tag = rel.get("tag_name") or "?"
    if rel.get("immutable") is not True:
        return None, ["R5 release 必须为 GitHub Immutable Release (immutable: true)"]
    attested, commit_sha, err = verify_sigstore_release_bundle(
        bundle, roots, repo, tag, expected_commit_sha=expected_commit
    )
    if err:
        return None, [f"R5 attestation 验签失败: {err}"]

    reasons = []
    _v2_check_bijection(assets_by_name, attested, reasons)
    lic_doc, reasons = _v2_check_licenses(lic_bytes, attested, reasons)
    if lic_doc is not None:
        _check_l2_tag_alignment(repo, tag, commit_sha, lic_doc, reasons)
    slsa_ok = _check_optional_slsa(slsa_bundle, require_slsa, roots, repo, tag, attested, reasons)
    if reasons or lic_doc is None:
        return None, reasons

    if license_fetch is not None and (warn := _license_url_warning(lic_doc["licenseUrl"], license_fetch)):
        print("  [warn] %s/%s: %s" % (repo, tag, warn), file=sys.stderr)

    entry = {
        "id": f"{repo}@{tag}",
        "repo": repo,
        "tag": tag,
        "contract": "v2.1",
        "version": lic_doc["version"],
        "commitSha": commit_sha,
        "immutable": True,
        "attestationPath": f"attestations/{repo}/{tag}/attestation.sigstore.json",
        "base": "%s/%s/releases/download/%s/" % (MIRROR.rstrip("/"), repo, tag),
        "base_proxy": "https://github.com/%s/releases/download/%s/" % (repo, tag),
        "license": {"id": lic_doc["license"], "url": lic_doc["licenseUrl"]},
    }
    if slsa_ok:
        entry["slsaVerified"] = True
    return entry, []


def fix_entry(entry, man_id, now):
    entry["id"] = man_id
    entry["verified_at"] = now
    return entry


def _retract_missing_entry(old, now, probe_tag):
    if old.get("status") == "retracted":
        return dict(old)
    rec = dict(old)
    if probe_tag is not None:
        state = probe_tag(old["repo"], old["tag"])
        if state == "present":
            raise RuntimeError(f"listing omitted live release {old['id']}; refusing false retraction")
        if state == "prerelease":
            rec["retracted_reason"] = "demoted-to-prerelease"
    rec["status"] = "retracted"
    rec["retracted_at"] = now
    return rec


def apply_retractions(prev_releases, current_releases, checked_v2_repos, now,
                      probe_tag=None, superseded_map=None):
    """R5 lifecycle: confirmed 404/prerelease-demoted 标 retracted，sources 声明的标 superseded。"""
    live_ids = {r["id"] for r in current_releases}
    sup = superseded_map or {}
    out = []
    for cur in current_releases:
        row = dict(cur)
        if row["id"] in sup and row.get("status") != "retracted":
            row["status"] = "superseded"
            row["supersededBy"] = sup[row["id"]]
        out.append(row)
    for old in prev_releases or []:
        if old.get("contract") in ("v2", "v2.1") and old.get("repo") in checked_v2_repos and old.get("id") not in live_ids:
            out.append(_retract_missing_entry(old, now, probe_tag))
    out.sort(key=lambda r: r["id"])
    return out


def _fetch_blob_with_retry(fetch_bytes, url, label):
    try:
        return fetch_bytes(url), None
    except OSError as e:
        for _ in range(3):
            try:
                return fetch_bytes(url), None
            except OSError:
                time.sleep(2)
        return None, "%s unreachable after 3 tries: %s" % (label, e)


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


def _validate_source_cfg(src):
    repo = src.get("repo") or "?"
    contract = src.get("contract", "v2.1")
    if contract != "v2.1":
        raise ValueError(f"unsupported contract {contract!r} for source {repo} (only 'v2.1' accepted)")


def _unpack_fetched_bundle(fetched):
    if isinstance(fetched, tuple) and len(fetched) == 3:
        return fetched
    return fetched[0], fetched[1], None


def _derive_v2_rel(repo, rel, assets, fetch_bytes, roots, fetch_bundle, now, require_slsa=False):
    tag = rel.get("tag_name") or "?"
    las = assets.get(LICENSES_NAME)
    if not las:
        return None, None, {"repo": repo, "tag": tag, "reason": "missing %s" % LICENSES_NAME}
    lic_b, err = _fetch_blob_with_retry(fetch_bytes, las["browser_download_url"], LICENSES_NAME)
    if lic_b is None:
        return None, None, {"repo": repo, "tag": tag, "reason": err}
    try:
        bundle, commit_sha, slsa_bundle = _unpack_fetched_bundle(fetch_bundle(repo, rel, assets))
    except Exception as exc:                                    # noqa: BLE001
        return None, None, {"repo": repo, "tag": tag, "reasons": [f"R5 {exc}"]}
    entry, reasons = verify_v2_entry(
        repo, rel, lic_b, bundle, roots, assets,
        expected_commit=commit_sha, license_fetch=fetch_bytes,
        slsa_bundle=slsa_bundle, require_slsa=require_slsa,
    )
    if entry is None:
        return None, None, {"repo": repo, "tag": tag, "reasons": reasons}
    return fix_entry(entry, entry["id"], now), bundle, None


def derive(sources, fetch_releases, fetch_bytes, _unused_runner, now,
           verbose=False, roots=None, fetch_bundle=None, bundles_out=None, require_slsa=False):
    """派生 catalogue（纯 v2）。**任何 source 配置或取数失败 ⇒ 抛异常**（fail-closed）。"""
    releases, excluded = [], []
    for src in sources:
        _validate_source_cfg(src)
        repo = src["repo"]
        if roots is None or fetch_bundle is None:
            raise ValueError(f"v2 source {repo} requires trusted_root + attestation fetcher")
        for rel in fetch_releases(repo):
            if rel.get("draft") or rel.get("prerelease"):
                continue
            assets = {a["name"]: a for a in rel.get("assets") or []}
            entry, bundle, exc_row = _derive_v2_rel(
                repo, rel, assets, fetch_bytes, roots, fetch_bundle, now,
                require_slsa=require_slsa or bool(src.get("requireSlsa")),
            )
            if entry is not None and bundles_out is not None:
                bundles_out[entry["attestationPath"]] = bundle
            (releases if entry is not None else excluded).append(entry if entry is not None else exc_row)

    ids = [r["id"] for r in releases]
    dup = sorted({i for i in ids if ids.count(i) > 1})
    if dup:
        raise SystemExit("FATAL: catalogue 里 id 重复（不同 release 自称同一 id）: %s" % ", ".join(dup))
    _finalize_excluded(excluded, verbose)
    releases.sort(key=lambda r: r["id"])
    excluded.sort(key=lambda r: (r.get("repo", ""), r.get("tag", "")))
    return releases, excluded


# ── v2 自证 ──────────────────────────────────────────────────────────────────
def _st_transient_then_ok():
    repo, rel, lic_raw, bundle, roots, assets, cs = _st_make_sigstore_fixture()
    calls = {"n": 0}

    def flaky(_u):
        calls["n"] += 1
        if calls["n"] <= 2:
            raise urllib.error.URLError("No route to host")
        return lic_raw

    def rels(_r):
        return [{"tag_name": rel["tag_name"], "immutable": True, "assets": [
            {"name": n, "size": v["size"], "browser_download_url": f"u/{n}"} for n, v in assets.items()
        ]}]

    rs, ex = derive([{"repo": repo, "contract": "v2.1"}], rels, flaky, None, "now",
                    roots=roots, fetch_bundle=lambda _r, _rl, _a: (bundle, cs))
    return len(rs) == 1 and not ex


def _st_fetch_fail_propagates():
    _, _, _, _, roots, _, _ = _st_make_sigstore_fixture()

    def boom(_):
        raise urllib.error.URLError("network down")
    try:
        derive([{"repo": "R", "contract": "v2.1"}], boom, lambda u: b"", None, "now",
               roots=roots, fetch_bundle=lambda *_: ({}, ""))
        return False
    except urllib.error.URLError:
        return True


def _der_len_b(n):
    if n < 0x80:
        return bytes([n])
    enc = n.to_bytes((n.bit_length() + 7) // 8, "big")
    return bytes([0x80 | len(enc)]) + enc


def _der_tlv(tag, val):
    return bytes([tag]) + _der_len_b(len(val)) + val


def _der_seq(*items):
    return _der_tlv(0x30, b"".join(items))


def _der_int(n):
    raw = n.to_bytes((max(n.bit_length(), 1) + 7) // 8, "big")
    if raw[0] & 0x80:
        raw = b"\x00" + raw
    return _der_tlv(0x02, raw)


def _der_oid_b(parts):
    first = bytes([parts[0] * 40 + parts[1]])
    rest = []
    for p in parts[2:]:
        segs = [p & 0x7F]
        p >>= 7
        while p:
            segs.append(0x80 | (p & 0x7F))
            p >>= 7
        rest.extend(reversed(segs))
    return _der_tlv(0x06, first + bytes(rest))


def _build_rfc3161_resp(dsse_sig_bytes, tsa_key, tsa_cert, now_utc):
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.hazmat.primitives.serialization import Encoding

    digest = hashlib.sha256(dsse_sig_bytes).digest()
    sha256_alg = _der_seq(_der_oid_b((2, 16, 840, 1, 101, 3, 4, 2, 1)), b"\x05\x00")
    msg_imprint = _der_seq(sha256_alg, _der_tlv(0x04, digest))
    tst_info = _der_seq(
        _der_int(1), _der_oid_b((1, 2, 3, 4)), msg_imprint, _der_int(42),
        _der_tlv(0x18, now_utc.strftime("%Y%m%d%H%M%SZ").encode("ascii")),
    )
    tst_digest = hashlib.sha256(tst_info).digest()
    attr_md = _der_seq(_der_oid_b((1, 2, 840, 113549, 1, 9, 4)), _der_tlv(0x31, _der_tlv(0x04, tst_digest)))
    attrs_raw = attr_md
    tsa_sig = tsa_key.sign(tsa_cert and _der_encode_set(attrs_raw), ec.ECDSA(hashes.SHA256()))
    sid = _der_seq(_der_tlv(0x30, tsa_cert.issuer.public_bytes()[2:]) if False else tsa_cert.issuer.public_bytes(),
                   _der_int(tsa_cert.serial_number))
    ecdsa_sha256 = _der_seq(_der_oid_b((1, 2, 840, 10045, 4, 3, 2)))
    si = _der_seq(_der_int(1), sid, sha256_alg, _der_tlv(0xA0, attrs_raw), ecdsa_sha256, _der_tlv(0x04, tsa_sig))
    encap = _der_seq(_der_oid_b((1, 2, 840, 113549, 1, 9, 16, 1, 4)), _der_tlv(0xA0, _der_tlv(0x04, tst_info)))
    sd = _der_seq(_der_int(3), _der_tlv(0x31, sha256_alg), encap,
                  _der_tlv(0xA0, tsa_cert.public_bytes(Encoding.DER)), _der_tlv(0x31, si))
    ci = _der_seq(_der_oid_b((1, 2, 840, 113549, 1, 7, 2)), _der_tlv(0xA0, sd))
    return _der_seq(_der_seq(_der_int(0)), ci)


def _st_make_sigstore_fixture(san_uri=GITHUB_RELEASE_SAN_URI, purl_override=None,
                              commit_sha="a" * 40, immutable=True,
                              slsa_san="https://github.com/example-org/polymath-studio/.github/workflows/release.yml@refs/tags/v2.4.0"):
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.hazmat.primitives.serialization import Encoding
    from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

    now = datetime.datetime(2026, 11, 29, 12, 0, 0, tzinfo=datetime.timezone.utc)
    ca_k = ec.generate_private_key(ec.SECP256R1())
    tsa_ca_k = ec.generate_private_key(ec.SECP256R1())
    leaf_k = ec.generate_private_key(ec.SECP256R1())
    tsa_k = ec.generate_private_key(ec.SECP256R1())

    def _cert(subj_cn, issuer_name, pub, sign_k, is_ca, eku=None, san=None):
        b = (x509.CertificateBuilder()
             .subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, subj_cn)]))
             .issuer_name(issuer_name).public_key(pub).serial_number(x509.random_serial_number())
             .not_valid_before(now - datetime.timedelta(days=1))
             .not_valid_after(now + datetime.timedelta(days=30))
             .add_extension(x509.BasicConstraints(ca=is_ca, path_length=None), critical=True)
             .add_extension(x509.KeyUsage(
                 digital_signature=not is_ca, content_commitment=False, key_encipherment=False,
                 data_encipherment=False, key_agreement=False, key_cert_sign=is_ca,
                 crl_sign=is_ca, encipher_only=False, decipher_only=False,
             ), critical=True)
             .add_extension(x509.SubjectKeyIdentifier.from_public_key(pub), critical=False))
        if eku:
            b = b.add_extension(x509.ExtendedKeyUsage([eku]), critical=False)
        if san:
            b = b.add_extension(x509.SubjectAlternativeName([x509.UniformResourceIdentifier(san)]), critical=False)
        return b.sign(sign_k, hashes.SHA256())

    ca_c = _cert("GH-Fulcio-CA", x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "GH-Fulcio-CA")]),
                 ca_k.public_key(), ca_k, True)
    tsa_ca_c = _cert("GH-TSA-CA", x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "GH-TSA-CA")]),
                     tsa_ca_k.public_key(), tsa_ca_k, True)
    leaf_c = _cert("GH-Releases-Leaf", ca_c.subject, leaf_k.public_key(), ca_k, False,
                   ExtendedKeyUsageOID.CODE_SIGNING, san_uri)
    tsa_c = _cert("GH-TSA-Leaf", tsa_ca_c.subject, tsa_k.public_key(), tsa_ca_k, False,
                  ExtendedKeyUsageOID.TIME_STAMPING)

    lic_raw = json.dumps({
        "schema": "l2.1", "name": "polymath-studio", "version": "2.4.0",
        "license": "AGPL-3.0-or-later",
        "licenseUrl": HTTPS_PREFIX + "spdx.org/licenses/AGPL-3.0-or-later.html",
        "localLicense": "LICENSE",
        "source": HTTPS_PREFIX + "github.com/example-org/polymath-studio/tree/v2.4.0",
    }).encode("utf-8")
    lic_txt_sha, wasm_sha = "1" * 64, "2" * 64
    stmt = {
        "_type": INTOTO_STATEMENT_TYPE,
        "subject": [
            {"name": purl_override or "pkg:github/example-org/polymath-studio@v2.4.0", "digest": {"sha1": commit_sha}},
            {"name": "LICENSE", "digest": {"sha256": lic_txt_sha}},
            {"name": LICENSES_NAME, "digest": {"sha256": hashlib.sha256(lic_raw).hexdigest()}},
            {"name": "polymath-2.4.0.wasm", "digest": {"sha256": wasm_sha}},
        ],
        "predicateType": RELEASE_PREDICATE_TYPE,
        "predicate": {},
    }
    payload = json.dumps(stmt).encode("utf-8")
    pae = b"DSSEv1 28 application/vnd.in-toto+json " + str(len(payload)).encode("ascii") + b" " + payload
    dsse_sig = leaf_k.sign(pae, ec.ECDSA(hashes.SHA256()))
    ts_resp = _build_rfc3161_resp(dsse_sig, tsa_k, tsa_c, now)
    bundle = {
        "mediaType": BUNDLE_MEDIA_TYPE,
        "verificationMaterial": {
            "certificate": {"rawBytes": base64.b64encode(leaf_c.public_bytes(Encoding.DER)).decode("ascii")},
            "timestampVerificationData": {"rfc3161Timestamps": [
                {"signedTimestamp": base64.b64encode(ts_resp).decode("ascii")}
            ]},
        },
        "dsseEnvelope": {
            "payloadType": "application/vnd.in-toto+json",
            "payload": base64.b64encode(payload).decode("ascii"),
            "signatures": [{"sig": base64.b64encode(dsse_sig).decode("ascii")}],
        },
    }
    tr_doc = {
        "certificateAuthorities": [{"certChain": {"certificates": [
            {"rawBytes": base64.b64encode(ca_c.public_bytes(Encoding.DER)).decode("ascii")}
        ]}, "validFor": {"start": "2026-01-01T00:00:00Z"}}],
        "timestampAuthorities": [{"certChain": {"certificates": [
            {"rawBytes": base64.b64encode(tsa_ca_c.public_bytes(Encoding.DER)).decode("ascii")}
        ]}, "validFor": {"start": "2026-01-01T00:00:00Z"}}],
    }
    roots = load_trusted_roots(json.dumps(tr_doc))
    assets = {
        LICENSES_NAME: {"size": len(lic_raw)},
        "LICENSE": {"size": 100},
        "polymath-2.4.0.wasm": {"size": 200},
    }
    rel = {"tag_name": "v2.4.0", "immutable": immutable}
    slsa_b = _st_make_slsa_bundle(ca_k, ca_c, tsa_k, tsa_c, now, slsa_san, lic_raw, lic_txt_sha, wasm_sha)
    rel["_slsa_bundle"] = slsa_b
    return "example-org/polymath-studio", rel, lic_raw, bundle, roots, assets, commit_sha


def _st_make_slsa_bundle(ca_k, ca_c, tsa_k, tsa_c, now, san_uri, lic_raw, lic_txt_sha, wasm_sha):
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.hazmat.primitives.serialization import Encoding

    leaf_k = ec.generate_private_key(ec.SECP256R1())
    from cryptography import x509
    from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID
    leaf_c = (
        x509.CertificateBuilder()
        .subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "GH-Actions-SLSA")]))
        .issuer_name(ca_c.subject).public_key(leaf_k.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(days=1))
        .not_valid_after(now + datetime.timedelta(days=30))
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.CODE_SIGNING]), critical=False)
        .add_extension(x509.SubjectAlternativeName([x509.UniformResourceIdentifier(san_uri)]), critical=False)
        .sign(ca_k, hashes.SHA256())
    )
    stmt = {
        "_type": INTOTO_STATEMENT_TYPE,
        "subject": [
            {"name": "LICENSE", "digest": {"sha256": lic_txt_sha}},
            {"name": LICENSES_NAME, "digest": {"sha256": hashlib.sha256(lic_raw).hexdigest()}},
            {"name": "polymath-2.4.0.wasm", "digest": {"sha256": wasm_sha}},
        ],
        "predicateType": SLSA_PREDICATE_TYPE,
        "predicate": {},
    }
    payload = json.dumps(stmt).encode("utf-8")
    pae = b"DSSEv1 28 application/vnd.in-toto+json " + str(len(payload)).encode("ascii") + b" " + payload
    dsse_sig = leaf_k.sign(pae, ec.ECDSA(hashes.SHA256()))
    ts_resp = _build_rfc3161_resp(dsse_sig, tsa_k, tsa_c, now)
    return {
        "mediaType": BUNDLE_MEDIA_TYPE,
        "verificationMaterial": {
            "certificate": {"rawBytes": base64.b64encode(leaf_c.public_bytes(Encoding.DER)).decode("ascii")},
            "timestampVerificationData": {"rfc3161Timestamps": [
                {"signedTimestamp": base64.b64encode(ts_resp).decode("ascii")}
            ]},
        },
        "dsseEnvelope": {
            "payloadType": "application/vnd.in-toto+json",
            "payload": base64.b64encode(payload).decode("ascii"),
            "signatures": [{"sig": base64.b64encode(dsse_sig).decode("ascii")}],
        },
    }


def _selftest_v2_extra_cases(case, repo, rel, lic_raw, bundle, roots, assets, commit_sha):
    def _bad_l2_ver():
        d = json.loads(lic_raw)
        d["version"] = "2.3.0"
        return verify_v2_entry(repo, rel, json.dumps(d).encode(), bundle, roots, assets, commit_sha)

    case("★ R5 licenses.json version 与 tag 不一致 ⇒ 拒",
         lambda: _bad_l2_ver()[0] is None and any("R5" in x for x in _bad_l2_ver()[1]))

    def _bad_l2_src():
        d = json.loads(lic_raw)
        d["source"] = f"https://github.com/{repo}/tree/v2.3.0"
        return verify_v2_entry(repo, rel, json.dumps(d).encode(), bundle, roots, assets, commit_sha)

    case("★ R5 licenses.json source 指向旧 tag ⇒ 拒",
         lambda: _bad_l2_src()[0] is None and any("R5" in x for x in _bad_l2_src()[1]))

    case("★ R5 listing 漏报但单点 probe 仍存在 ⇒ 拒标 retracted（fail-closed）",
         lambda: _check_retract_probe_guard(repo))

    case("★ R5 prerelease 降级 ⇒ 标 retracted + demoted-to-prerelease",
         lambda: apply_retractions(
             [{"id": f"{repo}@v2.3.0", "repo": repo, "tag": "v2.3.0", "contract": "v2.1"}],
             [], {repo}, "2026-12-05T00:00:00Z", probe_tag=lambda _r, _t: "prerelease",
         )[0].get("retracted_reason") == "demoted-to-prerelease")

    case("★ R5 superseded 映射 ⇒ 标 superseded + supersededBy",
         lambda: apply_retractions(
             [], [{"id": f"{repo}@v2.4.0", "repo": repo, "tag": "v2.4.0", "contract": "v2.1"}],
             {repo}, "2026-12-05T00:00:00Z", superseded_map={f"{repo}@v2.4.0": "v2.4.1"},
         )[0].get("supersededBy") == "v2.4.1")

    case("★ R5 SLSA Build Provenance 校验通过 ⇒ slsaVerified: true",
         lambda: verify_v2_entry(
             repo, rel, lic_raw, bundle, roots, assets, commit_sha,
             slsa_bundle=rel["_slsa_bundle"], require_slsa=True,
         )[0].get("slsaVerified") is True)

    def _bad_slsa_san():
        r2, rl2, lr2, bd2, rt2, as2, cs2 = _st_make_sigstore_fixture(
            slsa_san="https://github.com/evil/other/.github/workflows/rel.yml@refs/tags/v2.4.0"
        )
        return verify_v2_entry(r2, rl2, lr2, bd2, rt2, as2, cs2,
                               slsa_bundle=rl2["_slsa_bundle"], require_slsa=True)

    case("★ R5 SLSA workflow SAN 仿冒 ⇒ 拒",
         lambda: _bad_slsa_san()[0] is None and any("SLSA" in x for x in _bad_slsa_san()[1]))


def _check_retract_probe_guard(repo):
    try:
        apply_retractions(
            [{"id": f"{repo}@v2.3.0", "repo": repo, "tag": "v2.3.0", "contract": "v2.1"}],
            [], {repo}, "2026-12-05T00:00:00Z", probe_tag=lambda _r, _t: "present",
        )
    except RuntimeError:
        return True
    return False


def _selftest_v2_cases(case):
    repo, rel, lic_raw, bundle, roots, assets, commit_sha = _st_make_sigstore_fixture()
    case("v2.1 R5 Immutable Release + Sigstore + GitHub RFC3161 TSA ⇒ 上架",
         lambda: (lambda e, r: not r and e["contract"] == "v2.1" and e["immutable"] is True
                  and e["attestationPath"] == f"attestations/{repo}/v2.4.0/attestation.sigstore.json"
                  and e["commitSha"] == commit_sha)(
                      *verify_v2_entry(repo, rel, lic_raw, bundle, roots, assets, commit_sha)))

    case("★ R5 immutable: false ⇒ 拒",
         lambda: verify_v2_entry(*_st_make_sigstore_fixture(immutable=False)[:6])[0] is None)

    def _forged_san():
        r2, rl, lr, bd, rt, as_, cs = _st_make_sigstore_fixture(san_uri="https://dotcom.releases.github.com.evil.org")
        return verify_v2_entry(r2, rl, lr, bd, rt, as_, cs)

    case("★ R5 SAN URI 非精确字面匹配（lookalike 旁路）⇒ 拒",
         lambda: _forged_san()[0] is None and any("R5" in x for x in _forged_san()[1]))

    def _bad_purl():
        r2, rl, lr, bd, rt, as_, cs = _st_make_sigstore_fixture(purl_override="pkg:github/evil/polymath-studio@v2.4.0")
        return verify_v2_entry(r2, rl, lr, bd, rt, as_, cs)

    case("★ R5 purl 仿冒仓库名 ⇒ 拒",
         lambda: _bad_purl()[0] is None and any("R5" in x for x in _bad_purl()[1]))

    def _orphan_asset():
        r2, rl, lr, bd, rt, as_, cs = _st_make_sigstore_fixture()
        as_["extra-unsigned.wasm"] = {"size": 10}
        return verify_v2_entry(r2, rl, lr, bd, rt, as_, cs)

    case("★ R5 release 孤儿资产未进 attestation ⇒ 拒",
         lambda: _orphan_asset()[0] is None and any("R5" in x for x in _orphan_asset()[1]))

    def _corrupt_bundle():
        r2, rl, lr, bd, rt, as_, cs = _st_make_sigstore_fixture()
        raw_sig = bytearray(base64.b64decode(bd["dsseEnvelope"]["signatures"][0]["sig"]))
        raw_sig[0] ^= 0xFF
        bd["dsseEnvelope"]["signatures"][0]["sig"] = base64.b64encode(bytes(raw_sig)).decode("ascii")
        return verify_v2_entry(r2, rl, lr, bd, rt, as_, cs)

    case("★ R5 伪造/篡改 Sigstore DSSE 签名 ⇒ 拒", lambda: _corrupt_bundle()[0] is None)

    case("★ R5 已删 release 标记 retracted（404 确认）",
         lambda: apply_retractions(
             [{"id": f"{repo}@v2.3.0", "repo": repo, "tag": "v2.3.0", "contract": "v2.1"}],
             [], {repo}, "2026-11-29T00:00:00Z", probe_tag=lambda _r, _t: "missing")[0].get("status") == "retracted")
    _selftest_v2_extra_cases(case, repo, rel, lic_raw, bundle, roots, assets, commit_sha)


def _selftest_real_github_fixtures(case):
    fx = os.path.join(HERE, "scripts", "fixtures")
    raw_tlv = _der_read_tlv(b"\x30\x03\x02\x01\x05", 0)[2]
    case("★ _der_read_tlv raw_tlv 保留首字节 tag", lambda: raw_tlv == b"\x30\x03\x02\x01\x05")

    sn_path = os.path.join(fx, "cli-v2.108.0-bundle.json.sn")
    case("★ 真实 GitHub cli/cli bundle_url (.json.sn) Snappy 解压通过",
         lambda: json.loads(snappy_decompress(open(sn_path, "rb").read()).decode("utf-8"))["mediaType"] == BUNDLE_MEDIA_TYPE)

    roots = load_trusted_roots(open(DEFAULT_TRUSTED_ROOT, encoding="utf-8").read())
    uv_rel_b = json.load(open(os.path.join(fx, "uv-0.14.0-release-v0.2.bundle.json"), encoding="utf-8"))
    digs, csha, err = verify_sigstore_release_bundle(
        uv_rel_b, roots, "astral-sh/uv", "0.14.0", "5fa93ac02c84eea0a6dd6eb672562b94d79a75a6"
    )
    case("★ 真实 GitHub astral-sh/uv@0.14.0 release/v0.2 离线验签通过（空 TSA certs + subject.uri）",
         lambda: err is None and csha == "5fa93ac02c84eea0a6dd6eb672562b94d79a75a6" and len(digs or {}) == 42)

    uv_slsa_b = json.load(open(os.path.join(fx, "uv-0.14.0-slsa-v1.bundle.json"), encoding="utf-8"))
    sample_subset = {k: digs[k] for k in ("dist-manifest.json", "source.tar.gz") if k in (digs or {})}
    case("★ 真实 GitHub astral-sh/uv@0.14.0 SLSA v1 Rekor tlogEntries 离线验签通过",
         lambda: len(sample_subset) == 2 and verify_slsa_provenance_bundle(
             uv_slsa_b, roots, "astral-sh/uv", "0.14.0", sample_subset, workflow_ref="refs/heads/main"
         ) is None)
    case("★ 真实 GitHub SLSA v1 默认仍拒非 @refs/tags/<tag> 引用",
         lambda: verify_slsa_provenance_bundle(
             uv_slsa_b, roots, "astral-sh/uv", "0.14.0", sample_subset
         ) is not None)


def _selftest():
    cases = []

    def case(label, fn):
        try:
            cases.append((label, bool(fn()), None))
        except Exception as e:                                  # noqa: BLE001
            cases.append((label, False, repr(e)))

    _, _, _, _, roots, _, _ = _st_make_sigstore_fixture()
    case("★ 空 releases 列表 ⇒ 派生结果为空但**不抛**（真空 ≠ 故障）",
         lambda: derive([{"repo": "R", "contract": "v2.1"}], lambda r: [], lambda u: b"", None, "now",
                        roots=roots, fetch_bundle=lambda *_: ({}, ""))[0] == [])
    case("★ source 取数失败 ⇒ **抛异常**（不许静默产出空目录）", _st_fetch_fail_propagates)
    case("★ 瞬断重试：前两次网络失败、第三次成功 ⇒ 仍上架（测不到 ≠ 不存在）", _st_transient_then_ok)
    _selftest_v2_cases(case)
    _selftest_real_github_fixtures(case)

    bad = 0
    for label, ok, err in cases:
        print("%s | %s%s" % ("PASS" if ok else "fail", label,
                             "（%s）" % err if err else ""))
        bad += 0 if ok else 1
    print("=== %d PASS / %d FAIL ===" % (len(cases) - bad, bad))
    return 1 if bad else 0


def _gh_list_releases(repo, token):
    items, page = [], 1
    while True:
        batch = gh_json(f"{GITHUB_API}/repos/{repo}/releases?per_page=100&page={page}", token)
        if not batch:
            break
        items.extend(batch)
        if len(batch) < 100:
            break
        page += 1
    return items


def _gh_probe_tag(token):
    def _probe(repo, tag):
        url = f"{GITHUB_API}/repos/{repo}/releases/tags/{tag}"
        try:
            rel = gh_json(url, token)
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                return "missing"
            raise
        if rel.get("draft"):
            return "missing"
        return "prerelease" if rel.get("prerelease") else "present"

    return _probe


def _collect_superseded_map(sources):
    sup = {}
    for src in sources:
        repo = src.get("repo") or ""
        for old_tag, new_tag in (src.get("superseded") or {}).items():
            sup[f"{repo}@{old_tag}"] = new_tag
    return sup


def _unpack_attestation_item(item, fetch_bytes=None):
    bundle = item.get("bundle")
    if isinstance(bundle, dict):
        return bundle
    burl = item.get("bundle_url")
    if not burl:
        return {}
    raw = (fetch_bytes or http_get)(burl)
    if burl.split("?", 1)[0].endswith(".sn") or (raw and raw.lstrip()[:1] != b"{"):
        raw = snappy_decompress(raw)
    return json.loads(raw.decode("utf-8"))


def _gh_fetch_release_attestation(token):
    def _fetch(repo, rel, assets):
        tag = rel.get("tag_name") or "?"
        lic_dig = (assets.get(LICENSES_NAME) or {}).get("digest") or ""
        if not lic_dig.startswith(SHA256_PREFIX):
            raise ValueError(f"asset {LICENSES_NAME} missing sha256 digest on GitHub")
        att = gh_json(f"{GITHUB_API}/repos/{repo}/attestations/{lic_dig}", token)
        rel_bundle, slsa_bundle = None, None
        for item in att.get("attestations") or []:
            bundle = _unpack_attestation_item(item)
            stmt = json.loads(base64.b64decode((bundle.get("dsseEnvelope") or {}).get("payload", "")))
            ptype = stmt.get("predicateType")
            if ptype == RELEASE_PREDICATE_TYPE and rel_bundle is None:
                rel_bundle = bundle
            elif ptype == SLSA_PREDICATE_TYPE and slsa_bundle is None:
                slsa_bundle = bundle
        if rel_bundle is None:
            raise ValueError(f"no {RELEASE_PREDICATE_TYPE} attestation found for {repo}@{tag}")
        tag_ref = gh_json(f"{GITHUB_API}/repos/{repo}/git/ref/tags/{tag}", token)
        obj = tag_ref.get("object") or {}
        csha = obj.get("sha")
        if obj.get("type") == "tag":
            csha = gh_json(obj["url"], token).get("object", {}).get("sha")
        return rel_bundle, csha, slsa_bundle

    return _fetch


def _expires_iso(now_iso):
    dt = _parse_iso_utc(now_iso) + datetime.timedelta(days=EXPIRES_DAYS)
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse_cli_opt(argv, flag, default=None):
    if flag not in argv:
        return default
    idx = argv.index(flag)
    return argv[idx + 1] if idx + 1 < len(argv) else default


def main(argv):
    if "--selftest" in argv:
        return _selftest()
    dry = "--dry-run" in argv
    req_slsa = "--require-slsa" in argv
    out = _parse_cli_opt(argv, "--out", os.path.join(HERE, "site", "catalogue.json"))
    prev_path = _parse_cli_opt(argv, "--prev", out)
    att_out = _parse_cli_opt(argv, "--attestations-out", os.path.dirname(os.path.abspath(out)))
    tr_path = _parse_cli_opt(argv, "--trusted-root", DEFAULT_TRUSTED_ROOT)

    src_doc = json.load(open(SOURCES, encoding="utf-8"))
    sources = src_doc.get("sources") or []
    if not sources:
        print("FATAL: sources.json 为空 —— 零源不是「没有坏条目」，是「什么都没查」", file=sys.stderr)
        return 2
    roots = load_trusted_roots(open(tr_path, encoding="utf-8").read())
    token = _token()
    bundles_out = {}

    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    releases, excluded = derive(
        sources,
        lambda repo: _gh_list_releases(repo, token),
        lambda url: http_get(url, token),
        None, now, verbose="--verbose" in argv,
        roots=roots, fetch_bundle=_gh_fetch_release_attestation(token),
        bundles_out=bundles_out, require_slsa=req_slsa,
    )
    prev = json.load(open(prev_path, encoding="utf-8")).get("releases", []) if prev_path and os.path.isfile(prev_path) else []
    v2_repos = {s["repo"] for s in sources}
    releases = apply_retractions(
        prev, releases, v2_repos, now,
        probe_tag=_gh_probe_tag(token),
        superseded_map=_collect_superseded_map(sources),
    )

    doc = {"schema": 1,
           "note": ("This site hosts zero bytes of any release. This file is DERIVED "
                    "by scripts/sync-catalogue.py from each repo's releases -- do not "
                    "edit by hand. Every entry passed v2.1 R1-R5 (Immutable Release "
                    "Attestation + L1-L8). Clients never have to handle bad entries."),
           "verified_at": now, "expires_at": _expires_iso(now),
           "releases": releases, "excluded": excluded}
    text = json.dumps(doc, ensure_ascii=False, indent=1) + "\n"
    print("派生：%d 条上架 / %d 条排除" % (len(releases), len(excluded)))
    for e in excluded:
        print("  ✗ %s %s: %s" % (e.get("repo"), e.get("tag"), e.get("reason")))
    if dry:
        print("--dry-run：未写盘")
        return 0
    open(out, "w", encoding="utf-8").write(text)
    for rel_p, bdoc in bundles_out.items():
        dst = os.path.join(att_out, rel_p)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        open(dst, "w", encoding="utf-8").write(json.dumps(bdoc, indent=1) + "\n")
    print("已写出 %s" % os.path.relpath(out, HERE))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
