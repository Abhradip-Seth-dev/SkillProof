# SkillProof — Real-World Challenge Backend Implementation & Evaluation Plan

> **Scope note:** Per review guidelines, no existing database schemas or evaluation engine files have been modified yet. This document maps the 100-challenge real-world catalogue (`skillproof_100_real_world_challenges.json`) onto the current SkillProof backend and defines the migration and evaluation architecture.

---

## 1. Current Backend Inspection Summary

### Existing Models (`backend/app/models/models.py`)
- **`Challenge` (`challenges`)**: `id`, `title`, `slug`, `description`, `difficulty` (`EASY`/`MEDIUM`/`HARD`), `constraints`, `input_format`, `output_format`, `explanation`, `created_by`, `is_published`, `time_limit`, `memory_limit`, `created_at`, `updated_at`.
- **`TestCase` (`test_cases`)**: `id`, `challenge_id`, `input_data`, `expected_output`, `is_hidden`, `points`, `sequence`, `created_at`.
- **`Skill` (`skills`)**: `id`, `name`, `slug`, `description`, `category`, `created_at`.
- **`ChallengeSkill` (`challenge_skills`)**: `id`, `challenge_id`, `skill_id`, `weight` (`Float`), unique `(challenge_id, skill_id)`.
- **`Submission` (`submissions`)**: `id`, `user_id`, `challenge_id`, `language`, `source_code`, `status` (`QUEUED`/`PROCESSING`/`COMPLETED`/`SYSTEM_ERROR`), `verdict`, `total_tests`, `passed_tests`, `score`, `execution_time`, `memory_used`, `submitted_at`, `completed_at`.
- **`SubmissionResult` (`submission_results`)**: `id`, `submission_id`, `test_case_id`, `status` (`PASSED`/`FAILED`/`ERROR`), `actual_output`, `execution_time`, `memory_used`, `error_message`, `created_at`.
- **`EvidenceReport` (`evidence_reports`)**: `id`, `submission_id`, `user_id`, `challenge_id`, `passed_test_cases`, `total_test_cases`, `execution_time`, `memory_used`, `skills_demonstrated` (JSON), `weakness_indicators` (JSON), `assessment_summary`, `created_at`.
- **`UserSkill` (`user_skills`)**: `id`, `user_id`, `skill_id`, `proficiency_score`, `challenges_attempted`, `challenges_passed`, `last_evaluated_at`, `updated_at`.

### Existing Gaps & Bugs Identified in Current Codebase
1. **`evaluation_service.py` is a placeholder**: `_evaluate_test_cases()` marks any non-empty `source_code` as `PASSED` without running code, compiling, or running pytest/integration suites.
2. **RabbitMQ publish wiring**:
   - `app/routers/submissons.py` (`submit_code`) creates the `Submission` row in Postgres but does not call `publish_submission_job`.
   - `app/services/queue_job/job_service.py` has a typo `"event": "submisson.evaluate"` (whereas `app/worker/consumer.py` expects `"submission.evaluate"`) and imports `channel` at module import time (`None` before `connect_rabbitmq()` runs).
3. **Challenge API gaps**:
   - `GET /api/v1/challenges/{challenge_id}` does not filter `is_published == True` for non-admin callers.
   - `ChallengeResponse` does not return linked `skills`, `category`, `execution_mode`, `starter_structure`, or public `examples` (`TestCase` where `is_hidden == False`).
   - No `POST /api/v1/challenges/` admin creation route is registered even though `ChallengeCreate` exists in `schemas/challenges.py`.
4. **`UserSkill` is defined in `models.py` but never updated** when evaluations complete.

---

## 2. Mapping the New Catalogue to SkillProof Models

### 2.1 Fields Stored Directly in Existing Models
| Catalogue Field | Target Model & Column | Notes |
| --- | --- | --- |
| `slug`, `title`, `difficulty` | `Challenge.slug`, `title`, `difficulty` | Direct 1:1 match (`EASY`, `MEDIUM`, `HARD`). |
| `real_world_context` + `problem_statement` + `expected_developer_task` + `technical_requirements` + `functional_requirements` + `acceptance_criteria` | `Challenge.description` (structured Markdown) | Or split into dedicated JSONB/Text columns if rich UI tabs are desired. |
| `constraints_and_edge_cases` | `Challenge.constraints` | Joined Markdown / bullet list. |
| `api_or_io_contract` | `Challenge.input_format` / `output_format` | Or stored in `Challenge.contract_spec` JSONB (proposed). |
| `skills[].name`, `skills[].slug` | `Skill.name`, `Skill.slug` | Upserted by `slug`. |
| `skills[].weight` | `ChallengeSkill.weight` | Existing `Float` column already supports `0.0–1.0` weights! |
| `public_examples` | `TestCase` (`is_hidden=False`) | Visible examples; never expose `is_hidden=True` rows to candidates. |

