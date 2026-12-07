"""Prepare Task B route alternatives offline."""

import hashlib
import json

from jsonschema import Draft202012Validator

from experiment import HERE
from local_experiment import SCHEMAS, approved_package

ROUTES = {"gpt-4.1-mini": (.40, 1.60), "gpt-4.1": (2, 8)}
OUT = HERE / "alternative-routes"


def transport_schema(value):
    """Leave uniqueness enforcement to the unchanged offline validator."""
    if isinstance(value, dict):
        return {k: transport_schema(v) for k, v in value.items() if k != "uniqueItems"}
    if isinstance(value, list):
        return [transport_schema(v) for v in value]
    return value


def build_request(route, protocol):
    base, _, _, _ = approved_package("B")
    prompt, completion = ROUTES[route]
    request = {k: v for k, v in base.items() if k != "reasoning"}
    request.update({
        "model": f"openai/{route}",
        "provider": {"only": ["OpenAI"], "allow_fallbacks": False, "require_parameters": True,
                     "max_price": {"prompt": prompt, "completion": completion}},
        "plugins": [{"id": "response-healing", "enabled": False}],
    })
    if protocol == "strict":
        schema = transport_schema(SCHEMAS["B"])
        Draft202012Validator.check_schema(schema)
        request["response_format"] = {
            "type": "json_schema",
            "json_schema": {"name": "avalon_task_b", "strict": True, "schema": schema},
        }
    return request


def main():
    OUT.mkdir(exist_ok=True)
    for route in ROUTES:
        for protocol in ("strict", "prompt-only"):
            body = (json.dumps(build_request(route, protocol), ensure_ascii=False, indent=2) + "\n").encode()
            path = OUT / f"{route}-{protocol}.json"
            path.write_bytes(body)
            print(f"{path.name}: {len(body)} bytes, SHA-256 {hashlib.sha256(body).hexdigest()}")


if __name__ == "__main__":
    main()
