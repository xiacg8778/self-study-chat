import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CONVERTER = ROOT / "scripts" / "convert_openmaic_candidate.py"
COURSE_EXAMPLE = ROOT / "examples" / "openmaic-course.example.json"
SYSTEM_VALIDATOR = ROOT / "scripts" / "validate_system_contracts.py"


def build_candidate() -> dict:
    course = json.loads(COURSE_EXAMPLE.read_text(encoding="utf-8"))
    candidate = copy.deepcopy(course["evidence_callback"]["payload_template"])
    candidate.update(
        {
            "occurred_at": "2026-08-13T10:08:00+08:00",
            "recorded_at": "2026-08-13T10:08:05+08:00",
            "status": "candidate",
            "data_quality": {"status": "complete", "issues": []},
            "completion": {
                "started_at": "2026-08-13T10:00:00+08:00",
                "finished_at": "2026-08-13T10:08:00+08:00",
                "duration_seconds": 480,
                "completed": True,
            },
            "mastery_check": [
                {
                    "evidence_id": "evidence-openmaic-cp-01",
                    "checkpoint_id": "cp-01",
                    "answer_quote": None,
                    "retell_points": "分母表示平均份数，所以分母不变",
                    "hint_count": 1,
                    "independent": False,
                    "occurred_at": "2026-08-13T10:04:00+08:00",
                    "recorded_at": "2026-08-13T10:04:02+08:00",
                    "data_quality": {"status": "complete", "issues": []},
                    "source_refs": ["openmaic:checkpoint:cp-01"],
                },
                {
                    "evidence_id": "evidence-openmaic-cp-02",
                    "checkpoint_id": "cp-02",
                    "answer_quote": "先确认两个分数的分母相同",
                    "retell_points": None,
                    "hint_count": 0,
                    "independent": True,
                    "occurred_at": "2026-08-13T10:05:30+08:00",
                    "recorded_at": "2026-08-13T10:05:31+08:00",
                    "data_quality": {"status": "complete", "issues": []},
                    "source_refs": ["openmaic:checkpoint:cp-02"],
                },
                {
                    "evidence_id": "evidence-openmaic-cp-03",
                    "checkpoint_id": "cp-03",
                    "answer_quote": "7/9",
                    "retell_points": None,
                    "hint_count": 0,
                    "independent": True,
                    "occurred_at": "2026-08-13T10:07:00+08:00",
                    "recorded_at": "2026-08-13T10:07:01+08:00",
                    "data_quality": {"status": "complete", "issues": []},
                    "source_refs": ["openmaic:checkpoint:cp-03"],
                },
            ],
            "information_gaps": ["尚需跨日复测"],
        }
    )
    return candidate


def run_converter(
    candidate: dict, kernel_closure: dict
) -> subprocess.CompletedProcess[str]:
    with tempfile.TemporaryDirectory() as tmpdir:
        candidate_path = Path(tmpdir) / "candidate.json"
        closure_path = Path(tmpdir) / "kernel-closure.json"
        candidate_path.write_text(
            json.dumps(candidate, ensure_ascii=False), encoding="utf-8"
        )
        closure_path.write_text(
            json.dumps(kernel_closure, ensure_ascii=False), encoding="utf-8"
        )
        return subprocess.run(
            [
                sys.executable,
                str(CONVERTER),
                "--course",
                str(COURSE_EXAMPLE),
                "--candidate",
                str(candidate_path),
                "--kernel-closure",
                str(closure_path),
            ],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=False,
        )


def base_closure() -> dict:
    return {
        "mastery_level": "L3",
        "evidence_status": "initial_judgment",
        "adjudication_evidence_refs": [
            "evidence-openmaic-cp-01",
            "evidence-openmaic-cp-02",
            "evidence-openmaic-cp-03",
        ],
    }


def supplemental_wrapper(candidate: dict, event: dict, dimension: str) -> dict:
    return {
        "component_id": "component_23",
        "learner_id": candidate["learner_id"],
        "unit_id": candidate["unit_id"],
        "learning_object_id": candidate["learning_object_id"],
        "observation_id": "observation-component23-001",
        "evidence_dimension": dimension,
        "event": event,
    }


