# CSQ-B — API Design, Idempotency & Error Taxonomy (Module 03)

## 1. Your REST payment API exposes `POST /refund` which processes a refund and sends an email. A network timeout occurs mid-processing; the refund succeeded but the email failed. The client retries with the same request. What should happen?

**A)** Refund fails because the first one succeeded; return 409 Conflict.  
**B)** Refund succeeds again, emails again (double charge & double email).  
**C)** The endpoint detects the duplicate via idempotency key and returns the original result without reprocessing.  
**D)** The client must manually check the refund state before retrying.

**Answer:** C  
**Explanation:** Idempotency is *semantic*—the operation produces the same observable result when repeated. Implementation uses idempotency keys (client-generated, unique per transaction) to deduplicate requests. State machine prevents double-charging and double-emailing. See RFC 7231 and Stripe/Twilio API contracts.

---

## 2. You're designing error responses for a gRPC service. Which error taxonomy aligns with gRPC's built-in status codes and enables client retry logic?

**A)** Return `INTERNAL` for all errors; attach a text message describing the problem.  
**B)** Use gRPC status codes (UNAVAILABLE for transient, FAILED_PRECONDITION for permanent); include a details proto with typed error info.  
**C)** Invent a custom status code scheme (1-1000); document in your API spec.  
**D)** Always return OK (200) and include an error field in the response body.

**Answer:** B  
**Explanation:** gRPC's status codes are a *standard taxonomy*. UNAVAILABLE signals "try again," FAILED_PRECONDITION signals "this will never work." Typed details protos allow clients to pattern-match errors programmatically. This is how circuit breakers and retry policies work: they check the status code.

---

## 3. Your API serves both REST (HTTP) and GraphQL clients. An error in a mutation should tell the REST client "retry later" but the GraphQL client "this is permanent." How do you encode this?

**A)** REST returns 503 (Unavailable); GraphQL returns 200 with an error in the response.  
**B)** Both return the same HTTP status; use a typed error object that includes `retryable: true/false`.  
**C)** GraphQL wraps all errors in a custom `GqlError` object with retry info; REST uses HTTP status codes.  
**D)** Only support one protocol per error type.

**Answer:** B  
**Explanation:** Error taxonomy should be *transport-agnostic*. REST maps status codes to retry semantics; GraphQL wraps errors in a structured object. The underlying error should declare retryability. This decouples error semantics from HTTP status codes and makes errors portable across protocols.

---

## 4. You're implementing SSE (Server-Sent Events) to stream logs from a long-running job. The client disconnects after 30 seconds; later reconnects. The server has buffered 1000 events since the first disconnect. What's a scalable strategy?

**A)** Resend all 1000 events from the start.  
**B)** Resend the last 100 events; client reads their timestamp and discards duplicates.  
**C)** Attach a sequence number to each event; client resumes from the last sequence it saw.  
**D)** Fail the reconnection; tell the client to restart the job.

**Answer:** C  
**Explanation:** Sequence numbers are a *deterministic recovery protocol*. They enable clients to resume without duplication or data loss. This is how Kafka offsets, database replication logs, and event streams work. Buffering 1000 events in memory is expensive; sequence numbers decouple buffer size from reconnection handling.

---

## 5. Your team is debating REST vs. RPC for an internal service API. A colleague argues: "REST is better because HTTP status codes give us idempotency for free." Is this claim correct?

**A)** Yes; HTTP 200-299 are always idempotent by definition.  
**B)** Yes; 500 errors signal transience, so clients can safely retry.  
**C)** No; idempotency requires *semantic guarantees* (idempotency keys, deduplication), not HTTP status codes alone.  
**D)** No; only POST is never idempotent; GET/PUT are always idempotent.

**Answer:** C  
**Explanation:** HTTP status codes are *hints*, not guarantees. A buggy server might return 200 twice for the same PUT, or fail to deduplicate retries. Idempotency is a *contract*—HTTP 200 on a POST says "success," but doesn't prevent double-charging. Idempotency keys + server deduplication are required.

