import { readFile } from "node:fs/promises";

import { describe, expect, it } from "vitest";

const projectRoot = new URL("../..", import.meta.url);

describe("GSD-inspired agent capabilities", () => {
  it("configures a read-only, cost-proportionate plan checker", async () => {
    const planChecker = await readFile(
      new URL(".codex/agents/plan-checker.toml", projectRoot),
      "utf8",
    );

    expect(planChecker).toContain('name = "plan_checker"');
    expect(planChecker).toContain('model = "gpt-5.6-luna"');
    expect(planChecker).toContain('model_reasoning_effort = "medium"');
    expect(planChecker).toContain('sandbox_mode = "read-only"');
    expect(planChecker).toContain("acceptance criterion");
  });

  it("documents proportionate planning, verification, gap closure, and specification traceability", async () => {
    const [workflow, orchestration, reviewGates, specification] =
      await Promise.all([
        readFile(
          new URL("docs/agent-system/08-GSD-Inspired-Workflow.md", projectRoot),
          "utf8",
        ),
        readFile(
          new URL("docs/agent-system/01-Orchestration-Rules.md", projectRoot),
          "utf8",
        ),
        readFile(
          new URL("docs/agent-system/03-Review-Gates.md", projectRoot),
          "utf8",
        ),
        readFile(
          new URL(
            "docs/agent-system/09-Spec-Kit-Inspired-Workflow.md",
            projectRoot,
          ),
          "utf8",
        ),
      ]);

    expect(workflow).toContain("### Quick mode");
    expect(workflow).toContain("### Full mode");
    expect(workflow).toContain("Close gaps deliberately");
    expect(workflow).toContain("Do not auto-commit, merge, or deploy.");
    expect(orchestration).toContain("| Plan checker | GPT-5.6 Luna | medium |");
    expect(reviewGates).toContain("## Pre-execution plan check");
    expect(reviewGates).toContain("## Gap closure");
    expect(specification).toContain("## Feature Specification");
    expect(specification).toContain("## Clarify Before Planning");
    expect(specification).toContain("## Converge After Execution");
    expect(specification).toContain("Do not install `specify-cli`");
  });
});
