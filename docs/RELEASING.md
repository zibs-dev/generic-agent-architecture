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
git status --porcelain
```

The status command must print nothing.

Set the release values once:

```sh
export REPO="zibs-dev/generic-agent-architecture"
export CANDIDATE="$(git rev-parse origin/main)"
export POLICY="$(git rev-parse HEAD)"
export ANCHOR_TAG="$(gh variable get GAA_RELEASE_ANCHOR_TAG --repo "$REPO")"
export ANCHOR_COMMIT="$(gh variable get GAA_RELEASE_ANCHOR_COMMIT --repo "$REPO")"
export CODEX_VERSION="$(gh variable get GAA_RELEASE_CODEX_VERSION --repo "$REPO")"
export BUMP="minor"
export OUT="$(mktemp -d)"
```

Change `BUMP` to `patch`, `minor`, or `major` for the actual release.

Confirm the values:

```sh
printf 'candidate=%s\npolicy=%s\nanchor=%s\nanchor_commit=%s\ncodex=%s\nbump=%s\noutput=%s\n' \
  "$CANDIDATE" "$POLICY" "$ANCHOR_TAG" "$ANCHOR_COMMIT" "$CODEX_VERSION" "$BUMP" "$OUT"
```

Confirm the approved Codex version locally:

```sh
codex --version
```

It must match `CODEX_VERSION`. Sign in to Codex and GitHub before qualification:

```sh
codex login
gh auth status
```

Run qualification:

```sh
python3 scripts/release_gate.py qualify \
  --repo "$REPO" \
  --candidate "$CANDIDATE" \
  --policy-commit "$POLICY" \
  --anchor-tag "$ANCHOR_TAG" \
  --anchor-commit "$ANCHOR_COMMIT" \
  --codex-version "$CODEX_VERSION" \
  --bump "$BUMP" \
  --improve quality \
  --signing-key ~/.ssh/gaa-evidence \
  --report "$OUT/comparison.json" \
  --output "$OUT/qualification.txt"
```

Stop if qualification fails. Fix the release or rerun the required evaluation. Keep `$OUT/qualification.txt` because it is submitted to GitHub.

For reuse of already signed, still-valid matching evidence, append:

```sh
--reuse /path/to/previous/evidence.txt \
--reuse-key "$(awk '{print $1, $2}' /path/to/previous/evidence.pub)"
```

Do not reuse evidence if the candidate, baseline, policy, runtime, grade, fixtures, or improvement policy changed.

## Running the consumer pilot

The pilot requires separate disposable checkouts or source locations for the real consumers.

```sh
export SPRINT_POKER="../sprint-poker"
export MMMS="../mingming-management-system"

git -C "$SPRINT_POKER" status --porcelain
git -C "$MMMS" status --porcelain
```

Both status commands must print nothing. Consumer dependencies must already be installed.

Create the exact release context:

```sh
python3 scripts/release_gate.py context \
  --repo "$REPO" \
  --candidate "$CANDIDATE" \
  --policy-commit "$POLICY" \
  --anchor-tag "$ANCHOR_TAG" \
  --anchor-commit "$ANCHOR_COMMIT" \
  --codex-version "$CODEX_VERSION" \
  --bump "$BUMP" \
  > "$OUT/context.json"
```

Run the pilot with the separate pilot key:

```sh
python3 scripts/consumer_pilot.py \
  --context "$OUT/context.json" \
  --sprint-poker "$SPRINT_POKER" \
  --mmms "$MMMS" \
  --sprint-commit "$(git -C "$SPRINT_POKER" rev-parse HEAD)" \
  --mmms-commit "$(git -C "$MMMS" rev-parse HEAD)" \
  --report "$OUT/pilot.json" \
  --signing-key ~/.ssh/gaa-pilot \
  --output "$OUT/pilot.txt"
```

Stop if any consumer unit test or Codex pilot fails.

For an optional vendor change, add this flag only after the independent pilot signer has reviewed the upstream provenance:

```sh
--vendor-provenance-reviewed
```

Keep `$OUT/pilot.txt` because it is submitted to GitHub.

## Publishing the tag

Before dispatching, confirm:

- `$CANDIDATE` is still the protected `main` tip.
- Qualification and pilot evidence were created within the last 24 hours.
- The release policy and approved baseline variables have not changed.
- The full test suite has passed.

Dispatch the workflow with the two signed evidence files:

```sh
jq -n \
  --arg candidate "$CANDIDATE" \
  --arg bump "$BUMP" \
  --rawfile evidence "$OUT/qualification.txt" \
  --rawfile pilot "$OUT/pilot.txt" \
  '{candidate:$candidate,bump:$bump,evidence:$evidence,pilot:$pilot}' |
  gh workflow run release.yml \
    --ref release-policy \
    --repo "$REPO" \
    --json
```

Open the workflow run:

```sh
gh run list --repo "$REPO" --workflow release.yml --limit 5
```

Review the `verify` and `deterministic` jobs. Then approve the `gaa-release-publication` environment when the independent reviewer approves the exact candidate.

## Verifying a published release

After the workflow succeeds:

```sh
git fetch --tags origin
export NEW_TAG="v$(cat VERSION)"
git show-ref --tags
git rev-parse "refs/tags/$NEW_TAG^{commit}"
```

The commit must equal `$CANDIDATE`.

Inspect the changelog notes and tag:

```sh
git show "$NEW_TAG" --no-patch --decorate
git cat-file -p "$NEW_TAG"
```

The tag must be annotated and immutable.

## After publishing

Update the repository variables for the new approved stable baseline:

```sh
export NEW_TAG="$(cat VERSION)"
export NEW_COMMIT="$CANDIDATE"
gh variable set GAA_RELEASE_ANCHOR_TAG --repo "$REPO" --body "v$NEW_TAG"
gh variable set GAA_RELEASE_ANCHOR_COMMIT --repo "$REPO" --body "$NEW_COMMIT"
```

Do not move or replace existing tags. If a later release is made, repeat this runbook from the preparation section.
