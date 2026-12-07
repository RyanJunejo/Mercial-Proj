import copy
import hashlib
import json
import unittest

from jsonschema import Draft202012Validator

from alternative_routes import ROUTES, SCHEMAS, build_request
from local_experiment import approved_package


class AlternativeRouteTests(unittest.TestCase):
    def test_proposals_preserve_task_and_restrict_route(self):
        base, _, _, _ = approved_package("B")
        for model, prices in ROUTES.items():
            for protocol in ("strict", "prompt-only"):
                request = build_request(model, protocol)
                self.assertEqual(request["model"], f"openai/{model}")
                for key in ("messages", "temperature", "max_tokens"):
                    self.assertEqual(request[key], base[key])
                self.assertNotIn("reasoning", request)
                self.assertEqual(request["provider"], {
                    "only": ["OpenAI"], "allow_fallbacks": False, "require_parameters": True,
                    "max_price": dict(zip(("prompt", "completion"), prices)),
                })
                self.assertEqual(request["plugins"], [{"id": "response-healing", "enabled": False}])
                self.assertEqual("response_format" in request, protocol == "strict")

    def test_reviewed_mini_request_hash(self):
        request = build_request("gpt-4.1-mini", "strict")
        body = (json.dumps(request, ensure_ascii=False, indent=2) + "\n").encode()
        self.assertEqual(hashlib.sha256(body).hexdigest(),
                         "06401aa3ea2d0780a780acce38b9e966017dad15f4950f69c7443ca96bf84182")

    def test_transport_relaxes_only_uniqueness_and_offline_validator_keeps_it(self):
        transport = build_request("gpt-4.1-mini", "strict")["response_format"]["json_schema"]["schema"]
        expected = copy.deepcopy(SCHEMAS["B"])
        del expected["properties"]["proposal"]["properties"]["eligible"]["uniqueItems"]
        self.assertEqual(transport, expected)
        validator = Draft202012Validator(SCHEMAS["B"])
        candidate = approved_package("B")[3]["graph"]
        self.assertTrue(validator.is_valid(candidate))
        candidate["proposal"]["eligible"].append("P1")
        self.assertTrue(Draft202012Validator(transport).is_valid(candidate))
        self.assertFalse(validator.is_valid(candidate))
