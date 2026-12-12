# Project progress

## Slice 010 — Token usage investigation and optimisation

The optional benchmark opened 26 fresh sessions across three workloads on macOS with Codex CLI 0.174.0 and local ChatGPT authentication. All acceptance assertions passed. The baseline was `bf0dfea135afaf020b26063f5e9f3e4c61abeed6`. Both final batches used the same working-tree projection. The controller used GPT-6.1 Sol at medium effort except for the low-effort diagnostic. Worker and auditor pins were held fixed. [Ordered runs, projection hashes, full metrics and child usage](evidence/010-token-benchmark.json)

| Final matched workload | Runs | Input | Cached input | Uncached input | Output | Reasoning | Seconds | Tool calls | Child agents | Acceptance |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Native lookup | 2 | 10,036 | 5,696 | 4,340 | 6 | 0 | 5.93 | 0 | 0 | Pass |
| GAA lookup before | 2 | 11,414 | 6,144 | 5,270 | 6 | 0 | 7.84 | 0 | 0 | Pass |
| GAA lookup after | 2 | 11,365.5 | 3,072 | 8,293.5 | 6 | 0 | 6.50 | 0 | 0 | Pass |
| Single agent before | 2 | 11,503.5 | 4,608 | 6,895.5 | 31 | 5 | 5.23 | 0 | 0 | Pass |
| Single agent after | 2 | 11,441 | 6,144 | 5,297 | 25 | 0 | 4.78 | 0 | 0 | Pass |
| Single agent, low effort | 1 | 11,508 | 0 | 11,508 | 42 | 15 | 4.67 | 0 | 0 | Pass |
| Audited slice before | 1 | 60,077 | 56,704 | 3,373 | 413 | 0 | 24.09 | 8 | 2 | Pass |
| Audited slice after | 1 | 59,967 | 38,400 | 21,567 | 485 | 0 | 22.70 | 8 | 2 | Pass |

Token columns show mean controller usage for repeated runs. Tool calls cover the observed threads. Time is the exec turn wall time, excluding preflight and grading. Native Codex used the same evaluator settings and prompt without GAA files. GAA added 1,378 mean input tokens to that lookup before optimisation. The final candidate used 45–52 fewer input tokens in matched lookups and 59–66 fewer in single-agent implementations. In the audited slice, controller input fell by 110, worker input by 24 and auditor input by 16. The audited candidate used 18,194 more uncached controller tokens and produced 72 more controller output tokens. The single audited pair cannot establish a typical latency or total usage improvement.

- **Context and scope.** The 17 role files repeated a 515-byte preamble and asked children to read routing despite forbidding further delegation. Removed that read and shortened shared instructions while keeping stop, scope, reporting and authority safeguards. Total role instruction text fell from 13,112 to 10,647 bytes. The new-project `AGENTS.md` seed fell from 1,356 to 990 bytes by pointing to the canonical map and shared workflow. The workflow directs the controller to avoid an extra handoff on bounded work when no gate requires one, and to link only relevant references and existing evidence. Existing project authorities and gates are preserved.
- **Other context sources.** The installed projection contains unchanged descriptions for 17 roles and metadata for five skills. The skill files total 2,567 bytes, and the sample MMMS and Sprint Poker authority files are 8,214 and 6,350 bytes respectively. These are source sizes. The inline fixtures bypass on-demand documentation reads and keep tool settings fixed across each comparison, so the benchmark cannot assign the native overhead to individual tool schemas or quantify document-reading savings.
- **Caching and routing.** Fresh sessions showed 0 to 94% controller input cache reuse across workloads. The role-only trial was approximately flat on raw input and varied with cache warmth. The two low-effort observations both passed, with 0 and 15 reasoning tokens at 21.88 and 4.67 seconds. Medium observations also reached zero reasoning tokens. Direct work used no tools or children, while each audited run used eight tool calls and two child agents. This is the observed cost of the different workload and verification topology. It does not justify removing independent review or changing pins.
- **Verification and follow-up.** `python3 -m unittest discover -s tests -v` and the Python 3.11 CI runner each passed 58 tests, including consumer migrations and rollback. Independent review confirmed project-owned authority, specialist instructions, models and gates are preserved. An initial command used an incorrect baseline SHA and made no live calls. The benchmark was rerun with the verified SHA. Remaining work includes measuring document reads and tool schema contribution in a representative consumer workspace, repeating matched runs across cache conditions, and broader routing experiments in Slice 011.

