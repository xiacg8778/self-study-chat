#!/usr/bin/env python3
"""Validate the executable C2.1 runtime contract and its canonical examples.

This intentionally has no third-party runtime dependency. A standards-complete
JSON Schema validator is still used by the integration check; this CLI enforces
the cross-schema rules that JSON Schema alone cannot express across files.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Optional


EXPECTED_CLOSE_SEQUENCE = [
    "collect_evidence",
    "append_evidence",
    "project_snapshot",
    "prepare_analysis_summary",
    "issue_decision_envelope",
    "finalize_reports",
]

EXPECTED_ROUTES = {
    "knowledge_completion": [
        "kernel",
        "component_23_if_evidence_gap",
        "component_24",
    ],
    "process_completion": ["kernel", "paradigm_adapter", "component_24"],
    "openmaic_completion": [
        "kernel",
        "component_37",
        "component_23_if_evidence_gap",
        "component_24",
    ],
    "structure_test_request": [
        "component_25",
        "kernel",
        "component_23",
        "component_24",
    ],
    "stage_assessment_external_evidence": [
        "component_26",
        "kernel",
        "component_24",
    ],
}

COMMON_RESULT_FIELDS = {
    "contract_version",
    "schema_name",
    "schema_version",
    "result_id",
    "unit_id",
    "learner_id",
    "learning_object_id",
    "assessment_type",
    "status",
    "data_quality",
    "source_refs",
    "supersedes_id",
    "idempotency_key",
    "revision",
    "observed_at",
    "created_at",
    "module_id",
    "module_version",
    "evidence_events",
    "information_gaps",
}

COMMON_EVIDENCE_FIELDS = {
    "evidence_id",
    "event_type",
    "evidence_kind",
    "content",
    "occurred_at",
    "recorded_at",
    "status",
    "data_quality",
    "source_refs",
    "supersedes_id",
}

OPENMAIC_TEMPLATE_FIELDS = {
    "contract_version",
    "module_id",
    "module_version",
    "schema_name",
    "schema_version",
    "result_id",
    "assessment_type",
    "learner_id",
    "day_id",
    "unit_id",
    "session_id",
    "activity_id",
    "evidence_id",
    "occurred_at",
    "recorded_at",
    "status",
    "data_quality",
    "source_refs",
    "idempotency_key",
    "supersedes_id",
    "revision",
    "course_id",
    "chain_id",
    "kp_id",
    "learning_object_id",
    "completion",
    "mastery_check",
    "information_gaps",
}

EVIDENCE_STATUSES = {
    "single_observation",
    "initial_judgment",
    "repeated_validation",
    "confirmed",
    "insufficient",
}

LIFECYCLE_STATUSES = {"draft", "candidate", "accepted", "superseded", "rejected"}
DATA_QUALITY_STATUSES = {"complete", "partial", "unverified", "invalid"}
RESULT_OPTIONAL_FIELDS = {
    "suggested_path",
    "mastery_level",
    "evidence_status",
    "process_state",
}
EVIDENCE_OPTIONAL_FIELDS = {"context"}
MASTERY_CHECK_FIELDS = {
    "evidence_id",
    "checkpoint_id",
    "answer_quote",
    "retell_points",
    "hint_count",
    "independent",
    "occurred_at",
    "recorded_at",
    "data_quality",
    "source_refs",
}
ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]*$")
IDEMPOTENCY_KEY_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/-]*$")
MODULE_ID_RE = re.compile(r"^[a-z][a-z0-9_]*$")
SEMVER_RE = re.compile(
    r"^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)"
    r"(?:-[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?"
    r"(?:\+[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?$"
)
CHAIN_ID_RE = re.compile(
    r"^chain-[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-"
    r"[89ab][0-9a-f]{3}-[0-9a-f]{12}$"
)
KP_ID_RE = re.compile(
    r"^kp-[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-"
    r"[89ab][0-9a-f]{3}-[0-9a-f]{12}$"
)
RFC3339_DATETIME_RE = re.compile(
    r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T"
    r"(?:[01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9]"
    r"(?:\.[0-9]+)?(?:Z|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])$"
)


class ContractError(ValueError):
    pass


def strict_json_loads(text: str) -> Any:
    def reject_non_standard_constant(value: str) -> None:
        raise ValueError(f"non-standard JSON constant: {value}")

    def reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"duplicate JSON object key: {key}")
            result[key] = value
        return result

    value = json.loads(
        text,
        parse_constant=reject_non_standard_constant,
        object_pairs_hook=reject_duplicate_keys,
    )

    def require_valid_unicode(item: Any, path: str = "<root>") -> None:
        if isinstance(item, str):
            try:
                item.encode("utf-8", errors="strict")
            except UnicodeEncodeError as exc:
                raise ValueError(f"unpaired Unicode surrogate at {path}") from exc
        elif isinstance(item, float) and not math.isfinite(item):
            raise ValueError(f"non-finite JSON number at {path}")
        elif isinstance(item, dict):
            for key, child in item.items():
                require_valid_unicode(key, f"{path}.<key>")
                require_valid_unicode(child, f"{path}.{key}")
        elif isinstance(item, list):
            for index, child in enumerate(item):
                require_valid_unicode(child, f"{path}[{index}]")

    require_valid_unicode(value)
    return value


def load_json(path: Path) -> dict[str, Any]:
    try:
        value = strict_json_loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ContractError(f"missing required artifact: {path}") from exc
    except json.JSONDecodeError as exc:
        raise ContractError(f"invalid JSON in {path}: {exc}") from exc
    except ValueError as exc:
        raise ContractError(f"invalid JSON in {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise ContractError(f"top-level JSON value must be an object: {path}")
    return value


def require_fields(payload: dict[str, Any], fields: set[str], context: str) -> None:
    missing = sorted(fields - payload.keys())
    if missing:
        raise ContractError(f"{context} missing fields: {', '.join(missing)}")


def forbid_unknown_fields(
    payload: dict[str, Any], fields: set[str], context: str
) -> None:
    unknown = sorted(payload.keys() - fields)
    if unknown:
        raise ContractError(f"{context} has unexpected fields: {', '.join(unknown)}")


def validate_identifier(value: Any, context: str, max_length: int = 128) -> None:
    if (
        not isinstance(value, str)
        or not value
        or len(value) > max_length
        or not ID_RE.fullmatch(value)
    ):
        raise ContractError(f"{context} must be a valid identifier")


def validate_datetime(value: Any, context: str) -> datetime:
    if (
        not isinstance(value, str)
        or not value
        or not RFC3339_DATETIME_RE.fullmatch(value)
    ):
        raise ContractError(f"{context} must be a timezone-aware date-time")
    normalized = value[:-1] + "+00:00" if value.endswith("Z") else value
    try:
        parsed = datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise ContractError(f"{context} must be a timezone-aware date-time") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ContractError(f"{context} must be a timezone-aware date-time")
    return parsed


def validate_string_array(
    value: Any,
    context: str,
    *,
    non_empty: bool = False,
    max_item_length: Optional[int] = None,
) -> None:
    if not isinstance(value, list) or (non_empty and not value):
        qualifier = "a non-empty array" if non_empty else "an array"
        raise ContractError(f"{context} must be {qualifier}")
    seen: set[str] = set()
    for index, item in enumerate(value):
        if not isinstance(item, str) or not item:
            raise ContractError(f"{context}[{index}] must be a non-empty string")
        if max_item_length is not None and len(item) > max_item_length:
            raise ContractError(f"{context}[{index}] exceeds maximum length")
        if item in seen:
            raise ContractError(f"{context} values must be unique")
        seen.add(item)


def validate_data_quality(value: Any, context: str) -> None:
    if not isinstance(value, dict):
        raise ContractError(f"{context} must be an object")
    require_fields(value, {"status", "issues"}, context)
    forbid_unknown_fields(value, {"status", "issues"}, context)
    if value.get("status") not in DATA_QUALITY_STATUSES:
        raise ContractError(f"{context}.status is invalid")
    validate_string_array(value.get("issues"), f"{context}.issues")


def validate_source_refs(value: Any, context: str) -> None:
    validate_string_array(value, context, non_empty=True, max_item_length=500)


def validate_evidence_event(event: Any, index: int) -> None:
    context = f"evidence_events[{index}]"
    if not isinstance(event, dict):
        raise ContractError(f"{context} must be an object")
    require_fields(event, COMMON_EVIDENCE_FIELDS, context)
    forbid_unknown_fields(
        event, COMMON_EVIDENCE_FIELDS | EVIDENCE_OPTIONAL_FIELDS, context
    )
    validate_identifier(event.get("evidence_id"), f"{context}.evidence_id")
    if event.get("event_type") not in {"observation", "correction"}:
        raise ContractError(f"{context}.event_type is invalid")
    evidence_kind = event.get("evidence_kind")
    if (
        not isinstance(evidence_kind, str)
        or len(evidence_kind) > 100
        or not MODULE_ID_RE.fullmatch(evidence_kind)
    ):
        raise ContractError(f"{context}.evidence_kind is invalid")
    if not isinstance(event.get("content"), str) or not event["content"]:
        raise ContractError(f"{context}.content must be a non-empty string")
    occurred = validate_datetime(event.get("occurred_at"), f"{context}.occurred_at")
    recorded = validate_datetime(event.get("recorded_at"), f"{context}.recorded_at")
    if recorded < occurred:
        raise ContractError(f"{context}.recorded_at must not precede occurred_at")
    if event.get("status") not in LIFECYCLE_STATUSES:
        raise ContractError(f"{context}.status is invalid")
    validate_data_quality(event.get("data_quality"), f"{context}.data_quality")
    validate_source_refs(event.get("source_refs"), f"{context}.source_refs")
    supersedes_id = event.get("supersedes_id")
    if supersedes_id is not None:
        validate_identifier(supersedes_id, f"{context}.supersedes_id")
    if event.get("event_type") == "correction" and supersedes_id is None:
        raise ContractError(f"{context}.correction requires supersedes_id")
    if "context" in event and not isinstance(event["context"], dict):
        raise ContractError(f"{context}.context must be an object")


def validate_runtime_contract(contract: dict[str, Any], root: Path) -> None:
    if contract.get("contract_version") != "C2.1":
        raise ContractError("runtime contract_version must be C2.1")
    if contract.get("schema_version") != "runtime-contract@1.0.0":
        raise ContractError("runtime schema_version must be runtime-contract@1.0.0")

    if contract.get("close_sequence") != EXPECTED_CLOSE_SEQUENCE:
        raise ContractError("close_sequence must issue envelope before reports")

    assessment_types = contract.get("assessment_types")
    expected_types = {"knowledge", "writing", "habit", "reading_process"}
    if not isinstance(assessment_types, dict) or set(assessment_types) != expected_types:
        raise ContractError("assessment_types must define exactly four C2.1 types")
    knowledge = assessment_types["knowledge"]
    if knowledge.get("uses_mastery_level") is not True:
        raise ContractError("knowledge assessment must use mastery_level")
    if not {"mastery_level", "evidence_status"}.issubset(knowledge.get("requires", [])):
        raise ContractError("knowledge assessment must require mastery_level and evidence_status")
    if "process_state" not in knowledge.get("forbids", []):
        raise ContractError("knowledge assessment must forbid process_state")
    for name in expected_types - {"knowledge"}:
        rule = assessment_types[name]
        if rule.get("uses_mastery_level") is not False:
            raise ContractError(f"{name} must not use mastery_level")
        if "process_state" not in rule.get("requires", []):
            raise ContractError(f"{name} must require process_state")
        if "mastery_level" not in rule.get("forbids", []):
            raise ContractError(f"{name} must forbid mastery_level")
        if "evidence_status" not in rule.get("forbids", []):
            raise ContractError(f"{name} must forbid evidence_status")

    routes = contract.get("routes", {})
    for route_name, expected in EXPECTED_ROUTES.items():
        if routes.get(route_name) != expected:
            raise ContractError(f"{route_name} route is not canonical")
    wrong_answer = routes.get("wrong_answer_analysis", {})
    if wrong_answer.get("mode_a") != ["kernel", "component_30", "component_24"]:
        raise ContractError("mode_a wrong-answer route must pass component_30")
    if wrong_answer.get("mode_b") != ["component_30"]:
        raise ContractError("mode_b wrong-answer route must be owned by component_30")

    envelope = contract.get("decision_envelope", {})
    if envelope.get("owner") != "kernel":
        raise ContractError("decision envelope owner must be kernel")
    if not {"envelope_id", "unit_id", "assessment_type"}.issubset(
        envelope.get("required_fields", [])
    ):
        raise ContractError("decision envelope is missing required identity fields")
    if contract.get("report_reference") != {
        "required_field": "source_envelope_id",
        "must_equal": "decision_envelope.envelope_id",
    }:
        raise ContractError("reports must reference the finalized decision envelope")

    schemas = contract.get("schemas", {})
    for key in ("learning_unit_result", "openmaic_course"):
        relative = schemas.get(key)
        if not isinstance(relative, str) or not relative:
            raise ContractError(f"runtime contract missing schema path: {key}")
        schema_path = root / relative
        schema = load_json(schema_path)
        if schema.get("$schema") != "https://json-schema.org/draft/2020-12/schema":
            raise ContractError(f"{schema_path} must declare JSON Schema Draft 2020-12")


def validate_process_state(process_state: Any) -> None:
    if not isinstance(process_state, dict):
        raise ContractError("process_state must be an object")
    require_fields(process_state, {"stage", "status", "evidence_refs"}, "process_state")
    forbid_unknown_fields(
        process_state, {"stage", "status", "evidence_refs", "metrics"}, "process_state"
    )
    for field in ("stage", "status"):
        value = process_state.get(field)
        if (
            not isinstance(value, str)
            or len(value) > 100
            or not MODULE_ID_RE.fullmatch(value)
        ):
            raise ContractError(f"process_state.{field} is invalid")
    refs = process_state.get("evidence_refs")
    if not isinstance(refs, list) or not refs:
        raise ContractError("process_state.evidence_refs must be a non-empty array")
    seen_refs: set[str] = set()
    for index, evidence_id in enumerate(refs):
        validate_identifier(
            evidence_id, f"process_state.evidence_refs[{index}]"
        )
        if evidence_id in seen_refs:
            raise ContractError("process_state.evidence_refs values must be unique")
        seen_refs.add(evidence_id)
    if "metrics" in process_state:
        metrics = process_state["metrics"]
        if not isinstance(metrics, dict):
            raise ContractError("process_state.metrics must be an object")
        if any(isinstance(value, (dict, list)) for value in metrics.values()):
            raise ContractError("process_state.metrics values must be scalar")


def validate_learning_unit(payload: dict[str, Any]) -> None:
    require_fields(payload, COMMON_RESULT_FIELDS, "learning unit")
    forbid_unknown_fields(
        payload, COMMON_RESULT_FIELDS | RESULT_OPTIONAL_FIELDS, "learning unit"
    )
    if payload.get("contract_version") != "C2.1":
        raise ContractError("learning unit contract_version must be C2.1")
    if payload.get("schema_name") != "learning-unit-result":
        raise ContractError("learning unit schema_name must be learning-unit-result")
    if payload.get("schema_version") != "learning-unit-result@1.0.0":
        raise ContractError(
            "learning unit schema_version must be learning-unit-result@1.0.0"
        )
    for field in ("result_id", "unit_id", "learner_id", "learning_object_id"):
        validate_identifier(payload.get(field), f"learning unit {field}")
    if payload.get("status") not in LIFECYCLE_STATUSES:
        raise ContractError("learning unit status is invalid")
    validate_data_quality(payload.get("data_quality"), "learning unit data_quality")
    validate_source_refs(payload.get("source_refs"), "learning unit source_refs")
    supersedes_id = payload.get("supersedes_id")
    if supersedes_id is not None:
        validate_identifier(supersedes_id, "learning unit supersedes_id")
    idempotency_key = payload.get("idempotency_key")
    if (
        not isinstance(idempotency_key, str)
        or not idempotency_key
        or len(idempotency_key) > 200
        or not IDEMPOTENCY_KEY_RE.fullmatch(idempotency_key)
    ):
        raise ContractError("learning unit idempotency_key is invalid")
    revision = payload.get("revision")
    if not isinstance(revision, int) or isinstance(revision, bool) or revision < 1:
        raise ContractError("learning unit revision must be an integer >= 1")
    observed = validate_datetime(payload.get("observed_at"), "learning unit observed_at")
    created = validate_datetime(payload.get("created_at"), "learning unit created_at")
    if created < observed:
        raise ContractError("learning unit created_at must not precede observed_at")
    module_id = payload.get("module_id")
    if (
        not isinstance(module_id, str)
        or len(module_id) > 100
        or not MODULE_ID_RE.fullmatch(module_id)
    ):
        raise ContractError("learning unit module_id is invalid")
    module_version = payload.get("module_version")
    if not isinstance(module_version, str) or not SEMVER_RE.fullmatch(module_version):
        raise ContractError("learning unit module_version is invalid")
    validate_string_array(
        payload.get("information_gaps"), "learning unit information_gaps"
    )
    if "suggested_path" in payload and payload["suggested_path"] not in {
        "P1",
        "P2",
        "P3",
        "P4",
        "P5",
        "P6",
        "P7",
        "P8",
        "P9",
        None,
    }:
        raise ContractError("learning unit suggested_path is invalid")
    assessment_type = payload.get("assessment_type")
    if assessment_type not in {"knowledge", "writing", "habit", "reading_process"}:
        raise ContractError("unknown assessment_type")
    if assessment_type == "knowledge":
        require_fields(payload, {"mastery_level", "evidence_status"}, "knowledge assessment")
        if payload.get("mastery_level") not in {"L1", "L2", "L3", "L4", "暂无法判断"}:
            raise ContractError("knowledge assessment has invalid mastery_level")
        if payload.get("evidence_status") not in EVIDENCE_STATUSES:
            raise ContractError("knowledge assessment has invalid evidence_status")
        if "process_state" in payload:
            raise ContractError("knowledge assessment forbids process_state")
    else:
        if "mastery_level" in payload:
            raise ContractError("non-knowledge assessment forbids mastery_level")
        if "evidence_status" in payload:
            raise ContractError("non-knowledge assessment forbids evidence_status")
        validate_process_state(payload.get("process_state"))

    events = payload.get("evidence_events")
    if not isinstance(events, list) or not events:
        raise ContractError("learning unit evidence_events must be a non-empty array")
    event_ids: set[str] = set()
    for index, event in enumerate(events):
        validate_evidence_event(event, index)
        evidence_id = event.get("evidence_id")
        if evidence_id in event_ids:
            raise ContractError("evidence_events evidence_id values must be unique")
        event_ids.add(evidence_id)

    if assessment_type != "knowledge":
        refs = set(payload["process_state"]["evidence_refs"])
        if not refs.issubset(event_ids):
            raise ContractError(
                "process_state.evidence_refs must reference local evidence_events"
            )


def validate_openmaic_candidate(payload: dict[str, Any]) -> None:
    """Validate a standalone runtime candidate and its target compatibility."""

    require_fields(payload, OPENMAIC_TEMPLATE_FIELDS, "OpenMAIC candidate")
    forbid_unknown_fields(payload, OPENMAIC_TEMPLATE_FIELDS, "OpenMAIC candidate")
    constants = {
        "contract_version": "C2.1",
        "module_id": "openmaic_runtime",
        "module_version": "1.1.0",
        "schema_name": "learning-unit-result",
        "schema_version": "learning-unit-result@1.0.0",
        "assessment_type": "knowledge",
        "status": "candidate",
    }
    for field, expected in constants.items():
        if payload.get(field) != expected:
            raise ContractError(f"OpenMAIC candidate {field} must be {expected}")

    for field in (
        "result_id",
        "learner_id",
        "day_id",
        "unit_id",
        "session_id",
        "activity_id",
        "evidence_id",
        "course_id",
    ):
        maximum = 128 if field in {"result_id", "learner_id", "unit_id", "evidence_id"} else 160
        validate_identifier(payload.get(field), f"OpenMAIC candidate {field}", maximum)
    chain_id = payload.get("chain_id")
    if not isinstance(chain_id, str) or not CHAIN_ID_RE.fullmatch(chain_id):
        raise ContractError("OpenMAIC candidate chain_id is invalid")
    for field in ("kp_id", "learning_object_id"):
        value = payload.get(field)
        if not isinstance(value, str) or not KP_ID_RE.fullmatch(value):
            raise ContractError(f"OpenMAIC candidate {field} is invalid")
    if payload["kp_id"] != payload["learning_object_id"]:
        raise ContractError(
            "OpenMAIC candidate kp_id must equal learning_object_id"
        )

    occurred = validate_datetime(
        payload.get("occurred_at"), "OpenMAIC candidate occurred_at"
    )
    recorded = validate_datetime(
        payload.get("recorded_at"), "OpenMAIC candidate recorded_at"
    )
    if recorded < occurred:
        raise ContractError(
            "OpenMAIC candidate recorded_at must not precede occurred_at"
        )
    validate_data_quality(
        payload.get("data_quality"), "OpenMAIC candidate data_quality"
    )
    validate_source_refs(payload.get("source_refs"), "OpenMAIC candidate source_refs")
    supersedes_id = payload.get("supersedes_id")
    if supersedes_id is not None:
        validate_identifier(supersedes_id, "OpenMAIC candidate supersedes_id")
    idempotency_key = payload.get("idempotency_key")
    if (
        not isinstance(idempotency_key, str)
        or not idempotency_key
        or len(idempotency_key) > 200
        or not IDEMPOTENCY_KEY_RE.fullmatch(idempotency_key)
    ):
        raise ContractError("OpenMAIC candidate idempotency_key is invalid")
    revision = payload.get("revision")
    if not isinstance(revision, int) or isinstance(revision, bool) or revision < 1:
        raise ContractError("OpenMAIC candidate revision must be an integer >= 1")
    validate_string_array(
        payload.get("information_gaps"), "OpenMAIC candidate information_gaps"
    )

    completion = payload.get("completion")
    if not isinstance(completion, dict):
        raise ContractError("OpenMAIC candidate completion must be an object")
    completion_fields = {
        "started_at",
        "finished_at",
        "duration_seconds",
        "completed",
    }
    require_fields(completion, completion_fields, "OpenMAIC candidate completion")
    forbid_unknown_fields(completion, completion_fields, "OpenMAIC candidate completion")
    if not isinstance(completion.get("completed"), bool):
        raise ContractError("OpenMAIC candidate completion.completed must be boolean")
    duration = completion.get("duration_seconds")
    if duration is not None and (
        not isinstance(duration, (int, float))
        or isinstance(duration, bool)
        or not math.isfinite(duration)
        or duration < 0
    ):
        raise ContractError(
            "OpenMAIC candidate completion.duration_seconds must be non-negative"
        )
    parsed_completion_times: dict[str, datetime] = {}
    for field in ("started_at", "finished_at"):
        value = completion.get(field)
        if value is not None:
            parsed_completion_times[field] = validate_datetime(
                value, f"OpenMAIC candidate completion.{field}"
            )
    if completion["completed"] and (
        len(parsed_completion_times) != 2 or duration is None
    ):
        raise ContractError(
            "completed OpenMAIC candidate requires start, finish, and duration"
        )
    if (
        len(parsed_completion_times) == 2
        and parsed_completion_times["finished_at"]
        < parsed_completion_times["started_at"]
    ):
        raise ContractError(
            "OpenMAIC candidate completion.finished_at must not precede started_at"
        )

    mastery_check = payload.get("mastery_check")
    if not isinstance(mastery_check, list):
        raise ContractError("OpenMAIC candidate mastery_check must be an array")
    evidence_ids = {payload["evidence_id"]}
    checkpoint_ids: set[str] = set()
    for index, evidence in enumerate(mastery_check):
        context = f"OpenMAIC candidate mastery_check[{index}]"
        if not isinstance(evidence, dict):
            raise ContractError(f"{context} must be an object")
        require_fields(evidence, MASTERY_CHECK_FIELDS, context)
        forbid_unknown_fields(evidence, MASTERY_CHECK_FIELDS, context)
        validate_identifier(evidence.get("evidence_id"), f"{context}.evidence_id")
        validate_identifier(
            evidence.get("checkpoint_id"), f"{context}.checkpoint_id", 160
        )
        if evidence["evidence_id"] in evidence_ids:
            raise ContractError("OpenMAIC candidate evidence_id values must be unique")
        evidence_ids.add(evidence["evidence_id"])
        if evidence["checkpoint_id"] in checkpoint_ids:
            raise ContractError("OpenMAIC candidate checkpoint_id values must be unique")
        checkpoint_ids.add(evidence["checkpoint_id"])
        for field in ("answer_quote", "retell_points"):
            if evidence.get(field) is not None and not isinstance(
                evidence.get(field), str
            ):
                raise ContractError(f"{context}.{field} must be string or null")
        hint_count = evidence.get("hint_count")
        if (
            not isinstance(hint_count, int)
            or isinstance(hint_count, bool)
            or hint_count < 0
        ):
            raise ContractError(f"{context}.hint_count must be an integer >= 0")
        if not isinstance(evidence.get("independent"), bool):
            raise ContractError(f"{context}.independent must be boolean")
        if evidence["independent"] and hint_count > 0:
            raise ContractError(
                f"{context}.independent=true requires hint_count=0"
            )
        event_occurred = validate_datetime(
            evidence.get("occurred_at"), f"{context}.occurred_at"
        )
        event_recorded = validate_datetime(
            evidence.get("recorded_at"), f"{context}.recorded_at"
        )
        if event_recorded < event_occurred:
            raise ContractError(f"{context}.recorded_at must not precede occurred_at")
        validate_data_quality(evidence.get("data_quality"), f"{context}.data_quality")
        validate_source_refs(evidence.get("source_refs"), f"{context}.source_refs")


def validate_openmaic_course(payload: dict[str, Any]) -> None:
    metadata = payload.get("metadata")
    if not isinstance(metadata, dict):
        raise ContractError("OpenMAIC course missing metadata")
    if metadata.get("schema_version") != "openmaic-course@1.1.0":
        raise ContractError("OpenMAIC schema_version must be openmaic-course@1.1.0")
    require_fields(metadata, {"course_id", "chain_id"}, "OpenMAIC metadata")
    target = payload.get("target_kp")
    if not isinstance(target, dict):
        raise ContractError("OpenMAIC course missing target_kp")
    require_fields(target, {"kp_id", "kp_name", "goal_level"}, "OpenMAIC target_kp")
    callback = payload.get("evidence_callback")
    if not isinstance(callback, dict):
        raise ContractError("OpenMAIC course missing evidence_callback")
    if callback.get("target") != "kernel":
        raise ContractError("OpenMAIC callback target must be kernel")
    template = callback.get("payload_template")
    if not isinstance(template, dict):
        raise ContractError("OpenMAIC callback payload_template must be an object")
    require_fields(template, OPENMAIC_TEMPLATE_FIELDS, "OpenMAIC evidence callback")
    if template.get("contract_version") != "C2.1":
        raise ContractError("OpenMAIC callback contract_version must be C2.1")
    if template.get("assessment_type") != "knowledge":
        raise ContractError("OpenMAIC callback assessment_type must be knowledge")
    if template.get("schema_name") != "learning-unit-result":
        raise ContractError("OpenMAIC callback schema_name must be learning-unit-result")
    if template.get("schema_version") != "learning-unit-result@1.0.0":
        raise ContractError(
            "OpenMAIC callback schema_version must be learning-unit-result@1.0.0"
        )
    if template.get("status") != "draft":
        raise ContractError("OpenMAIC shipped payload_template must be draft")
    if "mastery_level" in template or "evidence_status" in template:
        raise ContractError("OpenMAIC runtime must not assign mastery or evidence status")


def validate_openmaic_candidate_against_course(
    candidate: dict[str, Any], course: dict[str, Any]
) -> None:
    """Bind a standalone candidate to the exact component-37 course package."""

    validate_openmaic_course(course)
    metadata = course["metadata"]
    target = course["target_kp"]
    current = course.get("chain_position", {}).get("current")
    if not isinstance(current, dict):
        raise ContractError("OpenMAIC course missing chain_position.current")
    bindings = {
        "course_id": metadata.get("course_id"),
        "chain_id": metadata.get("chain_id"),
        "kp_id": target.get("kp_id"),
        "learning_object_id": target.get("kp_id"),
    }
    if current.get("kp_id") != target.get("kp_id"):
        raise ContractError(
            "OpenMAIC course current kp_id must equal target_kp.kp_id"
        )
    for field, expected in bindings.items():
        if candidate.get(field) != expected:
            raise ContractError(
                f"OpenMAIC candidate {field} must match course package"
            )

    template = course["evidence_callback"]["payload_template"]
    stable_fields = {
        "contract_version",
        "module_id",
        "module_version",
        "schema_name",
        "schema_version",
        "result_id",
        "assessment_type",
        "learner_id",
        "day_id",
        "unit_id",
        "session_id",
        "activity_id",
        "evidence_id",
        "idempotency_key",
        "supersedes_id",
        "revision",
        "course_id",
        "chain_id",
        "kp_id",
        "learning_object_id",
    }
    for field in stable_fields:
        if candidate.get(field) != template.get(field):
            raise ContractError(
                f"OpenMAIC candidate {field} must match callback template"
            )

    mastery_definition = course.get("mastery_check")
    checkpoints = (
        mastery_definition.get("checkpoints")
        if isinstance(mastery_definition, dict)
        else None
    )
    if not isinstance(checkpoints, list) or not checkpoints:
        raise ContractError("OpenMAIC course checkpoints must be a non-empty array")
    expected_ids: list[str] = []
    for index, checkpoint in enumerate(checkpoints):
        if not isinstance(checkpoint, dict):
            raise ContractError(f"OpenMAIC course checkpoints[{index}] must be an object")
        checkpoint_id = checkpoint.get("checkpoint_id")
        validate_identifier(
            checkpoint_id, f"OpenMAIC course checkpoints[{index}].checkpoint_id", 160
        )
        expected_ids.append(checkpoint_id)
    if len(set(expected_ids)) != len(expected_ids):
        raise ContractError("OpenMAIC course checkpoint_id values must be unique")

    observed_ids = [item["checkpoint_id"] for item in candidate["mastery_check"]]
    unknown = sorted(set(observed_ids) - set(expected_ids))
    if unknown:
        raise ContractError(
            "OpenMAIC candidate references unknown course checkpoints: "
            + ", ".join(unknown)
        )
    if candidate["completion"]["completed"] and set(observed_ids) != set(expected_ids):
        raise ContractError(
            "completed OpenMAIC candidate must include all course checkpoints"
        )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--runtime-contract", type=Path)
    parser.add_argument("--learning-unit", type=Path)
    parser.add_argument("--openmaic-course", type=Path)
    parser.add_argument("--openmaic-candidate", type=Path)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    root = args.root.resolve()
    runtime_path = args.runtime_contract or root / "contracts" / "runtime-contract.json"
    learning_paths = [
        args.learning_unit
    ] if args.learning_unit else [
        root / "examples" / "learning-unit-result.knowledge.example.json",
        root / "examples" / "learning-unit-result.habit.example.json",
    ]
    openmaic_path = args.openmaic_course or root / "examples" / "openmaic-course.example.json"
    candidate_path = (
        args.openmaic_candidate
        or root / "examples" / "openmaic-candidate.example.json"
    )

    try:
        validate_runtime_contract(load_json(runtime_path), root)
        for path in learning_paths:
            validate_learning_unit(load_json(path))
        validate_openmaic_course(load_json(openmaic_path))
        candidate = load_json(candidate_path)
        course = load_json(openmaic_path)
        validate_openmaic_candidate(candidate)
        validate_openmaic_candidate_against_course(candidate, course)
    except ContractError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    print("P0 contract validation passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
