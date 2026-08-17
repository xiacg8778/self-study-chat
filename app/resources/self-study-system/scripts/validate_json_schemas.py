#!/usr/bin/env python3
"""Standards-complete Draft 2020-12 validation for the shipped C2.1 examples."""

from __future__ import annotations

import argparse
import copy
import json
import sys
from pathlib import Path
from typing import Any

try:
    from jsonschema import Draft202012Validator, FormatChecker
except ImportError:  # pragma: no cover - depends on the caller's environment
    print(
        "jsonschema[format]>=4.23 is required; run with "
        "`uv run --with 'jsonschema[format]>=4.23,<5' python "
        "scripts/validate_json_schemas.py --root .`",
        file=sys.stderr,
    )
    raise SystemExit(2)

from convert_openmaic_candidate import ConversionError, convert_openmaic_candidate


FORMAT_CHECKER = FormatChecker()
REQUIRED_FORMATS = {"date", "date-time"}
MISSING_FORMATS = sorted(REQUIRED_FORMATS - FORMAT_CHECKER.checkers.keys())
if MISSING_FORMATS:  # pragma: no cover - depends on optional package extras
    print(
        "jsonschema format validators are missing: "
        + ", ".join(MISSING_FORMATS)
        + "; install jsonschema[format]>=4.23,<5",
        file=sys.stderr,
    )
    raise SystemExit(2)


PAIRS = {
    "schemas/runtime-contract.schema.json": [
        "contracts/runtime-contract.json",
    ],
    "schemas/learning-unit-result.schema.json": [
        "examples/learning-unit-result.knowledge.example.json",
        "examples/learning-unit-result.habit.example.json",
        "examples/openmaic-learning-unit-result.example.json",
    ],
    "schemas/openmaic-course.schema.json": [
        "examples/openmaic-course.example.json",
    ],
}


def load_json(path: Path) -> dict[str, Any]:
    def reject_non_standard_constant(value: str) -> None:
        raise ValueError(f"non-standard JSON constant: {value}")

    value = json.loads(
        path.read_text(encoding="utf-8"),
        parse_constant=reject_non_standard_constant,
    )
    if not isinstance(value, dict):
        raise ValueError(f"top-level JSON value must be an object: {path}")
    return value


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path.cwd())
    return parser.parse_args()


