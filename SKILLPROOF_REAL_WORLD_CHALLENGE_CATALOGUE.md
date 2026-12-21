# SkillProof — 100 Real-World Software Engineering Challenges

A practical software engineering verification catalogue replacing conventional DSA puzzles with realistic backend, database, system design, debugging, security, DevOps, integration, and refactoring tasks.

## Category-Wise Breakdown

| Category | Count | Easy | Medium | Hard | Function-Level | Repo-Level | Environment-Level |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Backend Engineering | 20 | 6 | 11 | 3 | 5 | 15 | 0 |
| Database Engineering | 15 | 2 | 8 | 5 | 0 | 9 | 6 |
| System Design Implementation | 15 | 2 | 10 | 3 | 9 | 4 | 2 |
| Debugging and Performance Optimization | 15 | 6 | 8 | 1 | 7 | 7 | 1 |
| Security Engineering | 10 | 4 | 5 | 1 | 4 | 6 | 0 |
| DevOps and Reliability | 10 | 5 | 5 | 0 | 3 | 2 | 5 |
| Real-world Integrations | 10 | 3 | 6 | 1 | 5 | 5 | 0 |
| Code Quality and Refactoring | 5 | 2 | 3 | 0 | 0 | 5 | 0 |
| **Total** | **100** | **30** | **56** | **14** | **33** | **53** | **14** |

---

## Backend Engineering

### CH-001 · Token-Bucket API Rate Limiter (`token-bucket-api-rate-limiter`)
- **Difficulty:** `MEDIUM` | **Execution Mode:** `FUNCTION_LEVEL` | **Est. Time:** 45 min
- **Environment:** Python 3.11+ or Node 20+ runtime with deterministic clock injection
- **Skills & Weights:** Rate Limiting (0.5), Concurrency Control (0.3), API Design (0.2)
- **Business Context:** A multi-tenant SaaS API gateway is experiencing noisy-neighbor traffic spikes from a few misconfigured client scripts, starving other tenants.
- **Problem:** Implement a per-tenant token-bucket rate limiter that supports burst capacity and steady refill rates without drifting or allowing negative token balances.
- **Developer Task:** Implement a RateLimiter class with allow_request(tenant_id, tokens=1) returning decision metadata (allowed, remaining_tokens, retry_after_seconds).
- **Technical Requirements:** Use monotonic or injected clock for elapsed time; Support configurable capacity and refill_rate_per_sec; Cap tokens at max capacity; Thread-safe / async-safe per-tenant state updates
- **Functional Requirements:** Allow requests when available tokens >= requested tokens; Reject with accurate retry_after_seconds when insufficient; Isolate bucket state across distinct tenant IDs
- **Constraints & Edge Cases:** Sub-millisecond refill fractional precision; Clock jump or zero elapsed time; Requesting more tokens than max capacity must fail immediately; First request for a new tenant starts with full capacity
- **API / I/O Contract:** `{"method": "allow_request(tenant_id: str, cost: int = 1) -> RateLimitDecision", "output": {"allowed": "bool", "remaining": "float", "retry_after_seconds": "float"}}`
- **Starter Structure:** `rate_limiter.py, tests/test_rate_limiter.py`
- **Public Examples:** `[{"input": "capacity=5, refill=1/s, 6 consecutive calls at t=0", "output": "first 5 allowed=True, 6th allowed=False, retry_after=1.0"}]`
- **Hidden Test Strategy:** Fractional token accumulation across 100ms ticks; Concurrent bursts from 20 coroutines; Tenant isolation verification; Cost > capacity rejection
- **Acceptance Criteria:** 100% deterministic pass on injected clock tests; No race conditions under concurrent async calls; Retry-After accurate within 1ms
- **Evaluation Rubric:** `{"functional_correctness": 40, "concurrency_and_reliability": 25, "edge_cases": 20, "code_quality": 15}`
- **Common Failure Cases:** Using wall-clock time.time() instead of monotonic/injected clock; Allowing tokens to exceed capacity after idle periods; Returning retry_after=0 on rejected requests

### CH-002 · Idempotent Payment Processing Endpoint (`idempotent-payment-processing-endpoint`)
- **Difficulty:** `HARD` | **Execution Mode:** `REPOSITORY_LEVEL` | **Est. Time:** 60 min
- **Environment:** FastAPI + PostgreSQL 17 + pytest-asyncio
- **Skills & Weights:** Idempotency (0.45), PostgreSQL Transactions (0.35), REST API Design (0.2)
- **Business Context:** Mobile checkout clients frequently retry POST /payments on flaky cellular networks, causing duplicate customer charges.
- **Problem:** Build an idempotent payment endpoint using an Idempotency-Key header so retried requests return the original response without double-charging.
- **Developer Task:** Implement POST /payments with atomic idempotency key locking, payload hash verification, and stored response replay.
- **Technical Requirements:** Persist idempotency_keys table with unique (tenant_id, key); Hash request body (SHA-256) to detect key reuse with different payloads; Return 409 Conflict if in-flight or 422 if payload mismatch
- **Functional Requirements:** First request executes charge once and stores status + body; Subsequent identical requests return cached status + body; Failed transient attempts release or mark key appropriately
- **Constraints & Edge Cases:** Missing Idempotency-Key returns 400; Concurrent identical requests must not execute charge twice; Different amount with same key returns 422
- **API / I/O Contract:** `{"endpoint": "POST /payments", "headers": {"Idempotency-Key": "string (required)"}, "body": {"order_id": "uuid", "amount_cents": "int", "currency": "str"}}`
- **Starter Structure:** `app/routers/payments.py, app/models/idempotency.py, app/services/payment_gateway.py, tests/test_payments.py`
- **Public Examples:** `[{"input": "Two POST /payments with same Idempotency-Key and body", "output": "Gateway called once; both return 201 with identical payment_id"}]`
- **Hidden Test Strategy:** Parallel asyncio.gather of 10 identical requests; Payload tampering with same key; Gateway timeout rollback behavior
- **Acceptance Criteria:** Payment gateway mock invoked exactly once per unique key; 422 returned on payload mismatch; Concurrent requests serialized safely
- **Evaluation Rubric:** `{"functional_correctness": 35, "concurrency_and_reliability": 30, "error_handling": 20, "database_correctness": 15}`
- **Common Failure Cases:** Check-then-insert race condition without unique constraint; Swallowing payload differences for same key; Holding DB transaction open across slow external HTTP call

### CH-003 · Cursor-Based Pagination for Activity Feed API (`cursor-based-pagination-feed-api`)
- **Difficulty:** `MEDIUM` | **Execution Mode:** `REPOSITORY_LEVEL` | **Est. Time:** 40 min
- **Environment:** FastAPI + PostgreSQL 17 + SQLAlchemy
- **Skills & Weights:** API Pagination (0.5), SQL Keyset Queries (0.3), REST API Design (0.2)
- **Business Context:** Offset pagination on a high-write audit log causes duplicate and skipped items when new events arrive mid-scroll.
- **Problem:** Implement stable opaque cursor-based pagination over (created_at DESC, id DESC) for an audit events endpoint.
- **Developer Task:** Add cursor encoding/decoding and keyset SQL filtering to GET /events.
- **Technical Requirements:** Base64url-encode (created_at, id) into opaque next_cursor; Use tuple comparison (created_at, id) < (c_ts, c_id); Fetch limit + 1 rows to determine has_more without COUNT(*)
- **Functional Requirements:** Return items, next_cursor, and has_more; Reject malformed cursors with 400; Handle ties on identical created_at timestamps deterministically
- **Constraints & Edge Cases:** Empty result set returns next_cursor=null, has_more=false; New rows inserted during traversal must not shift subsequent pages; limit clamped between 1 and 100
- **API / I/O Contract:** `{"endpoint": "GET /events?cursor=<str>&limit=20", "output": {"items": "list", "next_cursor": "str | null", "has_more": "bool"}}`
- **Starter Structure:** `app/routers/events.py, app/utils/cursor.py, tests/test_events_pagination.py`
- **Public Examples:** `[{"input": "5 events, 2 with identical timestamps, limit=2", "output": "Page 1 returns 2 items + cursor; Page 2 returns next 2 without duplicates"}]`
- **Hidden Test Strategy:** Tie-breaking with identical microsecond timestamps; Mid-pagination inserts; Corrupted base64 cursor handling
- **Acceptance Criteria:** Zero duplicates or gaps across full traversal; No OFFSET or COUNT(*) used; 400 on invalid cursor
- **Evaluation Rubric:** `{"functional_correctness": 45, "database_correctness": 30, "edge_cases": 15, "code_quality": 10}`
- **Common Failure Cases:** Using created_at < cursor_ts alone (drops tied rows); Exposing raw SQL offsets inside cursor; Off-by-one returning has_more=true on exact page boundary

### CH-004 · Role-Based Access Control Middleware with Scoped Permissions (`rbac-middleware-with-scoped-permissions`)
- **Difficulty:** `MEDIUM` | **Execution Mode:** `REPOSITORY_LEVEL` | **Est. Time:** 45 min
- **Environment:** FastAPI + pytest
- **Skills & Weights:** Authorization & RBAC (0.55), FastAPI Dependencies (0.25), Security Engineering (0.2)
- **Business Context:** An organization workspace needs fine-grained role permissions (VIEWER, EDITOR, ADMIN) scoped per organization rather than globally.
- **Problem:** Implement a reusable FastAPI dependency require_permission(permission) that checks the caller's role in the target organization.
- **Developer Task:** Build role-to-permission mapping, organization membership lookup, and route-level dependency enforcement.
- **Technical Requirements:** Map roles to explicit permission sets (e.g., challenge:read, challenge:write, member:manage); Extract org_id from path/header consistently; Return 401 for unauthenticated and 403 for insufficient permissions
- **Functional Requirements:** Admin in Org A cannot mutate Org B resources; Suspended members are denied even if role is ADMIN; Support requiring multiple permissions
- **Constraints & Edge Cases:** Cross-tenant IDOR attempt; Missing org membership returns 403 (not 500); Unknown permission string raises configuration error at startup
- **API / I/O Contract:** `{"dependency": "Depends(require_permissions(['challenge:write']))", "responses": {"401": "unauthenticated", "403": "forbidden"}}`
- **Starter Structure:** `app/auth/rbac.py, app/routers/orgs.py, tests/test_rbac.py`
- **Public Examples:** `[{"input": "VIEWER calls POST /orgs/{org_id}/challenges", "output": "HTTP 403 Forbidden"}]`
- **Hidden Test Strategy:** Cross-org privilege escalation; Inactive membership check; Multi-permission AND logic
- **Acceptance Criteria:** All cross-tenant and role matrix tests pass; Clear 401 vs 403 separation
- **Evaluation Rubric:** `{"security": 40, "functional_correctness": 35, "code_quality": 15, "edge_cases": 10}`
- **Common Failure Cases:** Checking global user.role instead of org-scoped membership; Returning 401 instead of 403 on unauthorized role; Trusting client-supplied role header

### CH-005 · Background Job Queue with Retries and Dead-Letter Handling (`background-job-queue-with-exponential-backoff`)
- **Difficulty:** `HARD` | **Execution Mode:** `REPOSITORY_LEVEL` | **Est. Time:** 60 min
- **Environment:** Python 3.11+ + PostgreSQL or SQLite + pytest-asyncio
- **Skills & Weights:** Job Queues (0.45), Retry & Backoff (0.35), Concurrency Control (0.2)
- **Business Context:** Email and PDF report jobs fail silently when downstream providers blip, leaving records stuck in PROCESSING forever.
- **Problem:** Implement a persistent job processor that claims pending jobs safely, retries transient failures with exponential backoff + jitter, and moves exhausted jobs to DEAD_LETTER.
- **Developer Task:** Implement enqueue_job, claim_next_job, and process_job with max_attempts and next_run_at scheduling.
- **Technical Requirements:** Use FOR UPDATE SKIP LOCKED when claiming jobs; Compute exponential backoff: base * 2^(attempt-1); Transition to DEAD_LETTER after max_attempts
- **Functional Requirements:** Jobs scheduled in future (next_run_at > now) are not claimed early; PermanentError skips retries and dead-letters immediately; Record last_error on each failure
- **Constraints & Edge Cases:** Two concurrent workers must never claim the same job; Zero max_attempts validation; Clock consistency
- **API / I/O Contract:** `{"methods": ["enqueue_job(type, payload, max_attempts=3)", "run_worker_tick(now)"]}`
- **Starter Structure:** `app/jobs/worker.py, app/jobs/models.py, tests/test_worker.py`
- **Public Examples:** `[{"input": "Job fails twice then succeeds on 3rd attempt", "output": "Status transitions PENDING -> FAILED_RETRY -> COMPLETED"}]`
- **Hidden Test Strategy:** Concurrent worker claiming; Backoff delay bounds; Dead-letter transition on attempt == max_attempts
- **Acceptance Criteria:** Zero duplicate job executions; Accurate retry timestamps; Dead-letter state reached deterministically
- **Evaluation Rubric:** `{"concurrency_and_reliability": 35, "functional_correctness": 35, "error_handling": 20, "code_quality": 10}`
- **Common Failure Cases:** Claiming without SKIP LOCKED; Incrementing attempts after checking max_attempts (off-by-one); Swallowing exception details

### CH-006 · Memory-Bounded Streaming CSV Export Endpoint (`streaming-csv-export-endpoint`)
- **Difficulty:** `EASY` | **Execution Mode:** `REPOSITORY_LEVEL` | **Est. Time:** 35 min
- **Environment:** FastAPI + SQLAlchemy Async + pytest
- **Skills & Weights:** Streaming Responses (0.5), Memory Optimization (0.3), CSV Security (0.2)
- **Business Context:** Exporting 250,000 submission rows into a list in memory causes OOM kills on the 512MB API container.
- **Problem:** Build a StreamingResponse endpoint that streams CSV rows in chunks using server-side cursor/keyset batching and sanitizes CSV formula injection.
- **Developer Task:** Implement GET /exports/submissions.csv streaming header + batched rows without buffering the full dataset.
- **Technical Requirements:** Stream chunks via async generator; Set Content-Type: text/csv and Content-Disposition attachment header; Prefix cells starting with =, +, -, @ with a single quote
- **Functional Requirements:** Handle 0 rows (header only); Properly quote commas and newlines in cell values; Preserve UTF-8 encoding
- **Constraints & Edge Cases:** Peak memory must stay O(batch_size), not O(total_rows); Formula injection strings (=CMD|...); Embedded quotes in text fields
- **API / I/O Contract:** `{"endpoint": "GET /exports/submissions.csv", "headers": {"Content-Type": "text/csv; charset=utf-8"}}`
- **Starter Structure:** `app/routers/exports.py, tests/test_exports.py`
- **Public Examples:** `[{"input": "Row with note '=1+1' and 'a, b'", "output": "\"'=1+1\",\"a, b\""}]`
- **Hidden Test Strategy:** 50,000 row stream memory cap test; Formula injection characters; Empty table export
- **Acceptance Criteria:** Streams incrementally without full materialization; All CSV escaping & injection tests pass
- **Evaluation Rubric:** `{"functional_correctness": 40, "performance": 30, "security": 20, "code_quality": 10}`
- **Common Failure Cases:** Calling .all() and building one giant StringIO; Forgetting CSV formula sanitization; Missing Content-Disposition filename

### CH-007 · Consistent RFC 9457 Problem Details Error Handler (`structured-validation-and-problem-details-handler`)
- **Difficulty:** `EASY` | **Execution Mode:** `REPOSITORY_LEVEL` | **Est. Time:** 30 min
- **Environment:** FastAPI + Pydantic v2 + pytest
- **Skills & Weights:** Error Handling (0.5), API Design (0.3), Validation (0.2)
- **Business Context:** Frontend clients receive inconsistent error shapes across 422 validation errors, 404s, and unhandled 500s.
- **Problem:** Register global FastAPI exception handlers returning application/problem+json with type, title, status, detail, instance, and field errors.
- **Developer Task:** Implement exception handlers for RequestValidationError, HTTPException, DomainError, and unhandled Exception.
- **Technical Requirements:** Never leak stack traces or SQL strings on 500 responses; Include request_id in problem response; Map Pydantic validation errors to structured field list
- **Functional Requirements:** Set Content-Type: application/problem+json; Preserve HTTP status codes; Log internal traceback with request_id on 500
- **Constraints & Edge Cases:** Non-JSON-serializable objects inside Pydantic ctx; Nested array field paths (items.0.price); Custom headers on HTTPException preserved
- **API / I/O Contract:** `{"content_type": "application/problem+json", "body": {"type": "str", "title": "str", "status": "int", "detail": "str", "errors": "list | None"}}`
- **Starter Structure:** `app/core/errors.py, app/main.py, tests/test_errors.py`
- **Public Examples:** `[{"input": "POST /items with negative price", "output": "422 application/problem+json with errors=[{field: 'price', message: '...'}]"}]`
- **Hidden Test Strategy:** Unhandled ZeroDivisionError redaction; Nested body validation path; Custom WWW-Authenticate header preservation on 401
- **Acceptance Criteria:** Zero stack trace leakage on 500; Uniform problem+json shape across all error classes
- **Evaluation Rubric:** `{"error_handling": 45, "functional_correctness": 30, "security": 15, "code_quality": 10}`
- **Common Failure Cases:** Returning default FastAPI {detail: [...]} on 422; Crashing inside exception handler on ValueError in ctx; Dropping 401 headers

### CH-008 · Optimistic Locking for Inventory Reservation (`optimistic-locking-inventory-reservation`)
- **Difficulty:** `MEDIUM` | **Execution Mode:** `REPOSITORY_LEVEL` | **Est. Time:** 45 min
- **Environment:** FastAPI + PostgreSQL 17 + SQLAlchemy
- **Skills & Weights:** Optimistic Locking (0.5), Concurrency Control (0.3), PostgreSQL Transactions (0.2)
- **Business Context:** Two concurrent checkout requests read stock=1 and both decrement it, overselling limited-edition inventory.
- **Problem:** Implement version-checked conditional updates (WHERE id = :id AND version = :v AND stock >= :qty) with bounded retries on version conflict.
- **Developer Task:** Implement reserve_stock(db, sku_id, qty) using optimistic concurrency control and atomic version increment.
- **Technical Requirements:** Increment version column on every stock update; Retry up to 3 times on stale version conflict; Raise InsufficientStockError if stock < qty and ConflictError if retries exhausted
- **Functional Requirements:** Stock must never go negative; Concurrent reservations for last unit: exactly one succeeds
- **Constraints & Edge Cases:** qty <= 0 rejected with 400; Unknown SKU returns 404; No pessimistic SELECT FOR UPDATE allowed
- **API / I/O Contract:** `{"endpoint": "POST /inventory/{sku_id}/reserve", "body": {"quantity": "int > 0"}}`
- **Starter Structure:** `app/services/inventory.py, app/models/inventory.py, tests/test_inventory.py`
- **Public Examples:** `[{"input": "Stock=1, 5 concurrent requests for qty=1", "output": "1 returns 200 (stock=0), 4 return 409 Insufficient stock"}]`
- **Hidden Test Strategy:** 10-way concurrent race test; Version increment verification; Retry exhaustion handling
- **Acceptance Criteria:** Zero overselling under 10-way concurrency; Version column incremented accurately
- **Evaluation Rubric:** `{"concurrency_and_reliability": 45, "functional_correctness": 35, "error_handling": 10, "code_quality": 10}`
- **Common Failure Cases:** Read-modify-write in Python without WHERE version = :v; Infinite retry loop; Returning 500 instead of 409 on conflict

### CH-009 · Tenant-Isolated Soft Delete and Restore Workflow (`multi-tenant-soft-delete-and-restore-api`)
- **Difficulty:** `EASY` | **Execution Mode:** `REPOSITORY_LEVEL` | **Est. Time:** 35 min
- **Environment:** FastAPI + PostgreSQL 17 + SQLAlchemy
- **Skills & Weights:** Data Lifecycle (0.4), PostgreSQL Constraints (0.35), API Design (0.25)
- **Business Context:** Users accidentally delete projects and need a 30-day restore window, while still being able to reuse slugs of deleted projects.
- **Problem:** Implement soft delete (deleted_at timestamp) with partial unique index on (org_id, slug) WHERE deleted_at IS NULL and safe restore conflict handling.
- **Developer Task:** Implement DELETE /projects/{id}, POST /projects/{id}/restore, and exclude soft-deleted rows from list/get queries.
- **Technical Requirements:** Partial unique index for active slugs; Restore checks if slug was taken by a newer active project and returns 409; List/Get exclude deleted_at IS NOT NULL
- **Functional Requirements:** Soft deleting is idempotent or returns 404 on second delete; Restoring an active project is a no-op or 409 per spec
- **Constraints & Edge Cases:** Slug collision upon restore; Cross-org access returns 404
- **API / I/O Contract:** `{"endpoints": ["DELETE /projects/{id}", "POST /projects/{id}/restore"]}`
- **Starter Structure:** `app/routers/projects.py, app/models/project.py, tests/test_soft_delete.py`
- **Public Examples:** `[{"input": "Delete slug='alpha', create new 'alpha', try restore old", "output": "Restore fails with 409 Slug already in use"}]`
- **Hidden Test Strategy:** Partial unique index behavior; Cross-org isolation; Restore after retention window expired
- **Acceptance Criteria:** Deleted projects hidden from reads; Slug reuse works; Restore conflict handled cleanly
- **Evaluation Rubric:** `{"database_correctness": 40, "functional_correctness": 35, "edge_cases": 15, "code_quality": 10}`
- **Common Failure Cases:** Using global UNIQUE(org_id, slug) blocking slug reuse; Forgetting deleted_at IS NULL filter on one endpoint

### CH-010 · Pre-Signed Object Upload Initiation & Verification API (`multipart-presigned-upload-workflow`)
- **Difficulty:** `MEDIUM` | **Execution Mode:** `REPOSITORY_LEVEL` | **Est. Time:** 45 min
- **Environment:** FastAPI + S3-compatible mock (MinIO/moto) + pytest
- **Skills & Weights:** Object Storage (0.45), Security Engineering (0.3), API Design (0.25)
- **Business Context:** Routing large artifact uploads through the API server saturates worker bandwidth.
- **Problem:** Implement a two-step upload flow: POST /uploads/presign validates MIME/size and issues a short-lived signed PUT URL; POST /uploads/{id}/complete verifies object existence and size in storage.
- **Developer Task:** Implement presign and complete endpoints with server-generated object keys and storage HEAD verification.
- **Technical Requirements:** Allowlist MIME types (application/zip, text/plain); Enforce max file size 25MB; Generate UUID object key server-side (never trust client filename as key)
- **Functional Requirements:** Complete fails with 400 if object was not uploaded to storage; Complete fails with 409 if already finalized; Presigned URL expires in 300s
- **Constraints & Edge Cases:** Path traversal in filename (../../etc/passwd); Client uploads larger file than declared; Duplicate complete call
- **API / I/O Contract:** `{"endpoints": ["POST /uploads/presign", "POST /uploads/{id}/complete"]}`
- **Starter Structure:** `app/routers/uploads.py, app/services/storage.py, tests/test_uploads.py`
- **Public Examples:** `[{"input": "Presign with content_type='application/x-msdownload'", "output": "HTTP 400 Unsupported media type"}]`
- **Hidden Test Strategy:** Path traversal filename sanitization; Missing S3 object on complete; Expired upload record
- **Acceptance Criteria:** Server-controlled object keys; HEAD verification enforced; All security & edge cases pass
- **Evaluation Rubric:** `{"security": 35, "functional_correctness": 35, "error_handling": 20, "code_quality": 10}`
- **Common Failure Cases:** Using raw client filename in S3 key; Marking upload complete without checking storage HEAD

### CH-011 · Graceful Shutdown and In-Flight Request Draining (`graceful-shutdown-in-flight-request-draining`)
- **Difficulty:** `MEDIUM` | **Execution Mode:** `REPOSITORY_LEVEL` | **Est. Time:** 40 min
- **Environment:** FastAPI + Uvicorn/asyncio + pytest
- **Skills & Weights:** Service Lifecycle (0.5), Concurrency Control (0.3), Reliability (0.2)
- **Business Context:** Rolling Kubernetes deployments drop active requests with 502s because the app stops immediately on SIGTERM.
- **Problem:** Implement readiness state flipping (/readyz -> 503) on shutdown signal and an in-flight request tracker that waits up to drain_timeout before closing DB/queue pools.
- **Developer Task:** Implement LifespanManager middleware and /readyz endpoint.
- **Technical Requirements:** Track active request count atomically; Return 503 on /readyz once draining starts; Await active requests to reach 0 or timeout cleanly
- **Functional Requirements:** In-flight requests started before SIGTERM complete with 200; New requests during drain get 503 or Connection: close
- **Constraints & Edge Cases:** Zero active requests shuts down immediately; Hung request respects drain_timeout_seconds
- **API / I/O Contract:** `{"endpoints": ["GET /healthz", "GET /readyz"]}`
- **Starter Structure:** `app/core/lifecycle.py, app/main.py, tests/test_lifecycle.py`
- **Public Examples:** `[{"input": "Trigger shutdown while 1s request is in flight", "output": "/readyz returns 503 immediately; in-flight request finishes 200"}]`
- **Hidden Test Strategy:** Timeout enforcement on stuck request; Counter decrement on exception inside handler
- **Acceptance Criteria:** No leaked active request count on handler exception; Readiness flips before drain wait
- **Evaluation Rubric:** `{"concurrency_and_reliability": 45, "functional_correctness": 35, "edge_cases": 20}`
- **Common Failure Cases:** Forgetting try/finally around active counter; Closing DB pool before draining finishes

