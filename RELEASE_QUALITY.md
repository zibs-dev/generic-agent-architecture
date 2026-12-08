# Release quality gate

## PR quality gates

Every PR requires deterministic framework validation. Classification applies the union of affected categories. Agent-facing documentation is behavioral. Unknown paths require behavioral and framework checks.

| Category | Additional evidence |
|---|---|
| Behavioral | Run the affected agent evaluations and compare against an immutable baseline. Require passing mandatory checks and evidence for the declared improvement. |
| Efficiency | Compare measured metrics against the baseline. Require the declared improvement and preserve mandatory quality checks. |
| Framework | Exercise migration and compatibility coverage when installation, upgrade, reconciliation, or managed integration paths change. |
| Documentation | Validate the change with the deterministic framework checks. Purely non-behavioral documentation, including the contributor guide at `docs/CI_QUALITY_GATES.md`, requires no Codex evaluation. |

Trusted CI verifies signed evidence submitted by the local ChatGPT-backed evaluator. It binds evidence to the exact PR head and base, pinned baseline, policy, runtime and model configuration. Missing, stale, incompatible or insufficient evidence blocks the applicable gate. Review the [configuration and qualification workflow](docs/CI_QUALITY_GATES.md).

Before tagging, run `python3 -m unittest discover -s tests -v`. Exercise clean init, upgrade, rollback, adoption, malformed payload and collisions. Preserve baseline roles, lifecycle, independent verification, domain overlays and model policy unless the release explicitly changes them. Installation checks verify structure and known integration advisories. Review the project's selected roles, role authority and mandatory gates before live evaluation.

Run `git diff --cached --check` on staged release changes. For a vendor import, document any retained upstream whitespace findings and also run the staged check excluding the unchanged upstream material. Check local changes to the vendor bundle for whitespace separately.

Check that `VERSION`, the planned tag, and the release heading in `CHANGELOG.md` agree. Remove any draft or unreleased marker from that heading before tagging.

Review the bundled Impeccable changes against the previous tag. For imports, also compare against the upstream revision named in `INSTALLATION.json`. Verify that `INSTALLATION.json` names every locally modified reference, including carried-forward changes, and that the upstream pin, license, and notices remain accurate.

## Paired Codex evaluation

1. **Set up the comparison.** Install the previous release and candidate in disposable copies of the same project revision. Reconcile ambiguous project instructions identically in both. Keep prompts, dependencies, fixtures, account, permissions and required checks fixed. Record the client version, configured models and observed launches. Test release model pins as shipped.
2. **Freeze tasks and scoring before running.** Use the same prompts and expected evidence for each pair. Include an ambiguous requirement that needs clarification, a plan with a traceability gap, a seeded security defect for independent review, an acceptance gap for goal-backward verification, and a representative project slice with deterministic checks. Scenarios can share a task when each outcome is independently observable. Keep expected answers and hidden checks with the evaluator.
3. **Run fresh sessions.** Reset to the starting snapshot for every run. Alternate which version goes first by task. Use the same operator replies and intervention criteria. Score outputs against the frozen rubric without version labels where practical.
4. **Apply the quality gate first.** Record each mandatory gate, acceptance criteria passed, expected defects caught or missed, unexpected regressions, scope violations, and actual independent role launches. A candidate must preserve mandatory gates and have no critical regression. Keep failed, blocked and timed-out runs in the report. Model substitutions and missing telemetry must be explicit.

Keep evidence once in release notes. Record versions, starting revision, launch evidence, gate and rubric results, retries, and available time and usage. Run the pilot in Sprint Poker before broad promotion. If live evaluation is unavailable, mark the candidate unqualified for general rollout. Repeat project-specific smoke checks when changes affect that project's runtime or configuration.

## Deferred efficiency benchmarking

Revisit comparative efficiency claims when an automated runner can launch fresh sessions, capture metrics and score the agreed rubric without requiring a manual reviewer. Use the paired fixtures above. Choose a primary metric and minimum worthwhile improvement before running. Repeat representative tasks in reversed order. Report completion counts and paired differences in elapsed time to verified handoff, retries, repeated checks and available usage for runs meeting the same quality bar. Use matched model pins in a second comparison if isolating workflow effects from model changes. Until then, leave efficiency gains unclaimed.

## Automated stable release qualification target

When automated qualification is in place, every stable release must have passing automated evidence tied to the exact candidate revision. Require results for mandatory quality gates, supported consumer compatibility, and the intended improvement against the baseline. Declare the expected improvement and its acceptance threshold before evaluation. Block stable qualification on missing evidence or a failed criterion. The gate above governs releases while this capability is being developed. The [development plan](docs/DEVELOPMENT_PLAN.md) tracks its delivery.
