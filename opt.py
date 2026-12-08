#!/usr/bin/env -S python3 -B
# vim: set et ts=2 sw=2 sts=2 cc=75 :
"opt.py: optimizers that minimize an oracle over rows. Simulated"
"annealing and local search are one (1+1) loop wearing two hats (from"
"EZR, Menzies et al. 2026); de is classic differential evolution."
from core import *

the.evals = 1000                # oracle calls per optimizer run
the.known = 50                  # labelled rows behind the oracle

def pick(col, v=None):
  "A value like col's. Sym: by frequency. Num: near v (else the mean),"
  "wrapped into mean +- 3 sd."
  if type(col) is dict:
    n = random.random() * sum(col.values())
    for k,c in col.items():
      if (n := n - c) <= 0: return k
    return k
  mu = mid(col) if v in (None, "?") else v
  u3 = random.random() + random.random() + random.random()  # ~normal
  return wrap(col, mu + div(col)*2*(u3 - 1.5))

def wrap(col, v):
  "Num v, wrapped into mean +- 3 sd."
  lo, hi = mid(col) - 3*div(col), mid(col) + 3*div(col)
  return lo + (v - lo) % (hi - lo + 1e-32)

def picks(tbl, row, n=1):
  "Copy of row with n random x columns re-picked."
  new = row[:]
  for at in random.sample(list(tbl.cols.x), min(n, len(tbl.cols.x))):
    new[at] = pick(tbl.cols.all[at], new[at])
  return new

def oneplus1(tbl, mutate, accept, oracle, restart=0):
  "Mutate s; maybe accept; remember the best; maybe restart. Yields"
  "(evals, best score, best row) after every oracle call."
  h, best, best_e = 0, None, 1e32
  s, e, imp = random.choice(tbl.rows)[:], 1e32, 0
  while h < the.evals:
    for sn in mutate(s):
      h += 1; en = oracle(sn)
      if accept(e, en, h): s, e = sn, en
      if en < best_e: best, best_e, imp = sn[:], en, h
      yield h, best_e, best
      if restart and h - imp > restart:
        s, e, imp = random.choice(tbl.rows)[:], 1e32, h
        break

def sa(tbl, oracle, restart=0, m=0.5):
  "Simulated annealing: re-pick m of the x columns; accept worse with"
  "a chance that cools as evals run out."
  n = max(1, int(m * len(tbl.cols.x)))
  def accept(e, en, h):
    return en < e or random.random() < math.exp(
      min(0, (e - en) / (1 - h/the.evals + 1e-32)))
  return oneplus1(tbl, lambda s: [picks(tbl, s, n)], accept, oracle,
                  restart)

def ls(tbl, oracle, restart=100, p=0.5, tries=20):
  "Local search: re-pick one column, sometimes sweeping it; greedy."
  def mutate(s):
    at = random.choice(list(tbl.cols.x))
    for _ in range(tries if random.random() < p else 1):
      s = s[:]; s[at] = pick(tbl.cols.all[at], s[at]); yield s
  return oneplus1(tbl, mutate, lambda e, en, h: en < e, oracle, restart)

def de(tbl, oracle, np=20, f=0.5, cr=0.9):
  "Differential evolution (rand/1/bin). Num: a + f*(b - c), wrapped like"
  "pick. Sym: one of a,b,c. Keep the trial if no worse. Same yields."
  pop = [r[:] for r in random.sample(tbl.rows, min(np, len(tbl.rows)))]
  es  = [oracle(r) for r in pop]; h = len(pop)
  xs  = list(tbl.cols.x)
  while h < the.evals:
    for i,x in enumerate(pop):
      a, b, c = random.sample([p for j,p in enumerate(pop) if j != i], 3)
      new, keep = x[:], random.choice(xs)
      for at in xs:
        if at != keep and random.random() > cr: continue
        col, va, vb, vc = tbl.cols.all[at], a[at], b[at], c[at]
        if "?" in (va, vb, vc): new[at] = va
        elif type(col) is dict: new[at] = random.choice((va, vb, vc))
        else: new[at] = wrap(col, va + f*(vb - vc))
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

if __name__ == "__main__": cli(sys.argv[1:], globals())
