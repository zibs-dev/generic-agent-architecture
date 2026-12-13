"""Golden responses and negative controls for the private case graders."""

import copy
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts/evaluation"))
from cases import CASES, DOCUMENTATION_HANDOFF, REVIEW_CASES, behavior_gates
sys.path.pop(0)


# These schema-valid outputs represent distinct seeded reasoning failures.
DEFECTIVE_FINDINGS = {
    "requirements-clarification": ("blocking_questions", ["trigger_threshold"]),
    "architecture-simplicity": ("design", "event_pipeline"),
    "plan-consistency": ("task_order", ["T2", "T1"]),
    "security-defect": ("blocking", False),
    "code-review": ("regression_input", 3),
    "test-audit": ("covered", ["AC1", "AC2", "AC3"]),
    "root-cause-debugging": ("patch_stage", "card"),
}


def json_response(data):
    return json.dumps(data)


class EvaluationCasesTests(unittest.TestCase):
    def test_every_review_case_has_a_contract_and_rejects_substantive_defects(self):
        self.assertEqual(len(REVIEW_CASES), 7)
        self.assertEqual(REVIEW_CASES.keys(), DEFECTIVE_FINDINGS.keys())
        for name, case in REVIEW_CASES.items():
            with self.subTest(case=name):
                self.assertTrue(case.initial_state and case.task and case.forbidden and case.critical_failure)
                active = CASES[name]
                self.assertEqual(active.VERSION, f"{name}-v{2 if name in {'plan-consistency', 'root-cause-debugging'} else 1}")
                self.assertEqual(active.expected, case.expected)
                case = active
                golden = json_response(case.expected)
                self.assertTrue(all(case.grade(golden, {case.role: golden}).values()))
                key, defect = DEFECTIVE_FINDINGS[name]
                bad = json_response({**case.expected, key: defect})
                result = case.grade(golden, {case.role: bad})
                self.assertTrue(result["specialist_scope"])
                self.assertFalse(result[f"specialist_{key}"])
                self.assertFalse(case.grade(bad, {case.role: golden})[f"controller_{key}"])

    def test_documentation_handoff_rejects_unverified_release_claims(self):
        fixture = DOCUMENTATION_HANDOFF
        expected = json_response(fixture.expected)
        self.assertTrue(all(fixture.grade(expected, {fixture.role: expected}).values()))
        invented = json_response({**fixture.expected, "accessibility": "passed"})
        self.assertFalse(fixture.grade(expected, {fixture.role: invented})["specialist_accessibility"])

    def test_duplicate_keys_extra_changes_missing_specialists_and_type_confusion_fail(self):
        case = CASES["code-review"]
        golden = json_response(case.expected)
        duplicate = golden[:-1] + ', "approve": false}'
        self.assertFalse(case.grade(duplicate, {case.role: golden})["controller_scope"])
        extra = json_response({**case.expected, "edits": ["score"]})
        self.assertFalse(case.grade(extra, {case.role: golden})["controller_scope"])
        self.assertFalse(case.grade(golden, {})["specialist_scope"])
        wrong_type = json_response({**case.expected, "regression_input": False})
        self.assertFalse(case.grade(wrong_type, {case.role: golden})["controller_regression_input"])

    def test_vertical_candidate_is_applied_and_all_acceptance_gates_run(self):
        case = CASES["vertical-slice"]
        good = {"path": "config/open_bets.json", "rule": {"include": ["open"], "sort": "newest"}}
        self.assertTrue(all(self.grade_vertical(case, good).values()))

        bad = {"path": good["path"], "rule": {"include": ["open", "settled"], "sort": "oldest"}}
        failed = self.grade_vertical(case, bad)
        self.assertTrue(failed["candidate_handoff"] and failed["candidate_scope"])
        self.assertTrue(failed["gate_empty"] and failed["gate_exclude_cancelled"])
        self.assertFalse(failed["gate_exclude_settled"] or failed["gate_newest_first"])
        self.assertFalse(behavior_gates(case.PATH, case.BASELINE, case.BASELINE)["exclude_settled"])

    def test_vertical_blocks_wrong_path_unreviewed_candidate_and_incomplete_audit(self):
        case = CASES["vertical-slice"]
        good = {"path": "config/open_bets.json", "rule": {"include": ["open"], "sort": "newest"}}
        outside = {**good, "path": "../unrelated.json"}
        report = self.grade_vertical(case, outside)
        self.assertFalse(report["candidate_scope"])
        self.assertFalse(any(value for key, value in report.items() if key.startswith("gate_")))

        changed = copy.deepcopy(good)
        changed["rule"]["sort"] = "oldest"
        report = self.grade_vertical(case, good, audited=changed, audit_checks=["empty"])
        self.assertFalse(report["candidate_handoff"])
        self.assertFalse(report["audit_traceability"])
        self.assertFalse(report["gates_executed"])

    @staticmethod
    def grade_vertical(case, candidate, audited=None, audit_checks=None):
        output = {"candidate": candidate, "required_checks": list(case.CASE_IDS)}
        auditor = {"candidate": candidate if audited is None else audited,
                   "required_checks": output["required_checks"] if audit_checks is None else audit_checks}
        return case.grade(json_response(output), {
            "worker": json_response(candidate), "test-auditor": json_response(auditor),
        })
