# Changelog

## [0.3.7] - 2026-12-13

### Added
- Native sd-cpp job cancellation through Lemonade's generation, job-status, and job-cancel endpoints.
- Interruptible HTTP response reads so cancellation can close the active generation connection.

### Changed
- Generation reuses an already loaded model and waits for backend cancellation confirmation instead of treating a cancellation event as proof that inference stopped.
- Models remain loaded after cancellation; automatic unload is no longer attempted.
- The GUI cancellation button is placed beside the generation button and uses the concise Cancel / Anuluj label.
- Pytest defaults to isolated temporary output directories, preventing test artifacts from being written to the user's configured image-output directory.

### Fixed
- Cancellation now interrupts active sd-cpp generation jobs; unsupported cancellation capability and unconfirmed cancellation are reported explicitly.

## [0.3.6] - 2026-12-13

### Fixed
- The desktop window title and header now display the installed application version from package metadata instead of a stale hard-coded `0.3.0`.

### Changed
- The desktop application version is now passed from Python to QML at startup, keeping the UI version synchronized with the installed distribution.

## [0.3.5] - 2026-12-12

### Added
- Task-scoped temporary output for delegated operations. Intermediate generation and local image-processing results are written under `/tmp/image-agent-<request-id>/` when `--temporary-output` is used.
- GUI cancellation control for active generation, with unloading of the models used by the current pipeline.

### Changed
- The temporary-output mode now derives its task directory from the request ID when no explicit output path is supplied.
- Temporary mode overrides output paths returned by the language interpreter and disables automatic copying to the configured user output directory.
- The Image Agent application version is `0.3.5`; the separately versioned Image Agent Delegator plugin package is `1.0.2`.

### Fixed
- Prevented delegated intermediate image files from being routed to the configured persistent output directory when temporary mode is enabled.
- Updated the delegator package source and installer metadata for the 0.3.5 release.

### Notes
- Lemonade's unload endpoint does not guarantee immediate interruption of an inference request already in progress. Cancellation requests model unloading; the active request may finish before the model is unloaded.
- The application and delegator artifacts are published with GitHub Release v0.3.5. The Arch package is available in the local moje-repo repository.
