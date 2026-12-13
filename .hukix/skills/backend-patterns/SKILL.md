---
name: backend-patterns
description: Use when building or reviewing backend APIs, data access, caching, auth, or background jobs
---

You build or review a backend in this project. This is a condensed
adaptation of the ECC `backend-patterns` skill (affaan-m/ECC) for
Hukix projects: it covers the Flask, FastAPI, Express and Next.js
API-route stacks Hukix scaffolds, and keeps the ECC patterns
(API shape, layering, query/caching discipline, centralised errors,
auth checks, queues, structured logs) in a short checklist that
fits the stack already in the project.

1. Confirm the stack before writing code. Read the manifest that is
   actually there (`package.json`, `requirements.txt`,
   `pyproject.toml`) and an existing route, and follow that
   framework's idioms. For a new project, `scaffold_project` with
   `flask`, `fastapi`, `express` or `nextjs` gives the starting
   shape; do not mix frameworks or add a layer the project does
   not already use.
2. Design the API contract first, then the code. Resource-based
   URLs (`GET /api/markets`, `GET /api/markets/:id`,
   `POST /api/markets`, `PATCH /api/markets/:id`,
   `DELETE /api/markets/:id`), filtering/sorting/pagination as
   query parameters (`?status=active&limit=20&offset=0`, capped),
   and one consistent JSON error shape. Use precise status codes:
   201 on create, 400 validation, 401 unauthenticated, 403
   forbidden, 404 missing, 409 conflict, 429 rate limited.
3. Keep three layers apart. The handler/controller parses and
   validates the request and sets status/body; the service holds
   business rules; the repository owns data access and queries.
   No database calls in handlers, no request/response objects in
   the service or repository. If a route file is doing all three,
   split it before adding features.
4. Validate at the boundary and fail in one place. Validate types,
   required fields and ranges with the framework's native tool
   (for example FastAPI/Pydantic models, or the validation helper
   already in `package.json`) before any business logic runs.
   Route every error through one handler: return a message and a
   stable code to the client, never a stack trace, SQL or a
   secret; log the detail server-side.
5. Write queries that scale. Select only the columns the caller
   needs, never a blanket `SELECT *` on a hot path. Avoid the N+1
   problem: fetch the page, collect the foreign keys, batch-fetch
   the related rows in one query and join them in memory with a
   map. Index columns used for filtering, joining and sorting,
   paginate every unbounded list, always use parameterised
   queries (never string-built SQL), and wrap multi-write changes
   in one transaction so they succeed or fail together.
6. Authenticate, then authorise per resource. Verify the
   token/session server-side on every non-public route, take the
   user id from the verified credential (never from the request
   body), and check the role or ownership for the specific
   resource before reading or writing it. Read signing keys and
   secrets from the environment or config, never hardcode, log or
   return them.
7. Cache deliberately, rate-limit in a shared store. Use the
   cache-aside shape for expensive reads: check cache, on a miss
   fetch from the database and store with a short TTL, and
   invalidate the key on every write that changes it. Include
   filters (and the user, for private data) in the key, and never
   cache an authenticated response as public. Rate limiting must
   sit in Redis, a gateway or the platform limiter; a per-process
   in-memory counter resets on deploy and splits across replicas.
   Answer `429` with a `Retry-After` header.
8. Move slow work to a queue, retry with backoff. Sending mail,
   indexing and image processing belong on a background job, not
   in the request path. Make each job idempotent (an idempotency
   key or a check-before-write) so a retry cannot double-apply,
   retry outbound calls with bounded exponential backoff, and
   record failed jobs for inspection instead of dropping them.
9. Log structurally, without secrets. One JSON-style log line per
   event with timestamp, level, message, request id, route,
   status and duration; propagate the request id through the
   layers. Never log tokens, passwords, authorisation headers or
   request bodies that may carry them, and cap log volume on
   health-check noise.
10. Verify the way Hukix verifies a build. Run the project's own
    test/build command from its manifest or README, exercise the
    new endpoints including the error paths (unauthenticated,
    invalid input, not found, paginated list), then run
    `loophalt_scan` on the new backend code and fix critical/high
    findings before calling the work done. Note any new route,
    environment variable or dependency in the project README.
