# treatmint, in JavaScript

A port of treatmint's Python to Node: same methods, same tests, no
dependencies (two `require`s: Node's own `fs`, and our own files).
For how the code is written, see [CONTRIBUTE.md](CONTRIBUTE.md).

```sh
node plan.js --all      # every test in one file
node plan.js --treat    # one test
node tree.js --tree     # the tree, printed
```

| file      | what                                               |
|-----------|----------------------------------------------------|
| `core.js` | tables, summaries, distances, stats, reporting, cli |
| `plan.js` | active search (`seek`) and treatment learning (`treat`) |
| `knn.js`  | k-nearest neighbours, with kernels                 |
| `bayes.js`| Naive Bayes                                        |
| `tree.js` | classification and regression trees                |
| `opt.js`  | optimizers: simulated annealing, local search, DE  |

## Size

Code lines and characters, with comments and blank lines removed.

| module | py lines | py chars | js lines | js chars |
|--------|---------:|---------:|---------:|---------:|
| core   |      248 |   10,347 |      279 |   10,617 |
| plan   |      126 |    5,331 |      134 |    5,264 |
| knn    |       48 |    2,469 |       57 |    2,638 |
| bayes  |       44 |    1,912 |       62 |    2,324 |
| tree   |      118 |    5,232 |      144 |    5,755 |
| opt    |      123 |    5,192 |      131 |    5,460 |
| **total** | **707** | **30,483** | **807** | **32,058** |

JavaScript costs **14% more lines** and **5% more characters**. The
difference is four Python features with no JavaScript equivalent:

- `match`/`case`, used 15 times, mostly to dispatch on whether a
  summary is a Num, a Sym, a table or a set of columns. In JS that
  is an `if` ladder, and the objects need a tag (`it:"tbl"`) so that
  a symbolic column holding the value `"rows"` is not mistaken for a
  table.
- Generators (`yield`, 17 times). `cuts` yields candidate cuts as it
  finds them; the optimizers yield every step. The ports build
  arrays, and the optimizers return only their final answer --- a
  change of interface to work around a missing feature.
- Tuple unpacking: `(na,ma,va),(nb,mb,vb) = a,b` names six things in
  one line. JS says `a[0]`, `a[1]`, `a[2]`.
- Comprehensions (44), f-strings (29), keyword defaults.

So the Python reads better. The JavaScript, though, uses far less of
its language: no `class`, no `this`, no `new` (except `new Error`),
no `async`, no generators, no prototypes. Eleven constructs in all.
The Python uses more of Python than the JS uses of JS.

## Speed

Wall clock for `--all`, each file's whole test suite, on one laptop.

| module | cpython | pypy3 | node |
|--------|--------:|------:|-----:|
| plan   |    1.57 |  0.84 | **0.19** |
| knn    |   49.25 | 12.03 | **5.67** |
| bayes  |   16.40 |  3.62 | **3.06** |
| tree   |   24.51 | 10.70 | **9.45** |
| opt    |   47.43 |  8.01 | **4.79** |
| **total** | **139.2** | **35.2** | **23.2** |

Node is **6.0 times faster than CPython** and **1.5 times faster
than PyPy**. PyPy closes the gap on the longer runs (`tree`: 10.7
against 9.5), where its JIT has time to warm up; on short runs its
warm-up is pure cost.

JavaScript has no PyPy, because it does not need one: V8 is already
a JIT. The alternatives trade speed for size (QuickJS, an
interpreter, is far slower) or swap one JIT for another (Bun uses
JavaScriptCore; Deno uses V8, like Node).

## What the port cost, and what it taught

Three traps, each found by measuring, each now in CONTRIBUTE.md:

1. **Sorting.** Python's `sorted(key=f)` calls `f` once per item; a
   JavaScript comparator calls it twice per comparison. In `seek`
   the key is a distance over a 256-row pool, so the naive port did
   about 16 times the work: `plan --all` took 5.99 seconds until one
   helper fixed every sort in the codebase at once. It now takes
   0.19.
2. **`sorted` on arrays.** JavaScript's `<` turns an array into a
   string before comparing, so sorting `[distance, row]` pairs puts
   10 before 9 --- wrong answers, quietly, and slower too.
3. **Printing.** a2ps's JavaScript style sheet is older than regex
   literals: a quote mark inside `/.../` opens a string it never
   closes, and the rest of the listing prints in one colour.

Every ported function was checked against Python on identical
inputs. `cliffs`, `ks`, `same`, `fold` (adding, subtracting, and the
Sym case), `auc`, `abcd` and `xval` agree to six decimal places.
Results that depend on random numbers differ, because the two
runtimes use different generators (Python's Mersenne Twister, ours
Park-Miller) --- the methods agree, the draws do not.
