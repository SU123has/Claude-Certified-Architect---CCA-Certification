# How to Study This Workspace

> Treat learning like TDD: predict (red) → study (green) → re-explain (refactor) → quiz (test).

## Per-Lesson Loop (45–60 min)

1. **Read the objective + real-world hook** at the top of the lesson.
2. **Predict** the answer to the lesson's opening question _before_ reading.
3. **Read theory** (15 min). Underline anti-patterns.
4. **Run the example** in `examples/`. Modify one parameter and observe.
5. **Do the exercise.** Compare against the reference solution.
6. **Re-explain** the concept in `notes-from-me.md` in your own words.
7. If end-of-block: take the **quiz** in `quiz.md`. Log any wrong answer in `error-log.md` with _why_.

## Spaced Repetition

- Review `error-log.md` daily (5 min).
- Review `cheatsheet.md` of the prior module every Monday.
- Re-take wrong-answered quiz questions weekly until 100% correct twice.

## "Wrong-Answer Autopsy" Template (paste into `error-log.md`)

```
- Date:
- Quiz:
- Question (summary):
- My answer / why I picked it:
- Correct answer / why:
- Anti-pattern triggered (if any):
- Mnemonic to remember it:
```

## SWE Insight

This is the same loop you'd use for a flaky bug: reproduce, isolate, fix, add a regression test. Your error log is the regression test suite for your brain.
