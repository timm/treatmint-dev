# Contributing: JavaScript conventions

This is awk written in JavaScript. Every rule below serves one goal:
a function should be small enough to read in one glance.

No mainstream JS style guide fits (Standard, Airbnb, Google and
Prettier all put `}` on its own line, and none of them count lines),
so we have our own.

## Shape

- Node only. No npm, no bundler, no framework, no dependencies.
- One file per topic. `core.js` is the style reference; when this
  file and that code disagree, fix one of them.
- Two-space indent, 75 columns.
- `"use strict"` is implied by modules; we do not write it.

## The rules that matter

- **A closing brace never gets a line of its own.** Join it to the
  last statement: `return i }`. Nested ends pile up: `... } } }`.
- **No `class`, no `this`, no `new`, no `=>` chains.** Plain
  `function f(a,b) { ... }` declarations hoist, so they can be read
  in whatever order explains them best.
- **No destructuring, spread, optional chaining, or `async`** --
  except to pull names in at the top of a file: `let {abs, min, max}
  = Math` and the `require` line. Importing is the one place where
  it names things instead of hiding them.
- **Say `abs`, not `Math.abs`.** Import the maths once, at the top.
- Arrow functions only where a function is a *value*: a comparator,
  a key, a callback. One line, no braces: `sort(xs, r => r.n)`.
- **Dirty bits live in helpers**, never in the open. See the Helpers
  section of `core.js`: `isNum`, `isTbl`, `isCols`, `at`, `sort`,
  `sum`, `keys`, `last`, `least`, `most`, `up`. `Array.isArray(i)`
  says nothing; `isNum(i)` says what the test is for.
  A function that calls them reads like pseudocode.
- **Always sort with `sort(xs,f)`, never with `.sort(compare)`.**
  Python's `sorted(key=f)` calls `f` once per item; a JavaScript
  comparator calls it twice per comparison. Our `sort` keeps
  Python's behaviour. Getting this wrong made one test 35 times
  slower, and it looked like a language difference, not a bug.
- **`sorted(xs)` is for numbers and strings only.** JavaScript's `<`
  turns an array into a string before comparing it, so sorting pairs
  puts 10 before 9. Sort the items, with a key: `sort(xs, f)`.
- `let` for everything: two characters shorter, and one less rule
  to think about. (`const` would only repeat what the next three
  lines already show.)
- One `let` line after the header for the function's scratch, as in
  `let out = []`.

## Printing

`make jspdf` runs a2ps, whose JavaScript style sheet is older than
regex literals: a quote mark inside `/.../ ` opens a string it never
closes, and the rest of the file prints as one colour. Write those
characters as `\x22` and `\x27` instead. (Quotes inside `//`
comments are fine.)

## Names are the type hints

| name          | holds                                      |
|---------------|--------------------------------------------|
| `i`           | self: the thing a function updates         |
| `col`         | a Num (an array) or a Sym (an object)      |
| `t`, `tbl`    | a table                                    |
| `row`, `rows` | one csv row, a list of them                |
| `at`          | a column number                            |
| `v`, `x`      | one value                                  |
| `s`           | a string                                   |
| `n`           | a count                                    |
| `f`, `fn`     | a function                                 |
| `out`         | what the function returns                  |
| `d`           | a plain object used as a dictionary        |

## Data

- A **Num** is `[n, mu, m2]`, a plain array. A **Sym** is a plain
  object, value to count. `Array.isArray` tells them apart, which is
  why Nums are arrays and nothing else is.
- Objects that are not Syms carry a tag: `{it:"tbl"}`, `{it:"cols"}`.
  Without it, a symbolic column holding the value `"rows"` would be
  mistaken for a table.
- `"?"` is unknown, in every column, everywhere.

## Randomness

Park-Miller (`rand`, `srand`), never `Math.random`: one seed gives
one answer, in every runtime, and a run can be replayed.

## Tests

- Tests live in an `eg` object, registered in the order the code is
  explained: `eg.treat = function() { ... }`.
- Each test: one assert, one short print saying what was checked.
- `node plan.js --all` runs them and exits non-zero on any failure.
