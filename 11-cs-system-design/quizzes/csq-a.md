# CSQ-A — Tokenization, Schemas & Data Contracts (Modules 02)

## 1. A token counter service reports that a user's message "Hello world" is 4 tokens, but Claude's tokenizer shows 3 tokens. Your team wants to ensure consistent usage billing. Which approach best prevents contract drift?

**A)** Hardcode token counts directly in your counter; refresh manually when Claude updates its tokenizer.  
**B)** Import Claude's reference tokenizer as a versioned dependency in your billing service; version bills by tokenizer version.  
**C)** Use a lookup table mapping strings to tokens; update it whenever Claude releases new models.  
**D)** Accept 10% variance; bill users conservatively.

**Answer:** B  
**Explanation:** Tokenizer behavior is a *data contract* between your billing system and Claude's models. Versioning tokenization logic as a dependency makes contract changes explicit and testable. This prevents silent drift where older billing code doesn't match new Claude models' actual token counts.

---

## 2. You're designing a payment webhook that processes refund events. Which schema validation strategy minimizes breakage when Stripe adds optional new fields?

**A)** Validate against a strict JSON Schema that rejects unknown properties.  
**B)** Validate only the required fields (order_id, amount); log but ignore unknown fields; store the raw event.  
**C)** Require all fields from Stripe's latest OpenAPI spec; fail if any are missing.  
**D)** Skip validation; parse what you need from the JSON.

**Answer:** B  
**Explanation:** This follows *robustness principle* (be conservative in what you send, liberal in what you accept). Optional fields are additive and shouldn't break parsing. Logging unknowns detects drift; storing raw events enables replay if new fields become relevant later.

---

## 3. Your API server serializes responses as Protocol Buffers. A mobile client needs to log responses to a debug file and later replay them. Which is the best approach?

**A)** Serialize to both Protobuf and JSON; send JSON to mobile.  
**B)** Send Protobuf; mobile client calls a gRPC reflection endpoint to decode during replay.  
**C)** Wrap each Protobuf response with a schema version ID; mobile stores (version_id, binary_blob); uses reflection + cached schemas to decode later.  
**D)** Switch the API entirely to JSON for mobile compatibility.

**Answer:** C  
**Explanation:** Protobuf's compact encoding is valuable for bandwidth. Schema versioning + client-side reflection lets mobile decode historical responses even if the server schema evolved. This balances efficiency with debuggability and is how production systems handle heterogeneous clients.

---

## 4. Your REST API returns an error response. A parser combinator library fails to parse it because the error structure unexpectedly changed from `{"error": "string"}` to `{"errors": [{"code": "X", "message": "Y"}]}`. What contract enforcement would have caught this?

**A)** A JSON Schema validator on the error response in your test suite.  
**B)** An optional pre-flight OPTIONS request that returns the schema.  
**C)** A linter that flags all JSON keys; rejects new arrays.  
**D)** TypeScript types that reject unknown error shapes.

**Answer:** A  
**Explanation:** JSON Schema validators are *structural contracts*—they encode the shape your code expects. Adding to your test suite ensures regressions are caught before deploy. Option D (TypeScript) catches issues at compile time for that service but doesn't protect cross-service boundaries.

---

## 5. You're building a code generator that emits TypeScript types from a JSON Schema. A user adds `"additionalProperties": false` to the schema, then later wants to extend it with new fields. What problem do you now have?

**A)** The generated types are immutable; you must regenerate the entire file.  
**B)** TypeScript will reject the new fields because the type explicitly forbids extras.  
**C)** The schema is now stricter; clients treating the schema as a contract will reject payloads with new fields, breaking versioning.  
**D)** Nothing; additionalProperties is only enforced by JSON Schema validators, not by TypeScript.

**Answer:** C  
**Explanation:** `additionalProperties: false` is a *closed world assumption*. It breaks forward compatibility—new server fields will fail validation on old clients. This is why REST APIs typically omit this or only use it in private schemas. Open-world design (allowing unknowns) is safer for long-lived APIs.

---

## 6. Your team is migrating from a hand-rolled parser for log lines to a parser combinator library. A log entry that previously parsed as `{"severity": "ERROR", "msg": "..."}`  now parses as `{"severity": "error", "msg": "..."}` (lowercase). What's the root cause?

**A)** Parser combinator normalizes enum values; you must configure it to preserve case.  
**B)** The schema contract was implicit in the old parser; the new library requires an explicit schema and treats "ERROR" as an unknown variant.  
**C)** The JSON is malformed; check the log source.  
**D)** This is expected; normalize in your downstream code.

**Answer:** B  
**Explanation:** Hand-rolled parsers often have *implicit contracts* (the code itself is the contract). Parser combinators make contracts *explicit* (via grammar rules, type definitions). When the library sees an unknown variant, it might fail, downcase, or raise an error. Explicit schema prevents surprise behavior.

---

## 7. Your Protobuf service adds a new required field `api_version: int32` to a request message. A year-old mobile client tries to call the service. What happens?

**A)** The RPC fails; the client must update to include api_version.  
**B)** The request is rejected at the server because Protobuf rejects missing required fields.  
**C)** The request succeeds; Protobuf uses the default value (0) for missing required fields.  
**D)** Protobuf serializes a null and the server crashes.

**Answer:** B  
**Explanation:** Protobuf 3's *optional/required semantics* mean the server enforces schema. This is why major API changes (adding required fields) require versioning (e.g., v2 of the service). Good practice: use optional fields, server provides sane defaults, and bump the service version when breaking.

---

## 8. You're designing a data contract for a Kafka topic that multiple services consume. A downstream service wants to add JSON Schema validation to every message. What risk do you accept?

**A)** If the upstream service adds an optional field (to schema), downstream validation fails and the topic becomes unusable.  
**B)** New services can't join the topic without explicitly handling the schema.  
**C)** Protobuf becomes incompatible.  
**D)** Timestamp formats are ambiguous.

**Answer:** A  
**Explanation:** Strict JSON Schema validation with `additionalProperties: false` breaks when the producer evolves (adds fields). Better approach: use permissive validation (unknown fields allowed) or Confluent Schema Registry, which manages compatibility policies (backward, forward, full).

---

## 9. A scenario: Your LLM prompt caching feature expects a system message of exactly 1024 characters; you hard-code this assumption in tests. Six months later, you upgrade to support 2048 characters. Which pattern minimizes regression risk?

**A)** Update the hard-coded constant in all test files.  
**B)** Define a schema (JSON Schema or Protobuf) that declares max_system_message_length; generate constants from it; validation checks against it.  
**C)** Leave tests as-is; they're backward compatible.  
**D)** Ask the LLM team for a compatibility layer.

**Answer:** B  
**Explanation:** *Single source of truth* for contracts prevents drift. Schema-driven code generation ensures tests, validation, and business logic stay in sync. This is how 12-Factor and contract-first design work—contracts are explicit, versionable, and testable.

---

## 10. Your system processes user-submitted JSON payloads and stores them in a data lake. You want to detect when a user changes the payload schema (e.g., adds new fields, changes types). What's the best approach?

**A)** Store each payload's schema in your data lake alongside the data; compare schemas over time.  
**B)** Infer the schema using a library (e.g., Parquet's schema inference); detect schema mismatches.  
**C)** Compute a hash of each payload's structure; alert when the hash changes.  
**D)** Manually inspect samples each month.

**Answer:** A  
**Explanation:** Explicit schema storage enables schema evolution tracking, validation drift detection, and downstream compatibility checks. Tools like Apache Iceberg embed schema versioning; this enables safe evolution and audit trails. Hash-based detection is crude; explicit schemas are better.

---

