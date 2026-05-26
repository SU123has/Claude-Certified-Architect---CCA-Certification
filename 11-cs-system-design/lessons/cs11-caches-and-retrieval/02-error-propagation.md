# CS11.2 — Error propagation: panics, exceptions, Results

> _"Errors are not exceptional."_ — every Rust programmer ever.

There are three ways a function can fail to return its declared
result. Picking the right one for the right situation is most of
what separates fragile code from robust code.

## Three failure models

### 1. Panic (abort the process)

Failure that's unrecoverable. Memory corruption, invariant
violation, programmer mistake. The right response is "stop and let
the supervisor restart you."

Languages: Rust `panic!`, Go `panic()`, Erlang process exit, Java
`Error` (not `Exception`).

**Use for:** assertion failures, "this can't happen," and the
top-level catch-all in a supervisor.

**Never use for:** anything that can happen in production based on
user input or network conditions.

### 2. Exceptions (unwind the stack)

Failure that's recoverable but rare and "abnormal." The
runtime unwinds the stack until a handler catches the exception.

Languages: Java, C#, Python, Ruby, C++ (kind of).

**Pros:** No boilerplate when you don't care. Clean "happy path."

**Cons:** The type signature lies. `def get_user(id) -> User`
doesn't tell you it can raise `DBConnectionError`,
`UserNotFound`, `RateLimited`. Every caller is implicitly a
`try / except` waiting to be wrong.

The exam trap from M06: `except Exception: return {}` in a tool.
This _converts_ a recoverable exception into a _silent_ lie. The
caller now thinks there are zero results, not that the DB is on
fire. **Every silent-failure tool is a future incident.**

### 3. Results (errors in the type)

Failure that's _expected_ and is part of the function's contract.
Encoded as a value, not a control-flow side effect.

Languages: Rust `Result<T, E>` / `Option<T>`, Haskell `Either e a`
/ `Maybe a`, Scala `Either` / `Try`, Go `(T, error)`, OCaml
`result`, F# `Result`.

```python
@dataclass
class Ok[T]:
    value: T

@dataclass
class Err:
    category: ErrorCategory   # not_found | transient | ...
    message: str
    retryable: bool = False
    cause: BaseException | None = None

Result = Ok[T] | Err
```

The caller cannot ignore the failure case — the type forces them
to handle it (or explicitly unwrap and crash).

**Use for:** all tool boundaries in an agent system. All
boundaries between subsystems. Anything that crosses the
network. Anything where the failure is part of the _interface_.

## When to use which

| Failure type           | Mechanism | Example                                              |
| ---------------------- | --------- | ---------------------------------------------------- |
| Invariant broken       | Panic     | "This step set should have 3 items, got 0."          |
| Resource exhausted     | Result    | OOM in a sub-task; downstream retries or fails over. |
| Network transient      | Result    | `Err("rate_limited", retryable=True)`                |
| User input invalid     | Result    | `Err("invalid_input", retryable=False)`              |
| Auth denied            | Result    | `Err("permission_denied", retryable=False)`          |
| Library has a bug      | Exception | Caught at the boundary, converted to Result.         |
| Cosmic ray flipped bit | Panic     | Restart.                                             |

The rule: **the further from "expected" something is, the more
violent the failure mode should be.** Expected → Result; rare-and-
weird → Exception (caught at boundary, converted to Result);
impossible → Panic.

## Error category as routing key

In M06 we routed on category. This is **type-driven routing**:

```python
match err:
    case Err(category="transient" | "rate_limited" | "timeout",
             retryable=True):
        return retry_with_backoff()
    case Err(category="permission_denied"):
        return escalate_to_human()
    case Err(category="not_found"):
        return respond_not_found()
    case _:
        return escalate_to_human()   # safety default
```

The category is the _protocol_. As long as upstream tools speak
the protocol, the coordinator's routing is independent of which
tool failed. This composes.

## The monad bit (don't be scared)

`Result` and `Option` are both **monads** — meaning there's a
"bind" operation `>>=` that chains `Result`-returning calls
without writing `if is_err: return err` everywhere:

```python
def bind[T, U](r: Result[T], f: Callable[[T], Result[U]]) -> Result[U]:
    if is_err(r):
        return r
    return f(r.value)
```

In Rust this is the `?` operator. In Haskell it's `do`-notation.
In Python… we write `if is_err` because we don't have the sugar.

The pattern is: **failure short-circuits the pipeline; success
threads through.** Same shape as exceptions, but the failure is
visible in the type.

## Anti-patterns

| Anti-pattern                         | Why it bites                                                     |
| ------------------------------------ | ---------------------------------------------------------------- |
| `except Exception: return {}`        | Silent failure; caller can't distinguish empty from broken.      |
| Bare `raise` with no category        | Caller has to string-match the error message.                    |
| `return None` on failure             | `None`-vs-absence ambiguity; future bugs are cheap to introduce. |
| Catch broad, log, swallow            | Log spam; no observable failure path.                            |
| Mixed Result + Exception in same API | Caller doesn't know which to handle.                             |

## What to memorize

- Three failure modes: panic (impossible) / exception (rare-and-weird) / result (expected).
- Exceptions hide the failure path in the type; Results expose it.
- An agent tool that swallows exceptions is a bug factory.
- Categorized `Err` enables type-driven routing in the coordinator.
- Result/Either are monads; the `bind` pattern is just "early-return on Err."

## Reading

- Felleisen et al., _The Essence of Compiling with Continuations_ — origin of "the failure is a value."
- Wadler, _Monads for Functional Programming_ (1995).
- Rust Book, Ch. 9 — _Error Handling_.
- Joe Armstrong, _Programming Erlang_ — let-it-crash + supervisors.
