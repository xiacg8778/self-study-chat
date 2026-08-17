import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
VALIDATOR = ROOT / "scripts" / "validate_system_contracts.py"
DOCUMENT_VALIDATOR = ROOT / "scripts" / "validate_document_contracts.py"


def run_validator(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(VALIDATOR), "--root", str(ROOT), *args],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )


class P0ContractTests(unittest.TestCase):
    """Regression tests for the four P0 contract failures."""

    def test_current_workspace_contract_is_machine_valid(self) -> None:
        result = run_validator()
        self.assertEqual(
            result.returncode,
            0,
            msg=f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}",
        )
        self.assertIn("P0 contract validation passed", result.stdout)

    def test_active_documents_expose_the_same_p0_contract(self) -> None:
        result = subprocess.run(
            [sys.executable, str(DOCUMENT_VALIDATOR), "--root", str(ROOT)],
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
        self.assertIn("P0 document contract validation passed", result.stdout)

    def test_non_knowledge_assessment_rejects_mastery_level(self) -> None:
        source = ROOT / "examples" / "learning-unit-result.habit.example.json"
        self.assertTrue(source.exists(), "habit example must be shipped")
        payload = json.loads(source.read_text(encoding="utf-8"))
        payload["mastery_level"] = "L3"

        with tempfile.TemporaryDirectory() as tmpdir:
            invalid = Path(tmpdir) / "invalid-habit.json"
            invalid.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
            result = run_validator("--learning-unit", str(invalid))

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("non-knowledge assessment forbids mastery_level", result.stderr)

    def test_non_knowledge_assessment_rejects_evidence_status(self) -> None:
        source = ROOT / "examples" / "learning-unit-result.habit.example.json"
        payload = json.loads(source.read_text(encoding="utf-8"))
        payload["evidence_status"] = "single_observation"

        with tempfile.TemporaryDirectory() as tmpdir:
            invalid = Path(tmpdir) / "invalid-habit-evidence-status.json"
            invalid.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
            result = run_validator("--learning-unit", str(invalid))

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("non-knowledge assessment forbids evidence_status", result.stderr)

    def test_knowledge_assessment_rejects_process_state(self) -> None:
        source = ROOT / "examples" / "learning-unit-result.knowledge.example.json"
        payload = json.loads(source.read_text(encoding="utf-8"))
        payload["process_state"] = {
            "stage": "invalid_mixed_branch",
            "status": "invalid",
            "evidence_refs": [payload["evidence_events"][0]["evidence_id"]],
        }

        with tempfile.TemporaryDirectory() as tmpdir:
            invalid = Path(tmpdir) / "invalid-knowledge-process-state.json"
            invalid.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
            result = run_validator("--learning-unit", str(invalid))

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("knowledge assessment forbids process_state", result.stderr)

    def test_close_sequence_cannot_render_report_before_envelope(self) -> None:
        source = ROOT / "contracts" / "runtime-contract.json"
        self.assertTrue(source.exists(), "runtime contract must be shipped")
        payload = json.loads(source.read_text(encoding="utf-8"))
        payload["close_sequence"] = [
            "collect_evidence",
            "append_evidence",
            "project_snapshot",
            "prepare_analysis_summary",
            "finalize_reports",
            "issue_decision_envelope",
        ]

        with tempfile.TemporaryDirectory() as tmpdir:
            invalid = Path(tmpdir) / "invalid-runtime.json"
            invalid.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
            result = run_validator("--runtime-contract", str(invalid))

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("close_sequence must issue envelope before reports", result.stderr)

    def test_wrong_answer_route_cannot_skip_component_30(self) -> None:
        source = ROOT / "contracts" / "runtime-contract.json"
        self.assertTrue(source.exists(), "runtime contract must be shipped")
        payload = json.loads(source.read_text(encoding="utf-8"))
        payload["routes"]["wrong_answer_analysis"]["mode_a"] = [
            "kernel",
            "component_24",
        ]

        with tempfile.TemporaryDirectory() as tmpdir:
            invalid = Path(tmpdir) / "invalid-runtime.json"
            invalid.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
            result = run_validator("--runtime-contract", str(invalid))

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("mode_a wrong-answer route must pass component_30", result.stderr)

    def test_knowledge_route_cannot_force_unconditional_full_test(self) -> None:
        source = ROOT / "contracts" / "runtime-contract.json"
        payload = json.loads(source.read_text(encoding="utf-8"))
        payload["routes"]["knowledge_completion"] = [
            "kernel",
            "component_23",
            "component_24",
        ]

        with tempfile.TemporaryDirectory() as tmpdir:
            invalid = Path(tmpdir) / "invalid-knowledge-route.json"
            invalid.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
            result = run_validator("--runtime-contract", str(invalid))

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("knowledge_completion route is not canonical", result.stderr)

    def test_structure_test_route_cannot_skip_kernel(self) -> None:
        source = ROOT / "contracts" / "runtime-contract.json"
        payload = json.loads(source.read_text(encoding="utf-8"))
        payload["routes"]["structure_test_request"] = [
            "component_25",
            "component_23",
            "component_24",
        ]

        with tempfile.TemporaryDirectory() as tmpdir:
            invalid = Path(tmpdir) / "invalid-structure-route.json"
            invalid.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
            result = run_validator("--runtime-contract", str(invalid))

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("structure_test_request route is not canonical", result.stderr)

    def test_report_reference_must_match_decision_envelope(self) -> None:
        source = ROOT / "contracts" / "runtime-contract.json"
        payload = json.loads(source.read_text(encoding="utf-8"))
        payload["report_reference"]["must_equal"] = "unit_id"

        with tempfile.TemporaryDirectory() as tmpdir:
            invalid = Path(tmpdir) / "invalid-report-reference.json"
            invalid.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
            result = run_validator("--runtime-contract", str(invalid))

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("reports must reference the finalized decision envelope", result.stderr)


if __name__ == "__main__":
    unittest.main()
