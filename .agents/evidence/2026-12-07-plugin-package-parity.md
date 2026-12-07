# Image Agent Delegator — plugin package parity

Date: 2026-12-07
Repository: `/home/frs/Projekty/image-agent`
Source directory: `image-agent-delegator/`

## Source validation

- Source inventory contains exactly six files:
  - `.codex-plugin/plugin.json`
  - `README.md`
  - `agents/openai.yaml`
  - `assets/image4.png`
  - `plugin.json`
  - `skills/image-agent-delegation/SKILL.md`
- Both JSON manifests parse successfully and agree on plugin name `image-agent-delegator` and version `1.0.1`.
- `agents/openai.yaml` parses successfully with the available YAML parser.
- Both manifest icon/logo paths and the declared `./skills/` directory exist; the icon is a valid PNG.

## Fresh package

Built a new deterministic archive from the current source to `/tmp/image-agent-delegator-current.zip`. The archive contains the six source entries at the archive root (no enclosing `image-agent-delegator/` directory). Every archived entry was compared byte-for-byte with its source file; all match.

- Size: 12,027 bytes.
- SHA-256: `c7d587cd8e141fedf6f60de84e0b149d6c8e04819d493565e24ce190b24ea459`.

## Existing stale archive

The existing untracked `image-agent-delegator.zip` was read only and left untouched. Its SHA-256 at audit time is `b58965cac93e6a38c1f44b72391cc0b6cc7fc84b946463b5ada47aa1ed7f6cd8`. Its six entries are all nested under `image-agent-delegator/`; after removing that prefix, the inventory matches the source, but content differs in `.codex-plugin/plugin.json`, `README.md`, `plugin.json` and `skills/image-agent-delegation/SKILL.md`. The stale archive is therefore not a byte-current package.

## Live delegator protocol

A real `python -m image_agent.delegator` dry-run was invoked with a UUID request ID and a natural-language inspect request. It returned exit code 0 and a valid JSON envelope with:

- `protocol_version: 1`
- the exact request ID echoed in the response
- `status: dry_run`
- `exit_code: 0`
- `result.operation: inspect`
- `error: null`

No `--execute` flag was supplied and no image was written. Unit tests separately cover command construction, JSON parsing, request ID validation and no-shell execution.

## Boundary

No plugin was installed or updated in ChatGPT, Codex or another host. No release, publication, push or deployment was performed. The fresh package remains a verification artifact in `/tmp`; the stale untracked ZIP was not modified.

## Conclusion

Current plugin source and a fresh root-level archive are in exact byte parity, manifests/references are valid, and the live delegator dry-run protocol works. The package-parity gate is verified; host installation/update remains outside this authorization.


## Revision-2 revalidation

Built `/tmp/image-agent-delegator-f005.zip` from the six current source files and compared every archived byte with its source. All six matched. SHA-256: `31cc4449eee34ea0d7f3f00dfd3e2512fe9c2d82d0e7f8a722359f86d496dd2e`.
