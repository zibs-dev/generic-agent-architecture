# Publishing a stable GAA release

Stable tags are created by **Publish qualified stable release**. Consumers continue to run `python3 .framework/framework.py update` to install the latest compatible release.

## Normal release process

1. Set the next version in `VERSION`. Add a matching first heading such as `## 1.2.21` in `CHANGELOG.md` and explain the improvements in bullets. Use patch for compatible fixes, minor for compatible additions, and major for breaking changes. Merge the candidate into protected `main` through the PR gate.
2. Use a clean checkout of `release-policy`, which holds the reviewed release-checking code. The release candidate is a separate commit: the current protected `main`. Sign in to `gh` and Codex CLI with your existing ChatGPT account, then fetch the policy branch, `main` and stable tags. Substitute the current configuration values in the example.

   ```sh
   git fetch --tags origin main release-policy
   git switch --detach origin/release-policy
   candidate=$(git rev-parse origin/main)
   policy=$(git rev-parse HEAD)
   out=$(mktemp -d)

   python3 scripts/release_gate.py qualify \
     --repo zibs-dev/generic-agent-architecture --candidate "$candidate" --policy-commit "$policy" \
     --anchor-tag v1.2.20 --anchor-commit aa996d07daa071ac553112036ae2cddba0bc8b97 \
     --codex-version 0.174.0 --bump patch --improve quality \
     --signing-key ~/.ssh/gaa-evidence --report "$out/comparison.json" \
     --output "$out/qualification.txt"
   ```

   The command resolves the latest stable tag at or above the approved anchor and uses all net changes since that tag. It also picks up category labels from merged PRs in that range. For efficiency work, choose a named metric such as `--improve uncached_input_tokens`. Add `--allow-model-changes` only when intentionally evaluating eligible model changes. To reuse signed PR or release evidence, add `--reuse PATH --reuse-key "$(awk '{print $1, $2}' ~/.ssh/gaa-evidence.pub)"`. Reuse requires the exact candidate, baseline, runtime, grader, fixture set and improvement policy. A squash merge usually changes the candidate SHA and requires a fresh comparison. Incompatible evidence triggers a fresh comparison for the required cases.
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
