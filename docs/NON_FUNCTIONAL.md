# Non-functional requirements

- **Compatibility.** Compatible upgrades preserve project-owned files subject to documented reconciliations. Breaking changes require an explicit migration path. Published release tags are immutable.
- **Integrity.** Reject managed drift, unrecognized collisions and invalid releases before writing. Restore prior files on ordinary installer write failures. Verify managed files against lock hashes.
- **Safety and privacy.** Use trusted release sources and disposable test or evaluation copies. Keep credentials and adoption backups out of committed evidence. The protected main workflow publishes version bumps. External deployment actions require explicit authorization.
- **Maintainability.** Keep shared roles concise and their authority explicit. Preserve provenance and licensing for bundled third-party material. Keep each project fact in its canonical document.
