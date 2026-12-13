#!/usr/bin/env -S python3 -B
import re, sys, random, os, math
from math import sqrt, ceil
from bisect import bisect_right
from types import SimpleNamespace as o

the = o(seed=1234567891, p=2, bins=5, start=4, budget=45, pool=256,
        check=5, voters=30, cuts=16, cap=200, rcap=1000,
        file="~/gits/moot/optimize/misc/auto93.csv")

def coerce(s):
  for f in [int, float]:
    try: return f(s)
    except ValueError: pass
  return s.strip()

def csv(f):
  with open(os.path.expanduser(f), encoding="utf-8") as fp:
    for line in fp:
      line = re.sub(r'([\n\t\r"\' ]|#.*)', '', line)
      if line: yield [coerce(x) for x in line.split(",")]

def mean(xs): xs = list(xs); return sum(xs) / len(xs)
def shuffle(xs): xs = xs[:]; random.shuffle(xs); return xs

Num, Sym = (lambda: (0, 0, 0)), dict

def add(i, v):
  if v == "?": return i
  if type(i) is tuple:
    n, mu, m2 = i; n += 1; d = v - mu; mu += d / n
    return n, mu, m2 + d * (v - mu)
  if type(i) is dict: i[v] = i.get(v, 0) + 1; return i
  i.rows += [v]
  i.cols.all = [add(c, x) for c, x in zip(i.cols.all, v)]
  return i

def adds(xs, i=None):
  i = Num() if i is None else i
  for x in xs: i = add(i, x)
  return i

def mid(i):
  if type(i) is tuple: return i[1]
  if type(i) is dict: return max(i, key=i.get) if i else "?"
  return [mid(c) for c in i.cols.all]

def div(i):
  if type(i) is tuple: return 0 if i[0] < 2 else (i[2] / (i[0] - 1)) ** .5
  N = sum(i.values())
  return sum(n / N * math.log2(N / n) for n in i.values() if n > 0)

def Tbl(src):
  src = iter(src); names = next(src)
  i = o(rows=[], cols=o(names=names, all=[], x=[], y={}, klass=None))
  for at, s in enumerate(names):
    i.cols.all += [Num() if s[0].isupper() else Sym()]
    if s[-1] not in "+-!X": i.cols.x += [at]
    if s[-1] in "+-": i.cols.y[at] = s[-1] != "-"
    if s[-1] == "!": i.cols.klass = at
  for row in src: add(i, row)
  return i

def data(f=None): return Tbl(csv(f or the.file))
def clone(tbl, rows=[]): return Tbl([tbl.cols.names] + rows)

def halves(tbl):
  rows = shuffle(tbl.rows); n = len(rows) // 2
  return rows[:n], rows[n:]

def capped(rows, n, key=lambda r: 0):
  seen, out = {}, []
  for r in shuffle(rows):
    k = key(r); seen[k] = seen.get(k, 0) + 1
    if seen[k] <= n: out += [r]
  return out

def norm(num, v):
  if v == "?": return v
  z = (v - mid(num)) / (div(num) + 1e-32)
  return 1 / (1 + math.exp(-1.7 * max(-3, min(3, z))))

def minkowski(xs):
  n, d = 0, 0
  for x in xs: n += 1; d += x ** the.p
  return (d / n) ** (1 / the.p)

def disty(tbl, row):
  return minkowski(abs(norm(tbl.cols.all[at], row[at]) - goal)
                   for at, goal in tbl.cols.y.items())

def distx(tbl, r1, r2):
  return minkowski(dist1(tbl.cols.all[at], r1[at], r2[at])
                   for at in tbl.cols.x)

def dist1(col, a, b):
  if a == b == "?": return 1
  if type(col) is dict: return a != b
  a, b = norm(col, a), norm(col, b)
  a = a if a != "?" else (0 if b > .5 else 1)
  b = b if b != "?" else (0 if a > .5 else 1)
  return abs(a - b)

