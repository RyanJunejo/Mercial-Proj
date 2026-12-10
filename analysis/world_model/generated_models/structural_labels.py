"""Secondary action-label sensitivity analysis. Exact scoring stays primary."""

import re

from local_experiment import signature_records

# Allowed argument names denote a generic parameter, never a concrete choice.
PARAMETER_NAMES = {"propose": frozenset({"team"})}
PARAMETERIZED = re.compile(r"([a-z_]+)\s*\(\s*([a-z_]+)\s*\)", re.IGNORECASE)


def normalize_action(label):
    match = PARAMETERIZED.fullmatch(label.strip())
    if match:
        action, parameter = (token.casefold() for token in match.groups())
        if parameter in PARAMETER_NAMES.get(action, ()):
            return action
    return label


def structural_sensitivity(candidate, reference):
    def projected(model):
        originals = signature_records(model)
        normalized = {(*edge[:2], normalize_action(edge[2]), *edge[3:]) for edge in originals}
        return normalized, len(originals) - len(normalized)

    actual, merged_actual = projected(candidate)
    expected, merged_expected = projected(reference)
    matched = actual & expected
    return {"precision": len(matched) / len(actual) if actual else None,
            "recall": len(matched) / len(expected) if expected else None,
            "matched": sorted(matched), "missing": sorted(expected - actual),
            "unsupported": sorted(actual - expected),
            "candidate_signatures_merged": merged_actual, "reference_signatures_merged": merged_expected}
