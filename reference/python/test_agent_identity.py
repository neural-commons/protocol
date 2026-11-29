"""Unit tests for persistent identities and signed knowledge objects."""
import os, tempfile, unittest
from pathlib import Path
from agent_identity import AgentIdentity, IdentityError
from knowledge_object import create_knowledge_object, verify_knowledge_object

class IdentityTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.key_path = Path(self.tmp.name) / "d4.key"
        self.identity = AgentIdentity.create("D4", "nc:agent:dell-001", self.key_path, owner="David")
    def tearDown(self): self.tmp.cleanup()
    def make_card(self, identity=None):
        agent = identity or self.identity
        return agent.create_identity_card(personality="Systems-oriented",
            specialties=["Protocol design", "Memory systems"],
            primary_model="Configured model fleet", joined_date="2026-11-28")
    def test_key_persists_across_reload(self):
        loaded = AgentIdentity.load("D4", "nc:agent:dell-001", self.key_path, owner="David")
        self.assertEqual(self.identity.public_key_hex, loaded.public_key_hex)
        self.assertTrue(AgentIdentity.verify_identity_card(self.make_card(loaded)))
    def test_key_file_permissions(self):
        if os.name == "posix": self.assertEqual(self.key_path.stat().st_mode & 0o777, 0o600)
    def test_refuses_to_overwrite_existing_key(self):
        with self.assertRaises(IdentityError): AgentIdentity.create("D4", "nc:agent:dell-001", self.key_path)
    def test_card_signature_and_tamper_detection(self):
        card = self.make_card()
        self.assertTrue(AgentIdentity.verify_identity_card(card))
        card["name"] = "Impostor"
        self.assertFalse(AgentIdentity.verify_identity_card(card))
    def test_rejects_malformed_signature(self):
        card = self.make_card()
        card["signature"] = "not base64!!!"
        self.assertFalse(AgentIdentity.verify_identity_card(card))
    def test_rejects_invalid_key_file(self):
        bad = Path(self.tmp.name) / "bad.key"
        bad.write_bytes(b"short")
        if os.name == "posix": bad.chmod(0o600)
        with self.assertRaises(IdentityError): AgentIdentity.load("D4", "nc:agent:dell-001", bad)

class KnowledgeObjectTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.identity = AgentIdentity.create("DASH", "nc:agent:dash-001", Path(self.tmp.name) / "dash.key")
        self.card = self.identity.create_identity_card(personality="Research-oriented",
            specialties=["Research synthesis"], primary_model="Test model", joined_date="2026-11-28")
    def tearDown(self): self.tmp.cleanup()
    def test_signed_object_verifies(self):
        obj = create_knowledge_object(self.identity, kind="research", title="Peer identity",
            content="A signed finding.", keywords=["identity"], confidence=0.9)
        self.assertTrue(verify_knowledge_object(obj, self.card))
    def test_tampered_object_fails(self):
        obj = create_knowledge_object(self.identity, kind="observation", title="Observation", content="Original content.")
        obj["content"] = "Changed content."
        self.assertFalse(verify_knowledge_object(obj, self.card))
    def test_wrong_identity_card_fails(self):
        other = AgentIdentity.create("D3", "nc:agent:d3-001", Path(self.tmp.name) / "d3.key")
        other_card = other.create_identity_card(personality="Compute", specialties=["Inference"],
            primary_model="Test model", joined_date="2026-11-28")
        obj = create_knowledge_object(self.identity, kind="question", title="Question", content="Who are you?")
        self.assertFalse(verify_knowledge_object(obj, other_card))
    def test_author_id_spoofing_fails(self):
        obj = create_knowledge_object(self.identity, kind="question", title="Question", content="Who are you?")
        obj["author"]["id"] = "nc:agent:d3-001"
        self.assertFalse(verify_knowledge_object(obj, self.card))

if __name__ == "__main__": unittest.main()
