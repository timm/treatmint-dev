#!/usr/bin/env -S python3 -B
# vim: set et ts=2 sw=2 sts=2 cc=75 :
"""
core_eg.py : treatmint's tests for core.py (each asserts something)
(c) 2026 Tim Menzies <timm@ieee.org>, MIT license
"""
from core import *

def close(a, b, eps=1e-6): return abs(a - b) < eps

def test_the():
  "the: options parsed from docstrings, with types (p is an int)."
  print(the); assert type(the.p) is int and the.file

def test_csv():
  "csv: every row as wide as the header."
  rows = list(csv(the.file)); n = len(rows[0])
  print(len(rows)-1, "rows;", "header", rows[0])
  assert len(rows) > 1 and all(len(r) == n for r in rows)

def test_num():
  "Num: mid and div match a hand-computed mean and sd."
  xs  = [random.gauss(10, 2) for _ in range(1000)]
  num = adds(xs); mu = sum(xs)/len(xs)
  sd  = (sum((x-mu)**2 for x in xs)/(len(xs)-1))**.5
  print(f"mid {mid(num):.3f} div {div(num):.3f}")
  assert close(mid(num), mu) and close(div(num), sd)

def test_sub():
  "sub undoes add, for Num, Sym and tables; nothing goes negative."
  xs = [random.gauss(10, 2) for _ in range(100)]; num = adds(xs)
  for x in xs[50:]: num = sub(num, x)
  want = adds(xs[:50])
  assert close(mid(num), mid(want)) and close(div(num), div(want))
  for x in xs[:50]: num = sub(num, x)
  assert num == (0,0,0) and sub(num, 1) == (0,0,0)
  sym = adds("aabbbc", Sym())
  for x in "bcc": sub(sym, x)
  print(sym); assert sym == dict(a=2, b=2)
  t = data(); n = len(t.rows); all0 = mid(t)
  half = t.rows[n//2:]
  for r in half: sub(t, r)
  want = clone(t, t.rows)
  assert len(t.rows) == n//2
  assert all(close(a, b) for a,b in zip(mid(t), mid(want))
             if type(a) is float)
  for r in half: add(t, r)
  assert all(close(a, b) for a,b in zip(mid(t), all0)
             if type(a) is float)

def test_sym():
  "Sym: mode is mid; entropy of aabb is 1."
  sym = adds("aabbbc", Sym())
  print(sym, mid(sym), round(div(sym),3))
  assert mid(sym) == "b" and close(div(adds("aabb", Sym())), 1)

def test_fold():
  "Adding two halves = adding all; taking a half from all = the other."
  for xs,mk in [([random.random() for _ in range(100)], Num),
                (random.choices("abcd", k=100), Sym)]:
    a, b, ab = adds(xs[:30], mk()), adds(xs[30:], mk()), adds(xs, mk())
    for x,y in [(fold(a,b), ab), (fold(ab,b,-1), a)]:
      if mk is Sym: assert x == y
      else: assert all(close(u,v) for u,v in zip(x,y))
  print("ok")

def test_norm():
  "norm: 0..1, and keeps order."
  num = adds(range(100)); vs = [norm(num, x) for x in range(100)]
  print(round(vs[0],3), round(vs[50],3), round(vs[-1],3))
  assert all(0 <= v <= 1 for v in vs) and vs == sorted(vs)

def test_clone():
  "clone: same columns, rows and means as the original."
  t = data(); c = clone(t, t.rows)
  assert c.cols.names == t.cols.names and len(c.rows) == len(t.rows)
  assert all(close(a,b) for a,b in zip(mid(c), mid(t))
             if type(a) is float)
  print("ok")

def test_shuffle():
  "shuffle: a permuted copy; the original is untouched."
  xs = list(range(20)); ys = shuffle(xs)
  print(ys)
  assert xs == list(range(20)) and sorted(ys) == xs

def test_halves():
  "halves: a table and rows that split all rows, no overlap."
  t = data(); a, b = halves(t)               # a table, then rows
  print(len(a.rows), len(b))
  assert len(a.rows) + len(b) == len(t.rows)
  assert not set(map(id, a.rows)) & set(map(id, b))

def test_disty():
  "disty: every row's distance to heaven is in 0..1."
  t = data(); y = lambda r: disty(t,r); rs = sorted(t.rows, key=y)
  print("score", *t.cols.names, sep="\t")
  showends(rs, lambda r: [round(y(r),2)])
  assert all(0 <= y(r) <= 1 for r in t.rows)

def test_distx():
  "Metric: d(a,a)=0, symmetric, in [0,1], triangle inequality (no '?')."
  t  = data(); d = lambda a,b: distx(t,a,b)
  rs = [r for r in t.rows if "?" not in r]
  for _ in range(1000):
    a, b, c = random.sample(rs, 3)
    assert d(a,a) == 0 and close(d(a,b), d(b,a)) and 0 <= d(a,b) <= 1
    assert d(a,c) <= d(a,b) + d(b,c) + 1e-9
  print("1000 triples ok")

def test_stats():
  "Same: two samples of one distribution. Not same: shifted by 1 sd."
  xs = [random.gauss(10, 1) for _ in range(200)]
  ys = [random.gauss(10, 1) for _ in range(200)]
  zs = [random.gauss(11, 1) for _ in range(200)]
  xs, ys, zs = sorted(xs), sorted(ys), sorted(zs)   # cliffs, ks need it
  print(f"cliffs {cliffs(xs,ys):.2f} {cliffs(xs,zs):.2f}",
        f"ks {ks(xs,ys):.2f} {ks(xs,zs):.2f}")
  assert same(xs, ys) and not same(xs, zs) and cliffs(xs, xs) == 0
  assert same(xs, [x + .005 for x in zs], eps=2)   # close enough: same

def test_abcd():
  "abcd: tp fn fp tn, pd pf acc on a hand-made confusion matrix."
  pairs = [("y","y")]*6 + [("n","y")]*2 + [("y","n")]*1 + [("n","n")]*11
  r = abcd(pairs)["y"]                     # (got, want)
  print(r)
  assert (r.tp, r.fn, r.fp, r.tn) == (6, 2, 1, 11)
  assert close(r.pd, .75) and close(r.pf, 1/12) and close(r.acc, .85)
  assert close(r.prec, 6/7) and close(abcd(pairs)["n"].pd, 11/12)

def test_auc():
  "auc: 0.5 for no points, 1 for a perfect point."
  print(auc([]), auc([(0,1)]), auc([(.2,.6)]))
  assert auc([]) == .5 and auc([(0,1)]) == 1 and close(auc([(.2,.6)]), .7)

def test_xval():
  "xval: 25 folds; each train+test is all rows."
  rows = list(range(10)); folds = list(xval(rows))
  print(len(folds), folds[0])
  assert len(folds) == 25
  for train,test in folds: assert sorted(train + test) == rows

def test_report():
  "report on made-up numbers: fast = fast2 > slow (bigger is better)."
  def each():                              # yield (data, {rx: nums})
    for data in ["d1", "d2", "d3"]:
      yield data, {"slow":  [random.gauss(5, 1)  for _ in range(20)],
                   "fast":  [random.gauss(10, 1) for _ in range(20)],
                   "fast2": [random.gauss(10, 1) for _ in range(20)]}
  wins = report(each)                      # % of data where rx was 1st
  assert wins["slow"] == 0 and max(wins.values()) == 100

def test_rank():
  "rank: one(x) yields (rx, score)s; here x is a mean to sample around."
  def one(mu):
    for _ in range(20):
      yield "slow", random.gauss(mu, 1)
      yield "fast", random.gauss(mu + 5, 1)
  wins = rank(one, [("d1", 5), ("d2", 10)])
  assert wins == {"slow": 0, "fast": 100}

if __name__ == "__main__": cli(sys.argv[1:], globals())