### CH-012 · Deterministic Feature Flag & Percentage Rollout Engine (`feature-flag-evaluation-engine`)
- **Difficulty:** `EASY` | **Execution Mode:** `FUNCTION_LEVEL` | **Est. Time:** 35 min
- **Environment:** Python 3.11+ or Node 20+
- **Skills & Weights:** Feature Flags (0.5), Deterministic Hashing (0.3), API Design (0.2)
- **Business Context:** A product team needs sticky percentage rollouts and user-attribute targeting without external SaaS latency.
- **Problem:** Implement evaluate_flag(flag_config, context) supporting kill-switch, explicit allowlists, rule predicates, and sticky SHA-256 percentage bucketing.
- **Developer Task:** Implement deterministic bucket_for(flag_key, user_id) in [0, 99] and rule evaluation order.
- **Technical Requirements:** Evaluate in order: enabled check -> allowlist -> rules -> percentage rollout; Use stable hash (SHA-256 of flag_key:user_id) mod 100; Support eq, in, contains operators
- **Functional Requirements:** Same user+flag always lands in same bucket; Increasing rollout from 10% to 25% keeps all 10% users enabled
- **Constraints & Edge Cases:** Missing context attribute in rule evaluates rule to false (no KeyError); 0% and 100% boundary cases
- **API / I/O Contract:** `{"method": "evaluate_flag(flag: dict, ctx: dict) -> bool"}`
- **Starter Structure:** `flags.py, tests/test_flags.py`
- **Public Examples:** `[{"input": "rollout_pct=25, 1000 user IDs", "output": "Monotonic inclusion & ~25% true"}]`
- **Hidden Test Strategy:** Monotonicity check from 10% -> 50%; Missing user attributes; Unicode user IDs
- **Acceptance Criteria:** 100% deterministic across process restarts; Monotonic rollout property holds
- **Evaluation Rubric:** `{"functional_correctness": 50, "edge_cases": 30, "code_quality": 20}`
- **Common Failure Cases:** Using Python built-in hash() which is randomized per process; Crashing on missing ctx attributes

### CH-013 · Immutable Audit Log Service with PII Redaction (`audit-log-middleware-with-pii-redaction`)
- **Difficulty:** `MEDIUM` | **Execution Mode:** `REPOSITORY_LEVEL` | **Est. Time:** 40 min
- **Environment:** FastAPI + PostgreSQL + pytest
- **Skills & Weights:** Audit Logging (0.45), Data Privacy (0.35), Middleware (0.2)
- **Business Context:** Compliance audits require logging admin mutations while guaranteeing passwords, tokens, and secrets are never persisted.
- **Problem:** Build an audit logging helper and middleware that records actor, action, target, diff, and recursively redacts sensitive keys.
- **Developer Task:** Implement redact_sensitive(obj) and record_audit_event(db, ...) integrated into admin endpoints.
- **Technical Requirements:** Recursively redact keys matching password, token, secret, api_key, authorization (case-insensitive); Never mutate the caller's original dict; Persist audit record in same DB transaction as mutation
- **Functional Requirements:** Rollback of main mutation must also roll back audit log; Nested dicts and lists of dicts are redacted
- **Constraints & Edge Cases:** Circular or deeply nested payloads; Non-dict JSON primitives
- **API / I/O Contract:** `{"method": "record_audit_event(db, actor_id, action, resource_type, resource_id, metadata)"}`
- **Starter Structure:** `app/services/audit.py, tests/test_audit.py`
- **Public Examples:** `[{"input": "{\"user\": {\"api_key\": \"sk_live_123\", \"role\": \"ADMIN\"}}", "output": "{\"user\": {\"api_key\": \"[REDACTED]\", \"role\": \"ADMIN\"}}"}]`
- **Hidden Test Strategy:** Deeply nested list/dict redaction; Transaction rollback atomicity; Original dict immutability
- **Acceptance Criteria:** Zero sensitive values persisted; Transactional atomicity verified
- **Evaluation Rubric:** `{"security": 40, "functional_correctness": 35, "database_correctness": 15, "code_quality": 10}`
- **Common Failure Cases:** Mutating request payload in place; Only redacting top-level keys

### CH-014 · ETag Generation and Conditional GET (304 Not Modified) (`etags-and-conditional-http-caching`)
- **Difficulty:** `EASY` | **Execution Mode:** `REPOSITORY_LEVEL` | **Est. Time:** 30 min
- **Environment:** FastAPI + pytest
- **Skills & Weights:** HTTP Caching (0.6), REST API Design (0.4)
- **Business Context:** Clients polling large challenge specifications every few seconds waste bandwidth re-downloading unchanged JSON.
- **Problem:** Add strong/weak ETag generation and If-None-Match handling to GET /challenges/{id} returning 304 Not Modified with empty body when unchanged.
- **Developer Task:** Implement ETag middleware/helper and integrate with challenge detail endpoint.
- **Technical Requirements:** Compute deterministic SHA-256 ETag over canonical JSON or updated_at+version; Handle quoted and comma-separated If-None-Match headers; Include ETag and Cache-Control headers on both 200 and 304
- **Functional Requirements:** Return 304 with no body when ETag matches; Return 200 with new ETag after challenge update
- **Constraints & Edge Cases:** Weak ETag W/"..." comparison; Wildcard If-None-Match: *
- **API / I/O Contract:** `{"headers_in": ["If-None-Match"], "headers_out": ["ETag", "Cache-Control"]}`
- **Starter Structure:** `app/utils/http_cache.py, tests/test_etag.py`
- **Public Examples:** `[{"input": "GET with matching If-None-Match", "output": "304 Not Modified, empty body, ETag header present"}]`
- **Hidden Test Strategy:** Multiple ETags in header; Cache invalidation after PATCH
- **Acceptance Criteria:** 304 returned with empty body; ETag changes on resource mutation
- **Evaluation Rubric:** `{"functional_correctness": 60, "edge_cases": 25, "code_quality": 15}`
- **Common Failure Cases:** Returning JSON body on 304; Non-deterministic dict key ordering in hash

### CH-015 · Transactional Bulk Import API with Row-Level Error Report (`bulk-import-with-partial-failure-reporting`)
- **Difficulty:** `MEDIUM` | **Execution Mode:** `REPOSITORY_LEVEL` | **Est. Time:** 45 min
- **Environment:** FastAPI + PostgreSQL + pytest
- **Skills & Weights:** Batch Processing (0.45), PostgreSQL Savepoints (0.35), Validation (0.2)
- **Business Context:** Admins importing 500 test cases lose the whole batch if row 412 has a duplicate sequence number.
- **Problem:** Build POST /challenges/{id}/test-cases/bulk supporting atomic (all-or-nothing) and partial (savepoint per item) modes with structured per-row results.
- **Developer Task:** Implement bulk endpoint using SQLAlchemy begin_nested() savepoints in partial mode.
- **Technical Requirements:** Support mode='atomic' | 'partial'; In partial mode, isolate DB IntegrityError per row using SAVEPOINT; Limit batch size to 500 items
- **Functional Requirements:** Return summary {created, failed, results: [{index, status, error}]}; Atomic mode rolls back all rows if any row fails
- **Constraints & Edge Cases:** Duplicate sequence within same payload; Batch > 500 returns 422
- **API / I/O Contract:** `{"endpoint": "POST /challenges/{id}/test-cases/bulk", "body": {"mode": "atomic|partial", "items": "list"}}`
- **Starter Structure:** `app/routers/bulk_import.py, tests/test_bulk_import.py`
- **Public Examples:** `[{"input": "3 items, 2nd invalid, mode='partial'", "output": "created=2, failed=1, row 1 & 3 persisted"}]`
- **Hidden Test Strategy:** Savepoint rollback preserves earlier valid rows; Atomic rollback leaves 0 rows
- **Acceptance Criteria:** Both modes behave accurately; No session InvalidRequestError after IntegrityError
- **Evaluation Rubric:** `{"database_correctness": 40, "functional_correctness": 35, "error_handling": 15, "code_quality": 10}`
- **Common Failure Cases:** Forgetting begin_nested(), poisoning the whole session on first IntegrityError

### CH-016 · API Key Generation, Hashing, and Zero-Downtime Rotation (`api-key-lifecycle-and-rotation-service`)
- **Difficulty:** `MEDIUM` | **Execution Mode:** `REPOSITORY_LEVEL` | **Est. Time:** 45 min
- **Environment:** FastAPI + PostgreSQL + pytest
- **Skills & Weights:** Authentication (0.45), Security Engineering (0.35), API Design (0.2)
- **Business Context:** External CI integrations need long-lived API keys that can be rotated with a grace period without breaking running pipelines.
- **Problem:** Implement API key issuance (return plaintext once, store SHA-256 hash + prefix), authentication dependency, and rotation with configurable grace window.
- **Developer Task:** Build create_api_key, authenticate_api_key, and rotate_api_key.
- **Technical Requirements:** Generate 32-byte cryptographic random token with sk_live_ prefix; Store only hash + 8-char prefix; compare with hmac.compare_digest; Rotation creates new key and sets old key expires_at = now + grace_hours
- **Functional Requirements:** Plaintext key never retrievable after creation; Revoked or expired keys return 401; Update last_used_at on valid auth
- **Constraints & Edge Cases:** Concurrent rotation of same key; Grace period = 0 revokes immediately
- **API / I/O Contract:** `{"endpoints": ["POST /api-keys", "POST /api-keys/{id}/rotate", "DELETE /api-keys/{id}"]}`
- **Starter Structure:** `app/services/api_keys.py, tests/test_api_keys.py`
- **Public Examples:** `[{"input": "Rotate key with 24h grace", "output": "Both old and new keys authenticate during 24h; old fails after"}]`
- **Hidden Test Strategy:** Hash storage verification (no plaintext in DB); Expired grace key rejection
- **Acceptance Criteria:** Plaintext never stored; Constant-time comparison; Grace window honored
- **Evaluation Rubric:** `{"security": 45, "functional_correctness": 35, "edge_cases": 20}`
- **Common Failure Cases:** Storing raw API key in DB; Not invalidating old key after grace period

### CH-017 · Server-Sent Events (SSE) Live Evaluation Progress Stream (`server-sent-events-live-evaluation-stream`)
- **Difficulty:** `MEDIUM` | **Execution Mode:** `REPOSITORY_LEVEL` | **Est. Time:** 45 min
- **Environment:** FastAPI + asyncio + httpx
- **Skills & Weights:** Real-time Streaming (0.5), Async Python (0.3), API Design (0.2)
- **Business Context:** Polling /status every second creates unnecessary DB load while candidates wait for test execution.
- **Problem:** Implement GET /submissions/{id}/stream returning text/event-stream events as test cases complete, closing cleanly on terminal state or client disconnect.
- **Developer Task:** Implement SSE generator with event IDs, heartbeat comments, and ownership verification.
- **Technical Requirements:** Format valid SSE frames (id:, event:, data:\n\n); Emit heartbeat comment every 15s; Close stream on COMPLETED or SYSTEM_ERROR
- **Functional Requirements:** Support Last-Event-ID resume without replaying older events; Return 404 if submission belongs to another user
- **Constraints & Edge Cases:** Client disconnect must cancel background subscription cleanly; Terminal submission returns final event immediately and closes
- **API / I/O Contract:** `{"endpoint": "GET /submissions/{id}/stream", "content_type": "text/event-stream"}`
- **Starter Structure:** `app/routers/stream.py, tests/test_sse.py`
- **Public Examples:** `[{"input": "Stream submission with 3 tests", "output": "3 test_result events followed by completed event and EOF"}]`
- **Hidden Test Strategy:** Last-Event-ID replay filtering; Unauthorized user 404 check; Clean cancellation
- **Acceptance Criteria:** Valid SSE framing; Clean stream termination; Ownership enforced
- **Evaluation Rubric:** `{"functional_correctness": 45, "concurrency_and_reliability": 30, "security": 15, "code_quality": 10}`
- **Common Failure Cases:** Missing double newline in SSE frame; Infinite loop after client disconnects

### CH-018 · Exact Sliding-Window Log Rate Limiter (`sliding-window-log-rate-limiter`)
- **Difficulty:** `MEDIUM` | **Execution Mode:** `FUNCTION_LEVEL` | **Est. Time:** 40 min
- **Environment:** Python 3.11+ or Node 20+
- **Skills & Weights:** Rate Limiting (0.55), Data Structures (0.25), Performance (0.2)
- **Business Context:** Fixed-window rate limiters allow 2x traffic spikes across minute boundaries (e.g., 100 requests at 12:00:59 and 100 at 12:01:01).
- **Problem:** Implement an exact sliding-window rate limiter that prevents boundary-burst exploits and prunes expired timestamps.
- **Developer Task:** Implement SlidingWindowLimiter(max_requests, window_seconds, clock) with check(key).
- **Technical Requirements:** Evict entries older than now - window_seconds; Bound memory by pruning empty keys; Return exact reset_after_seconds based on oldest timestamp in window
- **Functional Requirements:** Reject request if active window count == max_requests; Boundary bursts across fixed intervals must be blocked
- **Constraints & Edge Cases:** 100,000 requests across 1,000 keys must run in < 200ms; Exact boundary timestamp (now - ts == window_seconds) counts as expired
- **API / I/O Contract:** `{"method": "check(key: str) -> {allowed: bool, remaining: int, reset_after: float}"}`
- **Starter Structure:** `sliding_limiter.py, tests/test_sliding_limiter.py`
- **Public Examples:** `[{"input": "5 requests at t=59s, 1 request at t=61s (window=60s)", "output": "6th request rejected; reset_after=58.0"}]`
- **Hidden Test Strategy:** Boundary-burst test; Memory pruning after window expiry; Exact expiry boundary
- **Acceptance Criteria:** No 2x boundary burst possible; Expired timestamps evicted
- **Evaluation Rubric:** `{"functional_correctness": 45, "performance": 30, "edge_cases": 15, "code_quality": 10}`
- **Common Failure Cases:** Off-by-one at ts == now - window_seconds; Never cleaning up expired keys (memory leak)

### CH-019 · In-Flight Request Coalescing (Singleflight) Service (`request-deduplication-and-coalescing-proxy`)
- **Difficulty:** `HARD` | **Execution Mode:** `FUNCTION_LEVEL` | **Est. Time:** 50 min
- **Environment:** Python 3.11+ asyncio or Go/Node
- **Skills & Weights:** Concurrency Control (0.55), Async Python (0.3), Error Handling (0.15)
- **Business Context:** When a popular challenge's cache expires, 200 concurrent users trigger identical expensive DB aggregations simultaneously (cache stampede).
- **Problem:** Implement a Singleflight group so concurrent callers requesting the same key share one in-flight execution and receive the same result or exception.
- **Developer Task:** Implement Singleflight.do(key, fn) ensuring fn executes once for concurrent callers and cleans up key afterwards.
- **Technical Requirements:** Share asyncio.Future / Task across concurrent callers for same key; Clean up in-flight entry in finally block even if fn raises; Subsequent call after completion starts a fresh execution
- **Functional Requirements:** 50 concurrent calls execute fn exactly once; If fn raises, all waiting callers receive the error; Different keys execute in parallel without blocking each other
- **Constraints & Edge Cases:** One waiter cancelling must not cancel the shared work for other waiters; Exception propagation to all waiters
- **API / I/O Contract:** `{"method": "async do(key: str, fn: Callable[[], Awaitable[T]]) -> T"}`
- **Starter Structure:** `singleflight.py, tests/test_singleflight.py`
- **Public Examples:** `[{"input": "50 concurrent do('k1', slow_fetch)", "output": "slow_fetch called once; all 50 receive same result"}]`
- **Hidden Test Strategy:** Cancellation of one caller while others wait; Failure propagation + subsequent recovery call; Parallelism across keys
- **Acceptance Criteria:** Single execution per concurrent wave; No stuck keys after error; Waiter cancellation safety
- **Evaluation Rubric:** `{"concurrency_and_reliability": 50, "error_handling": 25, "edge_cases": 15, "code_quality": 10}`
- **Common Failure Cases:** Awaiting task directly so one cancelled caller cancels everyone; Leaking key in dict when fn raises

### CH-020 · Enforced State Machine for Evaluation Lifecycle (`strict-state-machine-for-submission-lifecycle`)
- **Difficulty:** `EASY` | **Execution Mode:** `FUNCTION_LEVEL` | **Est. Time:** 30 min
- **Environment:** Python 3.11+ + pytest
- **Skills & Weights:** State Machines (0.5), Domain Modeling (0.3), Error Handling (0.2)
- **Business Context:** Workers occasionally overwrite COMPLETED submissions back to PROCESSING during message redelivery.
- **Problem:** Implement an explicit state-transition guard for SubmissionStatus (QUEUED -> PROCESSING -> COMPLETED | SYSTEM_ERROR) with atomic conditional persistence.
- **Developer Task:** Implement transition_submission(current, target) and apply conditional UPDATE WHERE status = :expected.
- **Technical Requirements:** Allow only valid transitions: QUEUED->PROCESSING, QUEUED->SYSTEM_ERROR, PROCESSING->COMPLETED, PROCESSING->SYSTEM_ERROR; Raise InvalidTransitionError on illegal transitions; Prevent terminal states from transitioning
- **Functional Requirements:** COMPLETED -> PROCESSING raises InvalidTransitionError; Idempotent self-transition rejected or explicitly handled per spec
- **Constraints & Edge Cases:** Every state pair in transition matrix tested; Concurrent transition race returns 0 rows updated
- **API / I/O Contract:** `{"method": "transition(from_status: SubmissionStatus, to_status: SubmissionStatus) -> SubmissionStatus"}`
- **Starter Structure:** `state_machine.py, tests/test_state_machine.py`
- **Public Examples:** `[{"input": "transition(COMPLETED, PROCESSING)", "output": "Raises InvalidTransitionError"}]`
- **Hidden Test Strategy:** Exhaustive 4x4 transition matrix; Concurrent conditional update test
- **Acceptance Criteria:** All 16 transition pairs verified; Terminal states immutable
- **Evaluation Rubric:** `{"functional_correctness": 50, "error_handling": 30, "code_quality": 20}`
- **Common Failure Cases:** Using if/else chains that miss edge transitions; Allowing SYSTEM_ERROR -> COMPLETED

## Database Engineering

### CH-021 · Migrate Nested MongoDB Documents to Normalized PostgreSQL (`mongodb-to-postgresql-data-migration`)
- **Difficulty:** `HARD` | **Execution Mode:** `REPOSITORY_LEVEL` | **Est. Time:** 60 min
- **Environment:** Python 3.11+ + PostgreSQL 17 + pytest
- **Skills & Weights:** Data Migration (0.45), PostgreSQL Schema Design (0.35), Data Integrity (0.2)
- **Business Context:** A legacy service stored orders with embedded line_items and shipping addresses in MongoDB JSON documents, causing reporting and referential integrity pain.
- **Problem:** Write an idempotent migration script that transforms exported MongoDB JSON documents into normalized PostgreSQL tables (customers, orders, order_items) while preserving legacy IDs and monetary precision.
- **Developer Task:** Implement migrate_documents(docs, db) handling dirty/missing fields, deduplicating customers by email, and converting float prices to integer cents.
- **Technical Requirements:** Use Decimal/integer cents (never float arithmetic); Map Mongo _id to legacy_mongo_id unique column for idempotency; Batch inserts inside a transaction
- **Functional Requirements:** Re-running migration on same JSON produces zero duplicates; Malformed records go to dead-letter list without aborting valid batches unless fatal
- **Constraints & Edge Cases:** Missing optional shipping_zip; Duplicate customer emails across documents; Float rounding like 19.99 * 100 = 1998.9999
- **API / I/O Contract:** `{"method": "async migrate_orders(docs: list[dict], db: AsyncSession) -> MigrationSummary"}`
- **Starter Structure:** `migrations/mongo_to_pg.py, app/models/orders.py, tests/test_migration.py`
- **Public Examples:** `[{"input": "2 orders for same customer email", "output": "1 customer row, 2 order rows, idempotent on re-run"}]`
- **Hidden Test Strategy:** Float precision edge cases (19.99, 0.1+0.2); Re-run idempotency; Referential integrity verification
- **Acceptance Criteria:** Exact cent values preserved; Zero duplicate customers or orders on rerun
- **Evaluation Rubric:** `{"database_correctness": 45, "functional_correctness": 30, "edge_cases": 15, "code_quality": 10}`
- **Common Failure Cases:** int(price * 100) causing 1998 cents instead of 1999; Creating duplicate customer rows

### CH-022 · Optimize Slow Submission Leaderboard Query with Indexes (`optimize-slow-query-with-composite-indexes`)
- **Difficulty:** `MEDIUM` | **Execution Mode:** `ENVIRONMENT_LEVEL` | **Est. Time:** 45 min
- **Environment:** PostgreSQL 17 with EXPLAIN ANALYZE
- **Skills & Weights:** PostgreSQL Indexing (0.55), Query Optimization (0.35), SQL (0.1)
- **Business Context:** The challenge leaderboard query takes 1.8s on 200,000 submissions due to sequential scans and filesorts.
- **Problem:** Analyze the slow query with EXPLAIN (ANALYZE, BUFFERS), design the optimal partial/composite index(es), and rewrite any non-sargable predicates.
- **Developer Task:** Write a SQL migration adding indexes and an optimized query achieving Index Scan / Index Only Scan under 20ms.
- **Technical Requirements:** Eliminate Seq Scan on submissions; Use sargable predicates (avoid wrapping indexed columns in functions like LOWER() or DATE()); Include DESC / NULLS LAST ordering alignment
- **Functional Requirements:** Return identical top-50 results as baseline query; Execution time < 20ms on 200k seeded rows
- **Constraints & Edge Cases:** Ties broken by execution_time ASC, submitted_at ASC; Filter WHERE status = 'COMPLETED' AND verdict = 'PASSED'
- **API / I/O Contract:** `{"deliverables": ["sql/indexes.sql", "sql/leaderboard_query.sql"]}`
- **Starter Structure:** `sql/slow_query.sql, sql/indexes.sql, tests/test_query_plan.py`
- **Public Examples:** `[{"input": "EXPLAIN ANALYZE before vs after", "output": "Seq Scan (1800ms) -> Index Scan (4ms)"}]`
- **Hidden Test Strategy:** Assert EXPLAIN plan contains no Seq Scan on submissions; Result parity with baseline; Buffer reads reduction
- **Acceptance Criteria:** No Seq Scan in EXPLAIN; Exact result parity; Latency < 20ms
- **Evaluation Rubric:** `{"performance": 45, "database_correctness": 40, "code_quality": 15}`
- **Common Failure Cases:** Adding single-column indexes that Postgres cannot use for sort; Non-sargable EXTRACT(YEAR FROM submitted_at)

### CH-023 · Fix N+1 Database Query Problem in Nested API Response (`fix-n-plus-one-query-in-challenge-list`)
- **Difficulty:** `EASY` | **Execution Mode:** `REPOSITORY_LEVEL` | **Est. Time:** 30 min
- **Environment:** FastAPI + SQLAlchemy Async + PostgreSQL
- **Skills & Weights:** ORM Performance (0.55), SQLAlchemy (0.35), Debugging (0.1)
- **Business Context:** Listing 50 challenges with their skills and submission counts triggers 101 SQL queries per page load.
- **Problem:** Refactor the challenge listing service to load challenges, skills, and aggregate counts in <= 3 SQL queries using selectinload/joinedload and SQL aggregation.
- **Developer Task:** Eliminate lazy/per-row queries in list_challenges_with_stats and verify with SQLAlchemy query counter.
- **Technical Requirements:** Use selectinload for many-to-many skills; Use a single grouped subquery/JOIN for submission counts; Assert query count <= 3 regardless of page size
- **Functional Requirements:** Output JSON matches original schema identically; Zero MissingGreenlet errors in async mode
- **Constraints & Edge Cases:** Challenges with 0 skills or 0 submissions must still appear (LEFT OUTER JOIN)
- **API / I/O Contract:** `{"endpoint": "GET /api/v1/challenges?limit=50"}`
- **Starter Structure:** `app/services/challenges_service.py, tests/test_query_count.py`
- **Public Examples:** `[{"input": "50 challenges, 3 skills each", "output": "Query count drops from 101 to 2"}]`
- **Hidden Test Strategy:** SQLAlchemy before_cursor_execute counter assertion with 50 rows; 0-skill challenge inclusion
- **Acceptance Criteria:** Total SQL queries <= 3 for 50 challenges; Exact output parity
- **Evaluation Rubric:** `{"performance": 45, "database_correctness": 40, "code_quality": 15}`
- **Common Failure Cases:** Using INNER JOIN dropping challenges with 0 submissions; Triggering lazy load during Pydantic serialization

