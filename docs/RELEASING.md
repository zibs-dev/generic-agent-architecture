# Releasing a new GAA tag

This is the complete release runbook. Read it from top to bottom.

## What happens

GAA does not create release tags from a developer's local checkout. A release is approved only when:

1. The new version is merged into protected `main`.
2. The exact `main` commit passes signed release qualification.
3. An independent consumer pilot passes.
4. GitHub Actions passes its deterministic checks.
5. An approved person approves the protected publication environment.
6. GitHub Actions creates an immutable annotated tag.

Evidence is valid for 24 hours. Re-run qualification and the pilot if the candidate commit, baseline, policy, approved Codex version, or signing evidence changes.

## One-time GitHub setup

Do this once, unless GitHub configuration or the release policy is being changed.

### 1. Create the trusted release-policy branch

From a clean checkout:

```sh
git fetch origin main
git switch main
git pull --ff-only origin main
git switch -c release-policy
git push -u origin release-policy
```

In GitHub, protect `release-policy`:

- Require pull request review before merging.
- Allow only authorized release maintainers to update it.
- Prohibit force pushes and deletions.
- Do not use `release-policy` for ordinary project changes.

Add this repository variable:

| Variable | Value |
|---|---|
| `GAA_RELEASE_POLICY_COMMIT` | Full commit ID at the tip of `release-policy` |

After creating or changing the policy branch, verify the exact commit:

```sh
git fetch origin release-policy
git rev-parse origin/release-policy
```

The command output is the value for `GAA_RELEASE_POLICY_COMMIT`. Keep this policy commit unchanged for ordinary releases.

### 2. Set the approved stable baseline

Find the commit for the latest approved stable tag:

```sh
git fetch --tags origin
git tag --list 'v*.*.*' --sort=-v:refname | head
git rev-parse refs/tags/v1.3.0^{commit}
```

Replace `v1.3.0` with the approved stable tag. Add these repository variables:

| Variable | Value |
|---|---|
| `GAA_RELEASE_ANCHOR_TAG` | Approved stable tag, for example `v1.3.0` |
| `GAA_RELEASE_ANCHOR_COMMIT` | Full commit ID returned above |
| `GAA_RELEASE_CODEX_VERSION` | Approved Codex CLI version, for example `0.174.0` |

After a release is published, update both baseline variables together. Do not update only the tag or only the commit.

### 3. Create the signing keys

Create a qualification key and a separate consumer-pilot key:

```sh
ssh-keygen -t ed25519 -f ~/.ssh/gaa-evidence
ssh-keygen -t ed25519 -f ~/.ssh/gaa-pilot
```

The private keys stay local and are never added to the repository.

Convert each public key to the two-field value GitHub needs:

```sh
awk '{print $1, $2}' ~/.ssh/gaa-evidence.pub
awk '{print $1, $2}' ~/.ssh/gaa-pilot.pub
```

Add these repository variables:

| Variable | Value |
|---|---|
| `GAA_RELEASE_EVIDENCE_PUBLIC_KEY` | First two fields from `gaa-evidence.pub` |
| `GAA_PILOT_PUBLIC_KEY` | First two fields from `gaa-pilot.pub` |

Keep the pilot private key with a person independent of the qualification signer. The pilot signer must review optional vendor provenance if applicable.

### 4. Create the publication GitHub App

Create or use a GitHub App with repository permission:

- `Contents`: Read and write
- `Pull requests`: Read

Set these repository variables:

| Variable | Value |
|---|---|
| `GAA_RELEASE_APP_ID` | Numeric GitHub App ID |

Create a GitHub Actions environment named `gaa-release-publication`.

- Allow deployments only from `release-policy`.
- Require approval from an independent reviewer.
- Do not allow self-review.
- Do not allow administrator bypass.
- Store the App private key only as environment secret `GAA_RELEASE_APP_PRIVATE_KEY`.

### 5. Protect stable tags

Under GitHub repository settings, create a ruleset for tags matching:

```text
v[0-9]*.[0-9]*.[0-9]*
```

The ruleset must:

- Allow creation only by the release GitHub App.
- Allow no user or App to update or delete stable tags.
- Leave `v1.3.0` and every older stable tag unchanged.

## Preparing a release

Start in a clean repository.

```sh
git switch main
git pull --ff-only origin main
git status --short
python3 -m unittest discover -s tests -v
git diff --check
```

Do not continue if the tests fail or the worktree is not clean.

### 1. Choose the version change

Use:

- `patch` for compatible fixes.
- `minor` for compatible additions.
- `major` for breaking changes.

Set `VERSION` to the next plain version without `v`, for example:

```text
1.4.0
```

Add a final changelog heading that exactly matches the version, for example:

```text
## 1.4.0
```

Do not use `(unreleased)`. Add at least one plain bullet describing the release.

Example:

```text
# Changelog

## 1.4.0

- Improve framework source override handling.
```

Commit the version and changelog changes, merge the work through the normal protected `main` pull request, and wait for it to become the current protected `main` tip.

### 2. Confirm the release is ready

Run:

```sh
git fetch origin main
git switch main
git pull --ff-only origin main

git rev-parse HEAD
cat VERSION
sed -n '1,12p' CHANGELOG.md
git status --short
```

Confirm:

- `VERSION` matches the first changelog heading.
- The changelog has no `(unreleased)` marker.
- The candidate is the full protected `main` commit ID.
- The worktree is clean.
- The next version does not already have a tag.

