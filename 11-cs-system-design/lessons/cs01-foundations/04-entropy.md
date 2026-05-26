# CS1.4 — Information Theory: Entropy & Perplexity

> Two concepts. Used in every LLM benchmark you'll ever read. ~15 minutes.

---

## 1. Entropy (Shannon)

Entropy `H` of a probability distribution `P` over outcomes:

$$
H(P) = -\sum_i P(x_i) \, \log_2 P(x_i)
$$

Intuitions:

- A fair coin: `H = -(0.5·log 0.5 + 0.5·log 0.5) = 1 bit`.
- A loaded coin (heads 99% / tails 1%): `H ≈ 0.08 bits`. Almost no
  uncertainty.
- A uniform distribution over `n` outcomes: `H = log₂ n`.

**One-sentence summary:** entropy is the **average number of bits needed
to encode a sample**. High entropy ⇒ unpredictable; low entropy ⇒
predictable.

> **CS adjacency.** Cross-entropy is the standard _training loss_ for
> language models. The model minimizes
> `−E[log P_model(next_token | context)]` — i.e., it wants to put high
> probability on the actually-observed next token.

---

## 2. Perplexity

Perplexity is `2^H` (or `exp(H)` with natural-log entropy). It's the
"effective vocabulary size" the model is uncertain among at each step:

- Perplexity 1 ⇒ model is certain of the next token (entropy 0).
- Perplexity 50 ⇒ model is as uncertain as if 50 equally-likely tokens
  remained.
- Perplexity 100,000 ⇒ model is roughly uniform over the vocabulary
  (useless).

Lower is better. It's a per-token metric — usually reported on held-out
text — and it's how foundation model teams compare checkpoints during
training.

---

## 3. Why architects care

You won't compute perplexity in your day job, but you'll see it in:

- **Model cards** ("X% better perplexity on Y").
- **Eval pipelines** when you compare candidate prompts; lower perplexity
  ≈ the model is more confident → lower variance → cheaper retries.
- **Reasoning about temperature.** Higher temperature ⇒ flatter
  distribution ⇒ higher _effective_ entropy → more diverse outputs.

> **Architect's bridge to Lesson 1.3.** When you set `temperature=0`, you
> collapse the distribution to its mode — _zero effective entropy_ per
> token decision. That's why determinism, caching, and reproducibility all
> trend together.

---

## 4. Tiny worked example

A 4-way classifier predicts `[0.7, 0.2, 0.07, 0.03]`:

```
H = -(0.7·log₂0.7 + 0.2·log₂0.2 + 0.07·log₂0.07 + 0.03·log₂0.03)
  ≈  0.36       + 0.46         + 0.27          + 0.15
  ≈ 1.24 bits
perplexity ≈ 2^1.24 ≈ 2.36
```

Interpretation: the model is acting as if it's choosing among
~2.36 equally-likely classes. With 4 classes possible, that's reasonably
confident.

---

## 5. Tie-back to the curriculum

- **Lesson 1.3 (sampling).** Temperature _literally_ divides the logits;
  the effective entropy of the sampled distribution goes up.
- **Module 02 (prompt engineering).** A better prompt → lower entropy at
  each next-token decision → more reliable structured output.
- **Module 04 (agents).** When the model is _less_ confident on the next
  tool call, you can request a retry, escalate, or insert a clarification
  step.
- **Module 07 (eval).** Many evals report log-likelihood / perplexity on
  reference answers as a sanity check alongside accuracy.

---

## 6. Mini-exercise

1. A distribution `[1.0, 0.0, 0.0, 0.0]` — entropy?
2. A distribution `[0.25, 0.25, 0.25, 0.25]` — entropy and perplexity?
3. If a model's perplexity drops from 20 → 10 on held-out text, is the
   model getting better or worse?

Answers:

1. 0 bits.
2. 2 bits; perplexity 4.
3. Better — it's more confident about the right answer.

---

## 7. Resources

- Shannon, _A Mathematical Theory of Communication_ (1948) — the
  founding paper. Surprisingly readable.
- _Speech and Language Processing_ (Jurafsky & Martin), perplexity
  chapter.

End of CS1 block. **Take CS-Quiz A** when you've also finished CS2 and CS3
(after Module 02).

Next CS block → [`cs02-design-by-contract/`](../cs02-design-by-contract/) (starts with Module 02).
