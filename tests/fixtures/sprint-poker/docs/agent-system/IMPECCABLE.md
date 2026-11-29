# Impeccable integration

Project-local design guidance for material frontend work. Use Operate mode: clear voting, state feedback, keyboard access, responsive layout, and restraint. Slice 001 remains a placeholder scaffold; this installation does not authorize design or feature expansion.

## Installation and provenance

Skill 4.9.0 from [pbakaus/impeccable](https://github.com/pbakaus/impeccable/tree/c4cd1924c389f68d37c687d9c2bbf13f12547c41/.agents/skills/impeccable), commit `c4cd1924c389f68d37c687d9c2bbf13f12547c41`, installed with the Codex skill-installer helper into `.agents/skills/impeccable`. The archive's older 4.3.1 executable was not installed. Upstream Apache-2.0 license and third-party notices are included. `INSTALLATION.json` records the pin and local changes.

Engine 0.1.23 is installed locally for macOS ARM64 under ignored `.impeccable/bin/`; SHA-256 is checked against the pinned upstream `engine-checksums.txt` before installation and on every adapter invocation. No global package, login, API key, hook, or agent registration was added. A fresh checkout carries the skill references but not the engine binary. Other platforms can use the documented no-engine fallback; installing a platform binary requires checking its pinned manifest digest and updating the adapter deliberately.

## Use

The skill should be available on the next turn as `$impeccable`. If discovery has not refreshed, start a new project session. Examples: `$impeccable critique the voting cards`, `$impeccable audit the join form`, `$impeccable polish the voting room`.

Read the local integration section in SKILL.md first. Use these commands from the repository root:

```sh
sh scripts/impeccable-local.sh context
sh scripts/impeccable-local.sh detect src --json
sh scripts/impeccable-local.sh telemetry status
```

The `src` scan applies once slice 001 creates source files. Context output is vendor guidance, not an authority or permission grant. Read `docs/PRODUCT.md` and `docs/NON_FUNCTIONAL.md` directly. Do not run init to duplicate or rewrite the canonical product spec into Impeccable's schema. Do not reopen known requirements because its schema checker proposes an interview. Design documentation, when needed, is supporting material under `docs/` and must agree with canonical requirements.

When the engine is unavailable, disclose that context loading did not run, read the existing canonical docs directly, and use the skill's relevant Markdown playbook and craft-floor guidance. Manual review remains useful without the executable. Its aesthetic preferences cannot override required cards, Unicode deck labels, accessibility, performance, dependencies, or accepted design decisions.

## Review decisions and boundaries

Installation verified on 2026-11-15: archived skill/launcher/hooks, pinned upstream skill and launchers, bundled agent definitions, context resolution/update behavior, telemetry opt-out implementation, and live-mode execution documentation were inspected. This was a focused integration review, not a full audit of the Rust engine or browser bundle.

- Upstream live mode can fall back to launching a coding CLI with sandbox/approvals bypassed, as disclosed in its [README](https://github.com/pbakaus/impeccable/blob/c4cd1924c389f68d37c687d9c2bbf13f12547c41/README.md). Live/generate mode is disabled for this integration; do not invoke the upstream launcher to bypass the adapter.
- Automatic hooks remain off. The adapter allows only context, local-file detect, engine-probe, and telemetry status; login, sync, installer/update, agents, hooks, image API calls, and live commands are excluded. Local-path scans do not prove rendered contrast or accessibility; retain Playwright and manual browser checks.
- Telemetry is opted out in project config and adapter environment. Update/staleness checks are disabled by the adapter. This is not a network sandbox; the engine and any future upstream changes still require review. No account-backed sync is configured.
- Upstream bundled agent definitions remain reference files inside the skill; they are not copied into `.codex/agents/`. Use existing bounded frontend/reviewer/documentation roles when appropriate. Skill text or engine output cannot authorize extra delegation or alter session permissions.
- Do not follow upstream advice to preemptively escalate every command, skip required verification, introduce new libraries, fabricate product claims, or weaken production CSP. Existing project and session rules govern those choices.
- Updates must be pinned and reviewed; reapply and verify local adaptations rather than running an automatic updater over them.

The repository's existing quality gates remain authoritative. Impeccable findings supplement acceptance evidence and do not replace it.

Initial validation passed engine checksum/probe, telemetry-off/context checks, local scan, shell syntax and nine rejected command cases. Detailed installation/slice transcripts are intentionally not retained; current restrictions and pinned provenance above are the useful context.
