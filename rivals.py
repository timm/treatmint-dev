#!/usr/bin/env -S python3 -B
# vim: set et ts=2 sw=2 sts=2 cc=75 :
"""
rivals.py : optimizers ours must beat, each minimizing an oracle: sa, ls, de
(c) 2026 Tim Menzies <timm@ieee.org>, MIT license

Options:
  evals=1000       oracle calls per optimizer run
  known=50         labelled rows behind the oracle
"""
from core import *
from random import random as rand, sample as any, choice as one

the = settings(__doc__)

def pick(col, v=None):
  "A value like col's: Sym by frequency; Num near v, within mean +- 3sd."
  if type(col) is dict:
    n = rand() * sum(col.values())
    for k,c in col.items():
      if (n := n - c) <= 0: return k
    return k
  mu = mid(col) if v in (None, "?") else v
  u3 = rand() + rand() + rand()  # ~normal
  return wrap(col, mu + div(col)*2*(u3 - 1.5))

def wrap(col, v):
  "Num v, wrapped into mean +- 3 sd."
  lo, hi = mid(col) - 3*div(col), mid(col) + 3*div(col)
  return lo + (v - lo) % (hi - lo + 1e-32)

def picks(tbl, row, n=1):
  "Copy of row with n random x columns re-picked."
  new = row[:]
  for at in any(list(tbl.cols.x), min(n, len(tbl.cols.x))):
    new[at] = pick(tbl.cols.all[at], new[at])
  return new

def oneplus1(tbl, mutate, accept, oracle, restart=0):
  "Mutate, maybe accept, keep best, maybe restart; yield (evals,y,row)."
  h, best, best_e = 0, None, 1e32
  s, e, imp = one(tbl.rows)[:], 1e32, 0
  while h < the.evals:
    for sn in mutate(s):
      h += 1; en = oracle(sn)
      if accept(e, en, h): s, e = sn, en
      if en < best_e: best, best_e, imp = sn[:], en, h
      yield h, best_e, best
      if restart and h - imp > restart:
        s, e, imp = one(tbl.rows)[:], 1e32, h
        break

def sa(tbl, oracle, restart=0, m=0.5):
  "Simulated annealing: re-pick m x cols; accept worse ever less often."
  n = max(1, int(m * len(tbl.cols.x)))
  def accept(e, en, h):
    return en < e or rand() < math.exp(
      min(0, (e - en) / (1 - h/the.evals + 1e-32)))
  return oneplus1(tbl, lambda s: [picks(tbl, s, n)], accept, oracle,
                  restart)

def ls(tbl, oracle, restart=100, p=0.5, tries=20):
  "Local search: re-pick one column, sometimes sweeping it; greedy."
  def mutate(s):
    at = one(list(tbl.cols.x))
    for _ in range(tries if rand() < p else 1):
      s = s[:]; s[at] = pick(tbl.cols.all[at], s[at]); yield s
  return oneplus1(tbl, mutate, lambda e, en, h: en < e, oracle, restart)

def interpolate(col, a, b, c, f):
  "Num: a + f*(b - c), wrapped like pick. Sym: one of a,b,c."
  if "?" in (a, b, c): return a
  if type(col) is dict: return one((a, b, c))
  return wrap(col, a + f*(b - c))

def de(tbl, oracle, np=20, f=0.5, cr=0.9):
  "Differential evolution (rand/1/bin); keep trial if no worse."
  pop = [r[:] for r in any(tbl.rows, min(np, len(tbl.rows)))]
  es  = [oracle(r) for r in pop]; h = len(pop)
  xs  = list(tbl.cols.x)
  while h < the.evals:
    for i,x in enumerate(pop):
      a, b, c = any([p for j,p in enumerate(pop) if j != i], 3)
      new, keep = x[:], one(xs)
      for at in xs:
        if at == keep or rand() <= cr:
          new[at] = interpolate(tbl.cols.all[at], a[at], b[at], c[at], f)
      h += 1; e = oracle(new)
      if e <= es[i]: pop[i], es[i] = new, e
      j = min(range(len(pop)), key=lambda j: es[j])
      yield h, es[j], pop[j]
      if h >= the.evals: break

def last(gen):
  "Run an optimizer to the end: its (best score, best row)."
  for _, e, best in gen: pass
  return e, best

def oracle(known):
  "Score a row by copying the y's of its nearest known row."
  def f(row):
    near = min(known.rows, key=lambda r: distx(known, row, r))
    for at in known.cols.y: row[at] = near[at]
    return disty(known, row)
  return f

# -------------------------------------------------------------------
def test_pick():
  "pick: Num picks stay within mean +- 3 sd; Sym by frequency."
  num, sym = adds(range(100)), adds("aaab", Sym())
  ns = [pick(num, 50) for _ in range(500)]
  ss = [pick(sym) for _ in range(500)]
  print(round(mean(ns),1), ss.count("a")/500)
  assert all(mid(num) - 3*div(num) <= n <= mid(num) + 3*div(num)
             for n in ns)
  assert abs(mean(ns) - 50) < 5 and .65 < ss.count("a")/500 < .85

def test_opt():
  "Each optimizer, on the oracle, beats the mean row it started near."
  t = data(); rs = shuffle(t.rows)
  known = clone(t, rs[:the.known]); f = oracle(known)
  mu = mean(f(r[:]) for r in known.rows)
  for name,run in [("sa", sa), ("ls", ls), ("de", de)]:
    e, best = last(run(clone(t, rs[the.known:]), f))
    print(f"{name} {e:.3f} (mean {mu:.3f})")
    assert e < mu

OPT6 = ["misc/auto93", "config/SS-A", "config/SS-M", "process/pom3a",
        "config/Apache_AllMeasurements", "process/nasa93dem"]

def test_opts():
  "Race sa, sa+restarts, ls, de, rand on 6 data, 10 repeats (smaller)."
  def one(t):
    for _ in range(10):
      rs = shuffle(t.rows); f = oracle(clone(t, rs[:the.known]))
      rest = clone(t, rs[the.known:])
      yield "rand", min(f(r[:]) for r in rest.rows[:the.evals])
      for name, run in [("sa", sa), ("sa100", lambda t,f: sa(t,f,100)),
                        ("ls", ls), ("de", de)]:
        yield name, last(run(rest, f))[0]
  wins = rank(one, csvs(OPT6, "optimize"), more=False,
              f=lambda x: f"{100*x:.0f}")
  assert sum(wins.values()) >= 100        # every set has a 1st

if __name__ == "__main__": cli(sys.argv[1:], globals())
