# CS1.1 — Tokenization Algorithms (BPE & WordPiece)

> **Why it matters now:** Lesson 1.2 told you "1 token ≈ 4 chars." This
> lesson explains _why_ — and gives you the algorithm that powers it. ~15
> minutes.

---

## 1. The problem tokenization solves

A language model needs a finite vocabulary. Two extremes:

- **One token per word.** Vocabulary explodes (millions); rare words have
  no signal; new words can't be represented.
- **One token per character.** Vocabulary tiny (~256), but sequences
  become very long → attention O(n²) hurts → costs balloon.

**Subword tokenization** is the compromise: common substrings become
single tokens; rare words decompose into smaller pieces. The vocabulary is
~30k–100k entries; sequences stay manageable; _any_ string can be encoded
(no out-of-vocabulary problem).

---

## 2. Byte-Pair Encoding (BPE), the core idea

BPE is a **greedy merging algorithm**. Given a training corpus:

1. Start with characters (or bytes) as the initial vocabulary.
2. Count adjacent symbol-pairs in the corpus. Find the most frequent pair.
3. Merge that pair into a single new token. Add to the vocabulary.
4. Repeat steps 2–3 until you've added `target_vocab_size − initial`
   merges.

**Toy example.** Corpus: `low low low lowest newer newer newest`.

- Initial vocab: `{l, o, w, e, s, t, n, r, ·}` (· = end-of-word marker).
- Most frequent pair: `l·o` → merge to `lo`. Vocab grows.
- Next: `lo·w` → `low`. Etc.
- After enough merges: `low`, `er`, `est`, `new` become single tokens;
  `lowest` tokenizes as `low + est`.

Inference is just a lookup-table application: scan the input, greedily
apply the longest learned merge at each position.

```python
def encode(text: str, merges: dict[tuple[str, str], str]) -> list[str]:
    tokens = list(text)  # start at character level
    changed = True
    while changed:
        changed = False
        i = 0
        new_tokens: list[str] = []
        while i < len(tokens):
            if i + 1 < len(tokens) and (tokens[i], tokens[i + 1]) in merges:
                new_tokens.append(merges[(tokens[i], tokens[i + 1])])
                i += 2
                changed = True
            else:
                new_tokens.append(tokens[i])
                i += 1
        tokens = new_tokens
    return tokens
```

This is exactly the algorithm GPT-2/3/4 and many other LLMs use, in
byte-level form. Anthropic uses a similar approach.

> **CS adjacency — greedy algorithms.** BPE is greedy: it makes the
> locally-best merge at each step. This is not always globally optimal,
> but it's fast and good enough — a recurring theme in real-world
> engineering.

---

## 3. WordPiece (Google / BERT)

Same idea but the merge criterion is different: instead of "most
frequent pair", merge the pair that maximizes the corpus
likelihood — equivalent to maximizing
`count(AB) / (count(A) × count(B))`.

In practice the two produce very similar vocabularies. The exam doesn't
care which; what matters is the _consequence_:

---

## 4. Architecturally-important consequences

1. **Token count is language-dependent.** English ~0.75 tokens/word.
   Languages with rich morphology (Finnish, Tamil, Turkish) can be 2–4×
   higher. Cost forecasts for multi-language workloads need adjustment.

2. **Whitespace matters.** "Hello" and " Hello" (leading space) are often
   different tokens. This is why trailing/leading whitespace in your
   prompts can quietly change behavior.

3. **Numbers are weird.** "2026" might be one token; "20260526" might be
   four. JSON dates can tokenize unpredictably; the model knows ISO
   format pretty well precisely because that's what tokenizers see most.

4. **Code tokenizes well.** Programming languages are mostly ASCII with
   high repetition; tokenizers learn keywords, common symbols, and
   indentation patterns as single tokens.

5. **Adversarial inputs.** A prompt-injection attack can use unusual
   Unicode to evade keyword filters — same string, different tokens. We
   revisit this in Module 07 (security).

---

## 5. Why we use a 4-chars-per-token _heuristic_

Real tokenization is data-dependent. For curriculum-grade cost math, 4
chars/token is close enough — within ±20% for English text. For
production capacity planning, use a real tokenizer (the Anthropic SDK
exposes `count_tokens(...)`). For exam math, the heuristic is fine.

---

## 6. Mini-exercise

Implement BPE encoding (10 lines) and decoding for the toy alphabet
`{a, b}` with one merge `(a,b) → X`. Show that:

- `encode("abab") == ["X", "X"]`
- `encode("a")  == ["a"]`
- Decoding (reverse: split `X` back into `a, b`) reconstructs the
  original.

This will deepen your intuition for why `ab` and `ba` are different
tokens, and why "spaces matter".

---

## 7. Resources to skim if curious

- Sennrich et al., _Neural Machine Translation of Rare Words with Subword
  Units_ (2015) — the BPE paper.
- Anthropic's tokenizer docs (in the SDK).
- Hugging Face's `tokenizers` library — production-grade implementations.

Next CS lesson → [`CS1.2 — Big-O recap`](./02-big-o.md)
