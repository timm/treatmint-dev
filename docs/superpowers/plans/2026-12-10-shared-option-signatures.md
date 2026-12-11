# Shared Option Signatures for SKILLS Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Cut the 28 one-use verbs in `SKILLS` by making skills share option signatures, so the same few options (`rand`, `truth`, `tree`, `near`, `centroid`, ...) appear across many skills.

**Architecture:** Options fall into four families, each with one call shape. A skill's eval function adapts the family's output to its task (top 10, best row, 10 oddest...). One universal `rand` and one `truth` (all-labels ceiling) serve every family that can use them. Ceilings are marked so they are reported but never chosen as a skill's `best`.

**Tech Stack:** Python 3.10+, stdlib only. Tests are `test_*` functions run by `core.cli` (`./skills_eg.py --name`); no pytest.

**Spec:** this file's "Design" section (agreed in conversation, 2026-12-10).

## Design

| family | signature | smaller/bigger | skills |
|---|---|---|---|
| learner | `f(train: Tbl, y: row->float) -> (row -> float)` predicted y | smaller y is better | guess, justify, remember |
| acquirer | `f(lab, best, rest) -> (row -> float)` key; `seek` labels the biggest next | bigger = label next | choose |
| oddity | `f(t: Tbl) -> (row -> float)` | bigger = odder | spot |
| special | unchanged | — | certify, flow, blame, fix, race |

Universal options (work in every family above, by signature):
- `rand(*_)` returns `g(*_) -> random.random()`.
- `truth(train, y)` returns `y` itself: a learner that reads every label. It is the ceiling, marked with `ceiling(...)`.

## Global Constraints

- Lines <= 75 chars; 2-space indent; docstrings one line.
- No lambdas inside the `SKILLS` block (helpers may use nested `def`).
- Options are named functions, or `(name, f, *args)` tuples compiled by `functools.partial`, preset args FIRST: `(name, f, a)` calls `f(a, *call_args)`.
- Keep the stdlib-only, no-dependency rule.
- Every learner except `truth` may read `y` only on rows of `train`.

## Review Focus

- A learner other than `truth` reading `y` on test rows: guess scores look too good. Task 2 adds `test_noleak`.
- `rand` used where a bool is needed (blame rules): `random.random()` is always truthy, so it blames every row. Blame keeps its own `coin`; Task 5 asserts `rand` is absent from `SKILLS["blame"]`.
- A ceiling chosen as `best`: `asks()` would report the cheat again. Task 1 adds `test_ceiling`.
- Acquirer key direction: `seek` pops the LARGEST key. A new acquirer that returns "smaller is better" silently labels the worst rows. Task 4's test checks `centroid` beats `rand` on auto93.
- `shallow` mutates `the.leaf`; an exception must restore it (keep `try/finally`). Task 2's `test_learners` checks `the.leaf` is unchanged after a call.

---

### Task 1: Universal options and ceilings

**Files:**
- Modify: `skills.py` (class `Skill`, class `Best`, option helpers section)
- Modify: `skills_eg.py` (`race_skill`)
- Test: `skills_eg.py`

**Interfaces:**
- Produces: `rand(*_) -> (*_ -> float)`; `truth(train, y) -> y`; `ceiling(*x)` marker like `best(*x)`; `Skill.ceilings: set[str]`.

- [ ] **Step 1: Write the failing tests** in `skills_eg.py`

```python
def test_rand():
  "rand: one helper, any signature, floats in 0..1."
  g = rand(1, 2, 3); xs = [g(), g("a"), g(1, 2)]
  assert all(0 <= x <= 1 for x in xs)

def test_ceiling():
  "Ceilings are options, but never a skill's best."
  s = up(remember) | ceiling(truth) | best(rand)
  assert "truth" in s.opts and s.ceilings == {"truth"} and s.best == "rand"
```

- [ ] **Step 2: Run, expect failure:** `./skills_eg.py --rand --ceiling` → `NameError: name 'rand'`.
- [ ] **Step 3: Implement** `rand`, `truth`, class `Ceiling` (alias `ceiling`) in `skills.py`; `Skill.__init__` adds `i.ceilings = set()`; `Skill.__or__` adds the option's name to `ceilings` when given a `Ceiling`. In `race_skill`, assert `best` beats every non-ceiling option: `max(v for k,v in wins.items() if k not in s.ceilings)`.
- [ ] **Step 4: Run, expect pass:** `./skills_eg.py --rand --ceiling` → no traceback.
- [ ] **Step 5: Commit** `git commit -am "skills: rand, truth, ceiling marker"`

### Task 2: Learners for guess and justify

**Files:**
- Modify: `skills.py` (guess and justify sections, `SKILLS` guess/justify entries)
- Test: `skills_eg.py`

**Interfaces:**
- Consumes: `rand`, `truth`, `ceiling` (Task 1).
- Produces learners, all `(..., train, y) -> (row -> float)`: `tree(train, y)`; `near(k, kern, train, y)`; `average(train, y)`; `shallow(frac, train, y)`. Replaces `treeg`, `knng`, `meang` and the factory form of `shallow`.

- [ ] **Step 1: Write the failing tests**

```python
def test_learners():
  "Every learner gives a float per row; shallow restores the.leaf."
  t = data(); y = Y(t); leaf0 = the.leaf
  for f in [tree, average, rand, partial(near, 1, "u"),
            partial(shallow, 1/8)]:
    g = f(t, y); assert all(type(g(r)) in (int, float) for r in t.rows[:5])
  assert the.leaf == leaf0

def test_noleak():
  "truth scores 0 on guess (the ceiling); tree does not."
  t = data(); assert guess(t, truth) == 0 and guess(t, tree) > 0
```

