# Ten skills, one query: SQL where reading `y` costs money

Every skill in `skills.py` is an ordinary SQL query made hard by one
rule: **you may not read the `y` column for free.** Each `y` value costs
a label: a test drive, a benchmark run, a finished project.

This tutorial takes one skill through that idea, then shows that the
other nine are the same query with one clause changed.

## 1. If labels were free

The car yard asks: "From 400 cars, find unusually great buys." Each car
has `x` columns (cylinders, volume, horsepower...) and three goals
(`Lbs-`, `Acc+`, `Mpg+`). Call a car's distance from the ideal on those
goals `y`; smaller is better. Then the ask is one line of SQL:

```sql
SELECT * FROM cars ORDER BY y LIMIT 10
```

In treatmint this is the option called `sorted`. It scores 94 out of 100
on the cars data. It is also a cheat: it reads all 398 `y` values, which
means test-driving every car on the lot.

## 2. When labels cost money

If you can afford only `the.budget` labels (45 by default), you cannot
`ORDER BY y`. You must instead:

1. **label**: choose which few rows to read `y` for;
2. **model**: learn something from those labelled rows;
3. **score**: give every row a number, using the model;
4. **pick**: sort by that number and take what you need.

```
label  ->  model  ->  score  ->  pick
```

`ORDER BY y` becomes `ORDER BY a guess at y`. Everything interesting is
in how the guess is made.

## 3. One skill in full: `remember`

Here is the skill as written in `skills.py`. Each option is a sentence:
a labeller, then `>>`, then a learner. The skill itself does the scoring
and picking (rank all rows, take 10, report their mean "win", where 100
is the best row in the table and 0 is an average row).

```python
  # SELECT * FROM rows ORDER BY y LIMIT 10
  #   -- y is costly: label a few, model them, order by the guess
  remember = up(remember)
    | ceiling("sorted", every >> truth)             # labels are free
    | best("seek",  labels(centroid) >> seen)       # no model
    | ("tree",   labels(centroid) >> tree)
    | ("nn1",    labels(centroid) >> near(1,"u"))
    | ("rtree",  labels(rand) >> tree)              # random labels
    | ("random", nobody >> rand),
```

Reading the sentences:

| option | label | model |
|---|---|---|
| `sorted` | every row | `truth`: the real `y` (the ceiling) |
| `seek` | 45 rows, chosen by `centroid` | `seen`: only what was labelled |
| `tree` | the same 45 | a regression tree |
| `nn1` | the same 45 | the nearest labelled row |
| `rtree` | 45 rows, chosen at random | a regression tree |
| `random` | none | a random number |

`labels(centroid)` labels a few random rows, then repeatedly labels the
unlabelled row that looks most like the best rows so far and least like
the rest. `labels(rand)` labels at random.

Results (`./skills_eg.py --remember`; `!` = ranked first):

| data | sorted | seek | tree | nn1 | rtree | random |
|---|---|---|---|---|---|---|
| auto93 (cars) | 94 | 85! | 48 | 44 | 1 | 3 |
| SS-M (database configs) | 100 | 94 | 98! | 77 | 98! | 23 |
| nasa93dem (projects) | 74 | 68! | 50 | 45 | 47 | -1 |

Three things to notice:

- **The ceiling is marked, not hidden.** `ceiling(...)` keeps `sorted`
  in the table as the best possible score, but it can never be the
  skill's `best`. The `!` marks are awarded with ceilings left out.
- **45 labels get most of the way.** `seek` reaches 85 of the ceiling's
  94 on cars after reading 11% of the labels.
- **Changing one slot changes the answer.** `tree` and `rtree` differ
  only in the label slot. On cars, choosing labels well is worth 48
  against 1.

## 4. The other nine skills: change one clause

| skill | the query, if `y` were free | what's hard |
|---|---|---|
| remember | `ORDER BY y LIMIT 10` | y is costly, so order by a guess |
| choose | `ORDER BY y LIMIT 1` | same, with very few labels |
| guess | `SELECT y` | the value itself must be predicted |
| spot | `ORDER BY oddness DESC LIMIT 10` | no y at all; define "odd" |
| blame | `WHERE <rule>` picks the bad rows | learn the rule |
| justify | the same `WHERE`, kept short | trade accuracy for brevity |
| fix | `UPDATE ... SET x = ...` to improve y | learn which change helps |
| flow | `LIMIT 1` on a stream | no going back |
| certify | is the gap between two `GROUP BY` averages real? | noise |
| race | two query plans for the same question | which plan wins |