def main() -> int:
    root = parse_args().root.resolve()
    failed = False
    validators: dict[str, Draft202012Validator] = {}
    loaded_data: dict[str, dict[str, Any]] = {}

    for schema_name, data_names in PAIRS.items():
        schema_path = root / schema_name
        try:
            schema = load_json(schema_path)
            Draft202012Validator.check_schema(schema)
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            print(f"INVALID schema {schema_name}: {exc}", file=sys.stderr)
            failed = True
            continue

        validator = Draft202012Validator(schema, format_checker=FORMAT_CHECKER)
        validators[schema_name] = validator
        for data_name in data_names:
            data_path = root / data_name
            try:
                data = load_json(data_path)
            except (OSError, ValueError, json.JSONDecodeError) as exc:
                print(f"INVALID data {data_name}: {exc}", file=sys.stderr)
                failed = True
                continue

            loaded_data[data_name] = data

            errors = sorted(validator.iter_errors(data), key=lambda item: list(item.path))
            if not errors:
                print(f"VALID {data_name} against {schema_name}")
                continue

            failed = True
            print(f"INVALID {data_name} against {schema_name}", file=sys.stderr)
            for error in errors:
                location = ".".join(map(str, error.absolute_path)) or "<root>"
                print(f"  {location}: {error.message}", file=sys.stderr)

    if failed:
        return 1

    learning_validator = validators["schemas/learning-unit-result.schema.json"]
    runtime_validator = validators["schemas/runtime-contract.schema.json"]
    openmaic_validator = validators["schemas/openmaic-course.schema.json"]
    knowledge = loaded_data["examples/learning-unit-result.knowledge.example.json"]
    habit = loaded_data["examples/learning-unit-result.habit.example.json"]
    runtime = loaded_data["contracts/runtime-contract.json"]
    course = loaded_data["examples/openmaic-course.example.json"]
    converted_example = loaded_data[
        "examples/openmaic-learning-unit-result.example.json"
    ]

    try:
        openmaic_candidate = load_json(
            root / "examples" / "openmaic-candidate.example.json"
        )
        kernel_closure = load_json(
            root / "examples" / "openmaic-kernel-closure.example.json"
        )
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"INVALID OpenMAIC conversion input: {exc}", file=sys.stderr)
        return 1

    runtime_course = copy.deepcopy(course)
    runtime_course["evidence_callback"]["payload_template"] = openmaic_candidate
    runtime_errors = sorted(
        openmaic_validator.iter_errors(runtime_course),
        key=lambda item: list(item.path),
    )
    if runtime_errors:
        failed = True
        print("INVALID standalone OpenMAIC candidate", file=sys.stderr)
        for error in runtime_errors:
            location = ".".join(map(str, error.absolute_path)) or "<root>"
            print(f"  {location}: {error.message}", file=sys.stderr)
    else:
        print("VALID standalone OpenMAIC candidate against callback schema")

    try:
        dynamically_converted = convert_openmaic_candidate(
            openmaic_candidate, kernel_closure, course
        )
    except ConversionError as exc:
        failed = True
        print(f"INVALID OpenMAIC conversion: {exc}", file=sys.stderr)
    else:
        conversion_errors = sorted(
            learning_validator.iter_errors(dynamically_converted),
            key=lambda item: list(item.path),
        )
        if conversion_errors:
            failed = True
            print(
                "INVALID converted OpenMAIC LearningUnitResult",
                file=sys.stderr,
            )
            for error in conversion_errors:
                location = ".".join(map(str, error.absolute_path)) or "<root>"
                print(f"  {location}: {error.message}", file=sys.stderr)
        elif dynamically_converted != converted_example:
            failed = True
            print(
                "INVALID OpenMAIC conversion: checked result is stale",
                file=sys.stderr,
            )
        else:
            print("VALID executable OpenMAIC candidate conversion")

    negative_cases: list[tuple[str, Draft202012Validator, dict[str, Any]]] = []

    invalid = copy.deepcopy(habit)
    invalid["mastery_level"] = "L3"
    negative_cases.append(("habit_with_mastery_level", learning_validator, invalid))

    invalid = copy.deepcopy(habit)
    invalid["evidence_status"] = "single_observation"
    negative_cases.append(("habit_with_evidence_status", learning_validator, invalid))

    invalid = copy.deepcopy(knowledge)
    invalid["process_state"] = {
        "stage": "invalid_mixed_branch",
        "status": "invalid",
        "evidence_refs": [invalid["evidence_events"][0]["evidence_id"]],
    }
    negative_cases.append(("knowledge_with_process_state", learning_validator, invalid))

    invalid = copy.deepcopy(knowledge)
    del invalid["mastery_level"]
    negative_cases.append(("knowledge_without_mastery_level", learning_validator, invalid))

    invalid = copy.deepcopy(knowledge)
    invalid["evidence_events"][0]["event_type"] = "correction"
    negative_cases.append(("correction_without_supersedes_id", learning_validator, invalid))

    invalid = copy.deepcopy(knowledge)
    invalid["moduleId"] = "component_23"
    negative_cases.append(("camel_case_machine_field", learning_validator, invalid))

    invalid = copy.deepcopy(converted_example)
    invalid["created_at"] = "not-a-date-time"
    negative_cases.append(("invalid_rfc3339_date_time", learning_validator, invalid))

    invalid = copy.deepcopy(runtime)
    invalid["close_sequence"][-2:] = reversed(invalid["close_sequence"][-2:])
    negative_cases.append(("report_before_envelope", runtime_validator, invalid))

    invalid = copy.deepcopy(course)
    invalid["evidence_callback"]["target"] = "component_24"
    negative_cases.append(("openmaic_direct_to_24", openmaic_validator, invalid))

    invalid = copy.deepcopy(course)
    invalid["evidence_callback"]["payload_template"]["status"] = "candidate"
    negative_cases.append(("openmaic_candidate_with_null_times", openmaic_validator, invalid))

    for case_name, validator, invalid in negative_cases:
        if any(validator.iter_errors(invalid)):
            print(f"REJECTED expected-invalid case: {case_name}")
        else:
            failed = True
            print(
                f"ACCEPTED expected-invalid case: {case_name}",
                file=sys.stderr,
            )

    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
