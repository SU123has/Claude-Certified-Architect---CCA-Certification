# Claude Certified Architect (CCA) – Foundations · Personal Learning Workspace

This workspace is a self-paced, deep-dive curriculum that prepares you for the
**Claude Certified Architect – Foundations** exam _and_ makes you a stronger
LLM engineer, software engineer, and system designer along the way.

It is built around three commitments:

1. **GitHub Copilot is the only LLM you need.** No Anthropic API key, no paid
   accounts. Interactive LLM exercises use Copilot Chat (with Claude selected
   in the model picker) and Copilot's agent mode. Runnable code examples use
   a local **mocked LLM client** (`FakeClaudeClient`) so you can study patterns
   deterministically, offline, and at zero cost.
2. **Every lesson is three-layered:** theory → real-world example → working
   code with tests. You don't just read about agentic loops; you implement
   one, test it, break it, fix it.
3. **Computer science & software engineering depth on every page.** The
   curriculum is intentionally CS/SWE/system-design heavy. Each module pairs
   the Claude topic with adjacent fundamentals — data structures behind
   tokenizers, distributed-system patterns behind retries, OWASP-LLM threat
   modeling, OpenTelemetry tracing, hexagonal architecture, schema evolution,
   and more. A parallel track (Module 11) is dedicated to system-design
   case studies and CS deep dives.

---

## 🧭 Start Here

1. Read [`00-study-map.md`](./00-study-map.md) — complete syllabus, weekly
   plan, test schedule, and CS/SWE integration.
2. Read [`01-meta/how-to-study.md`](./01-meta/how-to-study.md) — the
   TDD-of-learning loop.
3. Set up the environment via [`01-meta/setup.md`](./01-meta/setup.md)
   (Copilot-only, no API key).
4. Start **Module 01** and work top-to-bottom.

---

## 🚀 Clone & Install on a New Machine

The `.venv/`, `.env`, and various `*_cache/` folders are gitignored (they're
machine-specific or contain secrets). After cloning, recreate them like this:

```powershell
# 1. Clone
git clone <your-repo-url>
cd "Claude Certified Architect - CCA Certification"

# 2. Create & activate a fresh virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1          # Windows PowerShell
# source .venv/bin/activate            # macOS / Linux

# 3. Install pinned dependencies
python -m pip install --upgrade pip
pip install -r requirements.txt

# 4. (Optional) Create a .env for personal config — no API key required
#    See 01-meta/setup.md for what goes in here.

# 5. Verify
pytest -q
```

Full details (Python/Node versions, Copilot model picker, optional GitHub
Models) are in [`01-meta/setup.md`](./01-meta/setup.md).

---

## 📚 Curriculum at a Glance

| #   | Module                                                                      | Exam Domain | Weight | Tests      |
| --- | --------------------------------------------------------------------------- | ----------- | ------ | ---------- |
| 01  | LLM & Claude Foundations (+ CS: tokenization, attention)                    | Pre-req     | n/a    | Q1         |
| 02  | Prompt Engineering & Structured Output (+ SWE: contracts, schema evolution) | Domain 4    | ~20%   | Q2, Q3     |
| 03  | Tool Use & MCP Integration (+ SWE: API design, protocols, sandboxing)       | Domain 2    | ~20%   | Q4, Q5     |
| 04  | Agentic Architecture & Orchestration (+ Distributed systems patterns)       | Domain 1    | ~25%   | Q6, Q7, Q8 |
| 05  | Claude Code Configuration & Workflows (+ DevEx, CI/CD, IaC parallels)       | Domain 3    | ~20%   | Q9, Q10    |
| 06  | Context Management & Reliability (+ SRE: SLOs, recovery, idempotency)       | Domain 5    | ~15%   | Q11, Q12   |
| 07  | Cross-Cutting: Evaluation, Observability, Security, Cost                    | All         | —      | Q13        |
| 08  | Capstones (5 production projects covering 6 scenarios)                      | All         | —      | —          |
| 09  | Mock Exams & Final Review                                                   | All         | —      | Mocks 1–3  |
| 11  | **CS / System-Design Companion Track** (runs in parallel from Wk 2)         | —           | —      | CS quizzes |