## Slice 012 — GAA simplification and developer experience

- One required **GAA CI** result gates merges. The matrix and verdict were exercised locally using the workflow's shell commands. Successful test runs passed without Codex. Failing, skipped, missing and prematurely terminated suites, an incorrect SHA, and failed or skipped matrix results blocked validation. Parsed the workflow YAML and validated the Bash steps.
- Disposable Git repositories and a simulated GitHub release store verified publication at the exact tested commit, no publication for unchanged versions, idempotent and concurrent runs, tag conflict handling, and recovery after tag creation or a lost release response. Invalid versions, mismatched changelogs and symlink version metadata failed validation. Existing tags retained their original references.
- Both `python3 -m unittest discover -s tests -v` and the Python 3.11 CI runner passed 55 tests, including nine release regressions. The retained fresh-install, MMMS migration/rollback and Sprint Poker adoption/upgrade tests exercised consumer compatibility and project-owned gates. Vendor install and upgrade checks verified the bundled license, notices and provenance record.
- Optional Codex CLI 0.174.0 smoke installed `v1.2.20` and passed all three assertions using the local ChatGPT login. It observed one `explorer` invocation, two tool calls and 2,815 uncached input tokens. The first attempt failed to start the nested read-only sandbox. The approved rerun let the CLI start its own sandbox and passed. Offline evaluation and comparison tests also passed.
- CI, qualification and release implementation fell from 1,763 to 237 lines across three workflows and three gate/pilot scripts replaced by one workflow and two small scripts. Removed `quality-gate.yml`, `release.yml`, `quality_gate.py`, `release_gate.py`, `consumer_pilot.py`, their two test modules and the obsolete signed qualification runbook. Independent plan, test and release reviews confirmed the final missing-suite, symlink and concurrent release fixes.
- Hosted Actions, ruleset enforcement and GitHub Release creation remain unverified. `VERSION` stays at `1.3.0` for the cutover. The [release runbook](RELEASING.md#transition-from-signed-qualification) gives the one-time setup. No remote settings or Git refs were changed.

## Slices 006–008 historical closeout

- The former signed PR gate, pinned policy branch, release qualification and pilot were verified with local deterministic tests, including 74 tests in a disposable integrated copy. The exact Slice 008 branch passed 67. Disposable tags verified create-only behavior. Hosted qualification and publication were never exercised.
- The original live PR run hit the usage limit and failed two plan-consistency assertions. A later comparison against `d6e29f6` passed 14 of 16 slots and timed out twice. Separate live reruns passed both outstanding slots. The complete comparison remained insufficient, and the diagnostic matrix was kept unsigned. [Historical consumer pilot evidence](evidence/008-consumer-pilot.json)

## Slice 005 closeout

- The [comparison command](TEST_STRATEGY.md#baseline-and-candidate-comparison) pins the stable tag and candidate to full commit IDs. It runs the same trusted fixture, grader and policy against disposable Git projections and reports quality, efficiency and the predeclared improvement. Critical failures and missing evidence block qualification.
- All 44 framework tests passed. Offline controls verified threshold and verdict precedence, incomplete and unsupported evidence, security and scope failures, stale or incompatible cache data, moved tags, non-data Git objects, repeated ordering and usage-limit exhaustion. Independent review confirmed the cache identity and critical-failure corrections.
- The [live comparison evidence](evidence/005-baseline-candidate.json) records two requirements-clarification pairs on Codex CLI 0.174.0 using local ChatGPT authentication. The final pair compared stable `v1.2.15` with candidate `ebcb81a`. Both runs invoked `requirements-analyst` and passed all checks. The comparator exited 1 because both quality scores were 100% and the declared one-point improvement was absent. An earlier pair confirmed that the latest stable tag and candidate project to the same evaluated runtime. Neither pair establishes a release qualification.

## Slice 004 closeout

- The [agent evaluation suite](TEST_STRATEGY.md#agent-evaluation-suite) adds eight versioned synthetic MMMS, Sprint Poker and Ayt Bet cases using the existing local Codex harness. Each case declares its initial state, task, forbidden behavior and critical failures. Private graders check actual roles, response scope and acceptance evidence. The vertical case requires exact candidate agreement before running four behavior gates on a disposable configuration.
- All 35 framework tests passed. Offline controls reject a schema-valid defective output for each review case, a configuration that leaks settled rows and reverses ordering, unauthorized paths, artifact drift, and missing audit evidence. Independent review confirmed the final audit assertions and gate boundaries.
- The [live evidence](evidence/004-agent-evaluation-suite.json) records two passing runs on GAA `v1.2.20` with Codex CLI 0.174.0 and local ChatGPT authentication. Clarification invoked `requirements-analyst`. The vertical slice invoked `worker` and `test-auditor` and passed all four executable gates. An initial vertical run failed closed on unverified role selection. The other six cases were verified offline.
- The development plan records Slices 010 and 011. This slice collected controller-turn usage and caching, duration, tool calls and observed invocations for future comparison.

## Slice 003 closeout

- The [local smoke command](TEST_STRATEGY.md#local-codex-smoke-evaluation) installed and verified GAA `v1.2.20` in a disposable workspace. Codex CLI 0.174.0 authenticated with ChatGPT and verified the configured model and read-only sandbox profile.
- The [live JSON report](evidence/003-local-codex-smoke.json) verifies one real `explorer` invocation, two tool calls and passing independent grades for controller and child responses. The evaluated turn took 9.688 seconds. Token metrics cover the controller's exec turn.
- All 30 framework tests passed, with seven covering the harness. Negative checks covered missing and invalid evidence, invalid sandbox or model settings, missing role identity, usage-limit and authentication errors, child aborts, timeouts, concurrent runs and safe failure reporting. Independent review confirmed the terminal-error and abort handling. The live smoke ran on macOS.

## Slice 002 closeout

- Extended the existing profile mechanism's MMMS inputs to carry forward the independent Full-mode plan check and keep the agent capability test aligned with the migrated plan checker. First adoption preserves the project-owned role pool, skills, hooks and Impeccable bundle. The [migration guide](../MIGRATION.md) describes the supported baseline and standard upgrade.
- Framework verification passed all 23 tests, covering MMMS and Sprint Poker adoption, update, rollback and conflicts. The injected MMMS write failure verified that backups and restored originals retain their file permissions. Independent review identified inconsistent descriptions of the Full-mode gate, and the final profile tests cover the corrected workflow and review diagram.
- Disposable MMMS snapshot `7fb9b4c` passed dry run, adoption, standard update, rollback and a workflow conflict that left all files unchanged. Compared bytes and modes for 928 preserved tracked files and verified backups for all 25 changed originals. Both checks in the migrated MMMS capability test passed in Vitest.
- Disposable integrated snapshot `472e758` passed standard update, rollback and strict checks for all 12 project role contracts using local test tags. All 956 project-owned tracked files matched by bytes and mode. MMMS application gates and live Codex launches were outside this installer verification.

## Slice 001 closeout

- The [canonical document map](STRUCTURE.md) links the project requirements, architecture, test strategy, plan and progress. Controller review verified the links, the eight-slice order and the lifecycle against the shared workflow.
- Root `AGENTS.md` governs orchestration. This record retains closeout evidence, and the Slice 001 active plan is closed.
- The working-tree scope check confirmed that Slice 001 touched governance documentation only.
- `python3 -m unittest discover -s tests -v` passed all 22 tests. The whitespace check passed.
