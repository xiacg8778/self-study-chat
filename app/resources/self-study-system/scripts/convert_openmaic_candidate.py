#!/usr/bin/env python3
"""Convert a component-37 OpenMAIC candidate into LearningUnitResult.

The transport candidate contains only observations.  Kernel-owned assessment
fields are supplied separately so this converter never infers mastery or
evidence sufficiency on behalf of component 37.
"""

from __future__ import annotations

import argparse
import copy
import json
import sys
from pathlib import Path
from typing import Any

try:  # Support both `python scripts/...py` and package-style imports.
    from .validate_system_contracts import (
        ContractError,
        strict_json_loads,
        validate_evidence_event,
        validate_learning_unit,
        validate_openmaic_candidate,
        validate_openmaic_candidate_against_course,
    )
except ImportError:  # pragma: no cover - exercised by CLI subprocess tests
    from validate_system_contracts import (
        ContractError,
        strict_json_loads,
        validate_evidence_event,
        validate_learning_unit,
        validate_openmaic_candidate,
        validate_openmaic_candidate_against_course,
    )


MASTERY_LEVELS = {"L1", "L2", "L3", "L4", "暂无法判断"}
EVIDENCE_STATUSES = {
    "single_observation",
    "initial_judgment",
    "repeated_validation",
    "confirmed",
    "insufficient",
}
SUGGESTED_PATHS = {"P1", "P2", "P3", "P4", "P5", "P6", "P7", "P8", "P9"}
KERNEL_CLOSURE_FIELDS = {
    "mastery_level",
    "evidence_status",
    "adjudication_evidence_refs",
    "suggested_path",
    "information_gaps",
    "supplemental_evidence",
}
SUPPLEMENTAL_FIELDS = {
    "component_id",
    "learner_id",
    "unit_id",
    "learning_object_id",
    "observation_id",
    "evidence_dimension",
    "event",
}
EVIDENCE_DIMENSIONS = {"answer", "retelling", "explanation", "transfer"}


class ConversionError(ValueError):
    """Raised when a transport candidate cannot be converted safely."""


