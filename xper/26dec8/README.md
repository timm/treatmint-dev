# Reuse pilot, 26dec8: car yard, order 1→10, treatmint (then "camber"), 32-label limit, 3 runs

**Question:** does code written by earlier tasks make later tasks cheaper?

**Setup:** each task is a separate `claude -p` call in a clean sandbox,
which knows earlier tasks only through the code they left on disk
(`drive.py`, `prompt.txt`, `tasks.tsv`). Each task adds code, an eval
procedure, 2+ options and a `report`-ranked test.

**Totals:** 30/30 tests passed, $16.19 ($0.54/task), ~35 min wall-clock.

Median of 3 runs at each position (`analyze.py` → `analysis.txt`):

| pos | task | $ | new LOC | earlier functions reused |
|---:|---|---:|---:|---:|
| 1 | remember | .37 | 96 | 0 |
| 2 | guess | .29 | 87 | 1 |
| 3 | certify | .40 | 103 | 1 |
| 4 | flow | .45 | 93 | 2 |
| 5 | blame | .49 | 131 | 3 |
| 6 | justify | .53 | 118 | 8 |
| 7 | choose | .53 | 75 | 6 |
| 8 | fix | .68 | 121 | 5 |
| 9 | spot | .84 | 160 | 3 |
| 10 | race | .53 | 71 | 6 |

Rank correlation with position: reuse +0.77, cost +0.75, output tokens
+0.53, new LOC +0.16, changed LOC +0.19.

**Findings**
1. Reuse grows: later tasks call more of the earlier code.
2. Cost doesn't fall; it rises. New code stays flat at ~100 lines/task.
3. Little refactoring (0–4 changed lines per task): code piles up.
4. Repeats vary ±25% for the same task; 3 runs see a 2× effect.
5. Wall-clock is a poor measure: agent-written tests sometimes ran
   12+ minutes while cost stayed normal. Use dollars and tokens.

**Verdict:** not supported in this order, not yet refuted. Position is
confounded with task: late tasks (fix, spot) may just be harder.

**Next**
- Order 10→1: 30 tasks, ~$16, ~35 min. Resolves the confound.
- Stage-1 orthogonal array (order × background × label limit × table):
  180 tasks, ~$100.
- Before stage 1, add to the prompt: "use pypy3, keep tests under 60 s".
