# Module 10 — Mock Exams & Final Review

A programmatic mock-exam runner that mirrors the published exam format
(50 questions, weighted across 5 domains, 90-minute target on timed mocks,
≥ 80 % to pass).

| Test   | When                | Format                                       | Goal                  |
| ------ | ------------------- | -------------------------------------------- | --------------------- |
| Mock 1 | After all capstones | 50 q, untimed, broad coverage                | Identify weak domains |
| Mock 2 | +2 days             | 50 q, timed (90 min), anti-pattern emphasis  | Pace + accuracy       |
| Mock 3 | +2 days             | 50 q, timed, scenario integration            | ≥ 80 % to schedule exam |

## Layout

```
10-mock-exams/
├── README.md                         (this file)
├── anti-patterns-drill.md            18-anti-pattern flashcard set
├── gotchas.md                        last-minute exam-day reminders
├── scenario-whiteboards/             one Mermaid diagram per scenario
│   ├── scenario-1.md  (Support agent)
│   ├── scenario-2.md  (Code generation)
│   ├── scenario-3.md  (Multi-agent research)
│   ├── scenario-4.md  (Developer productivity)
│   ├── scenario-5.md  (CI/CD)
│   └── scenario-6.md  (Structured extraction)
├── conftest.py                       per-module sys.path isolation
├── src/
│   ├── schema.py                     Question dataclass + Domain enum + validators
│   ├── stats.py                      MockResult + per-domain breakdown
│   ├── runner.py                     interactive + scripted CLI
│   ├── bank.py                       MOCK_1 / MOCK_2 / MOCK_3 aggregator
│   └── mocks/
│       ├── mock_1.py                 50 questions (survey)
│       ├── mock_2.py                 50 questions (anti-pattern emphasis)
│       └── mock_3.py                 50 questions (scenario integration)
└── tests/
    ├── test_schema.py                schema + validator unit tests
    ├── test_runner.py                stats + runner I/O tests
    └── test_bank.py                  bank invariants (count, domain mix, no dups, …)
```

## Running a mock

From the `10-mock-exams/` folder (so `src/` is on `sys.path` via conftest):

```powershell
# Interactive untimed survey
& ..\.venv\Scripts\python.exe -m runner --mock 1 --explanations

# Timed 90-minute anti-pattern drill
& ..\.venv\Scripts\python.exe -m runner --mock 2 --timed 5400

# Timed scenario integration mock — your readiness gate
& ..\.venv\Scripts\python.exe -m runner --mock 3 --timed 5400
```

Each session prints a per-domain breakdown, identifies your weakest domain,
flags slow questions (>90 s), and lists the IDs of wrong answers so you can
review them in `src/mocks/mock_N.py`.

## Domain weights (from the published exam guide)

| Domain | Weight | Per-mock count |
|--------|-------:|---------------:|
| D1 — Agentic Architecture & Orchestration | 25 % | 13 |
| D2 — Tool Design & MCP Integration | 20 % | 10 |
| D3 — Claude Code Configuration & Workflows | 20 % | 10 |
| D4 — Prompt Engineering & Structured Output | 20 % | 10 |
| D5 — Context Management & Reliability | 15 % | 7 |
| **Total** | **100 %** | **50** |

The bank tests assert this distribution per mock (tolerance ±1 per domain).

## Question shape

```python
Question(
    id="m1-d1-q03",                    # m{mock}-d{domain}-q{NN}, globally unique
    domain=Domain.AGENTIC,             # 1..5
    stem="...",                        # 60–120 words, scenario-style
    options={"A": "...", "B": "...", "C": "...", "D": "..."},
    correct="A",                       # one of A/B/C/D
    explanation="...",                 # why correct is right + why strongest distractor is wrong
    scenario=1,                        # 1..6 if scenario-anchored
    anti_pattern_ref=17,               # 1..18 from 01-meta/anti-patterns.md
)
```

## Study workflow

1. **Pre-work**: read [anti-patterns-drill.md](anti-patterns-drill.md) until
   you can recite each fix from memory. Walk through the six
   [scenario-whiteboards/](scenario-whiteboards/) diagrams.
2. **Mock 1 (untimed)** with `--explanations`. Goal: identify weak domains.
3. **Targeted study**: revisit the capstone(s) that test your weakest domain.
4. **Mock 2 (timed, anti-pattern emphasis)**. Goal: ≥ 80 % at exam pace.
5. **Mock 3 (timed, scenario integration)**. Goal: ≥ 80 %; this is your
   readiness gate.
6. **Morning of exam**: skim [gotchas.md](gotchas.md). Don't cram new material.

## Capstone cross-reference

Every anti-pattern and every scenario has a corresponding implementation in
[../09-capstones/](../09-capstones/). When you miss a question, the
explanation includes pointers; the cross-reference table at the bottom of
[anti-patterns-drill.md](anti-patterns-drill.md) is the index.
