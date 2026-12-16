"""Pinned public identity for the SB11 MCP dev extension.

The public key is intentionally committed in manifest.json by build_dev.py.
It is not a secret. No private signing key is shipped or stored in this repo.
"""
from __future__ import annotations

import base64
import hashlib
import re

EXTENSION_PUBLIC_KEY = "MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEAnMuvyZ73bXguXsE7/wmmj07Mo+xmNUg2neoDP63/8gvu20u/UqZGF9WqkVYRkD2ehjbgw/947a/2D8oO07rdX88iibbwbZeJh3ZoS3SGl2wmaoQDz2K2WnUSDXAAOWlRhqFskQIkZZsRWdPM2pSzYp4iY9v6BQV4zz9gormaXc/GD/9uNhFsk6NDZ6y9tXJEhp9o37KuGW7L1NxMlrVMzyzXTN6obe9QQ4/2QaLsVPzw0uxGr4joFUX0gqrcxEhpWsyV4CFw2b5HgzLcFzIqlksiYGKNeCtl5paCS/RILH9HE4Ru6tKAeSX5bq/eLF+YX+PxM+koYfLH19X54Fv8bQIDAQAB"
EXTENSION_ID = "dddpdehleflcpcdmecdoamdmkmgbkmhc"
STORE_EXTENSION_ID = "mdfnoonpnelemjfahmdoalpikfjdlgpc"
# Explicit compatibility for the previously verified Aimino internal unpack path.
LEGACY_AIMINO_EXTENSION_ID = "edpdcopgonloboihpaejmfnkkikchdfj"
LEGACY_AIMINO_BUILD_IDS = (EXTENSION_ID, STORE_EXTENSION_ID, LEGACY_AIMINO_EXTENSION_ID)
# The v2.0.81 development unpacked build is path-derived (manifest has no
# public key) and is valid only while loaded from this exact local directory.
V2081_DEV_EXTENSION_ID = "kmjilpaaifcmbgbhogfojdhdejdenedb"
AIMINO_BUILD_IDS = (*LEGACY_AIMINO_BUILD_IDS, V2081_DEV_EXTENSION_ID)

def origin_for(extension_id):
    if not isinstance(extension_id, str) or not re.fullmatch(r"[a-p]{32}", extension_id):
        raise ValueError("invalid extension ID")
    return "chrome-extension://" + extension_id + "/"

def configured_origins(config):
    primary = config["origin"]
    origins = config.get("allowed_origins", [primary])
    if (not isinstance(origins, list) or not 1 <= len(origins) <= len(AIMINO_BUILD_IDS)
            or any(not isinstance(o, str) or not re.fullmatch(r"chrome-extension://[a-p]{32}/", o) for o in origins)
            or len(set(origins)) != len(origins) or primary not in origins):
        raise ValueError("invalid extension origins")
    # Accept the previous exact three-ID registration during migration and
    # the current exact four-ID registration. Never accept arbitrary subsets.
    if len(origins) != 1:
        approved_sets = (
            {origin_for(i) for i in LEGACY_AIMINO_BUILD_IDS},
            {origin_for(i) for i in AIMINO_BUILD_IDS},
        )
        if set(origins) not in approved_sets:
            raise ValueError("unsupported multi-origin configuration")
    return tuple(origins)


def extension_id_from_public_key(public_key: str = EXTENSION_PUBLIC_KEY) -> str:
    try:
        der = base64.b64decode(public_key, validate=True)
    except (ValueError, TypeError) as exc:
        raise ValueError("invalid extension public key") from exc
    if len(der) < 128:
        raise ValueError("extension public key is too short")
    digest = hashlib.sha256(der).hexdigest()[:32]
    return "".join(chr(ord("a") + int(nibble, 16)) for nibble in digest)


def resolve_extension_id(extension_id: str | None = None, allow_custom: bool = False) -> str:
    candidate = EXTENSION_ID if extension_id is None else extension_id
    if not isinstance(candidate, str) or not re.fullmatch(r"[a-p]{32}", candidate):
        raise ValueError("invalid extension ID")
    if candidate != EXTENSION_ID and not allow_custom:
        raise ValueError(
            f"This SB11 MCP extension is pinned to {EXTENSION_ID}; omit --extension-id. "
            "For a deliberately different custom build, pass --allow-custom-extension-id."
        )
    return candidate


if extension_id_from_public_key() != EXTENSION_ID:
    raise RuntimeError("pinned SB11 extension ID does not match its public key")
