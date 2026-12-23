"""Role-separated, PQ-signed offline evidence. No payment or deployment access."""
from dataclasses import dataclass
import hashlib
import json
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric import mldsa

ROLES = ("inventory", "verification")
DOMAIN = b"qpay-quorum/evidence/v1\x00"


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      allow_nan=False).encode("utf-8")


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


@dataclass(frozen=True)
class Attestation:
    role: str
    signature: bytes


def claim(asset, inventory_hash, epoch, ready=True):
    return {"asset": asset, "snapshot": inventory_hash, "epoch": epoch,
            "ready": ready, "schema": "qpay-evidence-v1"}


def new_keys():
    return {role: mldsa.MLDSA65PrivateKey.generate() for role in ROLES}


def attest(role, key, value):
    return Attestation(role, key.sign(DOMAIN + role.encode() + b"\x00" + canonical(value)))


def authorized(value, attestations, trusted, *, asset, snapshot, epoch):
    """Only a current, positive, exact claim signed by both allowlisted roles passes.
    Epoch is a trusted run-specific nonce/version, not wall time. No persistent ledger.
    """
    if value != claim(asset, snapshot, epoch) or value.get("ready") is not True:
        return False
    if set(trusted) != set(ROLES):
        return False
    # The two logical roles must have distinct pinned public keys.
    if len({key.public_bytes_raw() for key in trusted.values()}) != len(ROLES):
        return False
    if sorted(a.role for a in attestations) != sorted(ROLES):
        return False
    try:
        for a in attestations:
            trusted[a.role].verify(a.signature, DOMAIN + a.role.encode() + b"\x00" + canonical(value))
    except (InvalidSignature, ValueError, TypeError):
        return False
    return True


def admission(assets, snapshot, epoch, keys=None):
    """Independent simulated role observations; unavailable verification is fail closed."""
    keys = new_keys() if keys is None else keys
    trusted = {r: k.public_key() for r, k in keys.items()}
    result = []
    for a in assets:
        c = claim(a["id"], snapshot, epoch)
        statements = [attest("inventory", keys["inventory"], c)]
        if a["ready"]:
            statements.append(attest("verification", keys["verification"], c))
        result.append(authorized(c, statements, trusted, asset=a["id"],
                                 snapshot=snapshot, epoch=epoch))
    return result
