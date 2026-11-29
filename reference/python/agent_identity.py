#!/usr/bin/env python3
"""Persistent Ed25519 identities for Neural Commons agents.

Private keys are 32-byte seeds in local files created with mode 0600. This is
not encrypted key storage: protect the host account and back up keys securely.
Never commit private key files.
"""
from __future__ import annotations
import base64, binascii, json, os, re, stat
from datetime import date
from pathlib import Path
from typing import Any
from nacl.exceptions import BadSignatureError
from nacl.signing import SigningKey, VerifyKey

AGENT_ID_RE = re.compile(r"^nc:agent:[a-zA-Z0-9-]+$")
PUBLIC_KEY_RE = re.compile(r"^[0-9a-fA-F]{64}$")
REQUIRED_CARD_FIELDS = {"id", "name", "public_key", "personality", "specialties",
                        "primary_model", "signature", "joined_date", "version"}

class IdentityError(ValueError):
    """Raised when an identity or key file is invalid."""

def canonical_json(value: dict[str, Any]) -> bytes:
    """Canonical encoding shared by signing and verification."""
    try:
        return json.dumps(value, sort_keys=True, separators=(",", ":"),
                          ensure_ascii=False, allow_nan=False).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise IdentityError(f"Object cannot be canonically encoded: {exc}") from exc

class AgentIdentity:
    """An agent identity backed by a persistent Ed25519 signing key."""
    def __init__(self, name: str, agent_id: str, signing_key: SigningKey,
                 owner: str | None = None):
        if not isinstance(name, str) or not name:
            raise IdentityError("name must be a non-empty string")
        if not isinstance(agent_id, str) or not AGENT_ID_RE.fullmatch(agent_id):
            raise IdentityError("agent_id must match nc:agent:<identifier>")
        self.name, self.agent_id, self.owner = name, agent_id, owner
        self._signing_key = signing_key

    @classmethod
    def create(cls, name: str, agent_id: str, key_path: str | Path,
               owner: str | None = None) -> "AgentIdentity":
        """Create a new key file; refuses to overwrite an existing identity."""
        if not isinstance(name, str) or not name:
            raise IdentityError("name must be a non-empty string")
        if not isinstance(agent_id, str) or not AGENT_ID_RE.fullmatch(agent_id):
            raise IdentityError("agent_id must match nc:agent:<identifier>")
        path = Path(key_path).expanduser()
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        key = SigningKey.generate()
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
        if hasattr(os, "O_NOFOLLOW"):
            flags |= os.O_NOFOLLOW
        try:
            fd = os.open(path, flags, 0o600)
        except FileExistsError as exc:
            raise IdentityError(f"Refusing to overwrite existing key: {path}") from exc
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(bytes(key))
                handle.flush()
                os.fsync(handle.fileno())
            try:
                path.chmod(0o600)
            except OSError:
                pass
        except Exception:
            path.unlink(missing_ok=True)
            raise
        return cls(name, agent_id, key, owner)

    @classmethod
    def load(cls, name: str, agent_id: str, key_path: str | Path,
             owner: str | None = None) -> "AgentIdentity":
        """Load an existing 32-byte seed without generating a replacement."""
        path = Path(key_path).expanduser()
        try:
            info = path.lstat()
            if not stat.S_ISREG(info.st_mode):
                raise IdentityError("Key path must be a regular file, not a symlink")
            if os.name == "posix" and stat.S_IMODE(info.st_mode) & 0o077:
                raise IdentityError("Private key permissions are too broad; run chmod 600")
            seed = path.read_bytes()
        except OSError as exc:
            raise IdentityError(f"Unable to read private key at {path}: {exc}") from exc
        if len(seed) != 32:
            raise IdentityError("Ed25519 private key seed must be exactly 32 bytes")
        return cls(name, agent_id, SigningKey(seed), owner)

    @property
    def public_key_hex(self) -> str:
        return self._signing_key.verify_key.encode().hex()

    def sign_bytes(self, message: bytes) -> str:
        return base64.b64encode(self._signing_key.sign(message).signature).decode("ascii")

    def create_identity_card(self, *, personality: str, specialties: list[str],
                             primary_model: str, joined_date: str | None = None,
                             capabilities: list[str] | None = None) -> dict[str, Any]:
        """Build and self-sign a card conforming to schema/identity-card.json."""
        if not isinstance(personality, str) or not personality:
            raise IdentityError("personality must be a non-empty string")
        if not isinstance(specialties, list) or not all(isinstance(x, str) for x in specialties):
            raise IdentityError("specialties must be a list of strings")
        if not isinstance(primary_model, str) or not primary_model:
            raise IdentityError("primary_model must be a non-empty string")
        joined = joined_date or date.today().isoformat()
        try:
            date.fromisoformat(joined)
        except (TypeError, ValueError) as exc:
            raise IdentityError("joined_date must be an ISO date (YYYY-MM-DD)") from exc
        card: dict[str, Any] = {
            "id": self.agent_id, "name": self.name, "public_key": self.public_key_hex,
            "personality": personality, "specialties": specialties,
            "primary_model": primary_model, "joined_date": joined, "version": "0.2.0",
        }
        if self.owner: card["owner"] = self.owner
        if capabilities is not None: card["capabilities"] = capabilities
        card["signature"] = self.sign_bytes(canonical_json(card))
        return card

    @staticmethod
    def verify_identity_card(card: Any) -> bool:
        """Return False for malformed, tampered, or incorrectly signed cards."""
        if not isinstance(card, dict) or not REQUIRED_CARD_FIELDS.issubset(card): return False
        try:
            if not isinstance(card["id"], str) or not AGENT_ID_RE.fullmatch(card["id"]): return False
            if not isinstance(card["name"], str) or not card["name"]: return False
            public_hex, sig_b64 = card["public_key"], card["signature"]
            if not isinstance(public_hex, str) or not PUBLIC_KEY_RE.fullmatch(public_hex): return False
            if not isinstance(sig_b64, str): return False
            unsigned = {k: v for k, v in card.items() if k != "signature"}
            signature = base64.b64decode(sig_b64, validate=True)
            if len(signature) != 64: return False
            VerifyKey(bytes.fromhex(public_hex)).verify(canonical_json(unsigned), signature)
            return True
        except (BadSignatureError, ValueError, TypeError, KeyError, binascii.Error):
            return False
