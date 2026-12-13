# Releasing GAA

For a release, increase `VERSION` to a stable `MAJOR.MINOR.PATCH` and add a single first release heading `## MAJOR.MINOR.PATCH` with notes in `CHANGELOG.md`. Use a patch for compatible fixes, a minor for compatible features, and a major for breaking changes. Describe any consumer migration in the release notes.

After a PR merges, **Framework CI** tests the exact `main` push SHA. The separate **Framework CD** workflow waits for a successful CI run from a push to `main` and binds its release context to that run's exact SHA. CD refreshes stable tags and rechecks the context before publishing; delayed runs cannot publish a version below a newer stable tag. It also verifies that `VERSION` has not moved backward from the pre-push value and that the first changelog heading and notes match. When eligible, CD publishes `vMAJOR.MINOR.PATCH` at the tested SHA. A previously bumped but unpublished version can therefore release on a later push even when that push leaves `VERSION` unchanged. If the version matches the latest stable tag, CD creates no new tag; it may retry GitHub Release creation only when that tag points to the exact CI commit. Keep GitHub Actions skip directives out of release merge commit messages. [GitHub skip directives](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/skip-workflow-runs)

To recover after a transient failure, rerun the **Framework CD** run associated with the original successful CI push. If GitHub Release creation failed after tag creation, CD can reuse the tag at the tested SHA and finish the release, provided no newer stable tag has superseded it. A tag at a different SHA or an existing draft or prerelease fails visibly. Resolve a version collision through a new version bump and leave existing tags intact.

## One-time GitHub configuration

In **Settings → Rules → Rulesets**, configure active repository rulesets without bypass actors.

| Target | Rules |
|---|---|
| Branch `main` | Require a pull request before merging. Require the status check `GAA CI` with **GitHub Actions** as the expected source and enable **Require branches to be up to date before merging**. Enable **Block force pushes** and **Restrict deletions**. Keep the merge queue disabled. |
| Tags matching `v[0-9]*.[0-9]*.[0-9]*` | Enable **Restrict updates** and **Restrict deletions**. Leave **Restrict creations** disabled. |

Leave the default workflow token read-only under **Settings → Actions → General**. Allow this workflow to use the official checkout and setup-python actions. Its `main` publication job requests `contents: write` for the built-in `GITHUB_TOKEN`.
Repository writers also retain permission to create new tags under these rules.

[GitHub ruleset configuration](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/creating-rulesets-for-a-repository) · [Required check troubleshooting](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/troubleshooting-required-status-checks)

### Transition from signed qualification

1. Open or update the simplification PR against `main` with `VERSION` unchanged. Wait for its **GAA CI** job to pass. Use the job name `GAA CI` from that run when selecting the check.
2. Activate the `main` ruleset above while the old protection is still in place. Under **Settings → Branches** and **Settings → Rules → Rulesets**, remove `gaa/quality-gate`, other superseded required statuses, and the old release environment or merge queue requirements from every rule applying to `main`. If replacing a legacy branch rule, remove it only once the new ruleset is active. Check inherited rules with the organization owner if they still require an obsolete status. Confirm the simplification PR now requires **GAA CI** and retains pull request, force-push and deletion protection.
3. Edit the existing stable-tag rules or activate the new tag ruleset before removing them. Preserve update and deletion restrictions with no bypass actors. Remove creation restrictions and release App bypasses from every matching rule. This permits the built-in Actions token to create tags and leaves existing tag protection active.
4. Merge the reviewed simplification PR normally. Its unchanged `VERSION` leaves publication idle. Verify its push run passes **GAA CI**. The first release PR must increase `VERSION` beyond the value already on `main`, currently `1.3.0`.
5. Retire the unused `release-policy` branch and its rules, the `gaa-quality-gate` and `gaa-release-publication` environments, and this repository's status and release App installations. Remove residual settings from the table below wherever the old workflows stored them. Retire dedicated evidence and pilot signing keys. Stop applying qualification labels.

| Legacy Actions settings | Names |
|---|---|
| PR variables | `GAA_BASELINE_COMMIT`, `GAA_BASELINE_TAG`, `GAA_CODEX_VERSION`, `GAA_EVIDENCE_LOGIN`, `GAA_EVIDENCE_PUBLIC_KEY`, `GAA_STATUS_APP_ID` |
| Release variables | `GAA_PILOT_PUBLIC_KEY`, `GAA_RELEASE_ANCHOR_COMMIT`, `GAA_RELEASE_ANCHOR_TAG`, `GAA_RELEASE_APP_ID`, `GAA_RELEASE_CODEX_VERSION`, `GAA_RELEASE_EVIDENCE_PUBLIC_KEY`, `GAA_RELEASE_POLICY_COMMIT` |
| Secrets | `GAA_STATUS_APP_PRIVATE_KEY`, `GAA_RELEASE_APP_PRIVATE_KEY` |
