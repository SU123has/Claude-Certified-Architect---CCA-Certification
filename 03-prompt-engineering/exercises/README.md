# Module 02 — Exercises & Reference Answers

> Use after reading each lesson. Solve before peeking.

---

## E2.1 — Anatomy & role separation {#e21}

**Reference answers for the in-lesson exercise (Lesson 2.1 §8):**

1. **Bank chatbot, no interest rates:** _Policy_ (refuse interest-rate
   discussion) → `system`. _User question_ → `user`. Refusal phrasing →
   `system` (defines the _style_ of refusal so it's consistent).
2. **Legal RAG summarizer:** _Role + summarization contract_ → `system`.
   _Retrieved paragraphs_ → `user`, delimited (`<<<DOC>>>…<<<END_DOC>>>`).
   Don't paste documents into `system` — that mixes data with directives.
3. **Coding assistant, conversation-scoped memory:** _Citation rule + role_
   → `system`. _Yesterday's history_ → NOT replayed if this is a separate
   conversation. Today's edits go in `user`/`assistant` turns. Reminder:
   the model has _no_ cross-session memory; you choose what to replay.
4. **Multi-tenant SaaS:** Each tenant's _system_ prompt is rendered
   server-side from a template that _does not_ interpolate raw user
   input. Tenant data lives in the tenant's request only. The trust
   boundary is between tenants — never share a `system` with another
   tenant.

---

## E2.2 — Vague → explicit criteria {#e22}

1. **"Write a friendly email"** →
   - Length: 80–180 words.
   - Greet by first name (no honorifics).
   - End with a call-to-action sentence.
   - Tone: contractions allowed; no emoji; one exclamation point max.
   - Subject line: ≤ 60 chars; no ALL CAPS.

2. **"Summarize the legal contract"** →
   - Output as 4 sections: _Parties_, _Term_, _Obligations_, _Termination_.
   - Each section ≤ 80 words.
   - Quote section/clause numbers when referenced (e.g., "§4.2").
   - If a section is absent from the contract, output `"N/A"`; never
     fabricate.

3. **"Don't hallucinate"** (this is the big one — convert to enforceable):
   - Every factual claim must include a span (start/end char) of the source.
   - If a claim cannot be sourced, omit it.
   - Output a `"confidence"` value 0–1 per claim.
   - If overall confidence < 0.5, return `{"status":"unsupported"}`.

4. **"Use plain language"** →
   - Flesch-Kincaid grade ≤ 8.
   - Sentences ≤ 22 words.
   - No legalese: maintain a banned-words list (`heretofore`, `wherein`, …).
   - Replace numbers > 9 with digits ("17", not "seventeen").

---

## E2.3 — Schema designs {#e23}

1. **Medical classifier (10 conditions + uncertainty).** Use `oneOf` /
   discriminated unions on `kind ∈ {ok, unsure}`:

   ```jsonc
   {
     "type": "object",
     "additionalProperties": false,
     "oneOf": [
       {
         "properties": {
           "kind": { "const": "ok" },
           "condition": {
             "enum": [
               "asthma",
               "chf",
               "ckd",
               "copd",
               "diabetes_t1",
               "diabetes_t2",
               "hypertension",
               "pneumonia",
               "stroke",
               "other",
             ],
           },
           "confidence": { "enum": ["low", "medium", "high"] },
         },
         "required": ["kind", "condition", "confidence"],
       },
       {
         "properties": {
           "kind": { "const": "unsure" },
           "reason": { "type": "string" },
         },
         "required": ["kind", "reason"],
       },
     ],
   }
   ```

2. **Meeting minutes.** Decisions and action-items each as arrays; both
   _non-required_ on the parent (an agenda may have decisions but no
   actions). `assignee`/`due_date` nullable inside the action item.

3. **Toxicity moderator.** Closed object; `is_toxic: bool`; `category`
   enum including `other_safe` / `other_unsafe`; `confidence`. The
   `other_safe` / `other_unsafe` split is the enum escape-hatch trick.

4. **Trade confirmation.** Discriminated union on `kind: "stock"|"option"`:
   stock arm requires `ticker`, `shares`, `side`; option arm requires
   `ticker`, `expiry`, `strike`, `call_or_put`.

---

## E2.4 — `tool_choice` & retry strategy {#e24}

1. **Nightly receipts batch.** `tool_choice = {"type":"tool","name":"record_receipt"}`.
   Bounded retries on validation; transport backoff at the worker level.
2. **Live chat agent.** `auto`. The model may use search OR refund OR
   neither (some replies are pure conversation).
3. **Final user-visible turn.** `tool_choice = {"type":"none"}` — force
   prose so the model can't loop on tools at the end.
4. **Router.** `tool_choice = {"type":"any"}` — model must call _some_
   tool but may pick which.

---

## E2.5 — Multi-pass patterns {#e25}

1. **Coding assistant, 15% wrong:** drafter (Sonnet) + reviewer that
   _runs the tests_ (the reviewer is partly your CI). LLM-judge only the
   subset where tests pass but style is suspect.
2. **Medical letter drafter:** drafter (Sonnet) + reviewer (Sonnet,
   _different system prompt_, separate session). Reviewer flags factual
   claims without source spans. Refinement bounded to 2 rounds; then
   human review.
3. **200k tickets/day FAQ:** **no per-call reviewer**. Spend the budget
   _offline_ on a panel-of-3 judge against a sample, fix the prompt, ship.
   In production: trust the drafter, log low-confidence cases for human
   spot-checks.
4. **SQL generator inventing columns:** drafter + reviewer that runs
   `EXPLAIN` (mechanical, not LLM-graded). If columns don't exist, retry
   with the actual schema fed as context.

---

## E2.6 — Build-it-yourself stretch

Extend `03_validation_retry_and_review.py` to add a **panel-of-3**
reviewer: call `review(...)` three times with three different model
strings (`claude-sonnet-4-5`, `claude-haiku-4`, `claude-opus-4`), and
require **2/3 ACCEPT**. Position-shuffle the criteria each call to
guard against anchoring. Write tests using three `FakeClaudeClient`s.