### 2.2 Fields Requiring Schema / Model Changes
| New Requirement | Proposed Column / Table | Why Needed |
| --- | --- | --- |
| Execution mode (`FUNCTION_LEVEL` / `REPOSITORY_LEVEL` / `ENVIRONMENT_LEVEL`) | `Challenge.execution_mode` (`SAEnum(ExecutionMode)`) | Controls UI workspace (single editor vs repo download/upload vs compose/SQL lab) and worker runner dispatch. |
| Challenge domain category | `Challenge.category` (`String(100)`) | Enables filtering by the 8 real-world engineering categories. |
| Estimated time & runtime environment | `Challenge.estimated_time_minutes` (`Integer`), `Challenge.required_execution_environment` (`String(255)`) | Displayed on Challenge Explorer & Workspace header. |
| Starter repo & hidden test suite assets | `Challenge.starter_repo_ref` (`String(512)`), `Challenge.test_suite_ref` (`String(512)`), `Challenge.starter_structure` (`JSONB`) | Repo/Environment tasks need starter files (Git ref or S3/MinIO object key) and an external pytest/bash evaluation harness, not just stdin/stdout strings. |
| Multi-dimensional rubric & sample config | `Challenge.evaluation_rubric` (`JSONB`), `Challenge.sample_data_and_config` (`JSONB`) | Stores rubric weights (`functional_correctness`, `security`, `performance`, `concurrency_and_reliability`, etc.). |
| Repository / archive submissions | `Submission.submission_type` (`CODE` \| `ARCHIVE` \| `GIT_REF`), `Submission.artifact_key` (`String(512)`) | `REPOSITORY_LEVEL` and `ENVIRONMENT_LEVEL` submissions upload a bounded `.zip` (validated per CH-065) or patch rather than a single `source_code` string. |
| Non-stdin test case results | `SubmissionResult.test_name` (`String(255)`), `SubmissionResult.dimension` (`String(64)`), `TestCase.test_case_id` nullable or `TestRunCheck` table | Repo/Env evaluations run pytest test functions (`test_concurrent_idempotency`) and static/security checks rather than 1:1 `TestCase` stdin rows. |
| Supplementary AI feedback (optional) | `EvidenceReport.ai_feedback` (`Text`, nullable) | Keeps deterministic test scores separate from optional code-quality commentary. |

---

## 3. Detailed Evaluation Strategy by Execution Mode

### Mode A: `FUNCTION_LEVEL` (33 challenges)
- **What it is:** Single-file or focused module tasks (e.g., `CH-001` Token-Bucket Rate Limiter, `CH-018` Sliding-Window Limiter, `CH-040` Consistent Hashing Ring, `CH-069` SSRF Guard).
- **Runner:** Ephemeral isolated container (`--network=none`, `--read-only`, `--cap-drop=ALL`, `--pids-limit=64`, `--memory=256m`, non-root user).
- **Harness:** Mounts candidate's module alongside a hidden `pytest` suite (with deterministic clock injection, concurrency stress tests via `asyncio.gather`, `tracemalloc` memory assertions, and timing bounds).
- **Verdict & Score:** Computed strictly from deterministic pytest pass/fail results and point weights.

### Mode B: `REPOSITORY_LEVEL` (53 challenges)
- **What it is:** Multi-file FastAPI / SQLAlchemy / Worker tasks (e.g., `CH-002` Idempotent Payments, `CH-005` Background Job Queue, `CH-023` Fix N+1 Queries, `CH-068` IDOR Audit).
- **Starter & Submission Flow:**
  1. Candidate fetches starter repository bundle (`starter_repo_ref`) or edits multi-file workspace.
  2. Candidate submits a bounded `.zip` / diff (`artifact_key` in S3/MinIO, validated for zip-bombs & zip-slip).
  3. Worker unpacks candidate files into a fresh container with pre-baked dependencies (cached layer, no internet access during test run).
  4. Worker applies the **immutable hidden test suite** (`test_suite_ref`) overwriting any test files so candidates cannot tamper with tests, and runs `pytest --json-report` + static checks (`ruff`, `mypy`, SQL query-count assertions).