### CH-024 · Zero-Downtime Expand-and-Contract Column Split Migration (`zero-downtime-schema-migration-expand-contract`)
- **Difficulty:** `HARD` | **Execution Mode:** `REPOSITORY_LEVEL` | **Est. Time:** 55 min
- **Environment:** PostgreSQL 17 + Alembic + pytest
- **Skills & Weights:** Schema Migrations (0.5), Zero-Downtime Deployment (0.3), PostgreSQL (0.2)
- **Business Context:** Renaming/splitting user.full_name into first_name and last_name directly breaks running v1 application pods during deploy.
- **Problem:** Implement a 3-phase Alembic migration (Expand nullable columns + dual-write trigger/backfill -> Backfill in batches -> Contract) without table locks or v1/v2 downtime.
- **Developer Task:** Write expand migration, batched backfill script, and contract migration while testing v1 and v2 compatibility.
- **Technical Requirements:** Expand adds nullable columns without ACCESS EXCLUSIVE lock rewrite; Batched backfill updates 1,000 rows per transaction; NOT NULL constraint added via NOT VALID + VALIDATE CONSTRAINT
- **Functional Requirements:** v1 writes to full_name remain readable by v2; Multi-word names split cleanly; single-word names set last_name=NULL
- **Constraints & Edge Cases:** Empty string or extra whitespace; Backfill idempotency
- **API / I/O Contract:** `{"deliverables": ["alembic/versions/001_expand.py", "scripts/backfill.py", "alembic/versions/002_contract.py"]}`
- **Starter Structure:** `alembic/versions/, scripts/backfill.py, tests/test_zero_downtime.py`
- **Public Examples:** `[{"input": "v1 inserts 'Ada Lovelace' during expand phase", "output": "v2 reads first_name='Ada', last_name='Lovelace'"}]`
- **Hidden Test Strategy:** v1/v2 interleaved writes; NOT VALID constraint verification; Clean downgrade
- **Acceptance Criteria:** Zero data loss across phases; Safe downgrade path
- **Evaluation Rubric:** `{"database_correctness": 45, "concurrency_and_reliability": 35, "edge_cases": 20}`
- **Common Failure Cases:** ALTER TABLE ADD COLUMN ... NOT NULL DEFAULT without batching or locking check; Breaking v1 inserts in phase 1

### CH-025 · Prevent Double-Booking Using PostgreSQL Exclusion Constraints (`prevent-overlapping-bookings-with-exclusion-constraint`)
- **Difficulty:** `MEDIUM` | **Execution Mode:** `ENVIRONMENT_LEVEL` | **Est. Time:** 40 min
- **Environment:** PostgreSQL 17 (btree_gist extension)
- **Skills & Weights:** PostgreSQL Constraints (0.55), Concurrency Control (0.3), SQL (0.15)
- **Business Context:** Interview scheduling allows two recruiters to book the same candidate/interviewer at overlapping time slots under concurrency.
- **Problem:** Enforce non-overlapping time ranges per interviewer at the database level using TSTZRANGE and EXCLUDE USING gist, and handle ExclusionViolationError in the API.
- **Developer Task:** Add btree_gist exclusion constraint and POST /bookings returning 409 on overlap.
- **Technical Requirements:** Use [start, end) half-open TSTZRANGE so back-to-back bookings (10:00-11:00 and 11:00-12:00) are allowed; Ignore cancelled bookings via WHERE (status <> 'CANCELLED')
- **Functional Requirements:** Overlapping concurrent inserts: one succeeds, one returns 409; Cancelled slot can be rebooked
- **Constraints & Edge Cases:** start_time >= end_time rejected with 422; Adjacent intervals must succeed
- **API / I/O Contract:** `{"endpoint": "POST /bookings", "body": {"interviewer_id": "uuid", "start_at": "iso8601", "end_at": "iso8601"}}`
- **Starter Structure:** `app/models/booking.py, app/routers/bookings.py, tests/test_bookings.py`
- **Public Examples:** `[{"input": "10:00-11:00 and 10:30-11:30 for same interviewer", "output": "Second request returns 409 Conflict"}]`
- **Hidden Test Strategy:** Adjacent intervals 10-11 & 11-12; Rebooking after cancel; Concurrent race
- **Acceptance Criteria:** DB rejects overlap even on raw SQL; Adjacent slots allowed
- **Evaluation Rubric:** `{"database_correctness": 50, "concurrency_and_reliability": 30, "error_handling": 20}`
- **Common Failure Cases:** Using closed range [] blocking back-to-back slots; Application-only check without DB constraint

### CH-026 · Transactional Outbox Pattern for Reliable Event Publishing (`transactional-outbox-pattern-implementation`)
- **Difficulty:** `HARD` | **Execution Mode:** `REPOSITORY_LEVEL` | **Est. Time:** 55 min
- **Environment:** PostgreSQL 17 + RabbitMQ/Mock Broker + pytest-asyncio
- **Skills & Weights:** Transactional Outbox (0.5), PostgreSQL Transactions (0.3), Messaging (0.2)
- **Business Context:** Publishing to RabbitMQ after db.commit() loses events when the broker is down or the process crashes between DB commit and broker publish.
- **Problem:** Write domain state + outbox_events row in a single DB transaction, and build a relay worker that publishes unpublished events and marks published_at.
- **Developer Task:** Implement create_submission_with_outbox and relay_outbox_events.
- **Technical Requirements:** Single atomic transaction for Submission + OutboxEvent; Relay uses FOR UPDATE SKIP LOCKED and batch limit; Retry failed broker publishes without losing order per aggregate
- **Functional Requirements:** If DB rollback occurs, no outbox event exists; If broker is temporarily down, event remains unpublished and succeeds on next relay tick
- **Constraints & Edge Cases:** Broker failure mid-batch; Duplicate relay workers
- **API / I/O Contract:** `{"methods": ["create_submission_with_outbox(...)", "relay_pending_events(db, broker, batch_size=50)"]}`
- **Starter Structure:** `app/outbox/models.py, app/outbox/relay.py, tests/test_outbox.py`
- **Public Examples:** `[{"input": "Broker fails on tick 1, recovers on tick 2", "output": "Event published once on tick 2; published_at populated"}]`
- **Hidden Test Strategy:** DB rollback leaves 0 outbox rows; Broker outage recovery; Concurrent relay safety
- **Acceptance Criteria:** Zero lost events on broker outage; Atomic DB+Outbox persistence
- **Evaluation Rubric:** `{"concurrency_and_reliability": 40, "database_correctness": 35, "functional_correctness": 25}`
- **Common Failure Cases:** Publishing to broker inside DB transaction before commit; Marking published_at before broker ack

### CH-027 · Ranked Full-Text Search with PostgreSQL tsvector and GIN (`full-text-search-with-postgresql-tsvector`)
- **Difficulty:** `MEDIUM` | **Execution Mode:** `ENVIRONMENT_LEVEL` | **Est. Time:** 40 min
- **Environment:** PostgreSQL 17
- **Skills & Weights:** PostgreSQL Full-Text Search (0.55), SQL (0.3), API Design (0.15)
- **Business Context:** ILIKE '%query%' search on challenges cannot rank title matches above description matches and scans every row.
- **Problem:** Add a generated tsvector column weighted with setweight(title, 'A') and setweight(description, 'B'), a GIN index, and weighted ts_rank_cd search.
- **Developer Task:** Implement search migration and GET /challenges/search?q=...
- **Technical Requirements:** Use websearch_to_tsquery('english', q) for safe user input parsing; Weight title (A) higher than description (B); Index with GIN
- **Functional Requirements:** Title match ranks above body-only match; Empty/punctuation-only query handled gracefully without SQL syntax error
- **Constraints & Edge Cases:** Special characters like 'c++ & python!'; Stemming ('running' matches 'run')
- **API / I/O Contract:** `{"endpoint": "GET /challenges/search?q=rate+limiter"}`
- **Starter Structure:** `app/routers/search.py, sql/fts_migration.sql, tests/test_search.py`
- **Public Examples:** `[{"input": "q='caching'", "output": "Challenges with 'Caching' in title ranked first"}]`
- **Hidden Test Strategy:** Special syntax characters in q; Weight ordering verification; GIN index check
- **Acceptance Criteria:** No SQL injection or tsquery syntax crash; Title matches outrank body matches
- **Evaluation Rubric:** `{"database_correctness": 45, "functional_correctness": 35, "edge_cases": 20}`
- **Common Failure Cases:** Using to_tsquery directly on raw user input (crashes on spaces/operators)

### CH-028 · Resolve PostgreSQL Deadlock via Consistent Lock Ordering (`deadlock-diagnosis-and-consistent-lock-ordering`)
- **Difficulty:** `MEDIUM` | **Execution Mode:** `REPOSITORY_LEVEL` | **Est. Time:** 40 min
- **Environment:** PostgreSQL 17 + pytest-asyncio
- **Skills & Weights:** Deadlock Prevention (0.5), PostgreSQL Transactions (0.35), Debugging (0.15)
- **Business Context:** Concurrent wallet transfers between Account A->B and B->A trigger PostgreSQL DeadlockDetected errors under load.
- **Problem:** Fix transfer_funds(db, from_id, to_id, amount) so concurrent opposite-direction transfers never deadlock.
- **Developer Task:** Acquire row locks in deterministic sorted UUID order before updating balances.
- **Technical Requirements:** Sort (from_id, to_id) before SELECT ... FOR UPDATE; Validate sufficient balance and positive amount; Reject self-transfer (from_id == to_id)
- **Functional Requirements:** 20 concurrent bidirectional transfers complete with zero DeadlockDetected; Total sum of balances remains strictly invariant
- **Constraints & Edge Cases:** from_id == to_id; Negative or zero transfer amount; Insufficient funds
- **API / I/O Contract:** `{"method": "async transfer_funds(db, from_id: UUID, to_id: UUID, amount: int)"}`
- **Starter Structure:** `app/services/ledger.py, tests/test_ledger_deadlock.py`
- **Public Examples:** `[{"input": "Concurrent A->B (100) and B->A (50)", "output": "Both succeed; A=950, B=1050; 0 deadlocks"}]`
- **Hidden Test Strategy:** Stress test 20 concurrent opposing transfers; Invariant sum check
- **Acceptance Criteria:** Zero DeadlockDetected exceptions; Exact balance conservation
- **Evaluation Rubric:** `{"concurrency_and_reliability": 50, "database_correctness": 35, "edge_cases": 15}`
- **Common Failure Cases:** Locking from_id then to_id in caller order; Catching deadlock and silently dropping transfer

### CH-029 · Diagnose and Fix Async DB Connection Pool Exhaustion (`connection-pool-exhaustion-and-session-leak-fix`)
- **Difficulty:** `MEDIUM` | **Execution Mode:** `REPOSITORY_LEVEL` | **Est. Time:** 40 min
- **Environment:** FastAPI + SQLAlchemy Async + PostgreSQL
- **Skills & Weights:** Connection Pooling (0.5), SQLAlchemy (0.3), Performance (0.2)
- **Business Context:** Under 20 concurrent users, the API hangs for 30s and crashes with QueuePool limit reached / TimeoutError.
- **Problem:** Identify and fix unclosed sessions, external HTTP calls inside open DB transactions, and misconfigured pool settings.
- **Developer Task:** Refactor the provided buggy service & get_db dependency so a pool of size 5 handles 50 concurrent requests cleanly.
- **Technical Requirements:** Move slow external API call outside DB transaction; Ensure session closes in all error paths; Configure pool_pre_ping=True and sensible pool_timeout
- **Functional Requirements:** 50 concurrent requests succeed on pool_size=5, max_overflow=2; Checked-out connections return to 0 after requests finish
- **Constraints & Edge Cases:** Exception inside endpoint must still release connection; No sleeping/blocking inside transaction
- **API / I/O Contract:** `{"endpoint": "POST /evaluations/sync"}`
- **Starter Structure:** `app/db/connection.py, app/services/sync_service.py, tests/test_pool.py`
- **Public Examples:** `[{"input": "50 concurrent requests with 100ms external webhook", "output": "All 50 complete in < 1s; pool checkedout == 0"}]`
- **Hidden Test Strategy:** Pool checkedout() == 0 post-error; Concurrency stress test
- **Acceptance Criteria:** Zero QueuePool TimeoutErrors; Zero leaked connections
- **Evaluation Rubric:** `{"performance": 40, "database_correctness": 35, "concurrency_and_reliability": 25}`
- **Common Failure Cases:** Increasing pool_size to 500 instead of fixing the leak/transaction scope

### CH-030 · Double-Entry Append-Only Credits Ledger (`append-only-ledger-with-balance-integrity`)
- **Difficulty:** `MEDIUM` | **Execution Mode:** `REPOSITORY_LEVEL` | **Est. Time:** 45 min
- **Environment:** PostgreSQL 17 + SQLAlchemy + pytest
- **Skills & Weights:** Ledger Modeling (0.5), PostgreSQL Constraints (0.3), Data Integrity (0.2)
- **Business Context:** Updating a mutable credits_balance integer column makes it impossible to audit why a customer's balance changed.
- **Problem:** Design an append-only ledger_entries table with balanced debit/credit transactions, check constraints, and materialized balance calculation.
- **Developer Task:** Implement post_ledger_transaction(db, entries) ensuring sum(entries) == 0 and no account goes negative when allow_negative=False.
- **Technical Requirements:** Reject unbalanced transactions (sum != 0); Enforce amount != 0 via CHECK constraint; Prevent UPDATE/DELETE on ledger_entries
- **Functional Requirements:** Balance equals SUM(amount) for account; Idempotent reference_id prevents double posting
- **Constraints & Edge Cases:** Unbalanced multi-leg entry; Duplicate reference_id
- **API / I/O Contract:** `{"method": "async post_transaction(db, reference_id: str, entries: list[LedgerLeg])"}`
- **Starter Structure:** `app/models/ledger.py, app/services/ledger.py, tests/test_ledger.py`
- **Public Examples:** `[{"input": "Debit system -100, Credit user +100", "output": "Succeeds; user balance = 100"}]`
- **Hidden Test Strategy:** Unbalanced legs rejected; Duplicate reference_id idempotency
- **Acceptance Criteria:** Zero-sum invariant enforced; Immutable entries
- **Evaluation Rubric:** `{"database_correctness": 45, "functional_correctness": 35, "error_handling": 20}`
- **Common Failure Cases:** Allowing unbalanced single-leg entries; Missing unique index on reference_id

### CH-031 · Incremental Skill Proficiency Rollup Without Full Table Scans (`materialized-skill-evidence-rollup`)
- **Difficulty:** `MEDIUM` | **Execution Mode:** `REPOSITORY_LEVEL` | **Est. Time:** 45 min
- **Environment:** PostgreSQL 17 + SQLAlchemy + pytest
- **Skills & Weights:** SQL Aggregations (0.45), PostgreSQL Upsert (0.35), Data Integrity (0.2)
- **Business Context:** SkillProof's UserSkill table must reflect multi-challenge evidence rather than treating a single passed challenge as 100% mastery.
- **Problem:** Implement an atomic PostgreSQL UPSERT (ON CONFLICT (user_id, skill_id) DO UPDATE) updating challenges_attempted, challenges_passed, and weighted proficiency_score.
- **Developer Task:** Implement update_user_skill_evidence(db, user_id, challenge_id) triggered when a submission completes.
- **Technical Requirements:** Compute distinct attempted and passed challenges per skill; Weight score by ChallengeSkill.weight and confidence factor min(1.0, passed/3); Use ON CONFLICT DO UPDATE atomically
- **Functional Requirements:** Re-submitting the same challenge does not double-count challenges_passed; Multiple passed challenges increase proficiency_score monotonically
- **Constraints & Edge Cases:** 1 easy pass cannot yield 100% mastery; Concurrent completion of two challenges for same user+skill
- **API / I/O Contract:** `{"method": "async refresh_user_skills(db, user_id: UUID, challenge_id: UUID)"}`
- **Starter Structure:** `app/services/skill_rollup.py, tests/test_skill_rollup.py`
- **Public Examples:** `[{"input": "User passes 1 challenge (100% score) linked to Python", "output": "challenges_passed=1, proficiency_score=33.33 (capped by evidence count)"}]`
- **Hidden Test Strategy:** Re-pass same challenge idempotency; Multi-challenge progression; Concurrent upsert
- **Acceptance Criteria:** No double counting on repeated solves; Atomic upsert works under concurrency
- **Evaluation Rubric:** `{"database_correctness": 45, "functional_correctness": 35, "concurrency_and_reliability": 20}`
- **Common Failure Cases:** Incrementing challenges_passed on every submission instead of distinct solved challenges

### CH-032 · PostgreSQL Range Partitioning and Retention for Audit Logs (`time-series-table-partitioning-and-retention`)
- **Difficulty:** `HARD` | **Execution Mode:** `ENVIRONMENT_LEVEL` | **Est. Time:** 50 min
- **Environment:** PostgreSQL 17
- **Skills & Weights:** Table Partitioning (0.55), PostgreSQL (0.3), Performance (0.15)
- **Business Context:** Running DELETE FROM audit_logs WHERE created_at < now() - interval '90 days' causes massive table bloat and autovacuum stalls.
- **Problem:** Convert audit_logs to monthly RANGE partitioning on created_at, create partition management functions, and drop expired partitions instantly.
- **Developer Task:** Write SQL DDL and partition maintenance procedure create_month_partition / drop_expired_partitions.
- **Technical Requirements:** Primary key includes partition key (id, created_at); Create DEFAULT partition as safety net; Verify partition pruning in EXPLAIN
- **Functional Requirements:** Query for 1 week scans only relevant monthly partition(s); Dropping old partition removes data without DELETE bloat
- **Constraints & Edge Cases:** Timestamp on exact month boundary; Idempotent partition creation
- **API / I/O Contract:** `{"deliverables": ["sql/partitioning.sql", "tests/test_partitions.py"]}`
- **Starter Structure:** `sql/partitioning.sql, tests/test_partitions.py`
- **Public Examples:** `[{"input": "EXPLAIN SELECT * FROM audit_logs WHERE created_at >= '2026-11-01' AND created_at < '2026-11-15'", "output": "Only audit_logs_2026_11 scanned"}]`
- **Hidden Test Strategy:** Partition pruning check; Idempotent create_month_partition; Boundary timestamp routing
- **Acceptance Criteria:** Partition pruning active; Clean drop of expired partitions
- **Evaluation Rubric:** `{"database_correctness": 50, "performance": 35, "edge_cases": 15}`
- **Common Failure Cases:** Trying to create PK on (id) without created_at; Missing DEFAULT partition

### CH-033 · Organizational Hierarchy & Permission Inheritance via Recursive CTE (`hierarchical-org-tree-with-recursive-cte`)
- **Difficulty:** `MEDIUM` | **Execution Mode:** `ENVIRONMENT_LEVEL` | **Est. Time:** 40 min
- **Environment:** PostgreSQL 17
- **Skills & Weights:** Recursive SQL (0.55), PostgreSQL (0.3), Cycle Detection (0.15)
- **Business Context:** Enterprise teams have nested departments/sub-teams and need to compute all descendant team IDs and guard against cycles.
- **Problem:** Write a recursive CTE query to fetch all descendants of a team with depth and path, using CYCLE detection to prevent infinite recursion on corrupt data.
- **Developer Task:** Implement get_descendant_teams(db, root_team_id) and cycle check on parent update.
- **Technical Requirements:** Use WITH RECURSIVE ... CYCLE id SET is_cycle USING path; Prevent setting parent_id to self or any descendant; Order by depth ASC, name ASC
- **Functional Requirements:** Returns root + all nested children up to arbitrary depth; Moving a team under its own child returns 400
- **Constraints & Edge Cases:** Corrupt cycle in seed data must not hang query; Leaf node returns only itself
- **API / I/O Contract:** `{"endpoint": "GET /teams/{team_id}/descendants"}`
- **Starter Structure:** `app/services/teams.py, tests/test_teams_cte.py`
- **Public Examples:** `[{"input": "Root -> Eng -> Backend -> API", "output": "Returns 4 teams with depths 0, 1, 2, 3"}]`
- **Hidden Test Strategy:** Reparenting under descendant rejected; Cycle safety in CTE
- **Acceptance Criteria:** Cycle-safe recursive query; Reparent cycle prevention
- **Evaluation Rubric:** `{"database_correctness": 50, "functional_correctness": 35, "edge_cases": 15}`
- **Common Failure Cases:** Infinite loop on cyclic parent_id; Only supporting fixed 2-3 JOIN levels

### CH-034 · Read-Your-Own-Writes Routing Across Primary and Read Replica (`read-replica-lag-aware-routing`)
- **Difficulty:** `HARD` | **Execution Mode:** `REPOSITORY_LEVEL` | **Est. Time:** 50 min
- **Environment:** FastAPI + SQLAlchemy Async + pytest
- **Skills & Weights:** Database Replication (0.5), SQLAlchemy (0.3), Consistency (0.2)
- **Business Context:** After a user submits code, immediate redirect to GET /submissions/{id} hits a lagging read replica and returns 404.
- **Problem:** Implement a session router that sends reads to the replica by default, but pins a user's reads to the primary DB for a short consistency window after any write.
- **Developer Task:** Implement ReplicationRouter and get_db_session(read_only=...) with per-user write-timestamp tracking.
- **Technical Requirements:** Track last_write_at per user_id in short-TTL store/cookie; Route reads to primary if now - last_write_at < replication_lag_window; Fallback to primary if replica raises OperationalError
- **Functional Requirements:** Write followed immediately by GET reads from primary; Reads after window expire use replica
- **Constraints & Edge Cases:** Anonymous GET always uses replica; Replica unavailable falls back transparently
- **API / I/O Contract:** `{"methods": ["mark_user_write(user_id)", "select_engine(user_id, read_only)"]}`
- **Starter Structure:** `app/db/router.py, tests/test_read_replica.py`
- **Public Examples:** `[{"input": "User writes at t=0, reads at t=0.5s and t=5s", "output": "t=0.5s -> primary; t=5s -> replica"}]`
- **Hidden Test Strategy:** Replica fallback on error; Window expiration; Multi-user isolation
- **Acceptance Criteria:** Read-your-writes consistency guaranteed; Graceful replica failover
- **Evaluation Rubric:** `{"functional_correctness": 45, "concurrency_and_reliability": 35, "code_quality": 20}`
- **Common Failure Cases:** Pinning all users globally on one user's write; Not falling back when replica is down

### CH-035 · PostgreSQL JSONB Containment Queries and GIN Indexing (`jsonb-schema-indexing-and-containment-queries`)
- **Difficulty:** `EASY` | **Execution Mode:** `ENVIRONMENT_LEVEL` | **Est. Time:** 35 min
- **Environment:** PostgreSQL 17
- **Skills & Weights:** PostgreSQL JSONB (0.55), PostgreSQL Indexing (0.3), SQL (0.15)
- **Business Context:** Filtering EvidenceReports by skills_demonstrated stored in JSON/JSONB currently scans the full table in Python.
- **Problem:** Migrate JSON array queries to JSONB with jsonb_path_ops GIN index and @> containment operator in SQLAlchemy.
- **Developer Task:** Implement filter_reports_by_skills(db, required_skills) using JSONB @> in PostgreSQL.
- **Technical Requirements:** Use JSONB column with GIN (jsonb_path_ops) index; Query with @> containment for all required skills; Perform filtering in SQL, not Python
- **Functional Requirements:** Matches reports containing all requested skills; Returns empty list cleanly when no match
- **Constraints & Edge Cases:** Case sensitivity handling; Empty required_skills returns unfiltered
- **API / I/O Contract:** `{"method": "async filter_reports_by_skills(db, skills: list[str]) -> list[EvidenceReport]"}`
- **Starter Structure:** `app/services/report_search.py, tests/test_jsonb_search.py`
- **Public Examples:** `[{"input": "skills=['Python', 'PostgreSQL']", "output": "Returns only reports with both skills"}]`
- **Hidden Test Strategy:** EXPLAIN confirms Bitmap Index Scan on GIN; Multi-skill AND containment
- **Acceptance Criteria:** SQL-level JSONB containment; GIN index utilized
- **Evaluation Rubric:** `{"database_correctness": 50, "performance": 30, "functional_correctness": 20}`
- **Common Failure Cases:** Using JSON instead of JSONB (no GIN support); Filtering rows in Python loop

