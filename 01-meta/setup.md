# Environment Setup (GitHub Copilot-only)

You do **not** need an Anthropic API key. Every interactive LLM exercise runs
through GitHub Copilot in VS Code; every runnable code example uses a local
**mocked LLM client** so you can study patterns (agentic loops, retries,
validation, hooks) deterministically and offline.

## Prerequisites

- **Python 3.11+** — for all runnable examples & tests.
- **Node.js 20+** — optional, only for the MCP-server lesson in Module 03.
- **GitHub Copilot** (subscription you already have) inside **VS Code**.
- **Git**.

## 1. Workspace

If you already have the folder locally:

```powershell
cd "...<your-workspace>\Claude Certified Architect - CCA Certification"
```

### Fresh clone on a new machine

If you're starting from a clean checkout (the `.venv/`, `.env`, and caches are
gitignored and must be rebuilt locally):

```powershell
git clone <your-repo-url>
cd "Claude Certified Architect - CCA Certification"
```

## 2. Python virtual environment

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1          # Windows PowerShell
# source .venv/bin/activate            # macOS / Linux
python -m pip install --upgrade pip
```

## 3. Install dev dependencies

All pinned deps live in [`requirements.txt`](../requirements.txt) at the repo
root:

```powershell
pip install -r requirements.txt
```

Note: **no `anthropic` package needed.** Our `FakeClaudeClient` in
`01-meta/lib/` mimics the Messages-API contract and is what examples and tests
import.

### Reproducible installs (optional)

`requirements.txt` uses floor pins (`>=`) so it tracks reasonable upgrades.
For byte-identical installs across machines, freeze your resolved versions
after install:

```powershell
pip freeze > requirements.lock.txt
```

Then on the other machine: `pip install -r requirements.lock.txt`.

## 4. Use GitHub Copilot as your "live LLM"

Whenever a lesson says _"prompt Claude to…"_:

1. Open Copilot Chat (`Ctrl+Alt+I`).
2. In the model picker, choose **Claude Sonnet 4.5** (or the latest Claude
   model Copilot exposes).
3. Paste the lesson's prompt template (each lesson supplies one).
4. Compare the response against the lesson's reference answer.

For agentic-loop / tool-use exercises, run **Copilot in agent mode** so you
can observe real tool calls in the chat panel — that's our hands-on substitute
for the Anthropic SDK.

## 5. (Optional, bonus) GitHub Models — free programmatic LLM

If you later want code-level LLM calls without an Anthropic key, **GitHub
Models** exposes Claude under your GitHub account via an HTTP API.

- Docs: <https://docs.github.com/github-models>
- Drop-in replacement when you graduate from the mocked client.

The curriculum does **not** require this — `FakeClaudeClient` is enough.

## 5b. No-Copilot Path (zero paid tools)

If you do **not** have a paid GitHub Copilot subscription, you can still
complete every lesson, exercise, capstone, and quiz in this curriculum.
The runnable code uses `FakeClaudeClient` and never calls a real LLM, so
`pytest -q` works fully offline.

Only three things in the curriculum actually require an LLM:

| Use case                                  | Where it appears           | Free replacement                                |
| ----------------------------------------- | -------------------------- | ----------------------------------------------- |
| **A.** "Prompt Claude to…" chat exercises | Every module               | Any free web chatbot (see below)                |
| **B.** Agent-mode / tool-use demos        | Modules 03–05, capstones   | Manual loop in a chat UI, or a free API         |
| **C.** Inline code completion             | Authoring your own answers | Codeium, Continue.dev + Ollama, or just type it |

### A. Free web chat UIs (for "prompt Claude to…" lessons)

Paste the lesson's prompt template into any of these, then compare the
response to the lesson's reference answer:

| Service                 | URL                               | Notes                                                          |
| ----------------------- | --------------------------------- | -------------------------------------------------------------- |
| **Claude.ai (free)**    | <https://claude.ai>               | **Preferred** — the exam targets Claude, so use the real model |
| **GitHub Copilot Free** | <https://github.com/copilot>      | Free monthly quota, includes Claude in the model picker        |
| **Google Gemini**       | <https://gemini.google.com>       | Generous free tier                                             |
| **ChatGPT (free)**      | <https://chat.openai.com>         | Cross-check answers, but behavior ≠ Claude                     |
| **Mistral Le Chat**     | <https://chat.mistral.ai>         | Free, fast                                                     |
| **DuckDuckGo AI Chat**  | <https://duckduckgo.com/?ia=chat> | Anonymous proxy to Claude/GPT/Mistral, no account              |

When Claude.ai's daily cap hits, rotate to Gemini or Mistral. For exam
realism, prefer Claude.ai whenever it's available.

### B. Running agentic loops without Copilot agent mode

Three workable approaches, in order of recommendation:

1. **Human-in-the-loop tool runner (most educational).** In any chat UI,
   paste a system prompt that declares tools as JSON schemas (the lesson
   supplies these). When the model emits a `tool_use` block, _you_ execute
   the tool locally (run the Python function, do the calculation), paste
   the `tool_result` back, and continue until `stop_reason: end_turn`.
   This is exactly the loop `FakeClaudeClient` simulates, done by hand —
   you'll understand it better than someone who only watched an agent
   run automatically.

2. **Free programmatic APIs.** Add a real adapter next to
   `FakeClaudeClient` (same port — that's the hexagonal pattern in
   Module 11.3):

   | API                       | Free tier notes                                               |
   | ------------------------- | ------------------------------------------------------------- |
   | **GitHub Models**         | Free with any GitHub account, includes Claude — see section 5 |
   | **Google AI Studio**      | Generous free quota on Gemini Flash                           |
   | **Groq**                  | Free, ultra-fast Llama / Mixtral / DeepSeek inference         |
   | **OpenRouter**            | Rotating set of genuinely-free model routes                   |
   | **Mistral La Plateforme** | Free tier with rate limits                                    |

3. **Local models via Ollama or LM Studio.** 100% free, 100% offline,
   no rate limits.
   - <https://ollama.com> — `ollama pull qwen2.5-coder:14b` or
     `llama3.3:8b` or `deepseek-r1:8b`.
   - <https://lmstudio.ai> — GUI alternative.
   - Both expose an OpenAI-compatible HTTP API on `localhost`, so a thin
     adapter drops straight into the existing client port.
   - Caveat: 7B–14B local models handle tool-use JSON and prompt
     mechanics fine, but won't match Claude on subtle reasoning or
     long-context tasks. Good for _learning_, weaker for _exam realism_.

### C. Free inline code completion

| Option                    | Notes                                                        |
| ------------------------- | ------------------------------------------------------------ |
| **GitHub Copilot Free**   | Includes a monthly completion quota                          |
| **Codeium**               | Genuinely free unlimited completions for individuals         |
| **Continue.dev + Ollama** | Local, free, Copilot-like experience in VS Code              |
| **Cursor free tier**      | Editor with built-in completion and chat                     |
| **No completion**         | Honestly fine — typing the code yourself reinforces learning |

### Recommended no-Copilot path in one line

> Run code with `FakeClaudeClient` and `pytest`; do "prompt Claude to…"
> lessons on **claude.ai free tier**; do agent-mode lessons as a
> human-in-the-loop in claude.ai, then graduate to **GitHub Models** for
> programmatic exercises; install **Codeium** or **Continue.dev + Ollama**
> if you want editor completion.

## 6. Verify

```powershell
pytest -q
```

A fresh checkout has no tests yet — that's fine; it just confirms the
environment is wired up.

## 12-Factor Notes

- **Config in env**, not code (read via `python-dotenv` where needed).
- **Logs as streams** — `rich` for stdout logging.
- **Disposable** — every example runs end-to-end without persistent state.
- **No secrets**: `.env` (gitignored) carries only personal preferences.
