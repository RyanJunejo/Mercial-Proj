"""Prepare Task B route alternatives offline."""

import argparse
import hashlib
import json

from jsonschema import Draft202012Validator

from experiment import HERE
from local_experiment import SCHEMAS, approved_package

ROUTES = {"gpt-4.1-mini": (.40, 1.60), "gpt-4.1": (2, 8)}
OUT = HERE / "alternative-routes"


def transport_schema(value, omitted=frozenset({"uniqueItems"})):
    """Leave uniqueness enforcement to the unchanged offline validator."""
    if isinstance(value, dict):
        return {k: transport_schema(v, omitted) for k, v in value.items() if k not in omitted}
    if isinstance(value, list):
        return [transport_schema(v, omitted) for v in value]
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


def build_opus_request():
    request = build_request("gpt-4.1-mini", "strict")
    request.pop("temperature")
    request.update({
        "model": "anthropic/claude-opus-5.5",
        "max_tokens": 16000,
        "reasoning": {"effort": "high"},
        "provider": {"only": ["anthropic"], "allow_fallbacks": False, "require_parameters": True,
                     "max_price": {"prompt": 4, "completion": 20}},
    })
    # Claude accepts minItems 0/1, but not the other bounds below.
    schema = transport_schema(SCHEMAS["B"], {
        "uniqueItems", "minimum", "maximum", "minLength", "maxItems",
    })
    Draft202012Validator.check_schema(schema)
    request["response_format"]["json_schema"]["schema"] = schema
    return request


def write_request(name, request):
    body = (json.dumps(request, ensure_ascii=False, indent=2) + "\n").encode()
    path = OUT / name
    path.write_bytes(body)
    print(f"{path.name}: {len(body)} bytes, SHA-256 {hashlib.sha256(body).hexdigest()}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--opus", action="store_true", help="Prepare the Opus strict request only")
    args = parser.parse_args()
    OUT.mkdir(exist_ok=True)
    if args.opus:
        write_request("claude-opus-5.5-strict.json", build_opus_request())
        return
    for route in ROUTES:
        for protocol in ("strict", "prompt-only"):
            write_request(f"{route}-{protocol}.json", build_request(route, protocol))


if __name__ == "__main__":
    main()
