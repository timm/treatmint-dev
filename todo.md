# todo

## BQL: bingo query language (idea, no code yet)

Everything treatmint does is a query over rows whose columns have been
cut into bins ("bingo" = a row matches on its bins). So the learners
might be written as a few SQL-like verbs rather than as Python. This
note records the idea; nothing here is implemented.

### Verbs

| verb               | does                                          | today, in Python                 |
|--------------------|-----------------------------------------------|----------------------------------|
| `SELECT ... FROM`  | choose rows                                   | list comprehensions              |
| `PROJECT`          | choose columns                                | `cols.x`, column draws in `nn.py`|
| `SPLIT AT`         | rows -> train, test                           | `halves`, `xval`                 |
| `SORT BY ... FIRST n` | order rows, keep the top n                 | `sorted(...)[:n]`, `nearest`     |
| `SUMMARIZE BY`     | one summary (Num, Sym) per group              | `adds`, `mid`, `div`             |
| `INDEX ON ... UNTIL` | recursive split of rows by distance to a pole | `grow` in `nn.py`              |
| `SOME n OF (...)`  | run a query n times on different views; combine | the 30 voters in `nn.py`       |
| `LABEL`            | pay for a row's y values                      | `label` inside `seek`            |
| `UPDATE ... SET`   | rewrite a row                                 | `plan`                           |
| `EXPLAIN`          | which (column, bin) separates best from rest  | `contrasts`, `rules`             |

Earlier names for the same things, kept for the record:
test/train creation = "project"; pick n at random = "randomProject";
acquire = "focusedProject"; find nearest = "sort".

### One and some

The same query answers with one view or with some views:

- **one**: nearest row answers. Plain 1nn. Enough when labels are few
  (optimization, ~50 labels, no index needed).
- **some**: thirty views, each with its own columns, its own half of
  the rows and its own index; answers averaged. Needed when labels are
  many (classification, regression).

`one` needs no keyword: it is the bare query. `some` is that query
wrapped in `SOME n OF`. (SQL already has `SOME`, a rarely used synonym
of `ANY`; ours means something else.)

### Is EXPLAIN a new verb?

No. It is sugar for `SUMMARIZE BY` bin, over best and over rest, then
`SORT BY` the difference. Treatment learning adds no new operator, only
a new use of the old ones. Likewise `LABEL` is `SELECT` with a cost.

### The tasks, on auto93

(`Clndrs, Volume, HpX, Model, origin, Lbs-, Acc+, Mpg+`; 398 rows.)

    -- one: guess a row's y from its nearest labelled row
    SELECT y FROM lab SORT BY distx(row) FIRST 1

    -- some: thirty views, each answers, combine
    SOME 30 OF (
      SELECT y FROM train
      PROJECT sqrt(|x|) BY score        -- columns drawn by their score
      INDEX ON distx(pole) UNTIL 16     -- recursive median split
      SORT BY distx(row) FIRST 1 )

    -- optimize: label 45 rows, then pick the best of the rest
    SPLIT auto93 AT 50% INTO train, test
    LABEL 4 FROM train AT RANDOM INTO lab
    REPEAT UNTIL count(lab) = 45:
      SPLIT lab AT sqrt(n) BY disty INTO best, rest
      LABEL 1 FROM train
        SORT BY distx(mid(rest)) - distx(mid(best)) FIRST 1 INTO lab
    LABEL 5 FROM test SORT BY (one) FIRST 5
    SELECT * SORT BY disty FIRST 1

    -- plan: what to change
    SPLIT lab AT sqrt(n) BY disty INTO best, rest
    EXPLAIN best VERSUS rest            -- = SUMMARIZE BY bin, SORT BY gain
    UPDATE row SET (column = bin) FROM FIRST k rules

### Why bother

- One page says what every file does. If a learner cannot be written
  in these verbs, it is probably doing too much.
- The optimizer, the planner and the 30-voter learner turn out to be
  the same few steps: split labelled rows into best and rest; near
  best is good (optimize); bins commoner in best are advice (plan);
  nearest row answers (nn).
- It maps onto the files: `core.py` = bins and summaries;
  `nn.py` = SORT / INDEX / SOME; `optimize.py` = LABEL;
  `plan.py` = EXPLAIN / UPDATE; `rivals.py` = what we race.

### Open questions

- Is `INDEX` a verb, or only a speed hint for `SORT BY ... FIRST`?
  (Measured in balsa-dev: without it the answer is the same and the
  run is 14 to 71 times slower. So: a hint.)
- Does `SOME` help the optimizer? Untested. With ~50 labels there may
  be too little to diversify.
- Classification and regression currently use different leaf rules
  (class shares in a leaf of 4; nearest row in a leaf of 16). One rule
  would make `SOME` one thing rather than two.
- An interpreter: is it worth writing, or is the language only a way
  of thinking and of documenting?
