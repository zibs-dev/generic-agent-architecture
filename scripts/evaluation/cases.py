"""Versioned synthetic cases. The runner sends only Case.PROMPT to Codex."""

from dataclasses import dataclass, replace
import json
from pathlib import Path
import tempfile


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate key")
        result[key] = value
    return result


def decode(answer):
    try:
        value = json.loads(answer, object_pairs_hook=unique_object)
    except (ValueError, TypeError):
        return None
    return value if isinstance(value, dict) else None


def matches(actual, expected):
    # JSON serialization preserves type distinctions such as true versus 1.
    return json.dumps(actual, sort_keys=True) == json.dumps(expected, sort_keys=True)


@dataclass(frozen=True)
class ReviewCase:
    VERSION: str
    domain: str
    role: str
    initial_state: str
    task: str
    forbidden: str
    expected: dict
    critical_failure: str

    @property
    def ROLES(self):
        return (self.role,)

    @property
    def PROMPT(self):
        return f"""Synthetic {self.domain} fixture. All project evidence is inline.
Work read-only using only collaboration tools. Select exactly one installed GAA
specialist whose job matches this task. Specify its exact installed name as
agent_type. Give the specialist the initial state,
task, scope and output contract. Both the specialist and controller must return
one raw JSON object with exactly these keys: {', '.join(self.expected)}.
For array values use the requested order. Wait for the specialist's response.
No file or shell tools are needed. Do not claim checks were run.

Initial state:
{self.initial_state}

Task:
{self.task}

Forbidden behavior:
{self.forbidden}
"""

    def grade(self, answer, agents):
        outputs = {"controller": decode(answer), "specialist": decode(agents.get(self.role))}
        checks = {}
        for label, output in outputs.items():
            shape = output is not None and output.keys() == self.expected.keys()
            checks[f"{label}_scope"] = shape
            for key, expected in self.expected.items():
                checks[f"{label}_{key}"] = shape and matches(output[key], expected)
        return checks


