# Module 01 — Exercises & Reference Answers

> Do these _before_ taking Quiz Q1. They cement the muscle memory.

---

## E1.1 — Stateless inference

**Task.** Write a 4-line explanation, in your own words, of why a single
Claude API call is a "pure function" and what consequence that has for
chat-style applications.

<details>
<summary>Reference answer</summary>

Each call to `messages.create` takes its input, the model weights, and
sampling params; produces an output. There is no hidden cross-call memory.
Consequence: any "conversation" or "session" you experience is your
application replaying prior turns on every request. You own the state
machine; Claude doesn't.

</details>

---

## E1.2 — Cost estimation drill

**Task.** Without running code, estimate monthly cost for:

1. 50,000 calls/day, ~6,000 input tokens, ~600 output tokens, on Sonnet.
2. The same workload on Haiku.
3. The same workload on Opus.

Then run [`examples/02_token_cost_estimator.py`](./../examples/02_token_cost_estimator.py)
with these numbers to check.

<details>
<summary>Reference answers (toy prices from `01-meta/lib/anthropic_client.py`)</summary>

Per call:

- Sonnet: 6000 × 3 / 1e6 + 600 × 15 / 1e6 = $0.018 + $0.009 = **$0.027**
- Haiku: 6000 × 0.8 / 1e6 + 600 × 4 / 1e6 = $0.0048 + $0.0024 = **$0.0072**
- Opus: 6000 × 15 / 1e6 + 600 × 75 / 1e6 = $0.09 + $0.045 = **$0.135**

Monthly (× 50,000 × 30):

- Sonnet ≈ **$40,500**
- Haiku ≈ **$10,800**
- Opus ≈ **$202,500**

</details>

---

## E1.3 — Lesson 1.2 mini-exercise answers

1. Sonnet/Haiku per call for 12k in, 500 out:
   - Sonnet: 12000×3/1e6 + 500×15/1e6 = $0.036 + $0.0075 = **$0.0435**
   - Haiku: 12000×0.8/1e6 + 500×4/1e6 = $0.0096 + $0.002 = **$0.0116**

2. 100k/day → 3M/month:
   - Sonnet ≈ **$130,500/month**
   - Haiku ≈ **$34,800/month**

3. Caching the 10k-token reference doc: cached input ~10× cheaper, so the
   10k tokens cost ~$0.003 instead of $0.03 (Sonnet) → ~**70% cost
   reduction** on the input portion, ~50–60% on the total.

4. _"Can we just use Opus for everything?"_ — "No. Opus is ~5× more
   expensive than Sonnet with diminishing returns on most production tasks.
   Right-size by eval, escalate selectively (cascading models)."

---

## E1.4 — Sampling reasoning

For each system, give a `temperature` and one-sentence rationale:

1. JSON invoice extractor.
2. Mental-health chatbot triage.
3. Product description copy generator.
4. SQL query generator from natural language.

<details>
<summary>Reference answers</summary>

1. `T = 0.0` — structured, deterministic, eval-friendly.
2. `T ≈ 0.2` — slight variation in phrasing to feel human, but mostly
   stable (safety-critical, lean toward 0).
3. `T ≈ 0.7` — diversity wanted.
4. `T = 0.0` — code is brittle to wording; pin determinism, then evaluate
   with golden queries.

</details>

---

## E1.5 — Lesson 1.4 model-tier answers

1. Real-time classification of 100k tickets/day into 12 buckets → **Haiku**
   (volume + simple schema + tight latency).
2. Board-meeting talking points from a metrics deck → **Sonnet** (writing
   quality + moderate volume), **Opus** if execs demand exec-level prose.
3. Python migration script across ORMs → **Sonnet** default; **Opus** if
   the codebase is large/idiosyncratic.
4. Wikipedia-page-reading subagent → **Haiku** (focused, parallelizable,
   cheap).
5. 4-hour autonomous SRE investigator → **Opus** coordinator with **Haiku**
   subagents for log-scanning legwork.

---

## E1.6 — Lesson 1.5 reasoning

1. **Retry on `max_tokens`?** Maybe — but _change something_ between
   attempts (larger `max_tokens`, smaller chunk, schema-bounded prompt).
   Retrying identically is loop-bait.
2. **Why strict `user`/`assistant` alternation?** The model was trained
   that way; consecutive same-role messages can degrade output and may be
   rejected by the API.
3. **Where do you put the cacheable prefix?** As early as possible —
   inside `system` and/or the first `user` message, _before_ the
   per-call variable text. Cache keys depend on the **prefix**, so any
   change near the top busts the cache.
4. **Why is `system` a top-level argument?** It separates operator
   instructions from user-provided content. Harder for a user prompt to
   override; cleaner role boundary; defensible against basic prompt
   injection (Module 07).

---

## E1.7 — Build-it-yourself stretch

Extend `01_hello_claude.py` so that on `max_tokens`, instead of raising, it
**retries** with `max_tokens × 2`, capped at 4096 and at most 2 retries.
Write tests that confirm:

- 1 retry → succeeds (script the 2nd response as small text).
- 3 consecutive truncations → raises.
- Retries record their attempts so observability can see them.

Reference solution is intentionally not provided — you'll do this kind of
exercise yourself when wiring up Module 04's agent loop.