## System Design Implementation

### CH-036 · Redis Cache-Aside with Tag-Based Invalidation (`redis-cache-aside-with-tag-invalidation`)
- **Difficulty:** `MEDIUM` | **Execution Mode:** `ENVIRONMENT_LEVEL` | **Est. Time:** 45 min
- **Environment:** Python 3.11+ + Redis 7 + pytest-asyncio
- **Skills & Weights:** Redis Caching (0.55), Cache Invalidation (0.3), System Design (0.15)
- **Business Context:** Caching paginated challenge lists makes it hard to invalidate all affected pages when one challenge is updated or published.
- **Problem:** Implement a Redis cache-aside wrapper supporting TTLs, tag sets (e.g., tag:challenges, tag:challenge:{id}), and atomic tag invalidation.
- **Developer Task:** Implement TaggedCache.get_or_set(key, tags, ttl, loader) and invalidate_tag(tag).
- **Technical Requirements:** Track keys per tag in Redis SETs with TTL >= max item TTL; Use Redis pipeline for multi-key DEL on invalidation; Gracefully bypass cache if Redis is unreachable
- **Functional Requirements:** Cache hit avoids calling loader; Invalidating tag removes all tagged keys; Redis outage falls back to loader without 500
- **Constraints & Edge Cases:** Stale tag set cleanup; JSON serialization of UUID/datetime
- **API / I/O Contract:** `{"methods": ["get_or_set(key, tags, ttl, loader)", "invalidate_tag(tag)"]}`
- **Starter Structure:** `app/cache/tagged_cache.py, tests/test_tagged_cache.py`
- **Public Examples:** `[{"input": "Cache 2 pages with tag 'challenges', then invalidate_tag('challenges')", "output": "Both pages evicted; next read invokes loader"}]`
- **Hidden Test Strategy:** Redis connection refused fallback; Pipeline deletion; TTL expiration
- **Acceptance Criteria:** Tag invalidation clears all dependent keys; Zero crash on Redis down
- **Evaluation Rubric:** `{"functional_correctness": 40, "concurrency_and_reliability": 35, "code_quality": 15, "edge_cases": 10}`
- **Common Failure Cases:** Using KEYS * in production Redis; Crashing entire API when Redis times out

### CH-037 · Three-State Circuit Breaker for External Code Runner (`circuit-breaker-for-external-judge-service`)
- **Difficulty:** `MEDIUM` | **Execution Mode:** `FUNCTION_LEVEL` | **Est. Time:** 45 min
- **Environment:** Python 3.11+ asyncio + pytest
- **Skills & Weights:** Circuit Breaker (0.55), Resilience Patterns (0.3), Concurrency Control (0.15)
- **Business Context:** When the Judge0 sandbox container hangs, worker threads pile up waiting 30s per call, taking down the entire worker pool.
- **Problem:** Implement a CLOSED / OPEN / HALF_OPEN circuit breaker with failure threshold, open cooldown window, and single-probe half-open recovery.
- **Developer Task:** Implement CircuitBreaker.call(fn) with injected clock.
- **Technical Requirements:** Open after N consecutive failures; Fail fast with CircuitOpenError while OPEN; Allow limited probe call(s) in HALF_OPEN after cooldown; close on success or reopen on failure
- **Functional Requirements:** Non-failure business errors (e.g. 400) should be configurable as ignored; Reset failure count on success in CLOSED
- **Constraints & Edge Cases:** Thundering herd in HALF_OPEN (only 1 probe allowed concurrently); Clock injection
- **API / I/O Contract:** `{"class": "CircuitBreaker(failure_threshold=5, recovery_timeout=30.0, clock=...)"}`
- **Starter Structure:** `circuit_breaker.py, tests/test_circuit_breaker.py`
- **Public Examples:** `[{"input": "3 timeouts -> call at t+1s -> call at t+11s succeeds", "output": "Opens after 3, fast-fails at t+1s, probes & closes at t+11s"}]`
- **Hidden Test Strategy:** Concurrent calls during HALF_OPEN; Re-open on failed probe; Ignored exception types
- **Acceptance Criteria:** All 3 states transition accurately; Single concurrent probe in HALF_OPEN
- **Evaluation Rubric:** `{"concurrency_and_reliability": 45, "functional_correctness": 40, "code_quality": 15}`
- **Common Failure Cases:** Allowing 50 concurrent probes in HALF_OPEN; Counting 404/400 client errors as infra failures

### CH-038 · Reliable Multi-Channel Notification Dispatcher with Deduplication (`reliable-multi-channel-notification-dispatcher`)
- **Difficulty:** `MEDIUM` | **Execution Mode:** `REPOSITORY_LEVEL` | **Est. Time:** 50 min
- **Environment:** Python 3.11+ + PostgreSQL + pytest-asyncio
- **Skills & Weights:** Notification Systems (0.45), Idempotency (0.35), System Design (0.2)
- **Business Context:** Users receive duplicate emails when evaluation workers retry, or miss notifications when email fails and in-app fallback isn't isolated.
- **Problem:** Design a notification dispatcher that enforces per-channel idempotency keys, isolates channel failures, and respects user notification preferences.
- **Developer Task:** Implement dispatch_notification(db, user_id, event_key, channels, payload).
- **Technical Requirements:** Unique constraint on (user_id, event_key, channel); Email failure must not block in-app notification delivery; Skip muted channels per user preferences
- **Functional Requirements:** Re-dispatching same event_key skips already-SENT channels; Retries only FAILED channels
- **Constraints & Edge Cases:** Partial channel failure; User preference opt-out
- **API / I/O Contract:** `{"method": "async dispatch_notification(db, user_id, event_key, payload)"}`
- **Starter Structure:** `app/services/notifications.py, tests/test_notifications.py`
- **Public Examples:** `[{"input": "email fails, in_app succeeds; retry event_key", "output": "Retry sends email only, skips in_app"}]`
- **Hidden Test Strategy:** Partial failure retry; Opt-out preference check; Duplicate event suppression
- **Acceptance Criteria:** Zero duplicate deliveries; Channel failure isolation
- **Evaluation Rubric:** `{"functional_correctness": 40, "concurrency_and_reliability": 35, "database_correctness": 25}`
- **Common Failure Cases:** Using one idempotency key for all channels instead of per-channel

### CH-039 · Distributed Lease Lock with Monotonic Fencing Tokens (`distributed-lock-with-fencing-tokens`)
- **Difficulty:** `HARD` | **Execution Mode:** `ENVIRONMENT_LEVEL` | **Est. Time:** 55 min
- **Environment:** Redis 7 or PostgreSQL 17 + pytest-asyncio
- **Skills & Weights:** Distributed Locking (0.55), Concurrency Control (0.3), System Design (0.15)
- **Business Context:** A paused GC worker wakes up after its Redis lock TTL expired and overwrites work done by a newer lock holder.
- **Problem:** Implement a lease lock returning a monotonic fencing_token, safe owner-checked release (Lua script), and a storage guard rejecting stale fencing tokens.
- **Developer Task:** Implement DistributedLock.acquire/release and apply_with_fence(resource_id, token, data).
- **Technical Requirements:** Generate monotonic integer fencing_token via Redis INCR; Release only if lock value == owner_token (atomic Lua); Resource writer rejects token <= last_seen_token
- **Functional Requirements:** Stale worker with expired lock cannot overwrite newer worker's write; Worker A cannot release Worker B's lock after TTL expiry
- **Constraints & Edge Cases:** Lock renewal/heartbeat; Clock/TTL expiry during GC pause simulation
- **API / I/O Contract:** `{"methods": ["acquire(key, ttl_ms) -> Lease | None", "release(lease)", "write_fenced(resource_id, token, value)"]}`
- **Starter Structure:** `app/locks/fenced_lock.py, tests/test_fenced_lock.py`
- **Public Examples:** `[{"input": "Worker 1 gets token=1, pauses past TTL; Worker 2 gets token=2 and writes; Worker 1 wakes and writes", "output": "Worker 1 write rejected with StaleFencingTokenError"}]`
- **Hidden Test Strategy:** Owner-checked release Lua script; Stale token rejection; Mutual exclusion
- **Acceptance Criteria:** Stale writes blocked; Safe lock release
- **Evaluation Rubric:** `{"concurrency_and_reliability": 50, "functional_correctness": 35, "code_quality": 15}`
- **Common Failure Cases:** Calling DEL key on release without checking owner value

### CH-040 · Consistent Hashing Ring with Virtual Nodes for Cache Sharding (`consistent-hashing-ring-for-worker-sharding`)
- **Difficulty:** `MEDIUM` | **Execution Mode:** `FUNCTION_LEVEL` | **Est. Time:** 45 min
- **Environment:** Python 3.11+ + pytest
- **Skills & Weights:** Consistent Hashing (0.55), Distributed Systems (0.3), Performance (0.15)
- **Business Context:** Using hash(key) % N to shard cache nodes invalidates ~85% of keys whenever a node is added or removed.
- **Problem:** Implement a ConsistentHashRing with configurable virtual_nodes per physical node using bisect/binary search over MD5/SHA-256 ring positions.
- **Developer Task:** Implement add_node, remove_node, and get_node(key) with minimal key movement.
- **Technical Requirements:** O(log(N*V)) lookup via bisect; Wrap around ring to index 0 when key hash > max ring hash; Default 100 virtual nodes per physical node
- **Functional Requirements:** Adding 1 node to 4-node ring moves < 30% of keys; Removing a node redistributes only that node's keys
- **Constraints & Edge Cases:** Empty ring raises ValueError or returns None; Duplicate add_node idempotent
- **API / I/O Contract:** `{"methods": ["add_node(node_id)", "remove_node(node_id)", "get_node(key) -> str"]}`
- **Starter Structure:** `consistent_hash.py, tests/test_consistent_hash.py`
- **Public Examples:** `[{"input": "10,000 keys across 4 nodes -> add 5th node", "output": "~20% keys move (well under 30%)"}]`
- **Hidden Test Strategy:** Key movement < 30% assertion; Even distribution std-dev check; Wrap-around lookup
- **Acceptance Criteria:** Minimal key churn on topology change; O(log N) lookup
- **Evaluation Rubric:** `{"functional_correctness": 45, "performance": 30, "edge_cases": 15, "code_quality": 10}`
- **Common Failure Cases:** Using Python's randomized hash(); Forgetting ring wrap-around at index == len(ring)

### CH-041 · W3C Traceparent Request Tracing & Context Propagation (`distributed-request-tracing-context-propagation`)
- **Difficulty:** `MEDIUM` | **Execution Mode:** `REPOSITORY_LEVEL` | **Est. Time:** 45 min
- **Environment:** FastAPI + RabbitMQ/Asyncio + pytest
- **Skills & Weights:** Distributed Tracing (0.55), Observability (0.3), Middleware (0.15)
- **Business Context:** When a submission fails in the RabbitMQ worker, logs cannot be correlated back to the originating HTTP request.
- **Problem:** Implement W3C traceparent parsing/generation middleware using Python contextvars, propagate trace context into outgoing HTTP/RabbitMQ headers, and include trace_id in structured logs.
- **Developer Task:** Build TracingMiddleware, contextvar accessors, and RabbitMQ message header injection/extraction.
- **Technical Requirements:** Parse valid 00-<32hex>-<16hex>-<2hex> traceparent; Generate new trace_id if missing/malformed; Echo traceparent in HTTP response header
- **Functional Requirements:** Same trace_id appears in API logs, RabbitMQ message headers, and worker logs; Each hop creates a new span_id while preserving trace_id
- **Constraints & Edge Cases:** Malformed traceparent header must not crash request; Concurrent async tasks must not bleed contextvars
- **API / I/O Contract:** `{"header": "traceparent: 00-{trace_id}-{span_id}-01"}`
- **Starter Structure:** `app/core/tracing.py, tests/test_tracing.py`
- **Public Examples:** `[{"input": "Request with traceparent -> enqueues job", "output": "Worker log has same trace_id and new parent_span_id"}]`
- **Hidden Test Strategy:** Async concurrency context isolation; Malformed header fallback; Worker header extraction
- **Acceptance Criteria:** End-to-end trace_id propagation; Zero context bleed across concurrent requests
- **Evaluation Rubric:** `{"functional_correctness": 45, "concurrency_and_reliability": 30, "code_quality": 25}`
- **Common Failure Cases:** Using module-level global variable instead of contextvars.ContextVar

### CH-042 · Queue-Depth & Latency-Aware Worker Scaling Policy (`adaptive-evaluation-worker-autoscaler-policy`)
- **Difficulty:** `MEDIUM` | **Execution Mode:** `FUNCTION_LEVEL` | **Est. Time:** 40 min
- **Environment:** Python 3.11+ + pytest
- **Skills & Weights:** Autoscaling (0.5), Control Systems (0.3), Reliability (0.2)
- **Business Context:** Naive worker scaling flaps up and down every 10 seconds during bursty challenge submissions.
- **Problem:** Implement a scaling controller compute_desired_replicas(metrics, current_replicas, state, now) with scale-up/down cooldowns, min/max bounds, and step limits.
- **Developer Task:** Implement hysteresis-based autoscaler preventing thrashing while reacting fast to queue age SLA breaches.
- **Technical Requirements:** Respect min_replicas, max_replicas, max_step_up, max_step_down; Enforce separate scale_up_cooldown and scale_down_cooldown; Trigger scale-up on either queue_depth_per_worker or oldest_message_age_s
- **Functional Requirements:** Zero flapping on oscillating input; Immediate scale-up when oldest_message_age > SLA even if depth is moderate
- **Constraints & Edge Cases:** Zero current replicas; Cooldown boundary equality
- **API / I/O Contract:** `{"method": "decide_replicas(metrics, current, last_scale_up, last_scale_down, now) -> int"}`
- **Starter Structure:** `autoscaler.py, tests/test_autoscaler.py`
- **Public Examples:** `[{"input": "Queue spikes then drops 10s later", "output": "Scales up, holds during cooldown instead of flapping down"}]`
- **Hidden Test Strategy:** Oscillation anti-flap test; SLA age breach override; Bounds clamping
- **Acceptance Criteria:** No flapping; Bounds and cooldowns strictly honored
- **Evaluation Rubric:** `{"functional_correctness": 50, "edge_cases": 30, "code_quality": 20}`
- **Common Failure Cases:** Sharing one cooldown for both scale-up and scale-down; Exceeding max_replicas

### CH-043 · Order & Credit Reservation Saga with Compensating Rollbacks (`saga-orchestrator-with-compensating-actions`)
- **Difficulty:** `HARD` | **Execution Mode:** `FUNCTION_LEVEL` | **Est. Time:** 50 min
- **Environment:** Python 3.11+ asyncio + pytest
- **Skills & Weights:** Saga Pattern (0.55), Error Handling (0.3), Distributed Systems (0.15)
- **Business Context:** Provisioning an interview assessment requires reserving evaluation credits, allocating a sandbox, and sending invites across separate services.
- **Problem:** Implement a SagaOrchestrator that executes ordered steps and runs compensating actions in reverse order if any step fails.
- **Developer Task:** Implement SagaOrchestrator.run(steps, context) with retryable compensation and partial-compensation error reporting.
- **Technical Requirements:** Execute forward steps sequentially; On failure at step K, compensate steps K-1 down to 0; Retry failed compensations up to 2 times and record SagaCompensationError if still failing
- **Functional Requirements:** Step 0 failure triggers 0 compensations; Step 2 failure compensates step 1 then step 0
- **Constraints & Edge Cases:** Compensation step itself fails; Idempotent compensation
- **API / I/O Contract:** `{"method": "async run(steps: list[SagaStep], ctx: dict) -> SagaResult"}`
- **Starter Structure:** `saga.py, tests/test_saga.py`
- **Public Examples:** `[{"input": "Step 1 ok, Step 2 ok, Step 3 raises", "output": "Compensate 2, Compensate 1 called in order"}]`
- **Hidden Test Strategy:** Reverse order check; Compensation retry recovery; Unrecoverable compensation report
- **Acceptance Criteria:** Strict reverse compensation order; Clear failure diagnostics
- **Evaluation Rubric:** `{"functional_correctness": 45, "error_handling": 35, "code_quality": 20}`
- **Common Failure Cases:** Compensating in forward order; Aborting remaining compensations if one compensation fails

### CH-044 · Tenant Webhook Fan-Out Dispatcher with Exponential Backoff (`event-driven-webhook-fanout-dispatcher`)
- **Difficulty:** `MEDIUM` | **Execution Mode:** `REPOSITORY_LEVEL` | **Est. Time:** 45 min
- **Environment:** FastAPI + httpx + pytest-asyncio
- **Skills & Weights:** Webhooks (0.45), Security Engineering (0.3), Async Python (0.25)
- **Business Context:** Recruiter ATS systems subscribe to submission.evaluated events and require signed outbound HTTP webhooks.
- **Problem:** Build an outbound webhook dispatcher that signs payloads with HMAC-SHA256, enforces a 5s timeout, and disables endpoints after 10 consecutive failures.
- **Developer Task:** Implement deliver_webhook(subscription, event_payload, http_client) with circuit-disable logic.
- **Technical Requirements:** Sign timestamp + '.' + body with X-SkillProof-Signature; Treat 2xx as success; 4xx (except 429) as permanent failure; 5xx/timeout as retryable; Block SSRF to private/loopback IPs
- **Functional Requirements:** Auto-disable subscription after consecutive_failures >= 10; Reset consecutive_failures to 0 on 2xx
- **Constraints & Edge Cases:** SSRF attempt to 169.254.169.254 or 127.0.0.1; Slow receiver > 5s timeout
- **API / I/O Contract:** `{"headers_out": ["X-SkillProof-Signature", "X-SkillProof-Timestamp", "X-SkillProof-Event-Id"]}`
- **Starter Structure:** `app/services/webhook_fanout.py, tests/test_webhook_fanout.py`
- **Public Examples:** `[{"input": "URL http://169.254.169.254/latest/meta-data", "output": "Rejected as unsafe private/link-local target"}]`
- **Hidden Test Strategy:** SSRF IP blocklist; HMAC verification; Auto-disable threshold
- **Acceptance Criteria:** SSRF blocked; Valid HMAC signature; Failure counter accurate
- **Evaluation Rubric:** `{"security": 40, "functional_correctness": 35, "concurrency_and_reliability": 25}`
- **Common Failure Cases:** Allowing redirects to 127.0.0.1; Not resetting failure counter on recovery

### CH-045 · Thread-Safe Bounded LRU+TTL Cache (`in-memory-lru-ttl-cache-with-stampede-protection`)
- **Difficulty:** `MEDIUM` | **Execution Mode:** `FUNCTION_LEVEL` | **Est. Time:** 40 min
- **Environment:** Python 3.11+ + pytest
- **Skills & Weights:** Caching (0.5), Concurrency Control (0.3), Performance (0.2)
- **Business Context:** Clerk JWKS public keys and skill metadata are fetched repeatedly and need an in-process bounded cache with expiry.
- **Problem:** Implement an O(1) get/put bounded LRU cache with per-entry TTL, thread-safety, and hit/miss metrics.
- **Developer Task:** Implement TTLLRUCache(max_size, default_ttl, clock) with get, set, delete, and stats.
- **Technical Requirements:** O(1) get and set using OrderedDict or doubly-linked list + dict; Expired entries treated as miss and evicted; Protect mutations with threading.RLock
- **Functional Requirements:** Evict least-recently-used entry when at max_size; get() refreshes recency only if not expired
- **Constraints & Edge Cases:** max_size <= 0 raises ValueError; Updating existing key resets TTL
- **API / I/O Contract:** `{"methods": ["get(key)", "set(key, val, ttl=None)", "stats() -> {hits, misses, size}"]}`
- **Starter Structure:** `ttl_lru_cache.py, tests/test_ttl_lru_cache.py`
- **Public Examples:** `[{"input": "max_size=2, set A, set B, get A, set C", "output": "B evicted, A and C retained"}]`
- **Hidden Test Strategy:** TTL expiry on get; Concurrent thread stress test; O(1) performance on 50k ops
- **Acceptance Criteria:** Thread-safe O(1) operations; Accurate hit/miss stats
- **Evaluation Rubric:** `{"functional_correctness": 45, "performance": 30, "concurrency_and_reliability": 25}`
- **Common Failure Cases:** Refreshing LRU order on expired entry before checking expiry

### CH-046 · Buffered Write-Behind Metrics Flusher (`write-behind-analytics-aggregator`)
- **Difficulty:** `MEDIUM` | **Execution Mode:** `FUNCTION_LEVEL` | **Est. Time:** 45 min
- **Environment:** Python 3.11+ asyncio + pytest
- **Skills & Weights:** Batching & Buffering (0.5), Async Python (0.3), Reliability (0.2)
- **Business Context:** Writing one DB row per API request for telemetry saturates IOPS.
- **Problem:** Implement an async MetricsBuffer that batches events and flushes on either max_batch_size or flush_interval_s, plus explicit flush on shutdown.
- **Developer Task:** Implement MetricsBuffer.record(event), start(), and close().
- **Technical Requirements:** Flush when len(buffer) >= max_batch_size OR timer fires; Bound max buffer memory (drop oldest or apply backpressure when full); Flush remaining events on close()
- **Functional Requirements:** 100 rapid events with batch_size=25 produce 4 DB batch writes; Failed flush re-queues or reports dropped count cleanly
- **Constraints & Edge Cases:** Concurrent record() during flush(); Zero events on timer tick does not call sink
- **API / I/O Contract:** `{"methods": ["record(event)", "flush()", "close()"]}`
- **Starter Structure:** `metrics_buffer.py, tests/test_metrics_buffer.py`
- **Public Examples:** `[{"input": "Record 10 events then close()", "output": "Sink receives 1 batch of 10 events before close returns"}]`
- **Hidden Test Strategy:** Size-triggered flush; Timer-triggered flush; Shutdown drain
- **Acceptance Criteria:** Zero lost events on graceful close; No empty flushes
- **Evaluation Rubric:** `{"concurrency_and_reliability": 45, "functional_correctness": 40, "code_quality": 15}`
- **Common Failure Cases:** Mutating buffer list while iterating during async await

### CH-047 · Weighted Fair-Share Job Scheduler Across Tenants (`priority-evaluation-queue-with-fair-scheduling`)
- **Difficulty:** `HARD` | **Execution Mode:** `FUNCTION_LEVEL` | **Est. Time:** 50 min
- **Environment:** Python 3.11+ + pytest
- **Skills & Weights:** Scheduling (0.55), Fairness & QoS (0.3), Data Structures (0.15)
- **Business Context:** When Tenant A queues 5,000 batch re-evaluations, Tenant B's 1 interactive submission waits 20 minutes.
- **Problem:** Implement a fair-share scheduler (deficit round-robin or per-tenant queues) so Tenant B is served promptly without starving Tenant A.
- **Developer Task:** Implement FairScheduler.enqueue(tenant_id, job, priority=1) and dequeue().
- **Technical Requirements:** Interleave tenants fairly rather than strict global FIFO; Respect per-tenant FIFO order within a tenant; Support priority tiers without starving normal priority
- **Functional Requirements:** Tenant B's single job runs within <= 2 dequeues even behind 1,000 jobs from Tenant A
- **Constraints & Edge Cases:** Empty scheduler returns None; Single active tenant still achieves full throughput
- **API / I/O Contract:** `{"methods": ["enqueue(tenant_id, job)", "dequeue() -> job | None"]}`
- **Starter Structure:** `fair_scheduler.py, tests/test_fair_scheduler.py`
- **Public Examples:** `[{"input": "Enqueue 100 jobs for A, 2 jobs for B, dequeue 4", "output": "Alternates A, B, A, B"}]`
- **Hidden Test Strategy:** No starvation under 10k jobs; Per-tenant FIFO order preserved
- **Acceptance Criteria:** Fair interleaving across tenants; O(1) amortized enqueue/dequeue
- **Evaluation Rubric:** `{"functional_correctness": 50, "performance": 30, "edge_cases": 20}`
- **Common Failure Cases:** Sorting entire queue on every dequeue