Total ≈ **14 weeks**, ~1 hour/day (±15 min for the CS track). Adjustable.

---

## 🗂 Folder Structure

```
00-study-map.md                       ← Master plan (READ FIRST)
01-meta/                              ← How to study, setup, glossary, cheatsheets, shared lib
02-foundations/                       ← Module 01: LLM & Claude basics
03-prompt-engineering/                ← Module 02: Prompting & structured output (Domain 4)
04-tools-and-mcp/                     ← Module 03: Tool use & MCP (Domain 2)
05-agentic-architecture/              ← Module 04: Agents & orchestration (Domain 1)
06-claude-code/                       ← Module 05: Claude Code & workflows (Domain 3)
07-context-and-reliability/           ← Module 06: Context mgmt & reliability (Domain 5)
08-evaluation-observability-security/ ← Module 07: Cross-cutting concerns
09-capstones/                         ← Module 08: End-to-end projects
10-mock-exams/                        ← Module 09: Practice tests & scenarios
11-cs-system-design/                  ← CS/SWE/System-Design companion track
```

Each module folder follows the same layout:

```
<module>/
  README.md          ← What you'll learn, prerequisites, exit criteria
  lessons/           ← Numbered lesson notes (theory + real-world example + CS/SWE adjacency)
  examples/          ← Working code with tests (uses FakeClaudeClient)
  exercises/         ← Hands-on tasks (hints + reference solutions)
  copilot-drills.md  ← Prompt templates to run in Copilot Chat / agent mode
  quiz.md            ← Module quiz (questions + answer key + rationale)
  cheatsheet.md      ← One-page summary you can review before the exam
```

---

## 🔧 How Code Examples Work (no API key)

We ship a `FakeClaudeClient` (in `01-meta/lib/`) that:

- Matches the **shape** of the Anthropic Messages API (`messages.create(...)`,
  `stop_reason`, `tool_use` blocks, `tool_result` blocks).
- Returns **scripted responses** so agentic-loop / validation-retry / hook
  tests are 100% deterministic and run in milliseconds.
- Has a `RecordingClient` decorator that captures real Copilot Chat responses
  (you paste them in) so you can build regression tests from real outputs.

This mirrors how production teams build LLM systems: **wrap the SDK behind a
port, test against fakes, only hit the real model in integration tests.**
It's a hexagonal-architecture pattern (Module 11.3) applied to LLM apps.

---

## ✅ Engineering Discipline Applied Throughout

Per `default.instructions.md`, every code example follows:

- **TDD** — tests are written alongside (or before) implementation.
- **DRY** — shared utilities live in `01-meta/lib/` and are reused.
- **12-Factor** — config via env, no hardcoded secrets, stateless examples.
- **Coverage ≥ 80%** on changed code (`pytest --cov`).
- **Security** — input validation, no secrets in code, OWASP-LLM aware.
- **Docs** — README updated as we add modules.

---

## 🎯 Exit Criteria (You're Ready for the Exam When…)

- You can whiteboard each of the 6 exam scenarios in <5 minutes.
- You can name all 18 anti-patterns and explain _why_ each is wrong.
- You consistently score ≥ 85% on module quizzes, ≥ 80% on full mocks.
- All 5 capstones run with passing tests and ≥80% coverage.
- You can answer the CS/SWE companion quizzes (Module 11).

---

## 🔗 Primary Sources

- Claude Certified Architect overview — <https://claudecertifications.com/claude-certified-architect>
- 12-Week Study Plan — <https://claudecertifications.com/claude-certified-architect/study-guide>
- Exam Domains — <https://claudecertifications.com/claude-certified-architect/domains>
- Anti-Patterns — <https://claudecertifications.com/claude-certified-architect/anti-patterns>
- Exam Guide — <https://claudecertifications.com/claude-certified-architect/exam-guide>
- Claude Cookbooks — <https://github.com/anthropics/claude-cookbooks>
- Anthropic Docs — <https://docs.claude.com/>
- Model Context Protocol — <https://modelcontextprotocol.io/>
- OWASP Top 10 for LLMs — <https://owasp.org/www-project-top-10-for-large-language-model-applications/>