def load_json_object(path: Path, context: str) -> dict[str, Any]:
    try:
        value = strict_json_loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ConversionError(f"{context} file not found: {path}") from exc
    except OSError as exc:
        raise ConversionError(f"cannot read {context} file {path}: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise ConversionError(f"invalid JSON in {context} file {path}: {exc}") from exc
    except ValueError as exc:
        raise ConversionError(f"invalid JSON in {context} file {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise ConversionError(f"{context} must be a JSON object")
    return value


def _common_context(candidate: dict[str, Any]) -> dict[str, Any]:
    return {
        key: copy.deepcopy(candidate[key])
        for key in (
            "day_id",
            "session_id",
            "activity_id",
            "course_id",
            "chain_id",
            "kp_id",
            "learning_object_id",
        )
    }


def _session_event(candidate: dict[str, Any]) -> dict[str, Any]:
    completion = copy.deepcopy(candidate["completion"])
    completed = str(completion["completed"]).lower()
    duration = json.dumps(
        completion["duration_seconds"], ensure_ascii=False, separators=(",", ":")
    )
    return {
        "evidence_id": candidate["evidence_id"],
        "event_type": "observation",
        "evidence_kind": "openmaic_session",
        "content": (
            f"OpenMAIC session completed={completed}; duration_seconds={duration}"
        ),
        "occurred_at": candidate["occurred_at"],
        "recorded_at": candidate["recorded_at"],
        "status": "candidate",
        "data_quality": copy.deepcopy(candidate["data_quality"]),
        "source_refs": copy.deepcopy(candidate["source_refs"]),
        "supersedes_id": None,
        "context": {
            **_common_context(candidate),
            "completion": completion,
        },
    }


def _mastery_event(
    candidate: dict[str, Any], evidence: dict[str, Any]
) -> dict[str, Any]:
    answer = evidence["answer_quote"]
    retelling = evidence["retell_points"]
    has_observed_text = any(
        isinstance(value, str) and bool(value.strip()) for value in (answer, retelling)
    )
    if not has_observed_text:
        if evidence["data_quality"]["status"] == "complete":
            raise ConversionError(
                "mastery_check evidence has complete quality but no captured response: "
                f"{evidence['checkpoint_id']}"
            )
        observed_content = (
            "No answer or retelling captured for checkpoint "
            f"{evidence['checkpoint_id']}."
        )
    else:
        observed_content = json.dumps(
            {
                "answer_quote": answer,
                "retell_points": retelling,
            },
            ensure_ascii=False,
            separators=(",", ":"),
            sort_keys=True,
        )
    return {
        "evidence_id": evidence["evidence_id"],
        "event_type": "observation",
        "evidence_kind": "mastery_check",
        "content": observed_content,
        "occurred_at": evidence["occurred_at"],
        "recorded_at": evidence["recorded_at"],
        "status": "candidate",
        "data_quality": copy.deepcopy(evidence["data_quality"]),
        "source_refs": copy.deepcopy(evidence["source_refs"]),
        "supersedes_id": None,
        "context": {
            **_common_context(candidate),
            "parent_evidence_id": candidate["evidence_id"],
            "checkpoint_id": evidence["checkpoint_id"],
            "answer_quote": evidence["answer_quote"],
            "retell_points": evidence["retell_points"],
            "hint_count": evidence["hint_count"],
            "independent": evidence["independent"],
        },
    }


def _validate_kernel_closure(closure: dict[str, Any]) -> None:
    unexpected = sorted(closure.keys() - KERNEL_CLOSURE_FIELDS)
    if unexpected:
        raise ConversionError(
            "kernel_closure has unexpected fields: " + ", ".join(unexpected)
        )
    if closure.get("mastery_level") not in MASTERY_LEVELS:
        raise ConversionError("kernel_closure.mastery_level is missing or invalid")
    if closure.get("evidence_status") not in EVIDENCE_STATUSES:
        raise ConversionError("kernel_closure.evidence_status is missing or invalid")
    refs = closure.get("adjudication_evidence_refs")
    if (
        not isinstance(refs, list)
        or not refs
        or any(not isinstance(item, str) or not item for item in refs)
    ):
        raise ConversionError(
            "kernel_closure.adjudication_evidence_refs must be a non-empty "
            "string array"
        )
    if len(set(refs)) != len(refs):
        raise ConversionError(
            "kernel_closure.adjudication_evidence_refs values must be unique"
        )
    is_unknown = closure["mastery_level"] == "暂无法判断"
    is_insufficient = closure["evidence_status"] == "insufficient"
    if is_unknown != is_insufficient:
        raise ConversionError(
            "mastery_level=暂无法判断 and evidence_status=insufficient "
            "must be used together"
        )
    suggested_path = closure.get("suggested_path")
    if suggested_path is not None and suggested_path not in SUGGESTED_PATHS:
        raise ConversionError("kernel_closure.suggested_path is invalid")
    if "information_gaps" in closure and not isinstance(
        closure["information_gaps"], list
    ):
        raise ConversionError("kernel_closure.information_gaps must be an array")
    if "information_gaps" in closure:
        gaps = closure["information_gaps"]
        if any(not isinstance(item, str) or not item for item in gaps):
            raise ConversionError(
                "kernel_closure.information_gaps must contain non-empty strings"
            )
        if len(set(gaps)) != len(gaps):
            raise ConversionError(
                "kernel_closure.information_gaps values must be unique"
            )
    if "supplemental_evidence" in closure and not isinstance(
        closure["supplemental_evidence"], list
    ):
        raise ConversionError(
            "kernel_closure.supplemental_evidence must be an array"
        )


def _candidate_evidence_metadata(
    candidate: dict[str, Any], evidence: dict[str, Any]
) -> tuple[set[str], str]:
    dimensions: set[str] = set()
    if evidence["data_quality"]["status"] in {"complete", "partial"}:
        if isinstance(evidence["answer_quote"], str) and evidence[
            "answer_quote"
        ].strip():
            dimensions.add("answer")
        if isinstance(evidence["retell_points"], str) and evidence[
            "retell_points"
        ].strip():
            dimensions.add("retelling")
    return dimensions, candidate["session_id"]


def _build_supplemental_events(
    candidate: dict[str, Any], closure: dict[str, Any]
) -> tuple[list[dict[str, Any]], dict[str, set[str]], dict[str, str]]:
    events: list[dict[str, Any]] = []
    dimensions_by_id: dict[str, set[str]] = {}
    observation_by_id: dict[str, str] = {}
    for index, wrapper in enumerate(closure.get("supplemental_evidence", [])):
        context = f"kernel_closure.supplemental_evidence[{index}]"
        if not isinstance(wrapper, dict):
            raise ConversionError(f"{context} must be an object")
        unexpected = sorted(wrapper.keys() - SUPPLEMENTAL_FIELDS)
        missing = sorted(SUPPLEMENTAL_FIELDS - wrapper.keys())
        if missing:
            raise ConversionError(f"{context} missing fields: {', '.join(missing)}")
        if unexpected:
            raise ConversionError(
                f"{context} has unexpected fields: {', '.join(unexpected)}"
            )
        if wrapper["component_id"] != "component_23":
            raise ConversionError(f"{context}.component_id must be component_23")
        for field in ("learner_id", "unit_id", "learning_object_id"):
            if wrapper[field] != candidate[field]:
                raise ConversionError(f"{context}.{field} must match candidate")
        dimension = wrapper["evidence_dimension"]
        if dimension not in EVIDENCE_DIMENSIONS:
            raise ConversionError(f"{context}.evidence_dimension is invalid")
        observation_id = wrapper["observation_id"]
        if not isinstance(observation_id, str) or not observation_id:
            raise ConversionError(f"{context}.observation_id must be non-empty")
        event = copy.deepcopy(wrapper["event"])
        try:
            validate_evidence_event(event, index)
        except ContractError as exc:
            raise ConversionError(f"{context}.event is invalid: {exc}") from exc
        if event["event_type"] != "observation":
            raise ConversionError(f"{context}.event_type must be observation")
        if event["status"] != "candidate":
            raise ConversionError(f"{context}.event.status must be candidate")
        event_context = copy.deepcopy(event.get("context", {}))
        provenance = {
            "component_id": "component_23",
            "learner_id": candidate["learner_id"],
            "unit_id": candidate["unit_id"],
            "learning_object_id": candidate["learning_object_id"],
            "observation_id": observation_id,
            "evidence_dimension": dimension,
        }
        for field, expected in provenance.items():
            if field in event_context and event_context[field] != expected:
                raise ConversionError(
                    f"{context}.event.context.{field} conflicts with provenance"
                )
            event_context[field] = expected
        event["context"] = event_context
        evidence_id = event["evidence_id"]
        events.append(event)
        dimensions_by_id[evidence_id] = (
            {dimension}
            if event["data_quality"]["status"] in {"complete", "partial"}
            else set()
        )
        observation_by_id[evidence_id] = observation_id
    return events, dimensions_by_id, observation_by_id


def _validate_adjudication(
    closure: dict[str, Any],
    event_ids: set[str],
    dimensions_by_id: dict[str, set[str]],
    observation_by_id: dict[str, str],
    information_gaps: list[str],
) -> None:
    refs = closure["adjudication_evidence_refs"]
    missing = sorted(set(refs) - event_ids)
    if missing:
        raise ConversionError(
            "kernel_closure.adjudication_evidence_refs reference unknown events: "
            + ", ".join(missing)
        )
    substantive_refs = [ref for ref in refs if dimensions_by_id.get(ref)]
    dimensions: set[str] = set()
    for ref in substantive_refs:
        dimensions.update(dimensions_by_id[ref])
    mastery_level = closure["mastery_level"]
    evidence_status = closure["evidence_status"]
    if mastery_level != "暂无法判断" and not substantive_refs:
        raise ConversionError(
            "kernel adjudication requires substantive answer, retelling, "
            "explanation, or transfer evidence"
        )
    if mastery_level in {"L3", "L4"} and not dimensions.intersection(
        {"retelling", "explanation"}
    ):
        raise ConversionError(
            f"{mastery_level} adjudication requires retelling or explanation evidence"
        )
    if mastery_level == "L4" and "transfer" not in dimensions:
        raise ConversionError("L4 adjudication requires transfer evidence")
    observation_ids = {
        observation_by_id[ref]
        for ref in substantive_refs
        if ref in observation_by_id
    }
    if evidence_status == "single_observation" and len(observation_ids) != 1:
        raise ConversionError(
            "single_observation requires evidence from exactly one observation"
        )
    if evidence_status in {"repeated_validation", "confirmed"} and len(
        observation_ids
    ) < 2:
        raise ConversionError(
            f"{evidence_status} requires at least two distinct observations"
        )
    if evidence_status == "insufficient" and not information_gaps:
        raise ConversionError("insufficient adjudication requires information_gaps")


def convert_openmaic_candidate(
    candidate: dict[str, Any],
    kernel_closure: dict[str, Any],
    course: dict[str, Any],
) -> dict[str, Any]:
    """Return a deterministic canonical knowledge LearningUnitResult."""

    try:
        validate_openmaic_candidate(candidate)
        validate_openmaic_candidate_against_course(candidate, course)
    except ContractError as exc:
        raise ConversionError(str(exc)) from exc
    _validate_kernel_closure(kernel_closure)

    session_event = _session_event(candidate)
    evidence_events = [session_event]
    dimensions_by_id: dict[str, set[str]] = {candidate["evidence_id"]: set()}
    observation_by_id: dict[str, str] = {
        candidate["evidence_id"]: candidate["session_id"]
    }
    for index, evidence in enumerate(candidate["mastery_check"]):
        if not isinstance(evidence, dict):
            raise ConversionError(f"candidate.mastery_check[{index}] must be an object")
        try:
            evidence_events.append(_mastery_event(candidate, evidence))
            dimensions, observation_id = _candidate_evidence_metadata(
                candidate, evidence
            )
            dimensions_by_id[evidence["evidence_id"]] = dimensions
            observation_by_id[evidence["evidence_id"]] = observation_id
        except KeyError as exc:
            raise ConversionError(
                f"candidate.mastery_check[{index}] missing field: {exc.args[0]}"
            ) from exc

    supplemental, supplemental_dimensions, supplemental_observations = (
        _build_supplemental_events(candidate, kernel_closure)
    )
    evidence_events.extend(supplemental)
    dimensions_by_id.update(supplemental_dimensions)
    observation_by_id.update(supplemental_observations)
    information_gaps = kernel_closure.get(
        "information_gaps", candidate.get("information_gaps")
    )
    event_ids = [event["evidence_id"] for event in evidence_events]
    if len(set(event_ids)) != len(event_ids):
        raise ConversionError("evidence_events evidence_id values must be unique")
    _validate_adjudication(
        kernel_closure,
        set(event_ids),
        dimensions_by_id,
        observation_by_id,
        information_gaps,
    )
    session_event["context"]["kernel_adjudication"] = {
        "evidence_refs": copy.deepcopy(
            kernel_closure["adjudication_evidence_refs"]
        )
    }

    try:
        result: dict[str, Any] = {
            "contract_version": candidate["contract_version"],
            "schema_name": candidate["schema_name"],
            "schema_version": candidate["schema_version"],
            "result_id": candidate["result_id"],
            "unit_id": candidate["unit_id"],
            "learner_id": candidate["learner_id"],
            "learning_object_id": candidate["kp_id"],
            "assessment_type": "knowledge",
            "status": candidate["status"],
            "data_quality": copy.deepcopy(candidate["data_quality"]),
            "source_refs": copy.deepcopy(candidate["source_refs"]),
            "supersedes_id": candidate["supersedes_id"],
            "idempotency_key": candidate["idempotency_key"],
            "revision": candidate["revision"],
            "observed_at": candidate["occurred_at"],
            "created_at": candidate["recorded_at"],
            "module_id": "openmaic_runtime",
            "module_version": "1.1.0",
            "evidence_events": evidence_events,
            "information_gaps": copy.deepcopy(information_gaps),
            "mastery_level": kernel_closure["mastery_level"],
            "evidence_status": kernel_closure["evidence_status"],
        }
    except KeyError as exc:
        raise ConversionError(f"candidate missing field: {exc.args[0]}") from exc

    if "suggested_path" in kernel_closure:
        result["suggested_path"] = kernel_closure["suggested_path"]

    try:
        validate_learning_unit(result)
    except ContractError as exc:
        raise ConversionError(f"converted LearningUnitResult is invalid: {exc}") from exc
    try:
        json.dumps(result, ensure_ascii=False, allow_nan=False)
    except (TypeError, ValueError) as exc:
        raise ConversionError(
            f"converted LearningUnitResult is not strict JSON: {exc}"
        ) from exc
    return result


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Convert a component-37 OpenMAIC course, runtime candidate, and "
            "kernel closure into canonical LearningUnitResult JSON."
        )
    )
    parser.add_argument("--course", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--kernel-closure", type=Path, required=True)
    parser.add_argument(
        "--output",
        type=Path,
        help="write JSON to this path; stdout is used when omitted",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        candidate = load_json_object(args.candidate, "candidate")
        closure = load_json_object(args.kernel_closure, "kernel closure")
        course = load_json_object(args.course, "course")
        result = convert_openmaic_candidate(candidate, closure, course)
        rendered = json.dumps(
            result, ensure_ascii=False, indent=2, allow_nan=False
        ) + "\n"
        if args.output:
            args.output.write_bytes(rendered.encode("utf-8"))
        else:
            sys.stdout.buffer.write(rendered.encode("utf-8"))
    except (ConversionError, OSError, UnicodeError, ValueError) as exc:
        print(f"conversion error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