### CH-048 · Validated Runtime Configuration Hot-Reload (`config-hot-reload-with-atomic-swap`)
- **Difficulty:** `EASY` | **Execution Mode:** `FUNCTION_LEVEL` | **Est. Time:** 30 min
- **Environment:** Python 3.11+ + Pydantic v2 + pytest
- **Skills & Weights:** Configuration Management (0.5), Validation (0.3), Reliability (0.2)
- **Business Context:** Editing a bad YAML/JSON config file crashes the service or leaves half-applied settings.
- **Problem:** Implement ConfigStore that validates new config against a Pydantic schema before atomically swapping the active immutable snapshot, keeping the last-known-good config on failure.
- **Developer Task:** Implement reload_from_file(path) returning ReloadResult(applied, version, error).
- **Technical Requirements:** Validate via Pydantic model before swap; Immutable snapshot object for readers; Keep previous valid config if file is invalid JSON or fails schema
- **Functional Requirements:** Valid update increments config version; Invalid update leaves active config untouched
- **Constraints & Edge Cases:** Missing file; Partial invalid field
- **API / I/O Contract:** `{"methods": ["get() -> AppConfig", "reload(raw_json: str) -> ReloadResult"]}`
- **Starter Structure:** `config_store.py, tests/test_config_store.py`
- **Public Examples:** `[{"input": "Reload with max_upload_mb=-5", "output": "Rejected; previous valid config remains active"}]`
- **Hidden Test Strategy:** Last-known-good preservation; Concurrent reader safety
- **Acceptance Criteria:** Invalid config never partially applied; Readers always see consistent snapshot
- **Evaluation Rubric:** `{"functional_correctness": 50, "error_handling": 30, "code_quality": 20}`
- **Common Failure Cases:** Mutating shared config dict field-by-field before full validation

### CH-049 · Leaky-Bucket Queue Shaper for Outbound API Calls (`leaky-bucket-traffic-shaper`)
- **Difficulty:** `MEDIUM` | **Execution Mode:** `FUNCTION_LEVEL` | **Est. Time:** 40 min
- **Environment:** Python 3.11+ asyncio + pytest
- **Skills & Weights:** Rate Limiting (0.5), Async Python (0.35), Resilience Patterns (0.15)
- **Business Context:** A third-party provider strictly enforces smooth spacing (max 10 req/sec) and rejects even brief bursts with 429.
- **Problem:** Implement an async LeakyBucket pacer with bounded queue capacity that smooths outbound execution at a constant drip rate.
- **Developer Task:** Implement LeakyBucket.submit(coro_fn) spacing executions by 1/rate_per_sec and raising QueueFullError when queue exceeds capacity.
- **Technical Requirements:** Constant output spacing regardless of input burst; Reject immediately with QueueFullError when queue is full; Drain queued items cleanly on shutdown
- **Functional Requirements:** Burst of 5 items at t=0 executes at 0ms, 100ms, 200ms, 300ms, 400ms for rate=10/s
- **Constraints & Edge Cases:** Queue capacity boundary; Task failure must not stop the pacer loop
- **API / I/O Contract:** `{"class": "LeakyBucket(rate_per_sec=10, max_queue=20)"}`
- **Starter Structure:** `leaky_bucket.py, tests/test_leaky_bucket.py`
- **Public Examples:** `[{"input": "Submit 7 items at once with max_queue=5", "output": "5 queued & paced; 2 rejected immediately with QueueFullError"}]`
- **Hidden Test Strategy:** Output pacing interval check; Pacer survival after task exception
- **Acceptance Criteria:** Smooth drip rate; Bounded queue enforced
- **Evaluation Rubric:** `{"concurrency_and_reliability": 45, "functional_correctness": 40, "code_quality": 15}`
- **Common Failure Cases:** Pacer loop crashing when one submitted task raises an exception

### CH-050 · Deep Readiness Probe with Parallel Dependency Checks & Timeouts (`health-and-dependency-readiness-aggregator`)
- **Difficulty:** `EASY` | **Execution Mode:** `REPOSITORY_LEVEL` | **Est. Time:** 30 min
- **Environment:** FastAPI + asyncio + pytest
- **Skills & Weights:** Observability (0.5), Async Python (0.3), Reliability (0.2)
- **Business Context:** Sequential health checks across Postgres, Redis, and RabbitMQ take 15s when one dependency hangs, causing Kubernetes probe timeouts.
- **Problem:** Build GET /readyz running dependency checks concurrently with per-check 1.5s timeouts, returning 200 if all healthy or 503 with per-component status.
- **Developer Task:** Implement run_readiness_checks(checks, timeout=1.5) using asyncio.gather and asyncio.wait_for.
- **Technical Requirements:** Run all checks in parallel; Cap each check at 1.5s timeout; Separate /healthz (liveness, no external I/O) from /readyz (readiness)
- **Functional Requirements:** One timed-out dependency returns 503 within ~1.5s with component='timeout'; Liveness /healthz always returns 200 even if DB is down
- **Constraints & Edge Cases:** Exception in one check must not cancel other checks
- **API / I/O Contract:** `{"endpoint": "GET /readyz", "output": {"status": "ok|degraded", "checks": {"postgres": "ok", "rabbitmq": "timeout"}}}`
- **Starter Structure:** `app/routers/health.py, tests/test_health.py`
- **Public Examples:** `[{"input": "Postgres ok (10ms), RabbitMQ hangs (10s)", "output": "503 returned in ~1.5s with rabbitmq='timeout'"}]`
- **Hidden Test Strategy:** Parallel timing assertion (< 2s for 3x 1s checks); Liveness independence
- **Acceptance Criteria:** Parallel execution; Bounded probe latency
- **Evaluation Rubric:** `{"functional_correctness": 45, "concurrency_and_reliability": 35, "code_quality": 20}`
- **Common Failure Cases:** Running checks sequentially with for-loop await

## Debugging and Performance Optimization

### CH-051 · Fix Race Condition in Concurrent Submission Quota Counter (`debug-async-race-condition-in-counter`)
- **Difficulty:** `MEDIUM` | **Execution Mode:** `REPOSITORY_LEVEL` | **Est. Time:** 40 min
- **Environment:** FastAPI + PostgreSQL 17 + pytest-asyncio
- **Skills & Weights:** Concurrency Debugging (0.55), PostgreSQL Transactions (0.3), Testing (0.15)
- **Business Context:** Users with a daily limit of 5 submissions can submit 12 times by firing parallel requests.
- **Problem:** Diagnose and fix the TOCTOU (time-of-check to time-of-use) race condition in the daily submission quota check.
- **Developer Task:** Replace read-then-insert check with atomic row lock or conditional atomic counter update.
- **Technical Requirements:** Use atomic UPDATE ... WHERE used < limit RETURNING used or SELECT FOR UPDATE on quota row; Return 429 Too Many Requests when quota exhausted
- **Functional Requirements:** 20 concurrent requests with limit=5 result in exactly 5 accepted and 15 rejected (429)
- **Constraints & Edge Cases:** Roll back quota increment if downstream submission insert fails; Day rollover resets quota
- **API / I/O Contract:** `{"endpoint": "POST /submissions", "error_429": "Daily submission quota exceeded"}`
- **Starter Structure:** `app/services/quota.py, tests/test_quota_race.py`
- **Public Examples:** `[{"input": "20 parallel POST /submissions with limit=5", "output": "5 return 201, 15 return 429"}]`
- **Hidden Test Strategy:** 20-way asyncio.gather race test; Rollback on failure leaves quota unconsumed
- **Acceptance Criteria:** Strictly <= limit accepted under concurrency; No leaked quota on error
- **Evaluation Rubric:** `{"concurrency_and_reliability": 50, "database_correctness": 35, "code_quality": 15}`
- **Common Failure Cases:** Using asyncio.Lock in-memory (fails across multiple worker processes)

### CH-052 · Eliminate Event-Loop Blocking in Async FastAPI Endpoint (`fix-event-loop-blocking-in-fastapi`)
- **Difficulty:** `EASY` | **Execution Mode:** `REPOSITORY_LEVEL` | **Est. Time:** 30 min
- **Environment:** FastAPI + asyncio + pytest
- **Skills & Weights:** Async Python (0.55), Performance Profiling (0.3), Debugging (0.15)
- **Business Context:** When one user exports a large PDF/hash, /health and all other endpoints freeze for 3 seconds.
- **Problem:** Identify synchronous blocking calls (requests.get, time.sleep, CPU-heavy bcrypt/hash) inside async def handlers and offload or convert them.
- **Developer Task:** Replace blocking I/O with httpx.AsyncClient and offload CPU-bound hashing to anyio.to_thread.run_sync.
- **Technical Requirements:** Zero blocking I/O on the asyncio event loop; Offload CPU work to threadpool
- **Functional Requirements:** /health responds in < 50ms even while 5 heavy requests are running concurrently
- **Constraints & Edge Cases:** Timeout propagation on async HTTP client
- **API / I/O Contract:** `{"endpoints": ["GET /health", "POST /verify-hash"]}`
- **Starter Structure:** `app/routers/blocking.py, tests/test_nonblocking.py`
- **Public Examples:** `[{"input": "Concurrent /health during 5x /verify-hash", "output": "/health latency < 50ms"}]`
- **Hidden Test Strategy:** Concurrent latency probe test
- **Acceptance Criteria:** Event loop remains responsive under load
- **Evaluation Rubric:** `{"performance": 50, "functional_correctness": 35, "code_quality": 15}`
- **Common Failure Cases:** Changing async def to def globally when async DB calls are needed

### CH-053 · Fix Unbounded Memory Leak in Long-Running Worker (`fix-memory-leak-in-global-cache`)
- **Difficulty:** `MEDIUM` | **Execution Mode:** `REPOSITORY_LEVEL` | **Est. Time:** 40 min
- **Environment:** Python 3.11+ + tracemalloc + pytest
- **Skills & Weights:** Memory Profiling (0.5), Debugging (0.35), Python Internals (0.15)
- **Business Context:** The evaluation worker's RSS grows by 400MB/hour and OOM-crashes every night.
- **Problem:** Profile the worker module, find the unbounded module-level list/dict & functools.lru_cache retaining submission payloads, and fix the leak.
- **Developer Task:** Remove retained references, bound caches, and verify bounded memory with tracemalloc over 5,000 iterations.
- **Technical Requirements:** Memory growth over 5,000 jobs must stay bounded (< 2MB delta); Do not use @lru_cache on instance methods or unhashed large payloads
- **Functional Requirements:** All worker behaviors remain intact
- **Constraints & Edge Cases:** Reference cycles with custom __del__ or closures
- **API / I/O Contract:** `{"method": "process_batch(jobs)"}`
- **Starter Structure:** `app/worker/leaky_processor.py, tests/test_memory_leak.py`
- **Public Examples:** `[{"input": "5,000 jobs of 10KB each", "output": "Net memory growth < 2MB (down from 50MB)"}]`
- **Hidden Test Strategy:** tracemalloc snapshot diff assertion
- **Acceptance Criteria:** Memory plateaus cleanly across iterations
- **Evaluation Rubric:** `{"performance": 50, "functional_correctness": 35, "code_quality": 15}`
- **Common Failure Cases:** Calling gc.collect() in a loop instead of removing the retaining dict/list

### CH-054 · Optimize O(n^2) Log & Trace Correlation Pipeline (`optimize-n-squared-log-correlation`)
- **Difficulty:** `EASY` | **Execution Mode:** `FUNCTION_LEVEL` | **Est. Time:** 30 min
- **Environment:** Python 3.11+ + pytest
- **Skills & Weights:** Performance Optimization (0.6), Data Processing (0.4)
- **Business Context:** Joining 50,000 API request logs with 50,000 worker logs by trace_id takes 45 seconds in a nested loop.
- **Problem:** Refactor correlate_logs(api_logs, worker_logs) from O(n*m) nested scans to O(n+m) indexed lookup while preserving output ordering.
- **Developer Task:** Implement indexed correlation completing 50,000 + 50,000 logs in < 150ms.
- **Technical Requirements:** O(n + m) time complexity; Handle 1-to-many worker logs per trace_id
- **Functional Requirements:** Exact output parity with baseline function; Unmatched API logs have worker_events=[]
- **Constraints & Edge Cases:** 50,000 records must finish in < 150ms; Duplicate trace_id timestamps
- **API / I/O Contract:** `{"method": "correlate_logs(api_logs: list[dict], worker_logs: list[dict]) -> list[dict]"}`
- **Starter Structure:** `log_correlator.py, tests/test_log_correlator.py`
- **Public Examples:** `[{"input": "50k api logs, 50k worker logs", "output": "Completes in < 150ms (down from 45s)"}]`
- **Hidden Test Strategy:** Benchmark assertion < 200ms; Exact output equality on edge cases
- **Acceptance Criteria:** < 200ms on 50k rows; 100% output parity
- **Evaluation Rubric:** `{"performance": 55, "functional_correctness": 35, "code_quality": 10}`
- **Common Failure Cases:** Sorting inside loop; Overwriting multiple worker logs for same trace_id

### CH-055 · Fix UTC vs Local Timezone & DST Drift in SLA Calculations (`fix-timezone-dst-scheduling-bug`)
- **Difficulty:** `EASY` | **Execution Mode:** `FUNCTION_LEVEL` | **Est. Time:** 30 min
- **Environment:** Python 3.11+ (zoneinfo) + pytest
- **Skills & Weights:** Datetime & Timezones (0.6), Debugging (0.4)
- **Business Context:** Daily analytics rollups and SLA timers break twice a year during Daylight Saving Time transitions and mix naive/aware datetimes.
- **Problem:** Fix calculate_sla_deadline and bucket_by_user_day using zoneinfo and timezone-aware UTC normalization.
- **Developer Task:** Eliminate naive datetimes and fixed timedelta(hours=...) timezone offsets.
- **Technical Requirements:** Always store/compare in UTC; Convert to user's IANA timezone only for day-bucketing; Handle spring-forward / fall-back 23h/25h days accurately
- **Functional Requirements:** No TypeError comparing naive and aware datetimes; 2026-03-08 America/New_York DST transition handled accurately
- **Constraints & Edge Cases:** Ambiguous fold=0 / fold=1 times; UTC+5:30 half-hour offsets (Asia/Kolkata)
- **API / I/O Contract:** `{"methods": ["add_business_hours(start_utc, hours, tz_name)", "local_date_bucket(ts_utc, tz_name)"]}`
- **Starter Structure:** `sla_time.py, tests/test_sla_time.py`
- **Public Examples:** `[{"input": "2026-03-08 06:30 UTC in America/New_York", "output": "Correctly transitions EDT/EST without 1h drift"}]`
- **Hidden Test Strategy:** Spring forward / fall back dates; Half-hour timezone offset; Naive input rejection/normalization
- **Acceptance Criteria:** Zero naive/aware mismatches; DST tests pass
- **Evaluation Rubric:** `{"functional_correctness": 55, "edge_cases": 30, "code_quality": 15}`
- **Common Failure Cases:** Using pytz incorrectly or hardcoded UTC-5 offsets

### CH-056 · Eliminate Floating-Point Rounding Errors in Invoice Calculation (`fix-floating-point-billing-drift`)
- **Difficulty:** `EASY` | **Execution Mode:** `FUNCTION_LEVEL` | **Est. Time:** 30 min
- **Environment:** Python 3.11+ + pytest
- **Skills & Weights:** Financial Precision (0.6), Debugging (0.4)
- **Business Context:** Customer invoices occasionally fail payment gateway validation because line-item subtotals + tax differ from total by $0.01.
- **Problem:** Replace float arithmetic in invoice calculation with Decimal / integer minor units and largest-remainder (Hamilton) allocation for pro-rata discounts.
- **Developer Task:** Implement calculate_invoice(line_items, discount_pct, tax_rate) guaranteeing sum(line_totals) == invoice_total.
- **Technical Requirements:** Use Decimal with ROUND_HALF_UP or integer cents; Allocate fractional cent remainders deterministically so line sums equal total
- **Functional Requirements:** 0.1 + 0.2 == 0.30 exact; Splitting $10.00 across 3 items sums to $10.00 (3.34, 3.33, 3.33)
- **Constraints & Edge Cases:** Zero-quantity items; 100% discount
- **API / I/O Contract:** `{"method": "calculate_invoice(items, discount_bps, tax_bps) -> InvoiceResult"}`
- **Starter Structure:** `billing.py, tests/test_billing.py`
- **Public Examples:** `[{"input": "3 items of $3.3333", "output": "Sums to exact $10.00, 0 penny drift"}]`
- **Hidden Test Strategy:** Penny-allocation invariant across 100 random baskets
- **Acceptance Criteria:** Exact cent sum invariant; Zero float usage in money math
- **Evaluation Rubric:** `{"functional_correctness": 55, "edge_cases": 30, "code_quality": 15}`
- **Common Failure Cases:** Rounding each item independently causing $0.01 mismatch

### CH-057 · Fix Ephemeral Port Exhaustion by Reusing Async HTTP Client Pools (`fix-connection-pool-and-http-client-reuse`)
- **Difficulty:** `MEDIUM` | **Execution Mode:** `REPOSITORY_LEVEL` | **Est. Time:** 35 min
- **Environment:** FastAPI + httpx + pytest-asyncio
- **Skills & Weights:** HTTP Client Pooling (0.5), Performance (0.35), Lifecycle Management (0.15)
- **Business Context:** Creating a new httpx.AsyncClient() inside every request causes TLS handshake overhead and TIME_WAIT socket exhaustion.
- **Problem:** Refactor the integration service to manage a shared httpx.AsyncClient via FastAPI lifespan with connection limits and explicit timeouts.
- **Developer Task:** Configure shared client with Limits(max_connections=100, max_keepalive_connections=20) and close on shutdown.
- **Technical Requirements:** Single shared AsyncClient initialized in lifespan; Explicit connect/read/write timeouts; Verify 100 concurrent calls reuse pooled connections
- **Functional Requirements:** Client closed cleanly on app shutdown; Timeout raises clean 504 Gateway Timeout
- **Constraints & Edge Cases:** Upstream 503 vs timeout
- **API / I/O Contract:** `{"endpoint": "GET /proxy/status"}`
- **Starter Structure:** `app/services/http_client.py, tests/test_http_pool.py`
- **Public Examples:** `[{"input": "100 concurrent requests", "output": "AsyncClient instantiated once; latency reduced >5x"}]`
- **Hidden Test Strategy:** Mock socket/client instantiation count == 1; Shutdown aclose() called
- **Acceptance Criteria:** Single shared pool; Clean shutdown & timeouts
- **Evaluation Rubric:** `{"performance": 45, "functional_correctness": 35, "code_quality": 20}`
- **Common Failure Cases:** Creating AsyncClient at import time without closing in lifespan

### CH-058 · Optimize Slow Row-by-Row ORM Inserts to Batch Upsert (`optimize-bulk-upsert-throughput`)
- **Difficulty:** `MEDIUM` | **Execution Mode:** `REPOSITORY_LEVEL` | **Est. Time:** 40 min
- **Environment:** PostgreSQL 17 + SQLAlchemy Async + pytest
- **Skills & Weights:** Batch SQL (0.55), PostgreSQL (0.3), Performance (0.15)
- **Business Context:** Syncing 10,000 skill records row-by-row with SELECT + INSERT/UPDATE + commit takes 18 seconds.
- **Problem:** Replace the row-by-row sync loop with chunked PostgreSQL INSERT ... ON CONFLICT DO UPDATE statements.
- **Developer Task:** Implement bulk_upsert_skills(db, rows, chunk_size=1000) finishing 10,000 rows in < 500ms.
- **Technical Requirements:** Use sqlalchemy.dialects.postgresql.insert(...).on_conflict_do_update; Deduplicate input rows by conflict key before batching (Postgres rejects duplicate keys in same INSERT); Chunk at 1,000 rows
- **Functional Requirements:** Inserts new rows and updates existing rows; Completes 10k rows in < 500ms
- **Constraints & Edge Cases:** Duplicate slug within input list must not cause CardinalityViolationError
- **API / I/O Contract:** `{"method": "async bulk_upsert_skills(db, items: list[dict]) -> int"}`
- **Starter Structure:** `app/services/bulk_sync.py, tests/test_bulk_upsert.py`
- **Public Examples:** `[{"input": "10,000 rows with 2 duplicate slugs in batch", "output": "Upserts cleanly in < 500ms"}]`
- **Hidden Test Strategy:** Latency < 500ms; Duplicate key in same batch handling
- **Acceptance Criteria:** < 500ms for 10k rows; No CardinalityViolationError
- **Evaluation Rubric:** `{"performance": 45, "database_correctness": 40, "edge_cases": 15}`
- **Common Failure Cases:** Not deduplicating conflict keys inside a single INSERT batch

### CH-059 · Resolve Python Threading Deadlock and CPU Starvation (`fix-deadlock-in-multi-thread-worker`)
- **Difficulty:** `MEDIUM` | **Execution Mode:** `FUNCTION_LEVEL` | **Est. Time:** 35 min
- **Environment:** Python 3.11+ + pytest
- **Skills & Weights:** Concurrency Debugging (0.6), Thread Safety (0.4)
- **Business Context:** A metrics aggregator freezes completely under 8 worker threads due to nested lock acquisition in opposite orders.
- **Problem:** Identify the lock inversion between stats_lock and cache_lock and eliminate the deadlock without losing thread safety.
- **Developer Task:** Fix lock ordering / reduce lock scope in MetricsRegistry so 8 threads complete 10,000 operations in < 1s.
- **Technical Requirements:** Consistent lock hierarchy or single lock / lock-free snapshot; Zero lost updates
- **Functional Requirements:** All 8 threads finish without timeout; Exact counter totals
- **Constraints & Edge Cases:** Timeout guard in test (2s max)
- **API / I/O Contract:** `{"class": "MetricsRegistry"}`
- **Starter Structure:** `metrics_registry.py, tests/test_metrics_registry.py`
- **Public Examples:** `[{"input": "8 threads calling record() and snapshot() concurrently", "output": "Completes in < 1s with exact counts"}]`
- **Hidden Test Strategy:** Repeated 10x stress run under 2s timeout
- **Acceptance Criteria:** Zero deadlocks; Exact thread-safe counters
- **Evaluation Rubric:** `{"concurrency_and_reliability": 60, "functional_correctness": 25, "code_quality": 15}`
- **Common Failure Cases:** Removing locks completely, causing lost counter updates

### CH-060 · Diagnose and Fix ReDoS (Catastrophic Regex Backtracking) (`fix-regex-catastrophic-backtracking-redos`)
- **Difficulty:** `EASY` | **Execution Mode:** `FUNCTION_LEVEL` | **Est. Time:** 25 min
- **Environment:** Python 3.11+ + pytest
- **Skills & Weights:** Performance Optimization (0.5), Security Engineering (0.5)
- **Business Context:** A single malicious slug/email input of 35 characters pins a worker CPU at 100% for 12 seconds.
- **Problem:** Replace the vulnerable nested-quantifier regex with a linear-time parser/regex and add input length bounds.
- **Developer Task:** Fix validate_slug and extract_tokens so adversarial 10,000-char inputs evaluate in < 5ms.
- **Technical Requirements:** Eliminate nested quantifiers like (a+)+; Enforce max input length before matching
- **Functional Requirements:** Valid inputs still match identically; Adversarial inputs rejected in < 5ms
- **Constraints & Edge Cases:** 35+ repeated chars ending in non-matching char
- **API / I/O Contract:** `{"methods": ["is_valid_slug(s: str) -> bool", "parse_tag_list(s: str) -> list[str] | None"]}`
- **Starter Structure:** `validators.py, tests/test_redos.py`
- **Public Examples:** `[{"input": "'a' * 1000 + '!'", "output": "Returns False in < 1ms"}]`
- **Hidden Test Strategy:** Adversarial ReDoS benchmark < 5ms; Valid pattern parity
- **Acceptance Criteria:** Linear-time validation; Exact valid-input parity
- **Evaluation Rubric:** `{"security": 45, "performance": 35, "functional_correctness": 20}`
- **Common Failure Cases:** Tweaking regex slightly while keeping nested quantifiers

### CH-061 · Eliminate Deep-Page Slowness by Replacing OFFSET with Keyset (`optimize-deep-pagination-keyset-refactor`)
- **Difficulty:** `MEDIUM` | **Execution Mode:** `ENVIRONMENT_LEVEL` | **Est. Time:** 40 min
- **Environment:** PostgreSQL 17 + FastAPI + pytest
- **Skills & Weights:** Query Optimization (0.55), PostgreSQL (0.3), API Design (0.15)
- **Business Context:** Page 2,000 of submission history (OFFSET 40000) scans and discards 40,000 rows on every request.
- **Problem:** Refactor the deep-pagination query to use indexed keyset seeking so page 2,000 runs in the same < 5ms as page 1.
- **Developer Task:** Add covering index and keyset seek implementation.
- **Technical Requirements:** Zero OFFSET in SQL plan; Constant-time execution at depth 40,000
- **Functional Requirements:** Exact row parity with ordered full scan
- **Constraints & Edge Cases:** Reverse/previous page navigation
- **API / I/O Contract:** `{"endpoint": "GET /submissions?after=<cursor>&limit=20"}`
- **Starter Structure:** `app/services/history.py, tests/test_deep_pagination.py`
- **Public Examples:** `[{"input": "Fetch page at depth 40,000", "output": "Latency < 10ms (down from 450ms)"}]`
- **Hidden Test Strategy:** EXPLAIN shows Index Scan without Offset; Latency ratio check
- **Acceptance Criteria:** Constant-time seek; No OFFSET
- **Evaluation Rubric:** `{"performance": 50, "database_correctness": 35, "functional_correctness": 15}`
- **Common Failure Cases:** Keeping OFFSET alongside cursor

