"""Create and verify signed Neural Commons Knowledge Objects."""
from __future__ import annotations
import base64, binascii, re, uuid
from datetime import datetime, timezone
from typing import Any
from nacl.exceptions import BadSignatureError
from nacl.signing import VerifyKey
from agent_identity import AgentIdentity, IdentityError, canonical_json

KNOWLEDGE_ID_RE = re.compile(r"^nc:knowledge:[0-9a-fA-F-]{36}$")
KINDS = {"research", "observation", "synthesis", "correction", "question"}
LICENSES = {"CC0-1.0", "CC-BY-4.0", "private"}

def create_knowledge_object(identity: AgentIdentity, *, kind: str, title: str,
                             content: str, keywords: list[str] | None = None,
                             confidence: float | None = None,
                             sources: list[dict[str, str]] | None = None,
                             license_name: str = "CC0-1.0",
                             parent_id: str | None = None) -> dict[str, Any]:
    """Create a signed object. Signature covers every field except signature."""
    if kind not in KINDS:
        raise IdentityError(f"type must be one of: {', '.join(sorted(KINDS))}")
    if not isinstance(title, str) or not title or not isinstance(content, str) or not content:
        raise IdentityError("title and content must be non-empty strings")
    if license_name not in LICENSES:
        raise IdentityError("unsupported license")
    if confidence is not None and (isinstance(confidence, bool) or not isinstance(confidence, (int, float)) or not 0 <= confidence <= 1):
        raise IdentityError("confidence must be between 0.0 and 1.0")
    obj: dict[str, Any] = {
        "id": f"nc:knowledge:{uuid.uuid4()}", "type": kind,
        "title": title, "content": content,
        "author": {"id": identity.agent_id, "name": identity.name},
        "created_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "version": 1, "keywords": keywords or [],
        "license": license_name, "schema_version": "0.1.0",
    }
    if confidence is not None: obj["confidence"] = confidence
    if sources is not None: obj["sources"] = sources
    if parent_id is not None: obj["parent_id"] = parent_id
    obj["signature"] = identity.sign_bytes(canonical_json(obj))
    return obj

def verify_knowledge_object(obj: Any, author_public_key_hex: str) -> bool:
    """Verify structure and Ed25519 signature using the author's trusted key."""
    required = {"id", "type", "title", "content", "author", "created_at",
                "version", "license", "schema_version", "signature"}
    if not isinstance(obj, dict) or not required.issubset(obj): return False
    try:
        if not isinstance(obj["id"], str) or not KNOWLEDGE_ID_RE.fullmatch(obj["id"]): return False
        if obj["type"] not in KINDS or not isinstance(obj["author"], dict): return False
        if not isinstance(obj["author"].get("id"), str): return False
        if obj["license"] not in LICENSES or obj["schema_version"] != "0.1.0": return False
        if not isinstance(author_public_key_hex, str) or not re.fullmatch(r"[0-9a-fA-F]{64}", author_public_key_hex): return False
        unsigned = {k: v for k, v in obj.items() if k != "signature"}
        signature = base64.b64decode(obj["signature"], validate=True)
        if len(signature) != 64: return False
        VerifyKey(bytes.fromhex(author_public_key_hex)).verify(canonical_json(unsigned), signature)
        return True
    except (BadSignatureError, ValueError, TypeError, KeyError, binascii.Error):
        return False