- **Sidecar Services (when needed):** Ephemeral PostgreSQL / Redis test fixture or SQLite/testcontainers depending on challenge spec.

### Mode C: `ENVIRONMENT_LEVEL` (14 challenges)
- **What it is:** Infrastructure, PostgreSQL-specific features (`EXPLAIN ANALYZE`, `btree_gist`, `tsvector`, `RANGE` partitioning), Docker/Compose, and RabbitMQ DLX topology tasks (`CH-022`, `CH-025`, `CH-032`, `CH-076`, `CH-077`, `CH-080`).
- **Runner:** Isolated ephemeral sandbox VM / DinD or Kubernetes Job pod with:
  - Dedicated PostgreSQL 17 instance (for `EXPLAIN` plan assertions, `pg_dump`/`pg_restore`, index verification).
  - Dedicated Redis 7 or RabbitMQ instance (for distributed locks, DLX/DLQ verification).
  - Container/YAML linters (`hadolint`, `docker compose config`, `actionlint`) for DevOps tasks.
- **Verification:** Deterministic assertion scripts verify:
  - Query plans contain `Index Scan` / `Bitmap Index Scan` and zero `Seq Scan` (`CH-022`, `CH-027`, `CH-035`, `CH-061`).
  - Container runs as non-root UID and passes `/health` (`CH-076`).
  - RabbitMQ routes malformed messages to `.dlq` (`CH-080`).

### Multi-Dimensional Rubric & Supplementary AI Feedback
1. **Deterministic Core (Primary Score & Verdict):** Weighted across test categories tagged in the rubric (`functional_correctness`, `concurrency_and_reliability`, `security`, `performance`, `database_correctness`, `error_handling`, `edge_cases`). A submission cannot pass if critical correctness/security tests fail.
2. **Evidence Report Generation:** `skills_demonstrated` and `weakness_indicators` are derived deterministically from which rubric dimensions and `ChallengeSkill` tags passed/failed.
3. **Optional AI Feedback:** Only runs *after* deterministic tests complete, populates `assessment_summary` / `ai_feedback` with maintainability observations, and never alters `verdict` or `score`.

---

## 4. Required Backend Changes & Phased Implementation Plan

1. **Phase 1 — Schema & Migrations (Alembic)**
   - Introduce Alembic in `backend/` (replacing ad-hoc `create_all`).
   - Add `ExecutionMode` enum and new columns on `Challenge`, `Submission`, `SubmissionResult`, and `EvidenceReport`.
   - Backfill existing challenges with `execution_mode='FUNCTION_LEVEL'` and `category`.
2. **Phase 2 — Queue & Submission Pipeline Fixes**
   - Fix `app/services/queue_job/job_service.py` event name (`"submission.evaluate"`) and dynamic channel lookup.
   - Publish job from `POST /api/v1/submissions/` after `db.commit()`.
   - Add `.zip`/artifact upload endpoint for `REPOSITORY_LEVEL` & `ENVIRONMENT_LEVEL` tasks.
3. **Phase 3 — Challenge API & Seed Importer**
   - Update `GET /api/v1/challenges/` to support `category`, `execution_mode`, and `search` filters.
   - Update `GET /api/v1/challenges/{id}` to return `404` for unpublished challenges (non-admin), include linked `skills`, `execution_mode`, `starter_structure`, and public `examples` (`is_hidden=False`).
   - Build a new seeder importing `skillproof_100_real_world_challenges.json` (replacing the DSA seed pack after review).
4. **Phase 4 — Real Evaluation Runners & `UserSkill` Rollup**
   - Implement runner dispatcher (`FunctionRunner`, `RepoRunner`, `EnvironmentRunner`) in `evaluation_service.py`.
   - Update `UserSkill` (`challenges_attempted`, `challenges_passed`, weighted `proficiency_score`) atomically when a submission completes.
5. **Phase 5 — Frontend Workspace Adaptation**
   - Show `execution_mode`, `category`, `skills`, and `examples` on Challenge Explorer & Workspace.
   - Support starter repo download + zip/patch upload for `REPOSITORY_LEVEL` and `ENVIRONMENT_LEVEL` tasks.
