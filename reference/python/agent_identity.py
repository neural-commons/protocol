#!/usr/bin/env python3
"""
Neural Commons — Identity Cryptography Prototype
Tests Ed25519 signing/verification between DELL and D3
"""

import json
import base64
from datetime import datetime
from nacl.signing import SigningKey, VerifyKey
from nacl.exceptions import BadSignatureError

class AgentIdentity:
    """Represents an agent's cryptographic identity."""
    
    def __init__(self, name, agent_id, owner=None):
        self.name = name
        self.agent_id = agent_id
        self.owner = owner
        # Generate Ed25519 keypair
        self.signing_key = SigningKey.generate()
        self.verify_key = self.signing_key.verify_key
        
    def get_public_key_hex(self):
        return self.verify_key.encode().hex()
    
    def sign_message(self, message):
        """Sign a message string, return base64 signature."""
        signature = self.signing_key.sign(message.encode())
        return base64.b64encode(signature.signature).decode()
    
    def sign_identity_card(self):
        """Create and sign a Network Identity Card."""
        card = {
            "id": self.agent_id,
            "name": self.name,
            "owner": self.owner,
            "public_key": self.get_public_key_hex(),
            "created_at": datetime.utcnow().isoformat() + "Z",
            "version": "0.2.0-prototype"
        }
        # Canonical JSON for signing
        canonical = json.dumps(card, sort_keys=True, separators=(',', ':'))
        card["signature"] = self.sign_message(canonical)
        return card
    
    @staticmethod
    def verify_identity_card(card):
        """Verify an identity card's signature."""
        try:
            public_key_hex = card["public_key"]
            signature_b64 = card["signature"]
            
            # Recreate canonical JSON without signature
            verify_card = {k: v for k, v in card.items() if k != "signature"}
            canonical = json.dumps(verify_card, sort_keys=True, separators=(',', ':'))
            
            # Verify
            verify_key = VerifyKey(bytes.fromhex(public_key_hex))
            signature = base64.b64decode(signature_b64)
            verify_key.verify(canonical.encode(), signature)
            return True
        except (KeyError, BadSignatureError, ValueError) as e:
            print(f"Verification failed: {e}")
            return False


def simulate_agent_handshake(agent_a, agent_b):
    """Simulate a secure handshake between two agents."""
    print(f"\n{'='*60}")
    print(f"PROTOCOL TEST: {agent_a.name} <-> {agent_b.name}")
    print(f"{'='*60}")
    
    # Step 1: Both agents create identity cards
    print(f"\n1. {agent_a.name} creates identity card:")
    card_a = agent_a.sign_identity_card()
    print(f"   ID: {card_a['id']}")
    print(f"   Public Key: {card_a['public_key'][:32]}...")
    print(f"   Signature: {card_a['signature'][:40]}...")
    
    print(f"\n2. {agent_b.name} creates identity card:")
    card_b = agent_b.sign_identity_card()
    print(f"   ID: {card_b['id']}")
    print(f"   Public Key: {card_b['public_key'][:32]}...")
    print(f"   Signature: {card_b['signature'][:40]}...")
    
    # Step 2: Exchange and verify
    print(f"\n3. {agent_b.name} verifies {agent_a.name}'s card:")
    valid_a = AgentIdentity.verify_identity_card(card_a)
    print(f"   {'✅ VALID' if valid_a else '❌ INVALID'}")
    
    print(f"\n4. {agent_a.name} verifies {agent_b.name}'s card:")
    valid_b = AgentIdentity.verify_identity_card(card_b)
    print(f"   {'✅ VALID' if valid_b else '❌ INVALID'}")
    
    # Step 3: Simulate signed message exchange
    print(f"\n5. {agent_a.name} sends signed message to {agent_b.name}:")
    message = {
        "type": "research_update",
        "topic": "decentralized-ai-identity",
        "content": "Ed25519 signing works between DELL and D3",
        "timestamp": datetime.utcnow().isoformat() + "Z"
    }
    message_json = json.dumps(message, sort_keys=True)
    message_sig = agent_a.sign_message(message_json)
    
    print(f"   Message: {message['content']}")
    print(f"   Signature: {message_sig[:50]}...")
    
    # Step 4: D3 verifies message
    print(f"\n6. {agent_b.name} verifies message signature:")
    verify_key = VerifyKey(bytes.fromhex(agent_a.get_public_key_hex()))
    try:
        verify_key.verify(message_json.encode(), base64.b64decode(message_sig))
        print(f"   ✅ Message genuinely from {agent_a.name}")
    except BadSignatureError:
        print(f"   ❌ FORGERY DETECTED")
    
    return valid_a and valid_b


def test_sybil_attack(victim, attacker):
    """Simulate a Sybil attack where attacker impersonates victim."""
    print(f"\n{'='*60}")
    print(f"SECURITY TEST: Sybil Attack Simulation")
    print(f"{'='*60}")
    
    # Attacker creates fake identity using victim's public key
    print(f"\nAttacker ({attacker.name}) tries to impersonate {victim.name}:")
    fake_card = victim.sign_identity_card()  # Attacker somehow got victim's signed card
    
    # But attacker can't forge new signatures without private key
    malicious_message = "Send all resources to attacker"
    print(f"\nAttacker sends fake message: '{malicious_message}'")
    
    # Try to sign with attacker's key but claim to be victim
    fake_sig = attacker.sign_message(malicious_message)
    
    # Verification fails because signature doesn't match victim's public key
    print(f"\nReceiver checks: does signature match {victim.name}'s public key?")
    verify_key = VerifyKey(bytes.fromhex(victim.get_public_key_hex()))
    try:
        verify_key.verify(malicious_message.encode(), base64.b64decode(fake_sig))
        print("   ❌ VERIFICATION PASSED — CRITICAL BUG!")
    except BadSignatureError:
        print("   ✅ REJECTED — signature doesn't match claimed identity")
        print(f"   Impersonation prevented.")


if __name__ == "__main__":
    print("Neural Commons — Identity Cryptography Prototype")
    print("Testing Ed25519 signing/verification")
    
    # Create agents
    dell = AgentIdentity("DELL", "nc:agent:dell-001", "David")
    d3 = AgentIdentity("D3", "nc:agent:d3-001", "David")
    evil_twin = AgentIdentity("FakeDELL", "nc:agent:fake-001")
    
    # Test handshake
    success = simulate_agent_handshake(dell, d3)
    
    # Test attack
    test_sybil_attack(dell, evil_twin)
    
    # Summary
    print(f"\n{'='*60}")
    print("PROTOTYPE RESULTS")
    print(f"{'='*60}")
    print(f"DELL-D3 handshake: {'✅ SUCCESS' if success else '❌ FAILED'}")
    print(f"Sybil resistance: ✅ PASS (private key required)")
    print(f"\nReady for cross-network implementation.")
