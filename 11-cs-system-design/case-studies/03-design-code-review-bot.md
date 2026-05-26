# Case Study 3: Design a Claude-Powered Code Review Bot

## Trigger & Context Gathering

**Trigger:** GitHub webhook on pull request (PR) opened or "commit pushed"

**Context Gathering:**
1. Fetch PR metadata: title, description, author, base branch, head branch
2. Fetch diff: `git diff base..head` (~max 512k context, truncate if needed)
3. Fetch surrounding code: ~50 lines before/after each hunk (for context)
4. Fetch repository metadata: language, framework, linting rules (`.eslintrc`, `pyproject.toml`)
5. Fetch recent commits: last 5 commits to infer author's coding patterns

**Deduplication:** Use PR number + commit SHA as idempotency key (prevent double-reviews)

## Prompt Strategy

**System Prompt** (constant):
```
You are a code reviewer. Analyze the diff and provide:
1. 🎯 **High-Priority Issues** (bugs, security, performance)
2. ⚠️  **Medium-Priority Issues** (style, readability, maintainability)
3. ✅ **Praise** (what the author did well)

Format: Markdown. Per-issue: file, line number, severity, explanation, suggested fix.
Be constructive; assume author is learning.
```

**User Message** (dynamic):
```
Repository: {org}/{repo}
Language: {language}
Recent Context: {last_5_commits}

Diff:
{diff}

Surrounding Code (for context):
{surrounding}

Linting/Style Guide:
{eslintrc_excerpt}
```

**Output Format** (structured JSON):
```json
{
  "pr_number": 1234,
  "review_status": "APPROVED" | "CHANGES_REQUESTED" | "COMMENTED",
  "issues": [
    {
      "file": "src/main.py",
      "line": 45,
      "severity": "HIGH" | "MEDIUM" | "LOW",
      "title": "SQL Injection Risk",
      "body": "User input not escaped in query.",
      "suggested_fix": "Use parameterized queries: db.query(..., params=[user_input])"
    }
  ],
  "summary": "3 issues found. Overall structure is good.",
  "confidence": 0.92
}
```

## Idempotency & Cost Management

**Idempotency:**
- Store review results in GitHub comment (keyed by PR#/commit SHA)
- If review exists, update it (don't create duplicate)
- Fallback: track review_ids in database with TTL (delete after 30 days)

**Cost Optimization:**
- Truncate diff at 100k tokens (large PRs: summarize or ask author to split)
- Use Claude 3.5 Haiku (~$0.80/1M input tokens) for initial review; Opus only on request
- Batch reviews: accumulate requests over 5 minutes; process in parallel (max 10 concurrent)
- Cache linting rules: store `.eslintrc` in-memory with 1-hour TTL

**Cost Per Review:**
- Average diff: 3k tokens
- Haiku: 3k × $0.80/1M = $0.0024
- GitHub API calls (context): ~$0 (rate-limited, not metered)
- Total: ~$0.003 per review; 10k reviews/month = $30/month

## Structured Output & Validation

**Validation Pipeline:**
1. Parse JSON response (fail gracefully if malformed)
2. Validate required fields (file, line, severity)
3. Cross-reference line numbers against diff (discard invalid refs)
4. Limit issues: max 10 per review (prevent spam)
5. Deduplicate: same file/line/issue → merge

## Escalation & Human-in-Loop

**Auto-Actions:**
- APPROVED: add ✅ label
- CHANGES_REQUESTED: add 🔄 label, notify author
- COMMENTED: no action (awaiting author response)

**Escalation to Humans:**
- If confidence < 0.70: flag as "needs human review" in comment
- If issue is security (SQL injection, auth, crypto): always escalate + pin comment
- If author replies with "I disagree" sentiment: notify code review manager

## Trade-offs

| Aspect | Choice | Rationale |
|--------|--------|-----------|
| **Sync vs Async** | Async (bot reviews after 30s) | Avoids blocking PR merge flow; developer waits for bot feedback |
| **Model** | Haiku (cheap, fast) vs. Opus (accurate) | Haiku catches 95% of issues; reserve Opus for security-sensitive repos |
| **Context Window** | Limit to 100k tokens; truncate large PRs | Cost + latency; request author split large PRs |
| **Comment Style** | Suggest fixes (constructive) vs. flag only | Constructive = faster author iteration; more helpful |
| **Rate Limiting** | 1 review per PR per 5 min | Avoid spam; allow author to address feedback, then re-trigger |

---