def borders(col, xs, n):
  xs = sorted(x for x in xs if x != "?") if type(col) is tuple else []
  return xs[::max(1, len(xs) // n)]

def bin(bs, x):
  if x == "?" or not bs: return x
  return bs[max(0, bisect_right(bs, x) - 1)]

def win(tbl):
  ys = [disty(tbl, r) for r in tbl.rows]; lo, mu = min(ys), mean(ys)
  return lambda r: round(100 * (1 - (disty(tbl, r) - lo) / (mu - lo + 1e-32)))

def nearest(lab):
  return lambda r: disty(lab, min(lab.rows, key=lambda s: distx(lab, r, s)))

def binned(tbl, rows):
  cut = {at: borders(tbl.cols.all[at], [r[at] for r in rows], the.cuts)
         for at in tbl.cols.x}
  z = {at: 1 / max(1, len(b) - 1) if b else 0 for at, b in cut.items()}
  return z, lambda r: {at: max(0, bisect_right(b, r[at]) - 1)
                           if b and r[at] != "?" else r[at]
                       for at, b in cut.items()}

def distance(cols):
  def dist(u, v):
    d = 0
    for at, z, w in cols:
      a, b = u[at], v[at]
      x = w if a == "?" or b == "?" else w * (abs(a - b) * z if z else a != b)
      d += x * x if x < 1 else 1
    return d
  return dist

def mutual(items, at):
  b, y, both = {}, {}, {}
  for u, k in items:
    for d, v in (b, u[at]), (y, k), (both, (u[at], k)): d[v] = d.get(v, 0) + 1
  return div(b) + div(y) - div(both)

def explained(items, at):
  g = {}
  for u, y in items: g[u[at]] = add(g.get(u[at], Num()), y)
  return max(0, 1 - sum(m2 for _, _, m2 in g.values())
                    / (adds(y for _, y in items)[2] + 1e-32))

def grow(items, dist, stop, leaf):
  pole = random.choice(items)[0]
  d = lambda it: dist(pole, it[0])
  items = sorted(items, key=d); cut = d(items[len(items) // 2])
  if len(items) <= stop or cut == d(items[0]): return leaf(items)
  return (pole, cut,
          grow([i for i in items if d(i) < cut], dist, stop, leaf),
          grow([i for i in items if d(i) >= cut], dist, stop, leaf))

def some(z, w, items, stop, leaf):
  def view():
    cols = sorted(z, key=lambda at: random.random() ** (1 / w[at]))
    dist = distance([(at, z[at], 1) for at in cols[-ceil(sqrt(len(z))):]])
    return dist, grow(random.sample(items, max(1, len(items) // 2)),
                      dist, stop, leaf)
  views = [view() for _ in range(the.voters)]
  def leaves(u):
    for dist, node in views:
      while type(node) is tuple:
        node = node[2] if dist(node[0], u) < node[1] else node[3]
      yield node
  return leaves

def classify(tbl, rows=None):
  at = tbl.cols.klass
  rows = capped([r for r in rows or tbl.rows if r[at] != "?"],
                the.cap, lambda r: r[at])
  z, bins = binned(tbl, rows)
  items = [(bins(r), r[at]) for r in rows]
  share = lambda its: {k: n / len(its)
                       for k, n in adds((y for _, y in its), Sym()).items()}
  leaves = some(z, {c: mutual(items, c) + 1e-3 for c in z}, items, 4, share)
  def guess(row):
    votes = {}
    for leaf in leaves(bins(row)):
      for k, v in leaf.items(): votes[k] = votes.get(k, 0) + v
    return max(votes, key=votes.get)
  return guess

def regress(tbl, y, rows=None):
  rows = capped(rows or tbl.rows, the.rcap)
  z, bins = binned(tbl, rows)
  items = [(bins(r), y(r)) for r in rows]
  w = {c: explained(items, c) + 1e-3 for c in z}; top = max(w.values())
  near = distance([(c, z[c], sqrt(w[c] / top)) for c in z])
  few = lambda its: random.sample(its, min(16, len(its)))
  leaves = some(z, w, items, 16, few)
  def guess(row):
    u = bins(row)
    return mean(min(leaf, key=lambda it: near(it[0], u))[1]
                for leaf in leaves(u))
  return guess

def centroid(lab, best, rest):
  b, r = mid(best), mid(rest)
  return lambda x: distx(lab, x, r) - distx(lab, x, b)

def seek(tbl, rows=None, acquire=centroid):
  rows = shuffle(rows or tbl.rows)
  lab, pool = rows[:the.start], rows[the.start:][:the.pool]
  def ranked():
    t = clone(tbl, lab); lab.sort(key=lambda r: disty(t, r)); return t
  while pool and len(lab) < the.budget:
    t = ranked(); n = int(sqrt(len(lab)))
    pool.sort(key=acquire(t, clone(tbl, lab[:n]), clone(tbl, lab[n:])))
    lab += [pool.pop()]
  ranked()
  return lab

def validate(tbl, model=nearest):
  train, test = halves(tbl)
  lab = clone(tbl, seek(tbl, train))
  top = sorted(test, key=model(lab))[:the.check]
  lab = clone(tbl, lab.rows + top)
  return min(top, key=lambda r: disty(lab, r))

def treat(tbl, lab=None):
  lab = lab or tbl.rows
  t = clone(tbl, lab); y = lambda r: disty(t, r)
  lab = sorted(lab, key=y); n = int(sqrt(len(lab)))
  best, rest = lab[:n], lab[n:]
  xbins = {at: borders(t.cols.all[at], [r[at] for r in lab], the.bins)
           for at in t.cols.x}
  W = {}
  for rows, others in [(best, rest), (rest, best)]:
    mu = mean(map(y, others))
    for r in rows:
      for at in xbins:
        if r[at] != "?":
          k = (at, bin(xbins[at], r[at]))
          W[k] = W.get(k, 0) + len(others) * (mu - y(r))
  rules = sorted(((s, at, v) for (at, v), s in W.items() if s > 0),
                 key=lambda rule: -rule[0])
  return rules, lambda row, k: plan(row, rules, xbins, k)

def plan(row, rules, xbins, k):
  new, done = row[:], set()
  for _, at, v in rules:
    if len(done) == k: break
    if at in done: continue
    done.add(at)
    if bin(xbins[at], new[at]) != v: new[at] = v
  return new

def test_the(): print(the)

def test_tbl():
  t = data()
  print(len(t.rows), "rows;", len(t.cols.x), "x;", len(t.cols.y), "y")
  print([x if type(x) is str else round(x, 2) for x in mid(t)])
  assert adds([1, 2, 3, 4, 5])[1] == 3 and abs(div(adds([1, 2, 3, 4, 5])) - 1.58) < .01
  assert mid(adds("aaabbc", Sym())) == "a"

def test_dist():
  t = data(); r = t.rows[0]
  near = sorted(t.rows, key=lambda s: distx(t, r, s))
  assert distx(t, r, r) == 0 and near[0] is r
  assert all(0 <= distx(t, r, s) <= 1 and 0 <= disty(t, s) <= 1 for s in t.rows)
  for s in near[:3] + near[-3:]: print(round(distx(t, r, s), 2), s)

def test_classify():
  for f in ["iris", "diabetes", "soybean"]:
    t = data(f"~/gits/moot/classify/{f}.csv"); at = t.cols.klass
    train, test = halves(t); f1 = classify(t, train)
    s = mean(f1(r) == r[at] for r in test)
    n = mean(min(train, key=lambda q: distx(t, r, q))[at] == r[at] for r in test)
    print(f"some {s:.2f}  one {n:.2f}  {f}")

def test_regress():
  for f in ["misc/auto93", "config/SS-M", "process/pom3a"]:
    t = data(f"~/gits/moot/optimize/{f}.csv")
    t = clone(t, shuffle(t.rows)[:1000]); y = lambda r: disty(t, r)
    train, test = halves(t); mu = mean(map(y, train))
    err = lambda g: (mean(abs(g(r) - y(r)) for r in test)
                     / mean(abs(mu - y(r)) for r in test))
    s = err(regress(t, y, train))
    n = err(lambda r: y(min(train, key=lambda q: distx(t, r, q))))
    print(f"some {s:.2f}  one {n:.2f}  (mean = 1.00)  {f}")
    assert s < 1

def test_seek():
  t = data(); w = win(t); n = the.budget + the.check
  ours = sorted(w(validate(t)) for _ in range(20))
  rand = sorted(w(max(random.sample(t.rows, n), key=w)) for _ in range(20))
  print(f"win: validate {ours[10]}, random {rand[10]}  ({n} labels)")
  assert len(seek(t)) == the.budget

def test_treat():
  t = data(); y = lambda r: disty(t, r); train, test = halves(t)
  mu, lo = mean(map(y, t.rows)), min(map(y, t.rows))
  rules, change = treat(t, seek(t, train))
  for s, at, v in rules[:6]: print(f"{s:8.2f}  {t.cols.names[at]} = {v}")
  def gain(r):
    ref = lambda x: y(min((s for s in test if s is not r),
                          key=lambda s: distx(t, x, s)))
    return (ref(r) - ref(change(r, 4))) / (mu - lo + 1e-32)
  print(f"win gain {mean(map(gain, test[:100])):.2f}")

def test_all():
  for k, fn in list(globals().items()):
    if k.startswith("test_") and k != "test_all":
      print("\n#", k); random.seed(the.seed); fn()

def cli(args):
  while args:
    random.seed(the.seed)
    k = args.pop(0).lstrip("-")
    if fn := globals().get("test_" + k): fn()
    elif k in vars(the): setattr(the, k, coerce(args.pop(0)))
    else: print("unknown?", k)

if __name__ == "__main__": cli(sys.argv[1:])
