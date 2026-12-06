# Test and evaluation strategy

Run `python3 -m unittest discover -s tests -v` from the framework root. Framework CI runs the suite on Linux and macOS with Python 3.11. Add focused regression cases for installer changes. For documentation changes, verify links, scope and consistency with the shared lifecycle.

Use disposable consumer fixtures for installer compatibility and fresh Codex sessions for observed agent behavior. Follow the [release quality gate](../RELEASE_QUALITY.md) for paired tasks, scoring, pilot validation and the release evidence record. Installer results and observed Codex behavior answer different acceptance questions.

For adoption changes, exercise first install, a standard compatible update, rollback and a conflicting source for each affected profile. Check project-owned files and recovery backups against their starting snapshots. For MMMS, also verify the migration against disposable tracked copies of the legacy and already-integrated project.

The [development plan](DEVELOPMENT_PLAN.md) sequences automation of the runner, scenario suite, comparison, CI gates and release qualification.
