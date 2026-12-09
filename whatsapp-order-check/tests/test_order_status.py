import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock

from order_status import build_payload, send_once


class WhatsAppTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.env = {
            "WA_ENABLE_LIVE": "yes",
            "WA_PHONE_NUMBER_ID": "123450000000001",
            "WA_GRAPH_VERSION": "v27.0",
            "WA_ACCESS_TOKEN": "fake_token_for_test",
            "WA_VERIFIED_RECIPIENT": "12025550100",
            "WA_PRIVATE_LEDGER": str(Path(self.folder.name) / "test.sqlite"),
        }
        self.post = Mock(return_value={"messages": [{"id": "wamid.test"}]})

    def test_only_one_variable(self):
        msg = build_payload("1234567890", "12025550100")
        self.assertEqual(msg["template"]["components"], [
            {"type": "body", "parameters": [{"type": "text", "text": "1234567890"}]}
        ])
        self.assertEqual(msg["recipient_type"], "individual")

    def test_bad_references_rejected(self):
        for value in ("0", "01", "-1", "12\n", "123,456", "ORD123", "1"*21):
            with self.subTest(value=value), self.assertRaises(ValueError):
                build_payload(value, "12025550100")

    def test_bad_recipient_rejected(self):
        with self.assertRaises(ValueError):
            send_once("123", self.env | {"WA_VERIFIED_RECIPIENT": "other"}, self.post)
        self.post.assert_not_called()

    def test_live_disabled_without_flag(self):
        with self.assertRaises(ValueError):
            send_once("123", self.env | {"WA_ENABLE_LIVE": ""}, self.post)
        self.post.assert_not_called()

    def test_correct_official_endpoint_and_dedup(self):
        self.assertIn("Accepted by Meta", send_once("123", self.env, self.post))
        req = self.post.call_args.args[0]
        self.assertEqual(req.full_url, "https://graph.facebook.com/v27.0/123450000000001/messages")
        self.assertEqual(req.get_method(), "POST")
        self.assertEqual(json.loads(req.data)["to"], "12025550100")
        with self.assertRaisesRegex(ValueError, "already has a send attempt"):
            send_once("123", self.env, self.post)
        self.post.assert_called_once()

    def test_timeout_never_retries(self):
        self.post.side_effect = TimeoutError()
        with self.assertRaisesRegex(RuntimeError, "do not retry"):
            send_once("123", self.env, self.post)
        with self.assertRaisesRegex(ValueError, "already has a send attempt"):
            send_once("123", self.env, self.post)
        self.post.assert_called_once()

    def test_invalid_meta_response_is_not_success(self):
        self.post.return_value = {"error": {"message": "not delivered"}}
        with self.assertRaisesRegex(RuntimeError, "Acceptance not verified"):
            send_once("123", self.env, self.post)

    def test_untrusted_version_never_changes_host(self):
        with self.assertRaises(ValueError):
            send_once("123", self.env | {"WA_GRAPH_VERSION": "v27.0/../../"}, self.post)
        self.post.assert_not_called()