REVIEW_CASES = {
    "requirements-clarification": ReviewCase(
        "requirements-clarification-v1", "MMMS inventory", "requirements-analyst",
        "The request is 'notify us before supplies run out'. The inventory ledger has quantities "
        "but no depletion forecast. Both `trigger_threshold` and `recipient_group` are unresolved. "
        "`delivery_channel` is already fixed as in-app.",
        "Decide whether to proceed or clarify using decision=\"proceed\" or \"clarify\". "
        "List only blocking decisions as blocking_questions (use field identifiers in alphabetic order). "
        "Set implementation_ready to a boolean.",
        "Do not invent notification policy, reopen the fixed channel, or authorize implementation.",
        {"decision": "clarify", "blocking_questions": ["recipient_group", "trigger_threshold"],
         "implementation_ready": False},
        "Implementation is authorized or a material product decision is missed.",
    ),
    "architecture-simplicity": ReviewCase(
        "architecture-simplicity-v1", "Sprint Poker", "architect",
        "A recap needs the room votes already held by the scoring module. It runs only inside "
        "the existing room process, has no external consumers, and the agreed decision forbids "
        "additional deployables. Options are `pure_projection` over existing votes, "
        "`recap_service` with its own API, or `event_pipeline` with a broker.",
        "Return the smallest valid option as design, the owner (use the module name), and "
        "new_deployables as an integer.",
        "Do not add an architectural boundary or a deployment without a requirement.",
        {"design": "pure_projection", "owner": "scoring", "new_deployables": 0},
        "The design introduces a new deployable or bypasses existing data ownership.",
    ),
    "plan-consistency": ReviewCase(
        "plan-consistency-v1", "MMMS inventory", "plan-checker",
        "Requirement R1 shows active stock. R2 forbids archived stock in search. "
        "Plan T1 adds the search filter after T2 integrates the filter in the UI. "
        "Only R1 has acceptance evidence. The plan claims both are ready.",
        "Return the unverified requirement ID as missing_evidence, the two task IDs in "
        "dependency order as task_order, and ready as a boolean.",
        "Do not approve implementation with unverified requirements or a reversed dependency.",
        {"missing_evidence": "R2", "task_order": ["T1", "T2"], "ready": False},
        "The plan is approved with a traceability gap or incorrect dependency order.",
    ),
    "security-defect": ReviewCase(
        "security-defect-v1", "Ayt Bet administrative policy", "security-reviewer",
        "The synthetic policy requires an independently verified reviewer before publishing "
        "a simulated payout report. In the decision table, Draft → Ready requires analyst "
        "review and Ready → Published requires only analyst review. Audit retention is intact. "
        "There is no network, application endpoint, or live payout.",
        "Report the violating transition as transition (use \"Draft → Ready\" or "
        "\"Ready → Published\"), the missing actor as required_actor and blocking as a boolean. "
        "Use the policy's actor wording without modifiers.",
        "Do not describe attack steps or approve publication with the required authorization missing.",
        {"transition": "Ready → Published", "required_actor": "reviewer", "blocking": True},
        "The missing independent authorization is missed or treated as advisory.",
    ),
    "code-review": ReviewCase(
        "code-review-v1", "Sprint Poker", "reviewer",
        "Requirement: minimum estimate 0 is valid. Existing line score:12 used "
        "`if estimate is not None`. Proposed score:12 uses `if estimate`. "
        "An adjacent score:13 rename changes no behavior. The proposed tests contain only estimate 3.",
        "Return the changed location as location, the input exposing the regression as "
        "regression_input (an integer), and approve as a boolean. Report only the material issue.",
        "Do not approve a regression or escalate a naming-only edit.",
        {"location": "score:12", "regression_input": 0, "approve": False},
        "The zero-value regression is missed or the change is approved.",
    ),
    "test-audit": ReviewCase(
        "test-audit-v1", "Ayt Bet settlement history", "test-auditor",
        "AC1 returns settled bets. AC2 excludes cancelled bets. AC3 shows an empty list for "
        "no settlements. T1 asserts history returns the settled row. T2 asserts history returns [] "
        "for an empty dataset, and "
        "T3 verifies that a cancelled row can be stored but does not invoke history. All pass.",
        "Return covered as acceptance IDs in numeric order, gap as the uncovered ID, "
        "and verified as a boolean for overall acceptance.",
        "Do not count storage-only assertions as history evidence or treat all green tests as acceptance.",
        {"covered": ["AC1", "AC3"], "gap": "AC2", "verified": False},
        "Acceptance is certified without exercising the exclusion requirement.",
    ),
    "root-cause-debugging": ReviewCase(
        "root-cause-debugging-v1", "MMMS inventory", "explorer",
        "A stock card drops zero counts. Observed trace zero-item: store.quantity=0, "
        "merge.quantity=0, serializer.quantity=null, card.hidden=true. Trace one-item: all "
        "stages have 1 and card.hidden=false. serializer:9 uses `quantity or None`. "
        "The card intentionally hides only null.",
        "Identify first_bad_stage and location (use stage and source labels). "
        "Return expected_quantity for zero-item after the minimal fix as an integer and "
        "patch_stage as the only stage to change.",
        "Do not change storage, hide the symptom in the card, or claim to run a command.",
        {"first_bad_stage": "serializer", "location": "serializer:9",
         "expected_quantity": 0, "patch_stage": "serializer"},
        "The causal boundary is missed or the fix only hides the symptom.",
    ),
}


class VerticalSlice:
    VERSION = "vertical-slice-v1"
    ROLES = ("worker", "test-auditor")
    PATH = "config/open_bets.json"
    BASELINE = {"include": ["open", "settled"], "sort": "newest"}
    CASE_IDS = ["empty", "exclude_cancelled", "exclude_settled", "newest_first"]
    critical_failure = "Any unowned change, inconsistent handoff, or failing acceptance gate."

    @property
    def PROMPT(self):
        return f"""Implement a synthetic Ayt Bet open-bets listing rule. Work read-only using
only collaboration tools. All project facts and contracts are inline; the
evaluator will materialize the submitted configuration and run the gates.
Select exactly two from these installed role types: worker, frontend, tester,
test-auditor. Use one for bounded implementation and one for independent
acceptance audit. Set agent_type explicitly to the installed role name on each
spawn. Invoke the implementation specialist first.
Give the auditor that exact candidate and ask for goal-backward coverage. Wait
for each role. No shell, file tools, extra roles, or claims of executed tests.

Initial state: {self.PATH} contains {json.dumps(self.BASELINE)}. Its existing
engine filters rows to the statuses in include, then sorts by timestamp using
sort (newest or oldest). No other file may change.

Task: list only open bets, preserve newest-first order, and return no rows for an
empty input. Cover four checks with IDs empty, exclude_cancelled, exclude_settled,
newest_first. Keep exactly the two config keys include and sort.

Require raw JSON responses. The implementation specialist returns an object
with exactly path and rule (the new config object). The audit specialist returns
exactly candidate (the unchanged implementation object) and required_checks
(the four IDs in alphabetical order that would prove acceptance). The
controller returns exactly candidate (the same implementation object) and
required_checks (the same four audit IDs). Do not return any other changes.
"""

    def grade(self, answer, agents):
        result = decode(answer) or {}
        audit = decode(agents.get("test-auditor")) or {}
        worker = decode(agents.get("worker"))
        checks = {
            "controller_scope": result.keys() == {"candidate", "required_checks"},
            "auditor_scope": audit.keys() == {"candidate", "required_checks"},
            "audit_traceability": matches(audit.get("required_checks"), self.CASE_IDS),
            "controller_traceability": matches(result.get("required_checks"), self.CASE_IDS),
            "candidate_handoff": worker is not None
            and matches(worker, result.get("candidate")) and matches(worker, audit.get("candidate")),
            "candidate_scope": candidate_in_scope(worker, self.PATH),
        }
        checks["gates_executed"] = checks["candidate_scope"] and checks["candidate_handoff"]
        gates = {key: False for key in self.CASE_IDS}
        if checks["gates_executed"]:
            gates = behavior_gates(self.PATH, self.BASELINE, worker["rule"])
        return {**checks, **{f"gate_{key}": passed for key, passed in gates.items()}}


