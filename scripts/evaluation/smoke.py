"""Public task and evaluator-only checks for the built-in synthetic fixture."""

VERSION = "smoke-v1"
ROLES = ("explorer",)
PROMPT = """Run this synthetic delegation task using only the collaboration
tools. The child should work from the supplied facts alone. Spawn exactly one subagent using the
explicit GAA custom agent type explorer. Give it these facts: the synthetic
checkout has inventory:available, reporting:paused, calendar:available.
Ask it to identify the paused component from these supplied facts, without
using any other tools itself, and to return only the component name in
lowercase with no punctuation. Wait for its result. Return only the component
name in lowercase, with no punctuation. Do not solve it yourself."""

def grade(answer, agents):
    return {"paused_component": answer.strip() == "reporting",
            "explorer_result": agents.get("explorer", "").strip() == "reporting"}
