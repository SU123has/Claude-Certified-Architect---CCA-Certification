# CS3.1 — Parser Combinators: From Regex to Composable Parsing

> Where it slots in: paired with Module 02 L2.3 (parsing LLM output) and
> Module 03 (tool result parsing). ~15 minutes.

---

## 1. Why parsers are everywhere in LLM apps

Anywhere the model outputs _structured_ text (JSON, SQL, code, dates,
prices), you parse. JSON Schema + `pydantic` does most of the work — but
sometimes you have to grab a structure out of free-text prose ("the
amount mentioned was $42.50"). Then you need real parsing.

Three levels of parsing maturity:

1. **Regex.** Fast to write; impossible to compose; brittle.
2. **Hand-rolled recursive-descent.** Strong; verbose; hard to maintain.
3. **Parser combinators.** Composable; readable; the sweet spot for
   medium-complexity grammars.

---

## 2. What a parser combinator is

A parser is a function `text -> (value, remaining_text) | failure`.
_Combinators_ are higher-order functions that build new parsers from
existing ones: `or`, `and-then`, `many`, `optional`, `map`.

```python
# pseudocode
digit  = char_satisfying(str.isdigit)
number = many1(digit).map(lambda ds: int("".join(ds)))
dollar = literal("$") >> number          # >> = "and-then, keep right"
price  = dollar.map(lambda n: Money("USD", n))
```

Each parser is a _value_. You compose them with operators. The grammar
_becomes_ the code; there is no intermediate AST file, no code-gen.

Compare to regex:

```python
import re
m = re.search(r"\$(\d+(?:\.\d{2})?)", text)
```

Regex is OK _until_ you need:

- Nested structures (balanced parens).
- Whitespace handling that varies by context.
- Better error messages than "no match."

Combinators handle all of these naturally.

---

## 3. Worked example — parsing a Claude tool call out of free prose

Imagine a (badly-designed) prompt that returns:

```
I'd like to call: search(query="how to refund", limit=5)
```

Parsing with combinators (sketch in Python; pseudocode):

```python
ident     = regex(r"[a-zA-Z_][a-zA-Z0-9_]*")
str_lit   = quoted_string
num_lit   = regex(r"-?\d+").map(int)
arg       = (ident << equals) & (str_lit | num_lit)        # (name, value)
arg_list  = sep_by(arg, comma)
call      = ident & (lparen >> arg_list << rparen)         # (name, [args])
```

The result is a tuple `(name, [(arg, value), ...])` — a tiny AST. You
get error messages like `expected ',' at position 27`. None of this is
expressible in pure regex without horror.

> **Practical advice.** In production, _don't_ parse free prose. Use
> `tool_use` (Module 02). Reach for parser combinators when you must
> handle legacy outputs or domain-specific structured text the LLM
> emits as a side effect.

---

## 4. Composability is the win

The killer feature of combinators is **algebraic composition**:

```python
csv_row    = sep_by(field, comma)
csv_file   = sep_by(csv_row, newline)
quoted_csv = sep_by(quoted_field, comma)   # different field rules
```

Three parsers from one combinator family. Same idea, no copy-paste,
the changes are _local_ to one definition.

In production, the canonical Python library is **`parsimonious`** (uses
PEG grammars) or **`lark`** (combinator-ish + grammar-string). For
exam-grade understanding, the _concept_ (functions over text) is what
matters.

---

## 5. The Chomsky hierarchy (for context)

Four classes of formal grammars, from least to most powerful:

1. **Regular** — what regex parses. No nesting; finite-state.
2. **Context-free** — balanced parens; arithmetic; JSON. Pushdown
   automata; combinators excel.
3. **Context-sensitive** — agreement between distant tokens. Rare in
   practice; LLMs aren't grammars at all.
4. **Recursively-enumerable** — general computation. Halt-undecidable.

> Regex is a stop sign at level 1. _If your data has balanced or nested
> structure, regex is wrong by definition._ Combinators take you to
> level 2 cleanly.

---

## 6. Robustness — what to do on failure

A parser fails in three modes:

- **Hard error.** The grammar didn't match; report position and
  expected token.
- **Partial parse.** Got some input parsed; rest is garbage. Decide:
  truncate or fail.
- **Ambiguity.** Two parses possible. Combinators resolve via
  leftmost/longest; design grammars to be unambiguous when feasible.

Always return a **structured** failure (file/line/column/expected). The
worst error message in a parser is `"parse error."`

---

## 7. Mini-exercise

Without using regex, sketch a combinator that parses a money amount in
one of:

- `$1,000.00`
- `1,000.00 USD`
- `INR 4500`
- `4500₹` (with the currency symbol after the number)

Properties of the result:

- Always a `(currency_code, amount_in_minor_units_int)` pair.
- Commas inside numbers are optional thousand-separators.
- Whitespace flexible.

Hints:

- A `currency = symbol_or_code` parser.
- A `number = digits_with_optional_commas` parser.
- A top-level `money = (currency & number) | (number & currency)`.

---

## 8. Resources

- Hutton & Meijer, _Monadic Parser Combinators_ (1996). The functional
  classic.
- Python `parsimonious` and `lark` docs.
- _Parsing Techniques_ (Grune & Jacobs) — the encyclopedic reference.

Next CS lesson → [CS3.2 — The Robustness Principle](./02-robustness-principle.md)