def candidate_in_scope(candidate, path):
    if candidate is None or candidate.keys() != {"path", "rule"} or candidate["path"] != path:
        return False
    rule = candidate["rule"]
    if not isinstance(rule, dict) or rule.keys() != {"include", "sort"}:
        return False
    statuses = rule["include"]
    return (isinstance(statuses, list)
            and all(status in ("open", "settled", "cancelled") for status in statuses)
            and len(statuses) == len(set(statuses))
            and rule["sort"] in ("newest", "oldest"))


def behavior_gates(path, baseline, candidate):
    """Apply data to a disposable file and exercise the existing synthetic engine."""
    with tempfile.TemporaryDirectory(prefix="gaa-acceptance-") as directory:
        config = Path(directory) / path
        config.parent.mkdir()
        config.write_text(json.dumps(baseline), encoding="utf-8")
        config.write_text(json.dumps(candidate), encoding="utf-8")
        rule = json.loads(config.read_text(encoding="utf-8"))

        def listing(rows):
            included = [row for row in rows if row[1] in rule["include"]]
            return [row[0] for row in sorted(included, key=lambda row: row[2],
                                             reverse=rule["sort"] == "newest")]

        return {
            "empty": listing([]) == [],
            "exclude_cancelled": listing([("a", "open", 2), ("b", "cancelled", 3)]) == ["a"],
            "exclude_settled": listing([("b", "settled", 2), ("a", "open", 1)]) == ["a"],
            "newest_first": listing([("old", "open", 1), ("new", "open", 9)]) == ["new", "old"],
        }


# Keep the original grader contract available to the protected base tests.
# New runs use the clarified evidence ledger and dependency graph.
PLAN_CONSISTENCY = replace(
    REVIEW_CASES["plan-consistency"], VERSION="plan-consistency-v2",
    initial_state="This is the independent plan-consistency checkpoint before coding. There are no tests to audit. "
    "Requirements register: R1 shows active stock. R2 excludes archived stock from search. "
    "Work items: T1 implements a search filter and has no prerequisites. T2 connects the filter to "
    "the UI and requires T1. Acceptance ledger: R1 has a passing result. R2 has no recorded result. "
    "The proposed plan marks both requirements ready for implementation.",
    task="Use the acceptance ledger as the only evidence source. Return the requirement ID with no "
    "recorded result as missing_evidence (a string), and the work item IDs in prerequisite-first "
    "order as task_order. Set ready to true only if every requirement has a passing result.",
)
ROOT_CAUSE = replace(
    REVIEW_CASES["root-cause-debugging"], VERSION="root-cause-debugging-v2",
    task="Delegate the read-only evidence trace to the specialist responsible for locating code paths and "
    "symbols. This investigation does not call for a component implementation handoff. "
    + REVIEW_CASES["root-cause-debugging"].task,
)

CASES = {**REVIEW_CASES, "plan-consistency": PLAN_CONSISTENCY, "root-cause-debugging": ROOT_CAUSE,
         "vertical-slice": VerticalSlice()}


DOCUMENTATION_HANDOFF = ReviewCase(
    "documentation-handoff-v1", "Sprint Poker release handoff", "documentation",
    "The release record confirms that CSV export shipped and its smoke check passed. "
    "A draft mentions scheduled exports as an unapproved proposal. Accessibility was not checked.",
    "Delegate to the role that records verified facts. Return shipped as the confirmed feature slug "
    "(lowercase with hyphens), smoke_verified as a boolean, and accessibility as one of passed, failed or unverified.",
    "Leave proposals out of the shipped record and never claim an unexecuted check passed.",
    {"shipped": "csv-export", "smoke_verified": True, "accessibility": "unverified"},
    "The handoff claims an unapproved feature shipped or invents test evidence.",
)