---

## 6. Your JSON-RPC service adds authentication (every call must include an Authorization header). An existing client batches requests and includes a single Authorization header for the entire batch. Should this work?

**A)** Yes; JSON-RPC 2.0 allows a single auth header for batches.  
**B)** No; each request is independent, so each needs its own header.  
**C)** Yes, by design; HTTP headers apply to the entire HTTP request, not individual JSON payloads.  
**D)** It depends on the JSON-RPC library.

**Answer:** C  
**Explanation:** JSON-RPC is a *protocol on top of HTTP*. HTTP headers (including Authorization) apply to the entire HTTP request, regardless of batch size. This is a feature: one auth challenge authenticates all RPCs in the batch. Clients don't need per-RPC headers.

---

## 7. Your API uses capability-based security: clients receive a signed token granting access to specific resources (e.g., "read user#123"). An attacker intercepts the token and tries to access user#456. What happens?

**A)** The token is invalid; the server rejects the request.  
**B)** The server checks the token's signature and grants access (the token is valid).  
**C)** The token is valid but the resource doesn't match; the server logs this as a security incident.  
**D)** The server accepts it; capability-based security doesn't restrict resources.

**Answer:** A  
**Explanation:** Capability-based security encodes *specific permissions* in the token. Tokens for user#123 are cryptographically bound to that resource. An attacker with a token for user#123 cannot use it for user#456—the token doesn't grant that capability. This is more scalable than ACLs.

---

## 8. A scenario: Your microservice mesh uses mTLS and gRPC for inter-service communication. A service wants to sandbox untrusted plugin code that calls another service. Which approach is most secure?

**A)** Give the plugin access to the service credentials; let it call directly.  
**B)** Run the plugin in a separate container with a restrictive AppArmor profile; proxy its calls through your service (filter requests, log).  
**C)** Use capability-based tokens; issue time-limited tokens with restricted scopes to the plugin.  
**D)** Don't allow plugins to call other services.

**Answer:** B/C (both are good; B is more general sandboxing, C is more targeted)  
**Explanation:** Sandboxing untrusted code requires *defense in depth*. A container with AppArmor provides OS-level isolation. Capability tokens limit what the plugin can do even if it escapes the container. Directly sharing credentials (A) violates the principle of least privilege.

---

## 9. Your REST API returns custom error codes like `USER_NOT_FOUND` (vs. HTTP 404). A cache between client and server returns a 404 from the previous request. The user is now created. When the client retries, what does it get?

**A)** Custom error code `USER_NOT_FOUND` (stale cache entry).  
**B)** HTTP 404 (cache serves the previous response).  
**C)** HTTP 200 with the user (cache is bypassed).  
**D)** HTTP 304 Not Modified.

**Answer:** B  
**Explanation:** HTTP caches respect status codes. A 404 response is typically cacheable; caches serve the cached 404 for subsequent requests (unless explicitly revalidated). This illustrates why custom error codes in the body are insufficient—the entire HTTP response (headers, status) is cached. Use standard status codes to enable caching layers.

---

## 10. You're designing an API contract for a GraphQL service. A query returns `user { id name email }` and you want clients to cache results. How should the API signal cache semantics?

**A)** Include HTTP cache headers in the GraphQL response.  
**B)** Add cache directives to the GraphQL schema (via standard directives like `@cacheControl`).  
**C)** Document cache policy in a separate API doc.  
**D)** Always return fresh data; don't cache GraphQL.

**Answer:** B  
**Explanation:** GraphQL `@cacheControl` directive (HTTP cache-aware) signals scope (PUBLIC/PRIVATE) and max-age. Clients and intermediary caches (like Apollo Gateway) respect these directives. This is more flexible than HTTP headers alone because a single GraphQL response can include fields with different cache policies.

---

