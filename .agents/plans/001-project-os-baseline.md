# Plan 001: Complete the image-agent Project OS baseline

## Baseline and scope

The Project OS scaffold is initialized, but its initial STATE has no current helper receipt and CONTEXT still contains only generic scaffold notes. The user authorized starting point 1 of the pre-commit sequence: finish the current project-configuration baseline.

Outcome: record verified project authority, architecture, runtime configuration, supported interfaces and exact local verification commands in `.agents/CONTEXT.md`; then produce current evidence and a fresh checkpoint.

This is a documentation/control-plane task only. Do not modify application code, model files, global or Lemonade/OpenCode configuration, running services, user images or plugin installation state. Do not stage, commit, push or publish anything. Preserve existing caches, `.opencode/`, `.gitignore` and all existing project work.

## Implementation and interfaces

1. Reconcile project facts from `AGENTS.md`, `pyproject.toml`, README, design documents, source modules, tests and the local plugin package.
2. Record source precedence, architecture, dependencies, runtime configuration, verified commands and boundaries in `.agents/CONTEXT.md`.
3. Record observed verification in `.agents/evidence/2026-12-06-project-os-baseline.md`.
4. Verify Project OS structure and checkpoint freshness; close this bounded plan only when all gates and request routing are supported by evidence.

## Decisions and revisions

- Controlling request: R-001 (`dobrze zacznij od punktu 1`).
- No application behavior or runtime configuration changes are in scope.
- Candidate finding F-001 records a documentation discrepancy between the OpenCode agent's output-copy instructions and README/plugin documentation; it remains unresolved and will not be silently reconciled in this setup task.

## Acceptance and next action

The adjacent JSON contract owns the acceptance gates. Next action: complete CONTEXT and evidence, verify both gates, then close through the Project OS plan-completion helper.