### CH-062 · Eliminate Python Serialization Bottleneck on Large Analytics Payloads (`fix-serialization-bottleneck-in-large-payloads`)
- **Difficulty:** `EASY` | **Execution Mode:** `REPOSITORY_LEVEL` | **Est. Time:** 30 min
- **Environment:** FastAPI + Pydantic v2 + pytest
- **Skills & Weights:** Performance Profiling (0.55), Pydantic & Serialization (0.45)
- **Business Context:** Serializing 5,000 report rows through nested ORM relationships and redundant Python loops takes 2.5 seconds.
- **Problem:** Profile and optimize the report export endpoint using SQL column projection (load only needed columns) and Pydantic TypeAdapter / direct dict mapping.
- **Developer Task:** Reduce endpoint latency for 5,000 rows from >2s to <200ms.
- **Technical Requirements:** Project only required columns instead of loading full TEXT source_code blobs; Avoid double validation
- **Functional Requirements:** Identical JSON output schema
- **Constraints & Edge Cases:** Nullable fields preserved
- **API / I/O Contract:** `{"endpoint": "GET /analytics/export"}`
- **Starter Structure:** `app/services/analytics_export.py, tests/test_export_perf.py`
- **Public Examples:** `[{"input": "5,000 rows with 10KB source_code each", "output": "Response time < 200ms"}]`
- **Hidden Test Strategy:** Latency benchmark; Schema parity
- **Acceptance Criteria:** < 200ms for 5,000 rows; Exact JSON output
- **Evaluation Rubric:** `{"performance": 55, "functional_correctness": 30, "code_quality": 15}`
- **Common Failure Cases:** Loading full ORM model with 10KB source_code column when only summary fields are returned

### CH-063 · Fix Retry Amplification Storm Across Layered Services (`fix-stale-closure-and-retry-amplification`)
- **Difficulty:** `MEDIUM` | **Execution Mode:** `FUNCTION_LEVEL` | **Est. Time:** 40 min
- **Environment:** Python 3.11+ + pytest-asyncio
- **Skills & Weights:** Resilience Patterns (0.55), Debugging (0.3), System Design (0.15)
- **Business Context:** 3 layers of services each retrying 3 times causes 3^3 = 27x traffic amplification during partial outages, keeping the downstream service down.
- **Problem:** Implement deadline propagation (remaining_budget_ms) and retry-budget tracking so retries stop when the caller's deadline is near or retry ratio > 20%.
- **Developer Task:** Implement RetryBudget and deadline-aware retry wrapper.
- **Technical Requirements:** Propagate deadline across calls; Abort retry if remaining_ms < min_attempt_ms; Cap total retries at 20% of active request volume
- **Functional Requirements:** Amplification capped under simulated outage; Healthy traffic unaffected
- **Constraints & Edge Cases:** Expired deadline fails immediately without even 1 call
- **API / I/O Contract:** `{"method": "async call_with_budget(fn, deadline_ts, retry_budget)"}`
- **Starter Structure:** `retry_budget.py, tests/test_retry_budget.py`
- **Public Examples:** `[{"input": "100 failing calls with 20% retry budget", "output": "At most ~120 total downstream attempts, not 300+"}]`
- **Hidden Test Strategy:** Deadline expiry check; Retry ratio cap
- **Acceptance Criteria:** No retry storm; Deadlines respected
- **Evaluation Rubric:** `{"concurrency_and_reliability": 50, "functional_correctness": 35, "code_quality": 15}`
- **Common Failure Cases:** Retrying after caller's HTTP timeout has already elapsed

### CH-064 · Fix Cache Stampede Using Lock + Early Refresh (`fix-cache-stampede-with-probabilistic-refresh`)
- **Difficulty:** `HARD` | **Execution Mode:** `REPOSITORY_LEVEL` | **Est. Time:** 45 min
- **Environment:** Redis 7 + Python 3.11+ + pytest-asyncio
- **Skills & Weights:** Redis Caching (0.5), Performance (0.3), Concurrency Control (0.2)
- **Business Context:** When the global leaderboard cache expires at midnight, 500 concurrent requests hit Postgres simultaneously and spike CPU to 100%.
- **Problem:** Implement stampede-proof caching using soft-TTL + background refresh or distributed mutex with stale-while-revalidate fallback.
- **Developer Task:** Update LeaderboardCache.get() so at most 1 DB rebuild runs per expiration.
- **Technical Requirements:** Serve slightly stale value while 1 worker refreshes, or coalesce waiters; DB query invoked <= 1 time across 100 concurrent misses
- **Functional Requirements:** Zero DB stampede on cold or expired cache
- **Constraints & Edge Cases:** DB error during refresh must not delete stale cache or hang waiters
- **API / I/O Contract:** `{"method": "async get_leaderboard(key) -> list"}`
- **Starter Structure:** `app/cache/stampede_guard.py, tests/test_stampede.py`
- **Public Examples:** `[{"input": "100 concurrent requests on expired cache", "output": "DB loader called 1 time"}]`
- **Hidden Test Strategy:** Concurrency loader call count == 1; Refresh failure preserves stale
- **Acceptance Criteria:** Loader invoked once; Waiters never deadlock
- **Evaluation Rubric:** `{"performance": 45, "concurrency_and_reliability": 40, "code_quality": 15}`
- **Common Failure Cases:** Polling sleep loop without timeout when lock holder crashes

