<!--
Sync Impact Report
- Version change: 1.1.0 → 1.1.1
- Modified principles: Development Constraints AI model Gemini gemini-2.0-flash → gemini-3.6-flash (2.0 retired)
- Added sections: none
- Removed sections: none
- Follow-up TODOs: none
Canonical runtime copy for spec-kit CLI/skills: .specify/memory/constitution.md
Assignment-facing copy: this file (must stay in sync).
-->

# Used Cars Analysis Constitution

## Core Principles

### I. Spec Before Code (NON-NEGOTIABLE)

Every change that adds or alters behavior MUST be specified before implementation.
The living artifacts are `spec-kit/constitution.md`, the active feature `spec.md`,
`plan.md`, `tasks.md`, and `spec-kit/change-plan.md`. Code MUST NOT be the first
record of a requirement.

**Rationale:** The assignment grades Spec-Driven Development (spec-kit) as a
first-class deliverable. Spec-after-the-fact will fail that check.

### II. Three Dockerized Components

The system MUST be delivered as three components, all running through Docker
Compose: (1) data pipeline, (2) original analysis, (3) Streamlit UI with AI
insights. Local-only Python workflows MAY exist for unit tests, but the
supported run path for the product MUST be `docker-compose.yml`.

**Rationale:** Containerization is scored separately from application logic.
A Compose file that only wraps one process does not match the spec.

### III. In-Process DuckDB Only

Listing data MUST be stored and queried with DuckDB in-process. The system MUST
NOT introduce an external database server (PostgreSQL, MySQL, SQLite server
mode, or similar). The DuckDB file MAY live on a Docker volume.

**Rationale:** The assignment forbids installing a DB server. DuckDB is the
required in-process data structure.

### IV. Unit Tests Only

Automated tests MUST be pytest unit tests of pure functions and isolated
modules (cleaning, validation, SQL helpers on tiny in-memory data, prompt
builders, response parsers). Tests MUST NOT call Kaggle, Gemini, the full
Craigslist CSV, or Docker as a test harness.

**Rationale:** The assignment allows unit tests only and forbids integration
tests. Network and full-dataset tests would violate that rule and be slow.

### V. Original Analysis and Honest Failures

The five analyses MUST be original: they MUST NOT copy the Kaggle dataset page
or public notebooks. Before implementation, each analysis MUST be checked
against those sources and replaced if it is a duplicate.

User-facing AI insight generation MUST fail with a clear message for: missing
API key, network error, and invalid model response. Secrets MUST never be
committed or printed.

**Rationale:** Originality is scored under analysis. Silent AI failures would
fail the insights rubric and leak credentials.

## Development Constraints

- Language: Python 3.11 or newer.
- UI: Streamlit.
- Analysis libraries: pandas, matplotlib, seaborn.
- AI model: Gemini API, `gemini-3.6-flash`.
- Version control: Git with a readable commit history (spec → scaffold →
  each component → tests → docs). One dump commit at the end is not acceptable.
- Documentation is living: `README.md` and `AI_USAGE_LOG.md` MUST be updated in
  the same work slice as the change they describe.
- Raw dataset files, `.env` secrets, and Kaggle credentials MUST NOT be committed.

## Quality Gates & Workflow

1. Constitution check in `plan.md` MUST pass before research and again after design.
2. `/speckit-specify` → clarify → `/speckit-plan` → `/speckit-tasks` (and
   checklist/analyze when the change is non-trivial) MUST precede feature code.
3. Unit tests for a module SHOULD be written with the module, not deferred to
   a final testing night.
4. Spec vs code drift MUST be resolved by updating the spec or the code, then
   recording the decision in `spec-kit/change-plan.md`.

## Governance

This constitution supersedes ad-hoc chat decisions when they conflict.

- **Authority.** Principles I–V are binding gates. A plan that violates a MUST
  MUST record the violation in Complexity Tracking with justification, or the
  plan MUST be changed.
- **Amendments.** Changes require a version bump, an updated Sync Impact Report,
  and the same edit in both `.specify/memory/constitution.md` and
  `spec-kit/constitution.md`.
- **Versioning.** MAJOR = removed or redefined principle; MINOR = new principle
  or materially expanded rule; PATCH = clarification only.
- **Compliance review.** Each implementation slice MUST be checkable against
  the constitution. Unjustified violations block considering that slice done.

**Version**: 1.1.1 | **Ratified**: 2026-08-20 | **Last Amended**: 2026-08-24