class OpenMAICCandidateConverterTests(unittest.TestCase):
    def test_cli_maps_candidate_to_canonical_learning_unit_result(self) -> None:
        candidate = build_candidate()
        kernel_closure = {
            "mastery_level": "L3",
            "evidence_status": "initial_judgment",
            "adjudication_evidence_refs": [
                "evidence-openmaic-cp-01",
                "evidence-openmaic-cp-02",
                "evidence-openmaic-cp-03",
            ],
            "suggested_path": "P3",
            "information_gaps": ["需要下一学习日复测"],
            "supplemental_evidence": [],
        }

        with tempfile.TemporaryDirectory() as tmpdir:
            candidate_path = Path(tmpdir) / "candidate.json"
            closure_path = Path(tmpdir) / "kernel-closure.json"
            candidate_path.write_text(
                json.dumps(candidate, ensure_ascii=False), encoding="utf-8"
            )
            closure_path.write_text(
                json.dumps(kernel_closure, ensure_ascii=False), encoding="utf-8"
            )
            result = subprocess.run(
                [
                    sys.executable,
                    str(CONVERTER),
                    "--course",
                    str(COURSE_EXAMPLE),
                    "--candidate",
                    str(candidate_path),
                    "--kernel-closure",
                    str(closure_path),
                ],
                cwd=ROOT,
                text=True,
                capture_output=True,
                check=False,
            )

        self.assertEqual(
            result.returncode,
            0,
            msg=f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}",
        )
        actual = json.loads(result.stdout)

        common_context = {
            "day_id": candidate["day_id"],
            "session_id": candidate["session_id"],
            "activity_id": candidate["activity_id"],
            "course_id": candidate["course_id"],
            "chain_id": candidate["chain_id"],
            "kp_id": candidate["kp_id"],
            "learning_object_id": candidate["learning_object_id"],
        }
        expected = {
            "contract_version": "C2.1",
            "schema_name": "learning-unit-result",
            "schema_version": "learning-unit-result@1.0.0",
            "result_id": candidate["result_id"],
            "unit_id": candidate["unit_id"],
            "learner_id": candidate["learner_id"],
            "learning_object_id": candidate["kp_id"],
            "assessment_type": "knowledge",
            "status": "candidate",
            "data_quality": candidate["data_quality"],
            "source_refs": candidate["source_refs"],
            "supersedes_id": candidate["supersedes_id"],
            "idempotency_key": candidate["idempotency_key"],
            "revision": candidate["revision"],
            "observed_at": candidate["occurred_at"],
            "created_at": candidate["recorded_at"],
            "module_id": "openmaic_runtime",
            "module_version": "1.1.0",
            "evidence_events": [
                {
                    "evidence_id": candidate["evidence_id"],
                    "event_type": "observation",
                    "evidence_kind": "openmaic_session",
                    "content": (
                        "OpenMAIC session completed=true; duration_seconds=480"
                    ),
                    "occurred_at": candidate["occurred_at"],
                    "recorded_at": candidate["recorded_at"],
                    "status": "candidate",
                    "data_quality": candidate["data_quality"],
                    "source_refs": candidate["source_refs"],
                    "supersedes_id": None,
                    "context": {
                        **common_context,
                        "completion": candidate["completion"],
                        "kernel_adjudication": {
                            "evidence_refs": kernel_closure[
                                "adjudication_evidence_refs"
                            ]
                        },
                    },
                },
                {
                    "evidence_id": "evidence-openmaic-cp-01",
                    "event_type": "observation",
                    "evidence_kind": "mastery_check",
                    "content": json.dumps(
                        {
                            "answer_quote": None,
                            "retell_points": "分母表示平均份数，所以分母不变",
                        },
                        ensure_ascii=False,
                        separators=(",", ":"),
                        sort_keys=True,
                    ),
                    "occurred_at": "2026-08-13T10:04:00+08:00",
                    "recorded_at": "2026-08-13T10:04:02+08:00",
                    "status": "candidate",
                    "data_quality": {"status": "complete", "issues": []},
                    "source_refs": ["openmaic:checkpoint:cp-01"],
                    "supersedes_id": None,
                    "context": {
                        **common_context,
                        "parent_evidence_id": candidate["evidence_id"],
                        "checkpoint_id": "cp-01",
                        "answer_quote": None,
                        "retell_points": "分母表示平均份数，所以分母不变",
                        "hint_count": 1,
                        "independent": False,
                    },
                },
                {
                    "evidence_id": "evidence-openmaic-cp-02",
                    "event_type": "observation",
                    "evidence_kind": "mastery_check",
                    "content": json.dumps(
                        {
                            "answer_quote": "先确认两个分数的分母相同",
                            "retell_points": None,
                        },
                        ensure_ascii=False,
                        separators=(",", ":"),
                        sort_keys=True,
                    ),
                    "occurred_at": "2026-08-13T10:05:30+08:00",
                    "recorded_at": "2026-08-13T10:05:31+08:00",
                    "status": "candidate",
                    "data_quality": {"status": "complete", "issues": []},
                    "source_refs": ["openmaic:checkpoint:cp-02"],
                    "supersedes_id": None,
                    "context": {
                        **common_context,
                        "parent_evidence_id": candidate["evidence_id"],
                        "checkpoint_id": "cp-02",
                        "answer_quote": "先确认两个分数的分母相同",
                        "retell_points": None,
                        "hint_count": 0,
                        "independent": True,
                    },
                },
                {
                    "evidence_id": "evidence-openmaic-cp-03",
                    "event_type": "observation",
                    "evidence_kind": "mastery_check",
                    "content": json.dumps(
                        {"answer_quote": "7/9", "retell_points": None},
                        ensure_ascii=False,
                        separators=(",", ":"),
                        sort_keys=True,
                    ),
                    "occurred_at": "2026-08-13T10:07:00+08:00",
                    "recorded_at": "2026-08-13T10:07:01+08:00",
                    "status": "candidate",
                    "data_quality": {"status": "complete", "issues": []},
                    "source_refs": ["openmaic:checkpoint:cp-03"],
                    "supersedes_id": None,
                    "context": {
                        **common_context,
                        "parent_evidence_id": candidate["evidence_id"],
                        "checkpoint_id": "cp-03",
                        "answer_quote": "7/9",
                        "retell_points": None,
                        "hint_count": 0,
                        "independent": True,
                    },
                },
            ],
            "information_gaps": ["需要下一学习日复测"],
            "suggested_path": "P3",
            "mastery_level": "L3",
            "evidence_status": "initial_judgment",
        }
        self.assertEqual(actual, expected)

    def test_rejects_transport_fields_that_violate_candidate_contract(self) -> None:
        cases = {
            "draft": ("status", "draft"),
            "wrong module": ("module_id", "component_37"),
            "wrong module version": ("module_version", "2.0.0"),
            "wrong contract": ("contract_version", "C2.0"),
            "wrong assessment": ("assessment_type", "habit"),
            "null occurred_at": ("occurred_at", None),
            "naive recorded_at": ("recorded_at", "2026-08-13T10:08:05"),
            "non-RFC3339 recorded_at": (
                "recorded_at",
                "2026-08-13 10:08:05+08:00",
            ),
        }
        for label, (field, value) in cases.items():
            with self.subTest(label=label):
                candidate = build_candidate()
                candidate[field] = value
                result = run_converter(candidate, base_closure())
                self.assertEqual(result.returncode, 1)
                self.assertEqual(result.stdout, "")
                self.assertIn("conversion error:", result.stderr)
                self.assertNotIn("Traceback", result.stderr)

    def test_rejects_unknown_candidate_and_closure_fields(self) -> None:
        candidate = build_candidate()
        candidate["mastery_level"] = "L4"
        result = run_converter(candidate, base_closure())
        self.assertEqual(result.returncode, 1)

        candidate = build_candidate()
        closure = base_closure()
        closure["goal_level"] = "L4"
        result = run_converter(candidate, closure)
        self.assertEqual(result.returncode, 1)
        self.assertIn("unexpected fields", result.stderr)

    def test_rejects_complete_checkpoint_without_captured_response(self) -> None:
        candidate = build_candidate()
        candidate["mastery_check"][0]["answer_quote"] = None
        candidate["mastery_check"][0]["retell_points"] = None
        candidate["mastery_check"][0]["data_quality"] = {
            "status": "complete",
            "issues": [],
        }
        result = run_converter(candidate, base_closure())
        self.assertEqual(result.returncode, 1)
        self.assertIn("complete quality but no captured response", result.stderr)

    def test_preserves_uncaptured_partial_checkpoint_as_negative_evidence(self) -> None:
        candidate = build_candidate()
        evidence = candidate["mastery_check"][0]
        evidence["answer_quote"] = None
        evidence["retell_points"] = None
        evidence["data_quality"] = {
            "status": "partial",
            "issues": ["孩子未作答"],
        }
        closure = base_closure()
        closure["mastery_level"] = "L2"
        closure["adjudication_evidence_refs"] = ["evidence-openmaic-cp-03"]
        result = run_converter(candidate, closure)
        self.assertEqual(result.returncode, 0, msg=result.stderr)
        converted = json.loads(result.stdout)
        self.assertEqual(
            converted["evidence_events"][1]["content"],
            "No answer or retelling captured for checkpoint cp-01.",
        )
        self.assertIsNone(
            converted["evidence_events"][1]["context"]["answer_quote"]
        )

    def test_information_gaps_are_preserved_unless_explicitly_replaced(self) -> None:
        candidate = build_candidate()
        result = run_converter(candidate, base_closure())
        self.assertEqual(result.returncode, 0, msg=result.stderr)
        self.assertEqual(
            json.loads(result.stdout)["information_gaps"],
            candidate["information_gaps"],
        )

        closure = base_closure()
        closure["information_gaps"] = []
        result = run_converter(candidate, closure)
        self.assertEqual(result.returncode, 0, msg=result.stderr)
        self.assertEqual(json.loads(result.stdout)["information_gaps"], [])

    def test_rejects_duplicate_ids_across_all_evidence_sources(self) -> None:
        candidate = build_candidate()
        duplicate_event = {
            "evidence_id": candidate["mastery_check"][0]["evidence_id"],
            "event_type": "observation",
            "evidence_kind": "minimal_quiz",
            "content": "23 补测证据",
            "occurred_at": "2026-08-13T10:09:00+08:00",
            "recorded_at": "2026-08-13T10:09:01+08:00",
            "status": "candidate",
            "data_quality": {"status": "complete", "issues": []},
            "source_refs": ["component23:minimal-quiz:001"],
            "supersedes_id": None,
        }
        closure = base_closure()
        closure["supplemental_evidence"] = [
            supplemental_wrapper(candidate, duplicate_event, "answer")
        ]
        result = run_converter(candidate, closure)
        self.assertEqual(result.returncode, 1)
        self.assertIn("evidence_id values must be unique", result.stderr)

    def test_rejects_inconsistent_insufficient_adjudication(self) -> None:
        candidate = build_candidate()
        invalid_pairs = [
            ("L3", "insufficient"),
            ("暂无法判断", "initial_judgment"),
        ]
        for mastery_level, evidence_status in invalid_pairs:
            with self.subTest(
                mastery_level=mastery_level, evidence_status=evidence_status
            ):
                closure = {
                    "mastery_level": mastery_level,
                    "evidence_status": evidence_status,
                    "adjudication_evidence_refs": [
                        "evidence-openmaic-cp-01"
                    ],
                }
                result = run_converter(candidate, closure)
                self.assertEqual(result.returncode, 1)
                self.assertIn("暂无法判断", result.stderr)
                self.assertIn("insufficient", result.stderr)

    def test_bad_json_returns_one_without_traceback(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            candidate_path = Path(tmpdir) / "candidate.json"
            closure_path = Path(tmpdir) / "kernel-closure.json"
            candidate_path.write_text("{not-json", encoding="utf-8")
            closure_path.write_text("{}", encoding="utf-8")
            result = subprocess.run(
                [
                    sys.executable,
                    str(CONVERTER),
                    "--course",
                    str(COURSE_EXAMPLE),
                    "--candidate",
                    str(candidate_path),
                    "--kernel-closure",
                    str(closure_path),
                ],
                cwd=ROOT,
                text=True,
                capture_output=True,
                check=False,
            )
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertIn("invalid JSON", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_non_standard_nan_json_is_rejected(self) -> None:
        candidate = build_candidate()
        rendered = json.dumps(candidate, ensure_ascii=False)
        rendered = rendered.replace('"duration_seconds": 480', '"duration_seconds": NaN')
        self.assertIn("NaN", rendered)
        with tempfile.TemporaryDirectory() as tmpdir:
            candidate_path = Path(tmpdir) / "candidate.json"
            closure_path = Path(tmpdir) / "kernel-closure.json"
            candidate_path.write_text(rendered, encoding="utf-8")
            closure_path.write_text(
                json.dumps(base_closure(), ensure_ascii=False), encoding="utf-8"
            )
            result = subprocess.run(
                [
                    sys.executable,
                    str(CONVERTER),
                    "--course",
                    str(COURSE_EXAMPLE),
                    "--candidate",
                    str(candidate_path),
                    "--kernel-closure",
                    str(closure_path),
                ],
                cwd=ROOT,
                text=True,
                capture_output=True,
                check=False,
            )
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertIn("invalid JSON", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_incomplete_candidate_is_retained_as_insufficient_evidence(self) -> None:
        candidate = build_candidate()
        candidate["data_quality"] = {
            "status": "partial",
            "issues": ["课件在第一检查点前退出"],
        }
        candidate["completion"] = {
            "started_at": "2026-08-13T10:00:00+08:00",
            "finished_at": None,
            "duration_seconds": None,
            "completed": False,
        }
        candidate["mastery_check"] = []
        candidate["information_gaps"] = ["未采集到作答或复述"]
        closure = {
            "mastery_level": "暂无法判断",
            "evidence_status": "insufficient",
            "adjudication_evidence_refs": [candidate["evidence_id"]],
        }
        result = run_converter(candidate, closure)
        self.assertEqual(result.returncode, 0, msg=result.stderr)
        converted = json.loads(result.stdout)
        self.assertEqual(len(converted["evidence_events"]), 1)
        self.assertIn("completed=false", converted["evidence_events"][0]["content"])
        self.assertEqual(converted["mastery_level"], "暂无法判断")
        self.assertEqual(converted["evidence_status"], "insufficient")
        self.assertEqual(converted["information_gaps"], candidate["information_gaps"])

    def test_appends_component_23_evidence_with_verified_provenance(self) -> None:
        candidate = build_candidate()
        supplemental = {
            "evidence_id": "evidence-component23-001",
            "event_type": "observation",
            "evidence_kind": "minimal_quiz",
            "content": "孩子独立完成缺口补测。",
            "occurred_at": "2026-08-13T10:09:00+08:00",
            "recorded_at": "2026-08-13T10:09:01+08:00",
            "status": "candidate",
            "data_quality": {"status": "complete", "issues": []},
            "source_refs": ["component23:minimal-quiz:001"],
            "supersedes_id": None,
            "context": {"gap": "independent_transfer"},
        }
        closure = base_closure()
        closure["supplemental_evidence"] = [
            supplemental_wrapper(candidate, supplemental, "transfer")
        ]
        closure["information_gaps"] = []
        result = run_converter(candidate, closure)
        self.assertEqual(result.returncode, 0, msg=result.stderr)
        converted = json.loads(result.stdout)
        expected_supplemental = copy.deepcopy(supplemental)
        expected_supplemental["context"].update(
            {
                "component_id": "component_23",
                "learner_id": candidate["learner_id"],
                "unit_id": candidate["unit_id"],
                "learning_object_id": candidate["learning_object_id"],
                "observation_id": "observation-component23-001",
                "evidence_dimension": "transfer",
            }
        )
        self.assertEqual(converted["evidence_events"][-1], expected_supplemental)
        self.assertEqual(converted["information_gaps"], [])

    def test_shipped_examples_reproduce_the_checked_canonical_result(self) -> None:
        candidate = json.loads(
            (ROOT / "examples" / "openmaic-candidate.example.json").read_text(
                encoding="utf-8"
            )
        )
        closure = json.loads(
            (
                ROOT / "examples" / "openmaic-kernel-closure.example.json"
            ).read_text(encoding="utf-8")
        )
        expected = json.loads(
            (
                ROOT / "examples" / "openmaic-learning-unit-result.example.json"
            ).read_text(encoding="utf-8")
        )
        result = run_converter(candidate, closure)
        self.assertEqual(result.returncode, 0, msg=result.stderr)
        self.assertEqual(json.loads(result.stdout), expected)

    def test_system_validator_has_a_standalone_candidate_gate(self) -> None:
        candidate = build_candidate()
        candidate["module_id"] = "component_37"
        with tempfile.TemporaryDirectory() as tmpdir:
            invalid = Path(tmpdir) / "invalid-candidate.json"
            invalid.write_text(
                json.dumps(candidate, ensure_ascii=False), encoding="utf-8"
            )
            result = subprocess.run(
                [
                    sys.executable,
                    str(SYSTEM_VALIDATOR),
                    "--root",
                    str(ROOT),
                    "--openmaic-candidate",
                    str(invalid),
                ],
                cwd=ROOT,
                text=True,
                capture_output=True,
                check=False,
            )
        self.assertEqual(result.returncode, 1)
        self.assertIn("module_id must be openmaic_runtime", result.stderr)

    def test_rejects_completion_without_all_course_checkpoints(self) -> None:
        candidate = build_candidate()
        candidate["mastery_check"] = candidate["mastery_check"][:-1]
        result = run_converter(candidate, base_closure())
        self.assertEqual(result.returncode, 1)
        self.assertIn("all course checkpoints", result.stderr)

    def test_rejects_adjudication_without_required_evidence_dimensions(self) -> None:
        cases = [
            (
                "L3 without retelling",
                {
                    "mastery_level": "L3",
                    "evidence_status": "initial_judgment",
                    "adjudication_evidence_refs": ["evidence-openmaic-cp-03"],
                },
                "retelling",
                True,
            ),
            (
                "L4 without transfer",
                {
                    "mastery_level": "L4",
                    "evidence_status": "initial_judgment",
                    "adjudication_evidence_refs": [
                        "evidence-openmaic-cp-01",
                        "evidence-openmaic-cp-03",
                    ],
                },
                "transfer",
                False,
            ),
            (
                "confirmed from one observation",
                {
                    "mastery_level": "L2",
                    "evidence_status": "confirmed",
                    "adjudication_evidence_refs": ["evidence-openmaic-cp-03"],
                },
                "at least two",
                False,
            ),
        ]
        for label, closure, expected_error, remove_retelling in cases:
            with self.subTest(label=label):
                candidate = build_candidate()
                if remove_retelling:
                    candidate["mastery_check"][0]["retell_points"] = None
                    candidate["mastery_check"][0]["answer_quote"] = "分母不变"
                result = run_converter(candidate, closure)
                self.assertEqual(result.returncode, 1)
                self.assertIn(expected_error, result.stderr)

    def test_insufficient_adjudication_requires_an_explicit_gap(self) -> None:
        candidate = build_candidate()
        closure = {
            "mastery_level": "暂无法判断",
            "evidence_status": "insufficient",
            "adjudication_evidence_refs": [candidate["evidence_id"]],
            "information_gaps": [],
        }
        result = run_converter(candidate, closure)
        self.assertEqual(result.returncode, 1)
        self.assertIn("requires information_gaps", result.stderr)

    def test_rejects_foreign_or_already_adjudicated_supplemental_evidence(self) -> None:
        candidate = build_candidate()
        event = {
            "evidence_id": "evidence-component23-foreign",
            "event_type": "observation",
            "evidence_kind": "transfer_test",
            "content": "外部证据",
            "occurred_at": "2026-08-13T10:09:00+08:00",
            "recorded_at": "2026-08-13T10:09:01+08:00",
            "status": "accepted",
            "data_quality": {"status": "complete", "issues": []},
            "source_refs": ["component23:foreign"],
            "supersedes_id": None,
        }
        wrapper = supplemental_wrapper(candidate, event, "transfer")
        wrapper["unit_id"] = "unit-other"
        closure = base_closure()
        closure["supplemental_evidence"] = [wrapper]
        result = run_converter(candidate, closure)
        self.assertEqual(result.returncode, 1)
        self.assertTrue(
            "unit_id" in result.stderr or "status must be candidate" in result.stderr
        )

    def test_rejects_invalid_offset_and_unpaired_surrogate_without_traceback(self) -> None:
        candidate = build_candidate()
        candidate["recorded_at"] = "2026-08-13T10:08:05+07:60"
        result = run_converter(candidate, base_closure())
        self.assertEqual(result.returncode, 1)

        raw_closure = (
            '{"mastery_level":"L3",'
            '"evidence_status":"initial_judgment",'
            '"adjudication_evidence_refs":["evidence-openmaic-cp-01"],'
            '"information_gaps":["\\ud800"]}'
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            candidate_path = Path(tmpdir) / "candidate.json"
            closure_path = Path(tmpdir) / "closure.json"
            candidate_path.write_text(
                json.dumps(build_candidate(), ensure_ascii=False), encoding="utf-8"
            )
            closure_path.write_text(raw_closure, encoding="utf-8")
            result = subprocess.run(
                [
                    sys.executable,
                    str(CONVERTER),
                    "--course",
                    str(COURSE_EXAMPLE),
                    "--candidate",
                    str(candidate_path),
                    "--kernel-closure",
                    str(closure_path),
                ],
                cwd=ROOT,
                text=True,
                capture_output=True,
                check=False,
            )
        self.assertEqual(result.returncode, 1)
        self.assertNotIn("Traceback", result.stderr)

    def test_cli_stdout_is_utf8_even_in_ascii_environment(self) -> None:
        env = dict(__import__("os").environ)
        env["PYTHONIOENCODING"] = "ascii"
        result = subprocess.run(
            [
                sys.executable,
                str(CONVERTER),
                "--course",
                str(COURSE_EXAMPLE),
                "--candidate",
                str(ROOT / "examples" / "openmaic-candidate.example.json"),
                "--kernel-closure",
                str(ROOT / "examples" / "openmaic-kernel-closure.example.json"),
            ],
            cwd=ROOT,
            capture_output=True,
            check=False,
            env=env,
        )
        self.assertEqual(result.returncode, 0, msg=result.stderr.decode("utf-8"))
        json.loads(result.stdout.decode("utf-8"))

    def test_rejects_duplicate_json_keys(self) -> None:
        candidate = build_candidate()
        rendered = json.dumps(candidate, ensure_ascii=False)
        rendered = rendered.replace(
            '"status": "candidate"',
            '"status": "draft", "status": "candidate"',
            1,
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            candidate_path = Path(tmpdir) / "candidate.json"
            closure_path = Path(tmpdir) / "closure.json"
            candidate_path.write_text(rendered, encoding="utf-8")
            closure_path.write_text(
                json.dumps(base_closure(), ensure_ascii=False), encoding="utf-8"
            )
            result = subprocess.run(
                [
                    sys.executable,
                    str(CONVERTER),
                    "--course",
                    str(COURSE_EXAMPLE),
                    "--candidate",
                    str(candidate_path),
                    "--kernel-closure",
                    str(closure_path),
                ],
                cwd=ROOT,
                text=True,
                capture_output=True,
                check=False,
            )
        self.assertEqual(result.returncode, 1)
        self.assertIn("duplicate JSON object key", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_independent_checkpoint_cannot_claim_hints(self) -> None:
        candidate = build_candidate()
        candidate["mastery_check"][1]["hint_count"] = 1
        self.assertTrue(candidate["mastery_check"][1]["independent"])
        result = run_converter(candidate, base_closure())
        self.assertEqual(result.returncode, 1)
        self.assertIn("independent=true requires hint_count=0", result.stderr)

    def test_l4_requires_and_accepts_linked_component_23_transfer_evidence(self) -> None:
        candidate = build_candidate()
        transfer = {
            "evidence_id": "evidence-component23-transfer-001",
            "event_type": "observation",
            "evidence_kind": "transfer_test",
            "content": "孩子独立完成变式题并说明迁移点。",
            "occurred_at": "2026-08-13T10:07:30+08:00",
            "recorded_at": "2026-08-13T10:07:32+08:00",
            "status": "candidate",
            "data_quality": {"status": "complete", "issues": []},
            "source_refs": ["component23:transfer:001"],
            "supersedes_id": None,
        }
        wrapper = supplemental_wrapper(candidate, transfer, "transfer")
        wrapper["observation_id"] = "observation-component23-transfer-001"
        closure = {
            "mastery_level": "L4",
            "evidence_status": "initial_judgment",
            "adjudication_evidence_refs": [
                "evidence-openmaic-cp-01",
                "evidence-component23-transfer-001",
            ],
            "supplemental_evidence": [wrapper],
            "information_gaps": [],
        }
        result = run_converter(candidate, closure)
        self.assertEqual(result.returncode, 0, msg=result.stderr)
        converted = json.loads(result.stdout)
        self.assertEqual(converted["mastery_level"], "L4")
        self.assertEqual(
            converted["evidence_events"][-1]["context"]["evidence_dimension"],
            "transfer",
        )

    def test_l3_accepts_linked_component_23_explanation_evidence(self) -> None:
        candidate = build_candidate()
        explanation = {
            "evidence_id": "evidence-component23-explanation-001",
            "event_type": "observation",
            "evidence_kind": "minimal_quiz",
            "content": "孩子独立解释了分母不变的理由。",
            "occurred_at": "2026-08-13T10:07:30+08:00",
            "recorded_at": "2026-08-13T10:07:32+08:00",
            "status": "candidate",
            "data_quality": {"status": "complete", "issues": []},
            "source_refs": ["component23:explanation:001"],
            "supersedes_id": None,
        }
        wrapper = supplemental_wrapper(candidate, explanation, "explanation")
        wrapper["observation_id"] = "observation-component23-explanation-001"
        closure = {
            "mastery_level": "L3",
            "evidence_status": "initial_judgment",
            "adjudication_evidence_refs": [explanation["evidence_id"]],
            "supplemental_evidence": [wrapper],
        }

        result = run_converter(candidate, closure)

        self.assertEqual(result.returncode, 0, msg=result.stderr)
        self.assertEqual(json.loads(result.stdout)["mastery_level"], "L3")

    def test_unverified_evidence_cannot_support_repeated_or_confirmed_status(self) -> None:
        candidate = build_candidate()
        wrappers = []
        evidence_refs = []
        for ordinal in (1, 2):
            evidence_id = f"evidence-component23-unverified-{ordinal:03d}"
            event = {
                "evidence_id": evidence_id,
                "event_type": "observation",
                "evidence_kind": "minimal_quiz",
                "content": "来源尚未核验的作答。",
                "occurred_at": f"2026-08-13T10:0{7 + ordinal}:00+08:00",
                "recorded_at": f"2026-08-13T10:0{7 + ordinal}:01+08:00",
                "status": "candidate",
                "data_quality": {"status": "unverified", "issues": ["来源未核验"]},
                "source_refs": [f"component23:unverified:{ordinal:03d}"],
                "supersedes_id": None,
            }
            wrapper = supplemental_wrapper(candidate, event, "answer")
            wrapper["observation_id"] = (
                f"observation-component23-unverified-{ordinal:03d}"
            )
            wrappers.append(wrapper)
            evidence_refs.append(evidence_id)

        for evidence_status in ("repeated_validation", "confirmed"):
            with self.subTest(evidence_status=evidence_status):
                closure = {
                    "mastery_level": "L2",
                    "evidence_status": evidence_status,
                    "adjudication_evidence_refs": evidence_refs,
                    "supplemental_evidence": wrappers,
                }
                result = run_converter(candidate, closure)
                self.assertEqual(result.returncode, 1)
                self.assertIn("substantive", result.stderr)

    def test_pure_function_is_package_importable_and_does_not_mutate_inputs(self) -> None:
        from scripts.convert_openmaic_candidate import convert_openmaic_candidate

        candidate = build_candidate()
        closure = base_closure()
        course = json.loads(COURSE_EXAMPLE.read_text(encoding="utf-8"))
        before = copy.deepcopy((candidate, closure, course))
        converted = convert_openmaic_candidate(candidate, closure, course)
        self.assertEqual((candidate, closure, course), before)
        self.assertEqual(converted["status"], "candidate")

    def test_cli_output_path_contains_only_canonical_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            output = Path(tmpdir) / "learning-unit-result.json"
            result = subprocess.run(
                [
                    sys.executable,
                    str(CONVERTER),
                    "--course",
                    str(COURSE_EXAMPLE),
                    "--candidate",
                    str(ROOT / "examples" / "openmaic-candidate.example.json"),
                    "--kernel-closure",
                    str(ROOT / "examples" / "openmaic-kernel-closure.example.json"),
                    "--output",
                    str(output),
                ],
                cwd=ROOT,
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(result.returncode, 0, msg=result.stderr)
            self.assertEqual(result.stdout, "")
            actual = json.loads(output.read_text(encoding="utf-8"))
        self.assertEqual(actual["schema_name"], "learning-unit-result")
        self.assertEqual(actual["status"], "candidate")


if __name__ == "__main__":
    unittest.main()