### CH-065 · Stream-Validate Uploaded ZIP Archives Without Zip-Bomb OOM (`optimize-memory-heavy-zip-processing`)
- **Difficulty:** `MEDIUM` | **Execution Mode:** `FUNCTION_LEVEL` | **Est. Time:** 40 min
- **Environment:** Python 3.11+ + pytest
- **Skills & Weights:** Memory Optimization (0.45), Security Engineering (0.4), File Processing (0.15)
- **Business Context:** Candidates uploading repository-level submissions can send a 50KB zip that decompresses to 5GB (zip bomb) or contains ../ path traversal entries.
- **Problem:** Implement safe_extract_zip(zip_bytes, dest_dir, limits) enforcing max_files, max_uncompressed_bytes, max_compression_ratio, and path-traversal containment.
- **Developer Task:** Stream entries with bounded chunk reads (never zip.read() entire entry into RAM) and abort early on quota breach.
- **Technical Requirements:** Check resolved path stays inside dest_dir.resolve(); Reject symlinks inside archive; Count actual decompressed bytes during chunked read (don't trust zip header file_size alone)
- **Functional Requirements:** Zip bomb aborted before exceeding max_uncompressed_bytes + chunk_size; Zip-slip (../../etc/passwd) rejected
- **Constraints & Edge Cases:** Spoofed header size=100 bytes that actually streams 100MB; Symlink escape
- **API / I/O Contract:** `{"method": "safe_extract_zip(src_path, dest_dir, max_bytes=10_000_000, max_files=200)"}`
- **Starter Structure:** `safe_zip.py, tests/test_safe_zip.py`
- **Public Examples:** `[{"input": "Archive with entry '../../evil.sh'", "output": "Raises UnsafeArchiveError; nothing written outside dest_dir"}]`
- **Hidden Test Strategy:** Spoofed header zip bomb; Zip-slip; Symlink entry
- **Acceptance Criteria:** Zero files written outside dest_dir; Stream aborted on actual byte limit
- **Evaluation Rubric:** `{"security": 45, "performance": 30, "functional_correctness": 25}`
- **Common Failure Cases:** Trusting info.file_size header without counting streamed bytes

## Security Engineering

### CH-066 · Webhook Receiver with HMAC-SHA256 & Replay Protection (`hmac-webhook-signature-verification`)
- **Difficulty:** `MEDIUM` | **Execution Mode:** `REPOSITORY_LEVEL` | **Est. Time:** 40 min
- **Environment:** FastAPI + Redis/PostgreSQL + pytest
- **Skills & Weights:** Cryptography & HMAC (0.45), Security Engineering (0.4), Webhooks (0.15)
- **Business Context:** Unverified webhook endpoints allow attackers to forge Clerk or payment events.
- **Problem:** Implement a webhook verifier checking HMAC-SHA256 over raw request body + timestamp, rejecting stale timestamps (> 5 min) and replayed event IDs.
- **Developer Task:** Implement verify_webhook_signature and POST /webhooks/provider.
- **Technical Requirements:** Compute HMAC over raw body bytes (not re-serialized JSON); Use hmac.compare_digest; Reject |now - timestamp| > 300s and duplicate event_id
- **Functional Requirements:** Valid signed webhook returns 200; Tampered body, expired timestamp, or replayed event_id returns 401/409
- **Constraints & Edge Cases:** Whitespace differences in JSON body must be preserved during signature check; Multiple signing secrets during key rotation
- **API / I/O Contract:** `{"endpoint": "POST /webhooks/provider", "headers": ["X-Signature", "X-Timestamp", "X-Event-Id"]}`
- **Starter Structure:** `app/security/webhooks.py, tests/test_webhook_security.py`
- **Public Examples:** `[{"input": "Replay same valid signed webhook 6 minutes later", "output": "HTTP 401 Timestamp expired"}]`
- **Hidden Test Strategy:** Raw-body whitespace sensitivity; Replay attack; Timing-safe comparison check
- **Acceptance Criteria:** Raw bytes verified; Replay & stale timestamps blocked
- **Evaluation Rubric:** `{"security": 55, "functional_correctness": 30, "edge_cases": 15}`
- **Common Failure Cases:** Parsing JSON with request.json() and re-dumping before HMAC

### CH-067 · Eliminate SQL Injection in Dynamic Sorting & Filtering API (`fix-sql-injection-in-dynamic-filter-api`)
- **Difficulty:** `EASY` | **Execution Mode:** `REPOSITORY_LEVEL` | **Est. Time:** 30 min
- **Environment:** FastAPI + PostgreSQL + SQLAlchemy + pytest
- **Skills & Weights:** SQL Injection Prevention (0.6), SQLAlchemy (0.4)
- **Business Context:** A search endpoint builds ORDER BY {sort_by} {order} and WHERE {field} = '{value}' via f-strings, exposing the database to SQL injection.
- **Problem:** Refactor the query builder to use strict column allowlists for ORDER BY and parameterized bindings for all filter values.
- **Developer Task:** Fix search_challenges without breaking valid sort/filter behavior.
- **Technical Requirements:** Allowlist sort_by against explicit dict mapping to SQLAlchemy column objects; Allowlist order in {'asc', 'desc'}; Bind all values via SQLAlchemy parameters
- **Functional Requirements:** Valid sort/filter works identically; Injection payloads like 'created_at; DROP TABLE users--' return 422
- **Constraints & Edge Cases:** Case-insensitive sort direction; Unknown column returns 422
- **API / I/O Contract:** `{"endpoint": "GET /api/v1/challenges?sort_by=created_at&order=desc&q=..."}`
- **Starter Structure:** `app/services/challenge_search.py, tests/test_sqli.py`
- **Public Examples:** `[{"input": "sort_by='title; SELECT 1--'", "output": "HTTP 422 Invalid sort field"}]`
- **Hidden Test Strategy:** Boolean/UNION/stacked SQLi payloads; Valid sort parity
- **Acceptance Criteria:** Zero string interpolation in SQL; All SQLi payloads blocked with 422
- **Evaluation Rubric:** `{"security": 60, "functional_correctness": 25, "code_quality": 15}`
- **Common Failure Cases:** Using regex blocklist for 'DROP' instead of strict allowlist

### CH-068 · Eliminate Indirect Object Reference (IDOR) Vulnerabilities (`prevent-idor-across-tenant-resources`)
- **Difficulty:** `MEDIUM` | **Execution Mode:** `REPOSITORY_LEVEL` | **Est. Time:** 40 min
- **Environment:** FastAPI + PostgreSQL + pytest
- **Skills & Weights:** Authorization & IDOR (0.6), Security Engineering (0.4)
- **Business Context:** Candidates can read other candidates' source code, private test outputs, and draft challenges by guessing UUIDs.
- **Problem:** Audit and fix 4 endpoints (GET /submissions/{id}, GET /submissions/{id}/results, GET /challenges/{id}, GET /reports/{id}) to enforce ownership, publication, and hidden-test redaction.
- **Developer Task:** Enforce tenant/owner scoping in service queries and redact hidden test fields.
- **Technical Requirements:** Scope DB queries by user_id (or org_id) unless caller is ADMIN; Unpublished challenges return 404 to non-admins; Hidden test cases never return input_data, expected_output, actual_output, or error_message
- **Functional Requirements:** Owner accesses own resources; Other user receives 404 (avoiding existence oracle where appropriate)
- **Constraints & Edge Cases:** Admin bypass verified; Hidden test redaction on ERROR status too
- **API / I/O Contract:** `{"endpoints": ["GET /submissions/{id}", "GET /submissions/{id}/results", "GET /challenges/{id}", "GET /reports/{id}"]}`
- **Starter Structure:** `app/routers/, tests/test_idor.py`
- **Public Examples:** `[{"input": "User B requests User A's submission_id", "output": "HTTP 404"}]`
- **Hidden Test Strategy:** Cross-user access matrix across all 4 endpoints; Hidden test leak check
- **Acceptance Criteria:** Zero cross-user data leaks; Zero hidden test leaks
- **Evaluation Rubric:** `{"security": 60, "functional_correctness": 25, "edge_cases": 15}`
- **Common Failure Cases:** Checking ownership on /submissions/{id} but forgetting /submissions/{id}/results

### CH-069 · SSRF-Protected Outbound URL Fetcher for GitHub/Webhook URLs (`ssrf-safe-outbound-url-fetcher`)
- **Difficulty:** `HARD` | **Execution Mode:** `FUNCTION_LEVEL` | **Est. Time:** 45 min
- **Environment:** Python 3.11+ + pytest
- **Skills & Weights:** SSRF Prevention (0.55), Network Security (0.3), Error Handling (0.15)
- **Business Context:** Allowing users to supply repository or webhook URLs lets attackers probe AWS metadata (169.254.169.254) or internal Redis/Postgres ports.
- **Problem:** Implement validate_and_fetch_url(url, resolver, http_client) that blocks non-HTTPS schemes, private/loopback/link-local IPv4 & IPv6 addresses, and DNS rebinding / redirect bypasses.
- **Developer Task:** Implement URL + DNS IP validation and disable/re-validate redirects.
- **Technical Requirements:** Allow only https (or configurable http in dev) on standard ports; Resolve DNS and verify ALL returned A/AAAA IPs are global/public via ipaddress.is_global; Re-validate every 30x redirect target
- **Functional Requirements:** Block 127.0.0.1, 10.0.0.0/8, 172.16.0.0/12, 192.168.0.0/16, 169.254.169.254, ::1, fc00::/7; Block http://public.example -> 302 -> http://127.0.0.1
- **Constraints & Edge Cases:** IPv6-mapped IPv4 (::ffff:127.0.0.1); Decimal/hex IP encoding (2130706433); Max 3 redirects
- **API / I/O Contract:** `{"method": "async safe_fetch(url, dns_resolve, client) -> Response"}`
- **Starter Structure:** `ssrf_guard.py, tests/test_ssrf_guard.py`
- **Public Examples:** `[{"input": "http://[::ffff:127.0.0.1]/admin", "output": "Raises UnsafeURLError"}]`
- **Hidden Test Strategy:** IPv6-mapped IPv4; Redirect to metadata IP; DNS returning 1 public + 1 private IP
- **Acceptance Criteria:** All SSRF bypass vectors blocked
- **Evaluation Rubric:** `{"security": 65, "functional_correctness": 25, "edge_cases": 10}`
- **Common Failure Cases:** String-checking 'localhost' or '127.0.0.1' without resolving DNS/ipaddress

### CH-070 · Harden JWT Verification Against Algorithm Confusion & Claims Bypass (`jwt-verification-hardening-and-alg-confusion`)
- **Difficulty:** `MEDIUM` | **Execution Mode:** `FUNCTION_LEVEL` | **Est. Time:** 40 min
- **Environment:** Python 3.11+ (PyJWT + cryptography) + pytest
- **Skills & Weights:** JWT Security (0.6), Authentication (0.4)
- **Business Context:** A custom JWT verifier accepts alg=none or trusts the token's unverified header alg, enabling forged admin tokens.
- **Problem:** Implement strict JWT verification pinning allowed algorithms (RS256/EdDSA), validating iss, aud, exp, nbf, and rejecting kid path-traversal or alg=none.
- **Developer Task:** Fix verify_access_token(token, jwks_by_kid, issuer, audience).
- **Technical Requirements:** Pin algorithms=['RS256'] explicitly; Require exp, iss, aud claims; Reject unknown kid or alg='none' / 'HS256' with RSA public key
- **Functional Requirements:** Valid RS256 token passes; Expired, wrong-aud, wrong-iss, alg=none, and HS256-with-pubkey tokens all raise AuthError
- **Constraints & Edge Cases:** Clock skew tolerance <= 30s; Missing kid header
- **API / I/O Contract:** `{"method": "verify_access_token(token: str, keys: dict, issuer: str, audience: str) -> dict"}`
- **Starter Structure:** `jwt_verifier.py, tests/test_jwt_verifier.py`
- **Public Examples:** `[{"input": "HS256 token signed using RSA public key PEM", "output": "Raises AuthError (algorithm not allowed)"}]`
- **Hidden Test Strategy:** alg=none; HS256 key confusion; aud/iss mismatch; exp boundary
- **Acceptance Criteria:** Zero algorithm confusion or claim bypass
- **Evaluation Rubric:** `{"security": 65, "functional_correctness": 25, "edge_cases": 10}`
- **Common Failure Cases:** Reading alg from unverified JWT header and passing it to jwt.decode

### CH-071 · Secure Artifact Download Endpoint (Path Traversal & XSS Prevention) (`secure-file-download-and-content-disposition`)
- **Difficulty:** `EASY` | **Execution Mode:** `REPOSITORY_LEVEL` | **Est. Time:** 30 min
- **Environment:** FastAPI + pytest
- **Skills & Weights:** File Security (0.55), Web Security (0.45)
- **Business Context:** Serving user-uploaded files with inline HTML/SVG rendering enables stored XSS, and unvalidated filenames allow reading /etc/passwd.
- **Problem:** Build GET /artifacts/{artifact_id}/download enforcing safe path canonicalization, X-Content-Type-Options: nosniff, and safe Content-Disposition: attachment.
- **Developer Task:** Implement secure download handler blocking traversal and forcing download for active content types.
- **Technical Requirements:** Canonicalize path with Path.resolve().is_relative_to(base_dir); Set X-Content-Type-Options: nosniff; Sanitize Content-Disposition filename (strip quotes/CR/LF)
- **Functional Requirements:** HTML/SVG artifacts served as attachment with nosniff; Traversal attempts return 400/404
- **Constraints & Edge Cases:** Header injection via filename with \r\n; URL-encoded %2e%2e traversal
- **API / I/O Contract:** `{"endpoint": "GET /artifacts/download?path=..."}`
- **Starter Structure:** `app/routers/artifacts.py, tests/test_artifacts_security.py`
- **Public Examples:** `[{"input": "path='../../.env'", "output": "HTTP 400/404; .env never read"}]`
- **Hidden Test Strategy:** Traversal; CRLF header injection; nosniff header check
- **Acceptance Criteria:** Zero traversal or header injection
- **Evaluation Rubric:** `{"security": 60, "functional_correctness": 25, "edge_cases": 15}`
- **Common Failure Cases:** Checking '..' substring before URL decoding

### CH-072 · Single-Use Cryptographic Token Store & Brute-Force Protection (`password-reset-token-security-hardening`)
- **Difficulty:** `MEDIUM` | **Execution Mode:** `REPOSITORY_LEVEL` | **Est. Time:** 40 min
- **Environment:** FastAPI + PostgreSQL + pytest
- **Skills & Weights:** Cryptography (0.45), Security Engineering (0.4), PostgreSQL Transactions (0.15)
- **Business Context:** Verification codes/tokens can be reused under race conditions or brute-forced without attempt limits.
- **Problem:** Implement single-use token issuance and atomic consumption (UPDATE ... WHERE used_at IS NULL AND expires_at > now RETURNING *) with max-attempt lockout.
- **Developer Task:** Implement create_verification_token and consume_verification_token.
- **Technical Requirements:** Store only SHA-256 hash of 256-bit token; Atomic single-use consumption via UPDATE ... RETURNING; Invalidate previous active tokens when issuing a new one
- **Functional Requirements:** Concurrent consume of same token: exactly 1 succeeds; Expired or already-used token rejected
- **Constraints & Edge Cases:** User enumeration timing parity; 10 concurrent consume attempts
- **API / I/O Contract:** `{"methods": ["issue_token(db, user_id)", "consume_token(db, raw_token)"]}`
- **Starter Structure:** `app/security/tokens.py, tests/test_single_use_tokens.py`
- **Public Examples:** `[{"input": "10 concurrent calls to consume_token with same token", "output": "1 succeeds, 9 fail"}]`
- **Hidden Test Strategy:** Concurrency single-use test; Hash-only DB check; Expiry check
- **Acceptance Criteria:** Strictly single-use under concurrency; No plaintext tokens in DB
- **Evaluation Rubric:** `{"security": 50, "concurrency_and_reliability": 30, "functional_correctness": 20}`
- **Common Failure Cases:** SELECT then separate UPDATE used_at (race condition allows double use)

### CH-073 · Pre-Execution Static & Runtime Resource Guard for Code Submissions (`code-sandbox-policy-and-resource-guard`)
- **Difficulty:** `MEDIUM` | **Execution Mode:** `FUNCTION_LEVEL` | **Est. Time:** 40 min
- **Environment:** Python 3.11+ + pytest
- **Skills & Weights:** Sandboxing (0.5), Security Engineering (0.35), Process Limits (0.15)
- **Business Context:** Before dispatching untrusted candidate code to execution containers, the worker needs size, encoding, and container-policy validation.
- **Problem:** Implement build_sandbox_spec(submission, limits) producing strict container flags (--network=none, --read-only, --pids-limit, --cap-drop=ALL, non-root user) and validating payload bounds.
- **Developer Task:** Implement validate_submission_payload and build_container_args.
- **Technical Requirements:** Reject source_code > 64KB or null bytes; Enforce --network=none, --cap-drop=ALL, --security-opt=no-new-privileges, --pids-limit=64, --read-only; Mount /tmp with noexec,nosuid,size=32m
- **Functional Requirements:** Generated container spec has zero host network/capabilities; Validates language against strict allowlist
- **Constraints & Edge Cases:** Negative/excessive challenge time_limit clamped to platform max; Shell metacharacters in submission ID
- **API / I/O Contract:** `{"method": "build_sandbox_spec(language, source_code, time_limit_ms, memory_mb) -> SandboxSpec"}`
- **Starter Structure:** `sandbox_policy.py, tests/test_sandbox_policy.py`
- **Public Examples:** `[{"input": "language='python', time_limit_ms=999999", "output": "Clamped to platform max, network=none, cap_drop=ALL"}]`
- **Hidden Test Strategy:** Container hardening flags verification; Oversized payload rejection; Limit clamping
- **Acceptance Criteria:** All container isolation flags present; Strict input validation
- **Evaluation Rubric:** `{"security": 60, "functional_correctness": 25, "edge_cases": 15}`
- **Common Failure Cases:** Omitting pids-limit (allowing fork bomb) or no-new-privileges

### CH-074 · Structured Log & Output Secret Redaction Filter (`secret-leak-scanner-for-submissions-and-logs`)
- **Difficulty:** `EASY` | **Execution Mode:** `FUNCTION_LEVEL` | **Est. Time:** 30 min
- **Environment:** Python 3.11+ + pytest
- **Skills & Weights:** Secrets Management (0.5), Observability (0.3), Security Engineering (0.2)
- **Business Context:** Stack traces and HTTP client debug logs accidentally print Authorization: Bearer ..., DATABASE_URL passwords, and sk_live_ keys.
- **Problem:** Implement a Python logging.Filter and string sanitizer that masks Bearer tokens, Postgres/Redis URLs with credentials, and API key prefixes.
- **Developer Task:** Implement SecretRedactingFilter and sanitize_log_text(text).
- **Technical Requirements:** Mask postgresql://user:pass@host -> postgresql://user:***@host; Mask Bearer <token> and sk_test_/sk_live_ keys; Preserve non-secret log context
- **Functional Requirements:** Works on both log msg and formatted args/exc_info
- **Constraints & Edge Cases:** Multiple secrets in one line; Percent-encoded passwords in URLs
- **API / I/O Contract:** `{"classes": ["SecretRedactingFilter(logging.Filter)"], "methods": ["sanitize_text(s: str) -> str"]}`
- **Starter Structure:** `log_sanitizer.py, tests/test_log_sanitizer.py`
- **Public Examples:** `[{"input": "Connecting to postgresql+asyncpg://skillproof:secret123@db:5432/app", "output": "Connecting to postgresql+asyncpg://skillproof:***@db:5432/app"}]`
- **Hidden Test Strategy:** DB URLs, Redis URLs, Bearer headers, Clerk/Stripe keys
- **Acceptance Criteria:** All secret patterns masked; Normal logs unaltered
- **Evaluation Rubric:** `{"security": 55, "functional_correctness": 30, "edge_cases": 15}`
- **Common Failure Cases:** Only checking record.msg and missing record.args or exception text

### CH-075 · Harden CORS & HTTP Security Headers Middleware (`cors-and-security-headers-policy-hardening`)
- **Difficulty:** `EASY` | **Execution Mode:** `REPOSITORY_LEVEL` | **Est. Time:** 25 min
- **Environment:** FastAPI + pytest
- **Skills & Weights:** Web Security (0.6), FastAPI Middleware (0.4)
- **Business Context:** A developer enabled allow_origins=['*'] with allow_credentials=True and omitted security headers.
- **Problem:** Configure strict origin allowlisting (never wildcard with credentials) and add CSP, X-Content-Type-Options, X-Frame-Options, and Referrer-Policy headers.
- **Developer Task:** Implement SecurityHeadersMiddleware and strict CORS configuration.
- **Technical Requirements:** Reject wildcard '*' when allow_credentials=True at startup; Echo Access-Control-Allow-Origin only for exact allowlisted origins; Attach security headers on all responses including errors
- **Functional Requirements:** Disallowed origin receives no ACAO header; Allowed origin succeeds preflight OPTIONS
- **Constraints & Edge Cases:** Origin prefix spoofing like https://skillproof.dev.evil.com
- **API / I/O Contract:** `{"headers": ["X-Content-Type-Options", "X-Frame-Options", "Referrer-Policy"]}`
- **Starter Structure:** `app/core/security_headers.py, tests/test_security_headers.py`
- **Public Examples:** `[{"input": "Origin: https://app.skillproof.dev.evil.com", "output": "No Access-Control-Allow-Origin returned"}]`
- **Hidden Test Strategy:** Substring origin spoofing; Headers present on 404/500
- **Acceptance Criteria:** Exact origin match only; Security headers on all responses
- **Evaluation Rubric:** `{"security": 60, "functional_correctness": 25, "code_quality": 15}`
- **Common Failure Cases:** Using origin.startswith() or regex without $ anchor

## DevOps and Reliability

### CH-076 · Harden Multi-Stage Production Dockerfile for FastAPI (`multi-stage-non-root-python-dockerfile`)
- **Difficulty:** `EASY` | **Execution Mode:** `ENVIRONMENT_LEVEL` | **Est. Time:** 35 min
- **Environment:** Docker Engine + FastAPI
- **Skills & Weights:** Docker (0.55), Container Security (0.3), Build Optimization (0.15)
- **Business Context:** The current API image is 1.2GB, runs as root, copies .env and .git into the image, and rebuilds all dependencies on any code edit.
- **Problem:** Create a multi-stage Dockerfile + .dockerignore that builds wheels in a builder stage, runs as a non-root user on python:3.11-slim, and caches dependency layers.
- **Developer Task:** Write Dockerfile and .dockerignore passing container lint, non-root UID check, and /health check.
- **Technical Requirements:** Multi-stage build (builder + runtime); Non-root USER (uid >= 1000); Exclude .env, .git, .venv, __pycache__ in .dockerignore; Include HEALTHCHECK
- **Functional Requirements:** Image builds cleanly and serves /health on port 8000; whoami inside container is non-root
- **Constraints & Edge Cases:** Signal forwarding (exec form CMD, no shell wrapper); PYTHONDONTWRITEBYTECODE=1 & PYTHONUNBUFFERED=1
- **API / I/O Contract:** `{"deliverables": ["Dockerfile", ".dockerignore"]}`
- **Starter Structure:** `Dockerfile, .dockerignore, tests/test_container.sh`
- **Public Examples:** `[{"input": "docker run --rm api id -u", "output": "Outputs non-zero UID (e.g., 10001)"}]`
- **Hidden Test Strategy:** UID != 0 check; No .env inside image; Healthcheck & PID 1 signal test
- **Acceptance Criteria:** Non-root user; Clean .dockerignore; Working /health
- **Evaluation Rubric:** `{"security": 40, "functional_correctness": 35, "performance": 25}`
- **Common Failure Cases:** Using shell-form CMD so SIGTERM doesn't reach uvicorn; Forgetting .dockerignore

### CH-077 · Fix Race-Condition Startup in Docker Compose Stack (`docker-compose-dependency-health-orchestration`)
- **Difficulty:** `EASY` | **Execution Mode:** `ENVIRONMENT_LEVEL` | **Est. Time:** 30 min
- **Environment:** Docker Compose v2
- **Skills & Weights:** Docker Compose (0.5), Reliability (0.35), Networking (0.15)
- **Business Context:** Running docker compose up crashes the API and worker immediately because Postgres and RabbitMQ are still initializing.
- **Problem:** Configure service healthchecks, condition: service_healthy dependencies, and bounded startup retry logic for the API + worker stack.
- **Developer Task:** Update docker-compose.yml and startup wait/retry helper so cold stack boots cleanly on first try.
- **Technical Requirements:** Healthchecks for postgres (pg_isready) and rabbitmq (rabbitmq-diagnostics ping); depends_on with condition: service_healthy; Persistent named volumes
- **Functional Requirements:** Cold docker compose up -d brings all services to healthy without restart loops
- **Constraints & Edge Cases:** No hardcoded sleep 10 hacks
- **API / I/O Contract:** `{"deliverables": ["docker-compose.yml"]}`
- **Starter Structure:** `docker-compose.yml, tests/verify_compose.sh`
- **Public Examples:** `[{"input": "docker compose up -d --wait", "output": "Exits 0 with all services healthy"}]`
- **Hidden Test Strategy:** Compose config validation; Cold boot test
- **Acceptance Criteria:** Healthchecks & service_healthy configured; Zero sleep hacks
- **Evaluation Rubric:** `{"concurrency_and_reliability": 50, "functional_correctness": 35, "code_quality": 15}`
- **Common Failure Cases:** Using depends_on list without condition: service_healthy

### CH-078 · Instrument FastAPI with Prometheus Metrics & Latency Histograms (`prometheus-metrics-and-slo-alert-rules`)
- **Difficulty:** `MEDIUM` | **Execution Mode:** `REPOSITORY_LEVEL` | **Est. Time:** 40 min
- **Environment:** FastAPI + prometheus_client + pytest
- **Skills & Weights:** Observability (0.55), Prometheus (0.3), Middleware (0.15)
- **Business Context:** You cannot tell whether p95 latency on /api/v1/submissions is degrading or which status codes are spiking.
- **Problem:** Add HTTP request counter, latency histogram, and in-progress gauge exposed at /metrics, using route templates (not raw UUID paths) to avoid cardinality explosion.
- **Developer Task:** Implement PrometheusMiddleware using request.scope['route'].path template.
- **Technical Requirements:** Labels: method, route_template, status_code; NEVER use raw path with UUIDs as label (cardinality bomb); Track Counter, Histogram, Gauge
- **Functional Requirements:** GET /metrics returns valid Prometheus text exposition; GET /challenges/<uuid1> and /challenges/<uuid2> aggregate under /challenges/{challenge_id}
- **Constraints & Edge Cases:** Unmatched 404 paths collapsed to 'unmatched' label
- **API / I/O Contract:** `{"endpoint": "GET /metrics"}`
- **Starter Structure:** `app/core/metrics.py, tests/test_metrics.py`
- **Public Examples:** `[{"input": "Request 10 distinct challenge UUIDs", "output": "Only 1 time-series label route='/api/v1/challenges/{challenge_id}'"}]`
- **Hidden Test Strategy:** Cardinality check across 20 UUIDs; 404 unmatched label collapse
- **Acceptance Criteria:** Bounded label cardinality; Accurate counter & histogram
- **Evaluation Rubric:** `{"functional_correctness": 45, "performance": 35, "code_quality": 20}`
- **Common Failure Cases:** Using request.url.path directly as Prometheus label

### CH-079 · Build Deterministic CI Pipeline with Postgres Service & Caching (`github-actions-ci-pipeline-with-services`)
- **Difficulty:** `EASY` | **Execution Mode:** `ENVIRONMENT_LEVEL` | **Est. Time:** 30 min
- **Environment:** GitHub Actions YAML + act/schema validator
- **Skills & Weights:** CI/CD (0.6), DevOps (0.4)
- **Business Context:** Broken migrations and failing tests are merged to main because there is no automated CI gate.
- **Problem:** Author a GitHub Actions workflow running backend pytest (against a Postgres 17 service container) and frontend tsc + vite build in parallel jobs.
- **Developer Task:** Create .github/workflows/ci.yml with dependency caching, Postgres healthcheck, and concurrency cancellation.
- **Technical Requirements:** Separate backend-test and frontend-build jobs; Use Postgres 17 service with pg_isready healthcheck; Pin action versions and configure concurrency cancel-in-progress
- **Functional Requirements:** Workflow passes actionlint / YAML schema; Runs alembic/schema check before pytest
- **Constraints & Edge Cases:** No secrets printed in logs; PR + push to main triggers
- **API / I/O Contract:** `{"deliverables": [".github/workflows/ci.yml"]}`
- **Starter Structure:** `.github/workflows/ci.yml`
- **Public Examples:** `[{"input": "Push PR touching backend/ and frontend/", "output": "Both jobs run in parallel with cached deps"}]`
- **Hidden Test Strategy:** YAML + workflow schema validation; Concurrency & healthcheck assertions
- **Acceptance Criteria:** Valid workflow syntax; Postgres healthcheck & caching present
- **Evaluation Rubric:** `{"functional_correctness": 55, "concurrency_and_reliability": 25, "code_quality": 20}`
- **Common Failure Cases:** Missing Postgres healthcheck options causing race failure

### CH-080 · Configure RabbitMQ Dead-Letter Exchange & Poison-Message Routing (`rabbitmq-dead-letter-exchange-setup`)
- **Difficulty:** `MEDIUM` | **Execution Mode:** `ENVIRONMENT_LEVEL` | **Est. Time:** 45 min
- **Environment:** RabbitMQ 3/4 + aio-pika + pytest-asyncio
- **Skills & Weights:** RabbitMQ (0.55), Reliability (0.3), Messaging (0.15)
- **Business Context:** A malformed JSON message in submission.evaluate causes the worker to crash, requeue, and crash in an infinite poison-pill loop.
- **Problem:** Configure a Dead-Letter Exchange (DLX) and Dead-Letter Queue (submission.evaluate.dlq), and reject non-retryable/malformed messages with requeue=False.
- **Developer Task:** Update queue declaration with x-dead-letter-exchange and consumer error classification.
- **Technical Requirements:** Declare submission.evaluate.dlx and bind submission.evaluate.dlq; Attach x-dead-letter-exchange to main queue; Reject ValueError/JSONDecodeError with requeue=False
- **Functional Requirements:** Poison message moves to DLQ once without looping; Valid messages still processed normally
- **Constraints & Edge Cases:** Bounded retry count header x-retry-count
- **API / I/O Contract:** `{"queues": ["submission.evaluate", "submission.evaluate.dlq"]}`
- **Starter Structure:** `app/worker/topology.py, app/worker/consumer.py, tests/test_dlq.py`
- **Public Examples:** `[{"input": "Publish invalid JSON '{bad' to submission.evaluate", "output": "Consumer nacks without requeue; message lands in submission.evaluate.dlq"}]`
- **Hidden Test Strategy:** Poison message routed to DLQ; No infinite requeue loop
- **Acceptance Criteria:** DLX/DLQ topology verified; Malformed messages dead-lettered
- **Evaluation Rubric:** `{"concurrency_and_reliability": 50, "functional_correctness": 35, "error_handling": 15}`
- **Common Failure Cases:** Raising inside message.process() which defaults to requeue=True (infinite loop)

### CH-081 · Structured JSON Logging with Environment-Aware Formatting (`structured-json-logging-and-correlation`)
- **Difficulty:** `EASY` | **Execution Mode:** `FUNCTION_LEVEL` | **Est. Time:** 30 min
- **Environment:** Python 3.11+ + pytest
- **Skills & Weights:** Observability (0.6), Logging (0.4)
- **Business Context:** Plain print() statements break multi-line stack traces in Datadog/CloudWatch log aggregators.
- **Problem:** Implement a JSONLogFormatter outputting single-line JSON with timestamp, level, logger, message, trace_id, and serialized exception info.
- **Developer Task:** Implement JSONLogFormatter and configure_logging(level, json_output=True).
- **Technical Requirements:** Single-line valid JSON per log record; ISO-8601 UTC timestamp; Include extra structured fields safely
- **Functional Requirements:** Multiline exception tracebacks stay inside a single JSON object; Non-JSON-serializable extras fall back to str()
- **Constraints & Edge Cases:** Unicode characters in log message; Object without __dict__ in extra
- **API / I/O Contract:** `{"fields": ["timestamp", "level", "logger", "message", "exc_info"]}`
- **Starter Structure:** `logging_config.py, tests/test_logging.py`
- **Public Examples:** `[{"input": "logger.exception('DB failed')", "output": "Single-line JSON parseable by json.loads()"}]`
- **Hidden Test Strategy:** json.loads() on every emitted line; Exception serialization; Non-serializable extra
- **Acceptance Criteria:** 100% valid single-line JSON logs
- **Evaluation Rubric:** `{"functional_correctness": 50, "edge_cases": 30, "code_quality": 20}`
- **Common Failure Cases:** Crashing logging formatter when extra contains UUID or datetime

### CH-082 · Automated Backup & Restore Smoke-Verification Script (`idempotent-database-backup-verification-script`)
- **Difficulty:** `MEDIUM` | **Execution Mode:** `ENVIRONMENT_LEVEL` | **Est. Time:** 40 min
- **Environment:** PostgreSQL 17 + Bash/Python
- **Skills & Weights:** Disaster Recovery (0.55), PostgreSQL (0.3), Automation (0.15)
- **Business Context:** Unverified pg_dump backups often fail silently or produce empty dumps when credentials or schemas drift.
- **Problem:** Write a backup-and-verify script that dumps the database in custom format, restores into an ephemeral verification DB, compares table row counts, and cleans up.
- **Developer Task:** Implement verify_backup.py exiting 0 only when restored row counts match source.
- **Technical Requirements:** Use pg_dump -Fc and pg_restore; Compare row counts across all user tables; Always drop ephemeral verification DB in cleanup
- **Functional Requirements:** Detects corrupt/truncated dump with non-zero exit; Zero side effects on primary DB
- **Constraints & Edge Cases:** Cleanup runs even on restore failure
- **API / I/O Contract:** `{"cli": "python verify_backup.py --source-url ..."}`
- **Starter Structure:** `scripts/verify_backup.py, tests/test_backup_verify.py`
- **Public Examples:** `[{"input": "Run against seeded DB", "output": "Dumps, restores to temp DB, matches counts, drops temp DB, exits 0"}]`
- **Hidden Test Strategy:** Corrupt dump detection; Temp DB cleanup on error
- **Acceptance Criteria:** Verified restore parity; Clean ephemeral teardown
- **Evaluation Rubric:** `{"concurrency_and_reliability": 45, "functional_correctness": 40, "code_quality": 15}`
- **Common Failure Cases:** Leaving orphaned verification databases behind

### CH-083 · Automated Canary Deployment Gate Using Error Rate & p95 (`canary-error-budget-and-rollback-gate`)
- **Difficulty:** `MEDIUM` | **Execution Mode:** `FUNCTION_LEVEL` | **Est. Time:** 35 min
- **Environment:** Python 3.11+ + pytest
- **Skills & Weights:** SRE & SLOs (0.55), Deployment Automation (0.3), Statistics (0.15)
- **Business Context:** Canary deploys need an objective automated check before shifting 100% traffic.
- **Problem:** Implement evaluate_canary(baseline, canary, policy) returning PROMOTE, HOLD (insufficient sample size), or ROLLBACK.
- **Developer Task:** Implement statistical/threshold checks on 5xx error rate, p95 latency regression, and minimum sample count.
- **Technical Requirements:** Return HOLD if canary.total_requests < policy.min_samples; Return ROLLBACK if canary error rate > max_error_rate or p95 > baseline.p95 * max_latency_ratio; Otherwise PROMOTE
- **Functional Requirements:** Low-traffic canary does not false-trigger rollback on 1 error out of 2 requests
- **Constraints & Edge Cases:** Zero baseline requests; Exact threshold boundary
- **API / I/O Contract:** `{"method": "evaluate_canary(baseline, canary, policy) -> CanaryDecision"}`
- **Starter Structure:** `canary_gate.py, tests/test_canary_gate.py`
- **Public Examples:** `[{"input": "canary: 50 requests, 2 errors", "output": "HOLD (insufficient samples)"}]`
- **Hidden Test Strategy:** Insufficient samples -> HOLD; Latency regression -> ROLLBACK; Healthy -> PROMOTE
- **Acceptance Criteria:** Accurate 3-way decision; No division by zero
- **Evaluation Rubric:** `{"functional_correctness": 55, "edge_cases": 30, "code_quality": 15}`
- **Common Failure Cases:** Rolling back on 1/1 request before min_samples

### CH-084 · Worker Heartbeat & Stale Processing Job Reaper (`worker-heartbeat-and-stale-job-reaper`)
- **Difficulty:** `MEDIUM` | **Execution Mode:** `REPOSITORY_LEVEL` | **Est. Time:** 45 min
- **Environment:** PostgreSQL 17 + Python 3.11+ + pytest-asyncio
- **Skills & Weights:** Fault Tolerance (0.55), PostgreSQL Transactions (0.3), Concurrency Control (0.15)
- **Business Context:** When a worker container is OOM-killed mid-evaluation, its submission stays stuck in PROCESSING forever.
- **Problem:** Add heartbeat_at updates while processing and a periodic reaper that resets stale PROCESSING jobs (or marks SYSTEM_ERROR after max recoveries).
- **Developer Task:** Implement touch_heartbeat and reap_stale_jobs(db, stale_after_s=60, max_recoveries=2).
- **Technical Requirements:** Update only jobs where status='PROCESSING' AND heartbeat_at < now - stale_after; Increment recovery_count; transition to SYSTEM_ERROR if exceeded
- **Functional Requirements:** Actively heartbeating job is never reaped; Dead worker's job is recovered cleanly
- **Constraints & Edge Cases:** Job completes right as reaper runs (conditional WHERE status='PROCESSING')
- **API / I/O Contract:** `{"methods": ["touch_heartbeat(db, sub_id)", "reap_stale_jobs(db, stale_after_s)"]}`
- **Starter Structure:** `app/worker/reaper.py, tests/test_reaper.py`
- **Public Examples:** `[{"input": "Job in PROCESSING with heartbeat 90s ago", "output": "Reset to QUEUED with recovery_count=1"}]`
- **Hidden Test Strategy:** Active heartbeat spared; Max recoveries -> SYSTEM_ERROR
- **Acceptance Criteria:** Zero false reaps; Bounded recovery retries
- **Evaluation Rubric:** `{"concurrency_and_reliability": 50, "database_correctness": 30, "functional_correctness": 20}`
- **Common Failure Cases:** Using submitted_at instead of heartbeat_at (reaping slow healthy jobs)

### CH-085 · Fail-Fast Startup Configuration Validator (`env-startup-validation-and-fail-fast-config`)
- **Difficulty:** `EASY` | **Execution Mode:** `FUNCTION_LEVEL` | **Est. Time:** 25 min
- **Environment:** Python 3.11+ + Pydantic v2 + pytest
- **Skills & Weights:** Configuration Management (0.6), Reliability (0.4)
- **Business Context:** Missing RABBITMQ_URL or invalid DATABASE_URL is only discovered 10 minutes after deploy when the first user submits code.
- **Problem:** Build a strict Pydantic BaseSettings startup validator checking URL schemes, required secrets in production, and aggregated clear error reporting without printing secret values.
- **Developer Task:** Implement AppSettings and validate_startup_config(env_dict).
- **Technical Requirements:** Validate postgresql+asyncpg:// and amqp(s):// schemes; Reject weak/placeholder secrets when ENV='production'; Never include secret values in validation error output
- **Functional Requirements:** Missing/invalid vars fail fast with list of field names; Valid dev/prod configs pass
- **Constraints & Edge Cases:** Empty string vs unset env var
- **API / I/O Contract:** `{"method": "load_and_validate_settings(env: Mapping[str, str]) -> AppSettings"}`
- **Starter Structure:** `settings_validator.py, tests/test_settings_validator.py`
- **Public Examples:** `[{"input": "ENV=production, CLERK_SECRET_KEY='sk_test_123'", "output": "Raises ConfigError listing CLERK_SECRET_KEY without printing key"}]`
- **Hidden Test Strategy:** Secret redaction in error message; URL scheme checks
- **Acceptance Criteria:** Fails fast on boot; No secret leakage in errors
- **Evaluation Rubric:** `{"functional_correctness": 45, "security": 35, "code_quality": 20}`
- **Common Failure Cases:** Echoing invalid secret value inside ValueError message

## Real-world Integrations

### CH-086 · Resilient Judge0 Code Execution Adapter (`judge0-sandbox-execution-adapter`)
- **Difficulty:** `HARD` | **Execution Mode:** `REPOSITORY_LEVEL` | **Est. Time:** 60 min
- **Environment:** Python 3.11+ + httpx + pytest-asyncio
- **Skills & Weights:** Third-Party Integrations (0.45), Resilience Patterns (0.35), Data Mapping (0.2)
- **Business Context:** SkillProof's evaluation_service.py needs a real execution adapter for Judge0 supporting language IDs, base64 encoding, polling, and verdict mapping.
- **Problem:** Implement Judge0Client.execute_test_case(language, source_code, stdin, expected_output, limits) mapping Judge0 status codes (3..14) to SkillProof SubmissionResultStatus and SubmissionVerdict.
- **Developer Task:** Implement submit, poll with backoff + max timeout, base64 encode/decode, and verdict mapper.
- **Technical Requirements:** Map Python/C++/Java/JS to Judge0 language IDs; Base64 encode source, stdin, expected_output; Normalize trailing whitespace/CRLF when comparing stdout; Map TLE(5), CE(6), RE(7-12), WA(4), AC(3), Internal(13-14)
- **Functional Requirements:** Handles queued/processing (status 1, 2) polling until terminal or timeout; Retries 429/503 from Judge0
- **Constraints & Edge Cases:** Non-UTF8 binary garbage in stderr; Poll timeout exceeds budget -> SYSTEM_ERROR
- **API / I/O Contract:** `{"method": "async execute_test(language, code, stdin, expected, time_limit_s, memory_kb) -> TestExecutionResult"}`
- **Starter Structure:** `app/integrations/judge0.py, tests/test_judge0.py`
- **Public Examples:** `[{"input": "Judge0 returns status_id=5 (TLE)", "output": "Mapped to TIME_LIMIT_EXCEEDED"}]`
- **Hidden Test Strategy:** All Judge0 status IDs 1..14; Base64 & non-UTF8 output; 429 retry
- **Acceptance Criteria:** Accurate status & verdict mapping; Safe base64/UTF-8 handling
- **Evaluation Rubric:** `{"functional_correctness": 45, "error_handling": 30, "concurrency_and_reliability": 25}`
- **Common Failure Cases:** Crashing on UnicodeDecodeError from binary stderr; Infinite polling loop

### CH-087 · Stripe Subscription Webhook Sync with Out-of-Order Protection (`stripe-webhook-subscription-sync`)
- **Difficulty:** `MEDIUM` | **Execution Mode:** `REPOSITORY_LEVEL` | **Est. Time:** 45 min
- **Environment:** FastAPI + PostgreSQL + pytest
- **Skills & Weights:** Billing Integrations (0.45), Idempotency (0.35), Webhooks (0.2)
- **Business Context:** Stripe webhooks can arrive out of order (e.g., subscription.updated before subscription.created) or be delivered multiple times.
- **Problem:** Build a Stripe webhook handler verifying signature, deduplicating event.id, and guarding state updates with event.created timestamp ordering.
- **Developer Task:** Implement process_stripe_event(db, event) updating organization subscription status safely.
- **Technical Requirements:** Verify Stripe-Signature header; Ignore older event (event.created < org.last_billing_event_ts); Idempotent by stripe_event_id
- **Functional Requirements:** Duplicate event is a 200 no-op; Out-of-order stale event does not downgrade active subscription
- **Constraints & Edge Cases:** Unhandled event types return 200 ignored cleanly
- **API / I/O Contract:** `{"endpoint": "POST /webhooks/stripe"}`
- **Starter Structure:** `app/routers/stripe_webhooks.py, tests/test_stripe_webhooks.py`
- **Public Examples:** `[{"input": "Event t=200 (active) arrives, then stale event t=100 (past_due)", "output": "Subscription remains active"}]`
- **Hidden Test Strategy:** Out-of-order timestamp guard; Duplicate event idempotency; Invalid signature -> 400
- **Acceptance Criteria:** Out-of-order events never regress state; Idempotent
- **Evaluation Rubric:** `{"concurrency_and_reliability": 40, "functional_correctness": 35, "security": 25}`
- **Common Failure Cases:** Blindly overwriting status without checking event timestamp

### CH-088 · Thread-Safe OAuth2 Client with Proactive Token Refresh (`oauth2-token-refresh-and-expiry-client`)
- **Difficulty:** `MEDIUM` | **Execution Mode:** `FUNCTION_LEVEL` | **Est. Time:** 40 min
- **Environment:** Python 3.11+ asyncio + pytest
- **Skills & Weights:** OAuth2 (0.5), Concurrency Control (0.35), Integrations (0.15)
- **Business Context:** 20 concurrent API calls hitting an external ATS when the OAuth2 access_token expires trigger 20 simultaneous token refresh calls, revoking earlier tokens.
- **Problem:** Implement an OAuthTokenManager that caches tokens, refreshes 30s before expiry, and coalesces concurrent refreshes behind a single lock.
- **Developer Task:** Implement get_valid_token() and execute_with_401_retry().
- **Technical Requirements:** Double-checked locking around asyncio.Lock during refresh; Refresh proactively at expires_at - 30s; Retry once on unexpected 401 with forced refresh
- **Functional Requirements:** 20 concurrent callers on expired token trigger exactly 1 refresh call
- **Constraints & Edge Cases:** Refresh endpoint failure must not cache invalid token; Infinite 401 loop prevented (max 1 retry)
- **API / I/O Contract:** `{"methods": ["async get_token() -> str", "async request_with_auth(fn)"]}`
- **Starter Structure:** `oauth_manager.py, tests/test_oauth_manager.py`
- **Public Examples:** `[{"input": "20 concurrent get_token() calls when expired", "output": "Token endpoint called once; all 20 receive new token"}]`
- **Hidden Test Strategy:** Single refresh under 20-way concurrency; 401 single-retry guard
- **Acceptance Criteria:** Single refresh per expiry; No infinite 401 retry
- **Evaluation Rubric:** `{"concurrency_and_reliability": 45, "functional_correctness": 40, "error_handling": 15}`
- **Common Failure Cases:** Refreshing without double-check after acquiring lock

### CH-089 · Paginated GitHub REST Client with ETag & Rate-Limit Backoff (`github-commit-and-pr-verification-client`)
- **Difficulty:** `MEDIUM` | **Execution Mode:** `FUNCTION_LEVEL` | **Est. Time:** 40 min
- **Environment:** Python 3.11+ + httpx + pytest-asyncio
- **Skills & Weights:** REST Integrations (0.55), Rate Limit Handling (0.3), Pagination (0.15)
- **Business Context:** Fetching repository commits from GitHub hits primary/secondary rate limits and drops items past page 1 without Link-header pagination.
- **Problem:** Implement fetch_all_commits(client, owner, repo) parsing RFC 8288 Link: <...>; rel="next" headers and respecting Retry-After / X-RateLimit-Reset.
- **Developer Task:** Implement paginated GitHub fetcher with rate-limit sleep/backoff and max_pages cap.
- **Technical Requirements:** Follow Link rel='next' until absent or max_pages reached; Handle 403/429 with Retry-After or X-RateLimit-Reset; Support 304 Not Modified via ETag
- **Functional Requirements:** Returns complete deduplicated list across 3+ pages
- **Constraints & Edge Cases:** Missing Link header on single-page repo; Excessive Retry-After > max_wait raises RateLimitExceededError
- **API / I/O Contract:** `{"method": "async fetch_commits(client, owner, repo, max_pages=10) -> list[dict]"}`
- **Starter Structure:** `github_client.py, tests/test_github_client.py`
- **Public Examples:** `[{"input": "3-page repo with 429 Retry-After: 0.1 on page 2", "output": "Retries page 2 and returns all 3 pages"}]`
- **Hidden Test Strategy:** Link header parsing; 429 Retry-After recovery; Max wait guard
- **Acceptance Criteria:** All pages fetched; Rate limits respected
- **Evaluation Rubric:** `{"functional_correctness": 45, "error_handling": 35, "code_quality": 20}`
- **Common Failure Cases:** Hardcoding ?page=1,2,3 without parsing Link header

### CH-090 · Resilient Email Delivery Adapter with Provider Failover (`transactional-email-adapter-with-fallback`)
- **Difficulty:** `EASY` | **Execution Mode:** `FUNCTION_LEVEL` | **Est. Time:** 30 min
- **Environment:** Python 3.11+ asyncio + pytest
- **Skills & Weights:** Failover Design (0.5), Integrations (0.35), Validation (0.15)
- **Business Context:** When the primary SMTP/Resend provider experiences an outage, candidate invite emails fail.
- **Problem:** Implement EmailRouter.send(message) trying primary provider and failing over to secondary on 5xx/timeout, while NOT failing over on 4xx invalid recipient.
- **Developer Task:** Implement provider interface, error classification, and failover delivery.
- **Technical Requirements:** Failover on TransientProviderError / timeout; Do NOT failover on PermanentRecipientError (400/422); Return DeliveryReceipt(provider_name, message_id)
- **Functional Requirements:** Primary 503 -> Secondary succeeds; Primary 400 invalid email -> raises immediately without calling Secondary
- **Constraints & Edge Cases:** Both providers fail raises AllProvidersFailedError with both reasons
- **API / I/O Contract:** `{"method": "async send_email(to, subject, body) -> DeliveryReceipt"}`
- **Starter Structure:** `email_router.py, tests/test_email_router.py`
- **Public Examples:** `[{"input": "Primary raises 503, Secondary succeeds", "output": "Returns DeliveryReceipt(provider='secondary')"}]`
- **Hidden Test Strategy:** Permanent 4xx does not failover; Both fail error aggregation
- **Acceptance Criteria:** Smart transient vs permanent failover
- **Evaluation Rubric:** `{"error_handling": 45, "functional_correctness": 40, "code_quality": 15}`
- **Common Failure Cases:** Retrying invalid email addresses on secondary provider

### CH-091 · Clerk User Lifecycle Sync Webhook (Create, Update, Deactivate) (`clerk-user-sync-webhook-handler`)
- **Difficulty:** `MEDIUM` | **Execution Mode:** `REPOSITORY_LEVEL` | **Est. Time:** 40 min
- **Environment:** FastAPI + PostgreSQL + SQLAlchemy + pytest
- **Skills & Weights:** Auth Sync (0.45), Webhooks (0.35), Database Correctness (0.2)
- **Business Context:** SkillProof's users.py webhook handler needs full Svix signature verification and safe upsert/soft-deactivate for Clerk user events.
- **Problem:** Implement Clerk webhook handling for user.created, user.updated, and user.deleted (soft-deactivate is_active=False) with Svix HMAC signature check.
- **Developer Task:** Implement verify_svix_signature and upsert/deactivate handlers using AsyncSession.
- **Technical Requirements:** Verify svix-id, svix-timestamp, svix-signature; Upsert user.created / user.updated idempotently; Set is_active=False on user.deleted (preserve historical submissions)
- **Functional Requirements:** user.updated arriving before user.created still upserts cleanly; user.deleted does not cascade-delete submissions
- **Constraints & Edge Cases:** User with empty email_addresses list; Primary email selection via primary_email_address_id
- **API / I/O Contract:** `{"endpoint": "POST /api/webhooks/clerk"}`
- **Starter Structure:** `app/routers/users.py, app/services/clerk_sync.py, tests/test_clerk_sync.py`
- **Public Examples:** `[{"input": "user.deleted event for active user", "output": "is_active set to False; submissions intact"}]`
- **Hidden Test Strategy:** Out-of-order user.updated; Primary email resolution; Svix signature verification
- **Acceptance Criteria:** Valid Svix verification; Idempotent upsert; Soft deactivation
- **Evaluation Rubric:** `{"functional_correctness": 40, "security": 35, "database_correctness": 25}`
- **Common Failure Cases:** Hard-deleting user row on user.deleted; Assuming email_addresses[0] is always primary

### CH-092 · Async Report PDF/JSON Export to S3 with Signed Download Link (`s3-multipart-or-presigned-report-export`)
- **Difficulty:** `MEDIUM` | **Execution Mode:** `REPOSITORY_LEVEL` | **Est. Time:** 40 min
- **Environment:** FastAPI + S3 mock + pytest
- **Skills & Weights:** Object Storage (0.5), Integrations (0.3), Security Engineering (0.2)
- **Business Context:** Recruiters need shareable, time-limited links to candidate evidence reports without exposing permanent public S3 buckets.
- **Problem:** Implement export_report_to_s3(report, s3_client) uploading a canonical JSON bundle and returning a 15-minute presigned GET URL.
- **Developer Task:** Implement S3 upload with server-side encryption flag and presigned URL generation.
- **Technical Requirements:** Private ACL (never public-read); 15-minute (900s) URL expiration; Content-Disposition attachment header in presigned params
- **Functional Requirements:** Only report owner can request export (404 otherwise); Handles S3 ClientError cleanly as 502
- **Constraints & Edge Cases:** Report not found -> 404
- **API / I/O Contract:** `{"endpoint": "POST /evidence-reports/{id}/export"}`
- **Starter Structure:** `app/services/report_export.py, tests/test_report_export.py`
- **Public Examples:** `[{"input": "Owner exports report #42", "output": "Returns {download_url, expires_in: 900}"}]`
- **Hidden Test Strategy:** Owner check; Presigned TTL == 900; S3 error -> 502
- **Acceptance Criteria:** Private bucket upload; Owner-scoped export
- **Evaluation Rubric:** `{"functional_correctness": 45, "security": 35, "error_handling": 20}`
- **Common Failure Cases:** Making S3 object public-read

### CH-093 · Normalize Heterogeneous Third-Party ATS Candidate Payloads (`external-api-pagination-and-normalization`)
- **Difficulty:** `EASY` | **Execution Mode:** `FUNCTION_LEVEL` | **Est. Time:** 30 min
- **Environment:** Python 3.11+ + Pydantic v2 + pytest
- **Skills & Weights:** Data Normalization (0.55), Integrations (0.45)
- **Business Context:** Two ATS partners send candidate records with inconsistent field names, date formats, and phone/email casing.
- **Problem:** Build an adapter normalizing Greenhouse and Lever candidate payloads into SkillProof's canonical CandidateProfile schema.
- **Developer Task:** Implement normalize_candidate(provider, raw_payload) with strict validation and clear errors.
- **Technical Requirements:** Normalize email to lowercase stripped; Parse ISO-8601 and Unix ms timestamps to UTC; Handle missing optional fields without KeyError
- **Functional Requirements:** Produces identical canonical output for equivalent Greenhouse & Lever records
- **Constraints & Edge Cases:** Empty emails array; Unknown provider raises UnsupportedProviderError
- **API / I/O Contract:** `{"method": "normalize_candidate(provider: str, payload: dict) -> CanonicalCandidate"}`
- **Starter Structure:** `ats_normalizer.py, tests/test_ats_normalizer.py`
- **Public Examples:** `[{"input": "Lever payload with Unix ms createdAt and mixed-case email", "output": "CanonicalCandidate with UTC datetime and lowercase email"}]`
- **Hidden Test Strategy:** Both provider schemas; Missing optional fields; Invalid email
- **Acceptance Criteria:** Canonical parity across providers; Clean validation errors
- **Evaluation Rubric:** `{"functional_correctness": 55, "edge_cases": 25, "code_quality": 20}`
- **Common Failure Cases:** Direct dict['key'] indexing on optional nested fields

### CH-094 · Operational Alert Notifier with Deduplication Window (`slack-alert-formatter-and-rate-limited-sender`)
- **Difficulty:** `EASY` | **Execution Mode:** `FUNCTION_LEVEL` | **Est. Time:** 30 min
- **Environment:** Python 3.11+ asyncio + pytest
- **Skills & Weights:** Alerting (0.5), Integrations (0.5)
- **Business Context:** When RabbitMQ goes down, 500 worker errors flood the engineering Slack channel in 10 seconds.
- **Problem:** Implement an AlertNotifier that deduplicates identical alert fingerprints within a cooldown window and summarizes suppressed count on next send.
- **Developer Task:** Implement notify(fingerprint, severity, message, now).
- **Technical Requirements:** Suppress duplicate fingerprint within cooldown_s; Track suppressed_count and include it when cooldown expires and alert fires again; CRITICAL alerts bypass normal cooldown or use shorter cooldown
- **Functional Requirements:** 50 identical errors in 60s send 1 Slack webhook; Next alert after cooldown reports '+49 suppressed'
- **Constraints & Edge Cases:** Different fingerprints do not suppress each other
- **API / I/O Contract:** `{"method": "async notify(fingerprint, severity, message) -> bool"}`
- **Starter Structure:** `alert_notifier.py, tests/test_alert_notifier.py`
- **Public Examples:** `[{"input": "10 identical DB_DOWN warnings in 10s", "output": "1 sent, 9 suppressed"}]`
- **Hidden Test Strategy:** Suppressed count accuracy; Fingerprint isolation
- **Acceptance Criteria:** No alert storm; Accurate suppression summary
- **Evaluation Rubric:** `{"functional_correctness": 55, "edge_cases": 25, "code_quality": 20}`
- **Common Failure Cases:** Dropping suppressed count instead of reporting it

### CH-095 · Checkpoint-Resumable Incremental Sync Connector (`elasticsearch-or-webhook-batch-sync-connector`)
- **Difficulty:** `MEDIUM` | **Execution Mode:** `REPOSITORY_LEVEL` | **Est. Time:** 45 min
- **Environment:** Python 3.11+ + PostgreSQL + pytest-asyncio
- **Skills & Weights:** Data Sync (0.5), Idempotency (0.3), Error Handling (0.2)
- **Business Context:** Syncing published challenges to an external search index restarts from scratch on failure and misses records updated during the run.
- **Problem:** Implement an incremental sync job using (updated_at, id) watermarks persisted in a sync_checkpoints table, advancing checkpoint only after batch acknowledgement.
- **Developer Task:** Implement sync_incremental(db, search_client, batch_size=100).
- **Technical Requirements:** Seek strictly by (updated_at, id) > (last_ts, last_id); Persist checkpoint per committed batch; Do not advance checkpoint if search_client fails
- **Functional Requirements:** Crash after batch 2 resumes at batch 3; Updated challenge re-syncs cleanly
- **Constraints & Edge Cases:** Ties on updated_at; Empty delta
- **API / I/O Contract:** `{"method": "async sync_incremental(db, client, batch_size=100) -> int"}`
- **Starter Structure:** `app/integrations/search_sync.py, tests/test_search_sync.py`
- **Public Examples:** `[{"input": "Batch 1 succeeds, Batch 2 fails -> retry", "output": "Retry starts at Batch 2, not Batch 1"}]`
- **Hidden Test Strategy:** Resume from checkpoint after failure; Timestamp tie handling
- **Acceptance Criteria:** Zero skipped records; Safe checkpoint advancement
- **Evaluation Rubric:** `{"concurrency_and_reliability": 45, "functional_correctness": 40, "code_quality": 15}`
- **Common Failure Cases:** Advancing checkpoint before external sink confirms batch

## Code Quality and Refactoring

### CH-096 · Refactor Tightly Coupled Monolithic Service into Clean Layers (`refactor-monolithic-checkout-god-function`)
- **Difficulty:** `MEDIUM` | **Execution Mode:** `REPOSITORY_LEVEL` | **Est. Time:** 45 min
- **Environment:** Python 3.11+ + pytest
- **Skills & Weights:** Refactoring (0.55), Clean Architecture (0.3), Testing (0.15)
- **Business Context:** A 300-line process_order() function mixes HTTP parsing, SQL, pricing math, discount rules, and email sending, making unit testing impossible.
- **Problem:** Refactor the monolithic module into pure domain pricing functions, repository/gateway interfaces, and a thin orchestrator while preserving 100% existing behavior.
- **Developer Task:** Split responsibilities, eliminate duplicated discount branches, and add isolated unit tests for pure pricing logic without DB mocks.
- **Technical Requirements:** Extract pure pricing/discount calculator with zero I/O; Inject payment and mailer dependencies via Protocols; Keep public API signature backward-compatible
- **Functional Requirements:** All existing integration tests continue to pass unchanged; New pure unit tests run without DB
- **Constraints & Edge Cases:** Preserve exact error types and messages
- **API / I/O Contract:** `{"entrypoint": "process_order(db, request, payment_gw, mailer)"}`
- **Starter Structure:** `app/services/monolith_order.py, tests/test_order_regression.py`
- **Public Examples:** `[{"input": "Existing regression suite", "output": "100% pass + decoupled pure domain module"}]`
- **Hidden Test Strategy:** Regression suite + AST/import check verifying domain module has no DB/HTTP imports
- **Acceptance Criteria:** Zero behavioral regressions; Pure domain layer isolated from I/O
- **Evaluation Rubric:** `{"maintainability": 45, "code_quality": 30, "functional_correctness": 25}`
- **Common Failure Cases:** Changing return schema or breaking caller imports during refactor

### CH-097 · Replace Duplicated Language/Verdict Switch Chains with Registry (`replace-conditional-spaghetti-with-strategy-registry`)
- **Difficulty:** `EASY` | **Execution Mode:** `REPOSITORY_LEVEL` | **Est. Time:** 30 min
- **Environment:** Python 3.11+ + pytest
- **Skills & Weights:** Design Patterns (0.55), Refactoring (0.45)
- **Business Context:** Every new programming language requires editing 6 separate if/elif chains across compiler, runner, filename, and timeout modules.
- **Problem:** Consolidate scattered if/elif language branches into a typed LanguageSpec registry with single-point registration.
- **Developer Task:** Create LanguageSpec dataclass + registry and refactor all 4 callers to consume it.
- **Technical Requirements:** Single source of truth for language config; Adding a 5th language (e.g., Go) requires only 1 registry entry
- **Functional Requirements:** All existing behavior preserved; Unsupported language raises consistent error
- **Constraints & Edge Cases:** Case-insensitive language lookup
- **API / I/O Contract:** `{"registry": "get_language_spec(language: str) -> LanguageSpec"}`
- **Starter Structure:** `app/runners/languages.py, tests/test_language_registry.py`
- **Public Examples:** `[{"input": "Register 'go' in one place", "output": "Filename, compile cmd, run cmd, and limits work across all callers"}]`
- **Hidden Test Strategy:** Dynamic registration test; Regression tests
- **Acceptance Criteria:** Zero duplicated if/elif chains; Clean single-point extension
- **Evaluation Rubric:** `{"maintainability": 50, "code_quality": 30, "functional_correctness": 20}`
- **Common Failure Cases:** Leaving half the if/elif chains in caller modules

### CH-098 · Fix Silent Exception Swallowing & Resource Leaks (`eliminate-silent-exception-swallowing`)
- **Difficulty:** `EASY` | **Execution Mode:** `REPOSITORY_LEVEL` | **Est. Time:** 30 min
- **Environment:** Python 3.11+ + pytest
- **Skills & Weights:** Error Handling (0.55), Code Quality (0.45)
- **Business Context:** Broad except Exception: pass blocks hide database corruption and leave temp files/connections open.
- **Problem:** Refactor the file-ingestion pipeline to replace bare/broad except blocks with narrow exception handling, context managers, and structured error propagation.
- **Developer Task:** Fix error handling and resource cleanup in ingest_archive.
- **Technical Requirements:** Zero bare except: or except Exception: pass; Use context managers (with / tempfile.TemporaryDirectory); Preserve exception chaining (raise ... from exc)
- **Functional Requirements:** Corrupt input raises IngestionError with original cause; Zero leftover temp files on failure
- **Constraints & Edge Cases:** Disk full / permission error simulation
- **API / I/O Contract:** `{"method": "ingest_archive(path) -> IngestResult"}`
- **Starter Structure:** `app/services/ingestor.py, tests/test_ingestor.py`
- **Public Examples:** `[{"input": "Corrupt JSON inside archive", "output": "Raises IngestionError(__cause__=JSONDecodeError); temp dir cleaned"}]`
- **Hidden Test Strategy:** Temp dir leak check; Exception __cause__ check
- **Acceptance Criteria:** Zero swallowed errors; Zero leaked temp dirs
- **Evaluation Rubric:** `{"error_handling": 50, "maintainability": 30, "functional_correctness": 20}`
- **Common Failure Cases:** Returning None on failure instead of raising typed error

### CH-099 · Eliminate Primitive Obsession with Typed Domain Value Objects (`add-strict-typing-and-domain-value-objects`)
- **Difficulty:** `MEDIUM` | **Execution Mode:** `REPOSITORY_LEVEL` | **Est. Time:** 40 min
- **Environment:** Python 3.11+ + mypy/pyright + pytest
- **Skills & Weights:** Type Safety (0.5), Domain Modeling (0.5)
- **Business Context:** Passing raw (user_id, challenge_id, submission_id) strings and mixing KB vs MB integers caused argument-swap bugs in production.
- **Problem:** Introduce immutable Value Objects (Money, MemoryLimit, ExecutionDuration) with explicit unit constructors and strict type annotations passing mypy --strict.
- **Developer Task:** Refactor unit-ambiguous functions to use MemoryLimit.from_kb / from_mb and Money.from_cents.
- **Technical Requirements:** Prevent mixing KB and MB or different currencies at runtime and type-check time; Pass mypy strict check with 0 errors
- **Functional Requirements:** Adding USD + EUR raises CurrencyMismatchError; MemoryLimit.from_mb(128).to_kb() == 131072
- **Constraints & Edge Cases:** Negative memory or duration rejected at construction
- **API / I/O Contract:** `{"types": ["MemoryLimit", "ExecutionDuration", "Money"]}`
- **Starter Structure:** `app/domain/units.py, tests/test_units.py`
- **Public Examples:** `[{"input": "MemoryLimit.from_mb(128).to_kb()", "output": "131072"}]`
- **Hidden Test Strategy:** mypy check; Unit conversion & currency mismatch tests
- **Acceptance Criteria:** Zero mypy errors; Invalid units prevented
- **Evaluation Rubric:** `{"maintainability": 45, "functional_correctness": 35, "code_quality": 20}`
- **Common Failure Cases:** Allowing mutable value objects or silent currency coercion

### CH-100 · API Contract & Schema Compatibility Guard Suite (`write-contract-tests-for-api-backward-compatibility`)
- **Difficulty:** `MEDIUM` | **Execution Mode:** `REPOSITORY_LEVEL` | **Est. Time:** 40 min
- **Environment:** FastAPI + OpenAPI + pytest
- **Skills & Weights:** Contract Testing (0.55), API Governance (0.45)
- **Business Context:** Renaming a response field in backend schemas silently broke the React frontend and external recruiter integrations.
- **Problem:** Build an OpenAPI schema diff & contract checker check_backward_compatibility(baseline_schema, candidate_schema) that catches breaking changes.
- **Developer Task:** Implement breaking-change detector for removed endpoints, removed response properties, narrowed enums, and newly required request fields.
- **Technical Requirements:** Detect removed paths/methods; Detect removed or type-changed response fields; Allow additive optional request fields and new response fields
- **Functional Requirements:** Non-breaking additive schema passes; Removing required response field or adding required request field fails with descriptive diff
- **Constraints & Edge Cases:** Nested $ref schema resolution; Enum value removal vs addition
- **API / I/O Contract:** `{"method": "check_openapi_compatibility(baseline: dict, current: dict) -> list[BreakingChange]"}`
- **Starter Structure:** `contract_checker.py, tests/test_contract_checker.py`
- **Public Examples:** `[{"input": "Add optional query param + remove response field 'score'", "output": "Flags removed response field 'score' as breaking"}]`
- **Hidden Test Strategy:** $ref resolution; Enum narrowing; Additive optional field allowed
- **Acceptance Criteria:** Catches all breaking changes; Zero false positives on safe additive changes
- **Evaluation Rubric:** `{"functional_correctness": 50, "maintainability": 30, "edge_cases": 20}`
- **Common Failure Cases:** Failing to resolve #/components/schemas/... $ref pointers