Because the skills share slots, they share words. `choose` varies only
the label slot, so its options are labellers with no model:

```python
  # SELECT * FROM rows ORDER BY y LIMIT 1
  #   -- with only the.budget labels: which rows to label?
  choose = up(choose)
    | ("seek",   labels(centroid))
    | best("bayes", labels(bayesian))
    | ("random", labels(rand)),
```

`guess` fixes the label slot (half the rows) and varies only the model,
so its options are bare learners, the same ones `remember` uses:

```python
  # SELECT y FROM rows WHERE unseen
  #   -- label half; a model's guess stands in for y
  guess = down(guess)
    | ceiling(truth)
    | best(tree)
    | ("nn1",    near(1,"u"))
    | ("tri4",   near(4,"t"))
    | ("mean",   average)
    | ("random", rand),
```

One word, `rand`, fits every slot: as a labeller's guide, as a learner
and as a scorer it returns a random number. It is the floor in four
skills, just as `truth` is the ceiling in two.

## 5. The grammar

| you write | meaning |
|---|---|
| `up(f)`, `down(f)` | start a skill scored by `f`; bigger (or smaller) is better |
| `\| f` | add an option named after the function |
| `\| ("name", f)` | add an option with its own name |
| `\| ("name", f, a, b)` | the same, with `f`'s first arguments preset to `a, b` |
| `\| best(...)` | this option is the skill's default |
| `\| ceiling(...)` | this option reads every label: show it, never choose it |
| `labeller >> learner` | one sentence: label these rows, then learn this model |

Labellers: `every`, `nobody`, `labels(acquirer)`.
Acquirers: `centroid`, `bayesian`, `rand`.
Learners: `truth`, `seen`, `tree`, `near(k, kernel)`, `average`,
`shallow(frac)`, `rand`.

## 6. Under the hood: what the slots are made of

Each slot is a standard operation on a bag of rows:

| slot | operator | in treatmint |
|---|---|---|
| label | **select**: choose the rows whose y you may read | `clone(t, rows)`, `halves`, `seek` |
| model | **fold**: reduce rows to a summary | `adds`, `Num`, `Sym`, `Tree` |
| score | **map**: row to number, using the summary | `Y`, `distx`, `likes`, `leaf` |
| pick | **sort**, then **take** | `sorted(...)[:10]`, `min` |
| measure | **fold** again | `mean(map(win, ...))` |

The summaries are what make this cheap. `Num` and `Sym` can absorb a
value (`add`), merge with another summary (`fold`), and undo either. A
table is one summary per column. A tree is select and fold applied over
and over: cut the rows, summarize each side, repeat.

You rarely need this level. Its use is to explain why the slots can
share parts: a learner is any fold, a scorer is any map.

## 7. Three levels, three readers

| level | vocabulary | who it's for |
|---|---|---|
| asks | "Find the best car, test-driving very few" | people with the problem |
| slots | label, model, score, pick, shown as SQL | people choosing methods |
| operators | select, fold, map, sort, take | implementers |

`cars.py`, `dbms.py` and `projects.py` speak the first level: each maps
a skill to an ask in its domain. `skills.py` speaks the second. `core.py`
and `tree.py` speak the third.

## 8. What does not fit

- **`labels(...)` is a loop, not one pass.** It labels a row, refits,
  and repeats until the budget is spent.
- **`flow` is a scan.** It keeps a running summary over a stream and
  must stop at the first row that passes a test.
- **`fix` maps rows to rows**, not rows to numbers.
- **`certify` compares two summaries** and answers yes or no.
- **`blame`, `flow`, `certify`, `fix` and `race` still have their own
  option shapes.** Their options (rules, stopping tests, statistical
  tests, treatments, optimizers) are different kinds of thing, and are
  not yet written as `label >> model` sentences.

## 9. Try it

```sh
./skills_eg.py --tests        # list every race and check
./skills_eg.py --remember     # race remember's options on three data sets
./cars.py --asks              # each ask, its skill's best option, its score
./skills_eg.py -h             # options, such as --budget 30
```
