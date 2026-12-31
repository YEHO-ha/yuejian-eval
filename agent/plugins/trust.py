# -*- coding: utf-8 -*-
"""Explicit trust and authorization for third-party plugins.

A SHA256 match is *evidence of identity*, not a sandbox.  Execution therefore
also requires an explicit ``allow_execution=True`` call (or a trust-store entry
with ``approved: true``) and always happens in a separate worker process with a
timeout and, on POSIX, CPU/address-space limits.  The worker is a boundary, not
a claim of perfect isolation.
"""
from __future__ import annotations

import json
import os


class TrustError(Exception):
    pass


def load_trust_store(path=None):
    path = path or os.environ.get("YJ_PLUGIN_TRUST_FILE")
    if not path:
        return {"plugins": []}
    if not os.path.isfile(path):
        raise TrustError("plugin trust store not found: %s" % path)
    with open(path, encoding="utf-8-sig") as fh:
        data = json.load(fh)
    if not isinstance(data, dict) or not isinstance(data.get("plugins", []), list):
        raise TrustError("plugin trust store must contain a plugins list")
    return data


def find_trust_entry(digest, path=None):
    store = load_trust_store(path)
    for entry in store.get("plugins", []):
        if str(entry.get("sha256", "")).lower() == str(digest).lower():
            return entry
    return None


def authorize(module_path, digest, allowed_roots, approved_sha256=None,
              allow_execution=False, trust_store_path=None, expected_kind=None):
    """Return an execution policy or raise.

    Ordering is intentional: path/root and hash are checked first so a bad hash
    is never obscured by a missing authorization flag.
    """
    real = os.path.realpath(module_path)
    roots = [os.path.realpath(x) for x in (allowed_roots or [])]
    if not roots:
        raise TrustError("external plugin loading requires allowed_roots")
    if not any(os.path.commonpath([real, root]) == root for root in roots):
        raise TrustError("external plugin is outside allowed_roots")
    if not approved_sha256 or str(digest).lower() != str(approved_sha256).lower():
        raise TrustError("external plugin SHA256 is not approved: %s" % digest)
    entry = find_trust_entry(digest, trust_store_path)
    if entry is not None:
        if not entry.get("approved"):
            raise TrustError("plugin trust entry is not approved")
        if expected_kind and entry.get("kind") and entry["kind"] != expected_kind:
            raise TrustError("plugin trust kind mismatch")
    elif not allow_execution:
        raise TrustError("EXPLICIT_AUTHORIZATION_REQUIRED: pass allow_execution=True "
                         "or add this SHA256 to the trust store")
    if entry is None and not allow_execution:
        raise TrustError("EXPLICIT_AUTHORIZATION_REQUIRED")
    policy = {
        "timeout_seconds": float((entry or {}).get("timeout_seconds", 10)),
        "memory_mb": int((entry or {}).get("memory_mb", 512)),
        "allow_network": bool((entry or {}).get("allow_network", False)),
        "trust_store": os.path.abspath(trust_store_path) if trust_store_path else None,
        "trust_entry": entry,
        "approved_sha256": str(digest),
        "explicitly_authorized": True,
    }
    return policy
