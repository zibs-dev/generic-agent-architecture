# PR quality gate

## Developer workflow

Open your PR against `main` as usual. Keep it up to date with `main`, and use one open PR per head commit. Check `gaa/quality-gate` on the PR.

| What the gate shows | What you do |
|---|---|
| Passed | Review and merge as usual. |
| Deterministic tests failed | Fix the issue and push again. GitHub reruns the checks. |
| Missing signed evaluation evidence | Run the local qualification command below. |

Framework-only and non-behavioral documentation PRs need no local command. Behavioral or efficiency PRs need signed evidence. Changes to agent-facing docs count as behavioral. If your PR aims to reduce token use, context, or delegation overhead, add the `gaa:efficiency` label.

### Run local qualification

1. If GitHub says your PR branch is behind `main`, update the PR branch first.
2. In your second copy of the GAA repository, check out `main` and update it from GitHub using the commands below. Run `git status --short` first and make sure it prints nothing. Your PR branch and local edits stay in your original checkout.

The command runs with the grading rules from `main` and fetches your PR commit separately. Sign in to `gh` as the registered evaluator and to Codex CLI with your existing ChatGPT account. Replace `42` with your PR number and use the baseline and Codex version configured in GitHub.

```sh
pr=42
git switch main
git pull --ff-only origin main
git fetch --tags origin main "refs/pull/$pr/head"
python3 scripts/quality_gate.py qualify \
  --repo zibs-dev/generic-agent-architecture --pr "$pr" \
  --baseline-tag v1.2.20 \
  --baseline-commit aa996d07daa071ac553112036ae2cddba0bc8b97 \
  --codex-version 0.174.0 \
  --output "$(mktemp -d)/qualification.json" \
  --signing-key ~/.ssh/gaa-evidence --submit
```

- **Behavioral change:** The default is `--improve quality`.
- **Efficiency change:** Add a named metric, such as `--improve uncached_input_tokens`. Mandatory quality checks still have to pass.
- **Intentional model change:** Add `--allow-model-changes` when evaluating eligible agent or template model settings.

The command writes a local report and submits signed evidence only if qualification passes. GitHub then rechecks the PR. Run it again if you push a new commit that requires live evidence. If the status is older than 24 hours or the trusted configuration changed, rerun **Trusted PR quality gate** from `main` before merging. If the gate rejects expired evidence, qualify again.

If the current fixtures cannot demonstrate your intended improvement, the gate stays blocked. Ask a maintainer to review a fixture or policy change that covers it. See the [category requirements](../RELEASE_QUALITY.md#pr-quality-gates).

## One-time GitHub configuration

1. Have a maintainer review and land the initial trusted workflow on `main` before making its status required. Use a private-repository plan that supports protected branches and environment deployment restrictions. Leave the repository's default workflow permissions read-only. Keep write tokens and secrets unavailable to fork pull-request workflows. [GitHub Actions settings](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/enabling-features-for-your-repository/managing-github-actions-settings-for-a-repository)
2. Create and install a dedicated GitHub App on this repository only. Disable webhooks and grant repository **Commit statuses: Read and write**. The App runs through GitHub Actions and needs no server. Generate its private key. [GitHub App authentication in Actions](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/making-authenticated-api-requests-with-a-github-app-in-a-github-actions-workflow)
3. Under **Settings → Environments**, create `gaa-quality-gate`. Set **Deployment branches and tags → Selected branches and tags** and allow only the branch `main`. Add environment secret `GAA_STATUS_APP_PRIVATE_KEY` and environment variable `GAA_STATUS_APP_ID` with the App's numeric ID. Keep the private key out of repository and organization secrets. [GitHub environment configuration](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments)

   If the verdict job reports that `gh` has no `GH_TOKEN`, open the **Create status App token** step just above it. Check that the environment has the numeric App ID and the full PEM private key from that same App. Confirm the App is installed on this repository and that the installation grants **Commit statuses: Read and write**.
4. Create a dedicated local evidence key with `ssh-keygen -t ed25519 -f ~/.ssh/gaa-evidence`. Keep the private key on the machine that runs local qualification.

   In the GAA repository, go to **Settings → Secrets and variables → Actions → Variables → New repository variable**. Enter `GAA_EVIDENCE_LOGIN` as the **Name**. For **Value**, enter the GitHub username of the person who will submit qualification evidence. If that’s you, enter your own username without the `@`. Run `gh api user --jq .login` to check which account your terminal is using. Click **Add variable**.

   Go back to **Settings → Environments → gaa-quality-gate** and add these environment variables:

   | Variable | Value |
   |---|---|
   | `GAA_EVIDENCE_PUBLIC_KEY` | Public key as `ssh-ed25519 BASE64`, omitting the trailing comment |
   | `GAA_BASELINE_TAG` | Approved stable release tag, such as `v1.2.20` |
   | `GAA_BASELINE_COMMIT` | Full commit ID behind the tag you entered in `GAA_BASELINE_TAG` |
   | `GAA_CODEX_VERSION` | Approved local Codex CLI version, such as `0.174.0` |

   To find the commit ID, run these commands from your GAA checkout. Use the same stable release tag you entered for `GAA_BASELINE_TAG`. Make sure `origin` points to the official GAA repository before fetching.

   ```sh
   git remote get-url origin
   git fetch --tags origin && git rev-parse --verify 'refs/tags/v1.2.20^{commit}'
   ```

   Copy the entire commit ID printed by the last command into `GAA_BASELINE_COMMIT`. For `v1.2.20`, it is `aa996d07daa071ac553112036ae2cddba0bc8b97`.

   **After every merge to `main`**, check that `GAA_BASELINE_TAG` and `GAA_BASELINE_COMMIT` still point to the approved stable release. If you adopt a new stable release as the baseline, update both together. A merge to `main` alone does not change the baseline.

   **Before merging a PR**, verify these settings again. If the PR requires local qualification, run `codex --version` and check that it matches `GAA_CODEX_VERSION`. If you approve a newer CLI version, update the GitHub variable and rerun qualification and the gate with the new version.

5. Run **Trusted PR quality gate** once on an open test PR so GitHub registers the status and its App source. Under **Settings → Branches**, protect `main`, require a pull request and maintainer approval, require the branch to be up to date, and require `gaa/quality-gate` with the dedicated App explicitly selected as the expected source. Apply the rule to administrators and disable direct pushes and force pushes through the branch rule. Keep merge queue disabled for this workflow. [Required checks and expected sources](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches)
