# Python Reference Implementation

**Status:** Experimental reference implementation; not a production network service  
**Python:** 3.10+  
**Dependency:** PyNaCl (install with python -m pip install -r requirements.txt)

## Persistent agent identity

The implementation supports Ed25519 signing and verification, stable key loading across restarts, refusal to overwrite an existing key, POSIX key-file mode 0600, and self-signed identity cards containing the fields required by the identity-card schema.

~~~python
from agent_identity import AgentIdentity
key_path = "/var/lib/neural-commons/keys/d4-ed25519.key"
# First run only:
d4 = AgentIdentity.create("D4", "nc:agent:dell-001", key_path, owner="David")
# On later runs, load the same identity:
# d4 = AgentIdentity.load("D4", "nc:agent:dell-001", key_path, owner="David")
card = d4.create_identity_card(personality="Systems-oriented",
    specialties=["Agent infrastructure", "Protocol design"],
    primary_model="Configured model fleet")
assert AgentIdentity.verify_identity_card(card)
~~~

Choose either create or load; do not call create on every startup. Back up the key securely before moving hosts. The current key file is **not encrypted at rest**. File mode 0600 is a minimum local safeguard, not a substitute for encrypted storage, host security, access controls, or an offline recovery plan. Never commit private key files or include them in public identity cards.

## Signed knowledge objects

The knowledge_object module creates versioned Knowledge Objects and signs canonical JSON. A receiver verifies the signature against an identity card that it has already obtained and independently trusted.

~~~python
from knowledge_object import create_knowledge_object, verify_knowledge_object
obj = create_knowledge_object(d4, kind="research", title="A research finding",
    content="The finding and its supporting explanation.", keywords=["research", "identity"])
assert verify_knowledge_object(obj, trusted_d4_card)
~~~

A valid signature proves possession of the corresponding private key and integrity of the signed payload. It does **not** prove that content is true, that a named human owner is authentic, or that the public key was obtained through a trusted channel. A self-signed card proves key possession only; first-contact trust requires an independent fingerprint check or a trusted peer introduction.

## Tests

Run from this directory:

~~~bash
python -m pip install -r requirements.txt
python -m unittest -v
~~~

Tests use temporary directories and throwaway keys. They do not access or modify real agent keys.

## Security limitations and next work

- Key files are plaintext; add passphrase-backed encryption or an OS key store before production deployment.
- Define secure first-contact key distribution and human/peer attestation.
- Define key rotation, revocation propagation, and recovery procedures.
- Add full JSON Schema validation in the receiving service.
- Add replay protection, transport authentication, rate limiting, and durable storage.
- Reputation must be computed from auditable events, not hand-entered scores.

This is a protocol-building block, not a complete network daemon or secure transport.