- [ ] **Step 2: Run, expect failure:** `./skills_eg.py --learners --noleak` → `NameError: name 'tree'`.
- [ ] **Step 3: Implement** the four learners with the signatures above (bodies from `treeg`, `knng`, `meang`, `shallow`), delete the old four, and rewrite the entries:

```python
  guess = down(guess)
    | ceiling(truth) | best(tree) | rand | average
    | ("nn1",  near, 1, "u")
    | ("tri4", near, 4, "t"),

  justify = down(guess)
    | ("n/4",  shallow, 1/4)
    | ("n/8",  shallow, 1/8)
    | ("n/16", shallow, 1/16)
    | best("n/32", shallow, 1/32),
```

- [ ] **Step 4: Run, expect pass:** `./skills_eg.py --learners --noleak --guess --justify` → no traceback; `guess` table shows `truth` 0 and `rand` worst.
- [ ] **Step 5: Commit** `git commit -am "skills: shared learners for guess, justify"`

### Task 3: remember uses learners

**Files:**
- Modify: `skills.py` (`remember`, delete `tree_rank`, `ranked`, `shuffled`; `SKILLS` remember entry)
- Test: `skills_eg.py`

**Interfaces:**
- Consumes: learners (Task 2), `rand`, `truth`, `ceiling`.
- Produces: `remember(t, learn) -> float`: label `seek(t)` rows, `g = learn(clone(t, lab), Y(t))`, rank ALL `t.rows` by `g` ascending, return mean `win(t)` of the top 10.

- [ ] **Step 1: Write the failing test**

```python
def test_remember_truth():
  "remember with truth = the old all-labels 'sorted' score."
  t = data(); w = win(t); top = sorted(t.rows, key=Y(t))[:10]
  assert remember(t, truth) == mean(map(w, top))
```

- [ ] **Step 2: Run, expect failure:** `./skills_eg.py --remember_truth` → `TypeError` (old `remember` calls `m(t)`).
- [ ] **Step 3: Implement** `remember(t, learn)` as in Interfaces; entry becomes `up(remember) | ceiling(truth) | best(tree) | ("nn1", near, 1, "u") | average | rand`.
- [ ] **Step 4: Run, expect pass:** `./skills_eg.py --remember_truth --remember` → no traceback.
- [ ] **Step 5: Commit** `git commit -am "skills: remember ranks rows with a learner"`

### Task 4: choose uses acquirers

**Files:**
- Modify: `skills.py` (`choose`, delete `bayes`, `sampled`; `SKILLS` choose entry)
- Test: `skills_eg.py`

**Interfaces:**
- Consumes: `centroid`, `bayesian` from `plan.py` (signature `(lab, best, rest) -> (row -> float)`, bigger = label next); `rand`.
- Produces: `choose(t, acquire) -> float`: `win(t)` of the best row in `seek(t, acquire=acquire)`.

- [ ] **Step 1: Write the failing test**

```python
def test_acquire():
  "Guided labelling beats random labelling on auto93 (median of 9)."
  t = data(); runs = lambda a: sorted(choose(t, a) for _ in range(9))[4]
  assert runs(centroid) >= runs(rand)
```

- [ ] **Step 2: Run, expect failure:** `./skills_eg.py --acquire` → `TypeError` (old `choose` calls `m(t)`).
- [ ] **Step 3: Implement** `choose(t, acquire)`; import `centroid` from `plan`; entry becomes `up(choose) | centroid | best(bayesian) | rand`.
- [ ] **Step 4: Run, expect pass:** `./skills_eg.py --acquire --choose` → no traceback.
- [ ] **Step 5: Commit** `git commit -am "skills: choose takes an acquirer"`

### Task 5: spot and blame baselines

**Files:**
- Modify: `skills.py` (delete `noise`; `SKILLS` spot entry)
- Test: `skills_eg.py`

**Interfaces:**
- Consumes: `rand`, `far(k, t)`, `unlikely(t)`.

- [ ] **Step 1: Write the failing test**

```python
def test_baselines():
  "spot's floor is rand; blame keeps coin (rand would blame every row)."
  assert "rand" in SKILLS["spot"].opts and "noise" not in globals()
  assert SKILLS["blame"].opts["random"] is coin
```

- [ ] **Step 2: Run, expect failure:** `./skills_eg.py --baselines` → `AssertionError`.
- [ ] **Step 3: Implement:** spot entry `up(spot) | ("knn", far, 1) | ("all", far, None) | best("nb", unlikely) | rand`; delete `noise`.
- [ ] **Step 4: Run, expect pass:** `./skills_eg.py --baselines --spot` → no traceback.
- [ ] **Step 5: Commit** `git commit -am "skills: spot uses shared rand"`

### Task 6: Re-race, reset bests, recount verbs

**Files:**
- Modify: `skills.py` (`best(...)` markers only)
- Create: `xper/26dec10/races.txt`

- [ ] **Step 1: Run the races:** `./skills_eg.py --all > xper/26dec10/races.txt 2>&1`. Expected: ends `# N failure(s)`; any failure is a `best is not X` assert.
- [ ] **Step 2: For each failing skill,** move `best(...)` to the non-ceiling option with the top `totals`; re-run that skill until it passes.
- [ ] **Step 3: Recount verbs** with the counter used on 2026-12-10 (strings vs identifiers in the `SKILLS` block). Expected: one-use verbs well under 28; `rand` used in 4 skills, `truth` in 2.
- [ ] **Step 4: Check the domains:** `./cars.py --asks`; no row may show a ceiling (`truth`) as its option.
- [ ] **Step 5: Commit** `git add xper/26dec10 && git commit -am "skills: re-race after shared signatures"`