## Running release qualification

Use a clean checkout of the trusted `release-policy` branch.

   ```sh
   git fetch --tags origin main release-policy
   git switch --detach origin/release-policy
   candidate=$(git rev-parse origin/main)
   policy=$(git rev-parse HEAD)
   out=$(mktemp -d)

   python3 scripts/release_gate.py qualify \
     --repo zibs-dev/generic-agent-architecture --candidate "$candidate" --policy-commit "$policy" \
     --anchor-tag v1.2.20 --anchor-commit aa996d07daa071ac553112036ae2cddba0bc8b97 \
     --codex-version 0.174.0 --bump patch \
     --signing-key ~/.ssh/gaa-evidence --report "$out/comparison.json" \
     --output "$out/qualification.txt"
   ```

   The command resolves the latest stable tag at or above the approved anchor and uses all net changes since that tag. It also picks up category and objective labels from merged PRs in that range. The default comparison checks for non-regression. Release qualification collects the named improvement targets from merged PR labels and enforces all of them. Add `--allow-model-changes` only when intentionally evaluating eligible model changes. To reuse signed PR or release evidence, add `--reuse PATH --reuse-key "$(awk '{print $1, $2}' ~/.ssh/gaa-evidence.pub)"`. Reuse requires the exact candidate, baseline, runtime, grader, fixture set and improvement policy. A squash merge usually changes the candidate SHA and requires a fresh comparison. Incompatible evidence triggers a fresh comparison for the required cases.
3. Obtain the signed Sprint Poker pilot evidence for this exact release from the consumer pilot process. **Publication stays blocked until Slice 008 supplies this evidence.** The `context` subcommand accepts the same repository, candidate, policy, anchor, CLI and bump options and prints the binding required by the pilot.
4. In GitHub Actions, manually run **Publish qualified stable release** from `release-policy`. Enter the exact candidate SHA, bump type, signed qualification envelope and signed pilot envelope. The workflow verifies both signatures and runs protected and candidate deterministic tests on Ubuntu and macOS. Review the run and approve the publication environment if all required results pass. The workflow rechecks the signed evidence, current protected `main` and latest stable baseline, then creates the tag with notes from the changelog and actual verification. Failed validation leaves existing stable tags intact.

Evidence expires after 24 hours. If `main`, the policy, approved runtime or stable baseline changes before publication, qualify the new release context. If gate code has changed on the candidate, review and update the separately pinned release policy before qualifying.

## One-time GitHub configuration

1. **Set up the trusted release checker.**
   - Ask a maintainer to review and merge `.github/workflows/release.yml` to the default branch (`main`).
   - Create `release-policy` at the reviewed commit containing the release workflow and gate code. This branch is the trusted copy of the checker; `main` is where release candidates come from.
   - Protect `release-policy`: allow only authorized policy maintainers to change it, require review, and prohibit force pushes.
   - Add repository Actions variable `GAA_RELEASE_POLICY_COMMIT` with the full commit ID at the tip of `release-policy`. The workflow checks that the variable and branch point to the exact same commit, and that the candidate has the same gate code.

   **For normal releases, keep this commit unchanged.** Update `release-policy` and `GAA_RELEASE_POLICY_COMMIT` together only when the release-checking code changes and has been separately reviewed. Changes to ordinary release content do not require a new policy commit. [Manual workflow dispatch](https://docs.github.com/en/actions/managing-workflow-runs-and-deployments/managing-workflow-runs/manually-running-a-workflow)
2. Add repository Actions variables `GAA_RELEASE_ANCHOR_TAG` and `GAA_RELEASE_ANCHOR_COMMIT` for the currently approved stable release, and `GAA_RELEASE_CODEX_VERSION` for the approved CLI version. Apply stable tag protection before relying on automatic baseline selection. Add `GAA_RELEASE_EVIDENCE_PUBLIC_KEY` with the same two-field SSH public key used for PR evaluation. Leave `GAA_PILOT_PUBLIC_KEY` unset until the trusted Slice 008 pilot verifier is in place. Configure its independent public key there when available.
3. Install a dedicated GitHub App on this repository with **Contents: Read and write**. Create environment `gaa-release-publication`. Allow deployments only from the protected `release-policy` branch and require an independent reviewer. Prevent self-review and administrator bypass. Add environment variable `GAA_RELEASE_APP_ID` and secret `GAA_RELEASE_APP_PRIVATE_KEY`. Keep the private key in that environment. [GitHub environment protection](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments)
4. Under **Settings → Rules → Rulesets**, create two active rulesets targeting stable tags such as `v[0-9]*.[0-9]*.[0-9]*`. In the first, restrict creation and allow only the release App to bypass it. In the second, restrict updates and deletions with an empty bypass list, including for the App. Confirm existing stable tags are correct before enabling the rules. [GitHub rulesets](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/about-rulesets)

The pilot envelope must be signed by the configured pilot key and use kind `consumer-pilot`. It must include the release binding and policy digest from `context`, the actual Sprint Poker commit, a link to the verification run, and passing `install_or_upgrade`, `consumer_quality_gates`, and `representative_codex_pilot` checks. For changes under `optional/`, the trusted evidence producer must also attest a passing `optional_vendor_provenance` review against the [release policy](../RELEASE_QUALITY.md). A failed additional check blocks publication. The release workflow verifies the signed attestation. The trusted producer is responsible for verifying the linked run and actual results.
