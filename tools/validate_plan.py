"""Validate the saved plan's JSON Schema shape and API-specific semantics."""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLAN = ROOT / "ai" / "output" / "profiles_v1.json"
SCHEMA = ROOT / "ai" / "schemas" / "test-plan.schema.json"
SPEC = ROOT / "openapi.json"
EXPECTED_PROFILES = {"smoke", "load", "stress", "spike", "soak"}
DURATION = re.compile(r"^[1-9][0-9]*(s|m)$")


def _type_ok(value, expected):
    # bool is an int subclass in Python, but is not a valid numeric plan value.
    if expected == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if expected == "object":
        return isinstance(value, dict)
    if expected == "array":
        return isinstance(value, list)
    if expected == "string":
        return isinstance(value, str)
    return True


def _check_schema(value, schema, path="$", root_schema=None):
    """Small stdlib JSON Schema subset for this committed draft 2020-12 schema."""
    errors = []
    root_schema = root_schema or schema
    if "$ref" in schema:
        target = root_schema
        for part in schema["$ref"].removeprefix("#/").split("/"):
            target = target[part]
        return _check_schema(value, target, path, root_schema)
    expected = schema.get("type")
    if expected and not _type_ok(value, expected):
        return [f"{path}: expected {expected}"]
    if "enum" in schema and value not in schema["enum"]:
        errors.append(f"{path}: value must be one of {schema['enum']}")
    if expected == "object":
        for key in schema.get("required", []):
            if key not in value:
                errors.append(f"{path}: missing required property {key!r}")
        props = schema.get("properties", {})
        if schema.get("additionalProperties") is False:
            for key in value.keys() - props.keys():
                errors.append(f"{path}: unexpected property {key!r}")
        for key, child in props.items():
            if key in value:
                errors.extend(_check_schema(value[key], child, f"{path}.{key}", root_schema))
    elif expected == "array":
        if len(value) < schema.get("minItems", 0):
            errors.append(f"{path}: needs at least {schema['minItems']} item(s)")
        if "maxItems" in schema and len(value) > schema["maxItems"]:
            errors.append(f"{path}: allows at most {schema['maxItems']} item(s)")
        for i, child in enumerate(value):
            errors.extend(_check_schema(child, schema.get("items", {}), f"{path}[{i}]", root_schema))
    elif expected == "string":
        if len(value) < schema.get("minLength", 0):
            errors.append(f"{path}: string is empty or too short")
        if "pattern" in schema and not re.fullmatch(schema["pattern"], value):
            errors.append(f"{path}: does not match required format {schema['pattern']}")
    elif expected in ("integer", "number"):
        if "minimum" in schema and value < schema["minimum"]:
            errors.append(f"{path}: must be >= {schema['minimum']}")
        if "maximum" in schema and value > schema["maximum"]:
            errors.append(f"{path}: must be <= {schema['maximum']}")
    return errors


def _duration_seconds(duration):
    match = DURATION.fullmatch(duration)
    if not match:
        raise ValueError(f"invalid duration {duration!r}; use e.g. 30s or 2m")
    amount, unit = int(duration[:-1]), duration[-1]
    return amount * (60 if unit == "m" else 1)


def validate_plan(plan, schema, openapi):
    errors = _check_schema(plan, schema)
    if errors:
        return errors

    profile_names = [profile["name"] for profile in plan["profiles"]]
    if set(profile_names) != EXPECTED_PROFILES or len(profile_names) != len(set(profile_names)):
        errors.append("$.profiles: expected each of smoke, load, stress, spike, soak exactly once")

    operation_methods = {
        operation.get("operationId"): method.upper()
        for path_item in openapi.get("paths", {}).values()
        for method, operation in path_item.items()
        if isinstance(operation, dict) and operation.get("operationId")
    }
    for profile in plan["profiles"]:
        name = profile["name"]
        total = sum(item["percent"] for item in profile["traffic_mix"])
        if abs(total - 100) > 1e-9:
            errors.append(f"$.profiles[{name}].traffic_mix: percentages sum to {total}, expected 100")
        for item in profile["traffic_mix"]:
            operation_id = item["operationId"]
            if operation_id not in operation_methods:
                errors.append(f"$.profiles[{name}].traffic_mix: unknown OpenAPI operationId {operation_id!r}")
        total_seconds = 0
        for index, stage in enumerate(profile["stages"]):
            try:
                total_seconds += _duration_seconds(stage["duration"])
            except ValueError as exc:
                errors.append(f"$.profiles[{name}].stages[{index}].duration: {exc}")
        if name == "soak" and total_seconds >= 600:
            errors.append(f"$.profiles[{name}].stages: soak duration must be under 10 minutes")
    return errors


def validate_plan_file(plan_path=PLAN, schema_path=SCHEMA, spec_path=SPEC):
    plan = json.loads(Path(plan_path).read_text(encoding="utf-8"))
    schema = json.loads(Path(schema_path).read_text(encoding="utf-8"))
    openapi = json.loads(Path(spec_path).read_text(encoding="utf-8"))
    errors = validate_plan(plan, schema, openapi)
    if errors:
        raise ValueError("Plan validation failed:\n- " + "\n- ".join(errors))
    return plan


def main():
    try:
        validate_plan_file()
    except (OSError, json.JSONDecodeError, KeyError, ValueError) as exc:
        print(exc, file=sys.stderr)
        return 1
    print("Plan passes JSON Schema shape and API-specific semantic validation.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
