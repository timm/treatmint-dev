#!/usr/bin/env -S python3 -B
# vim: set et ts=2 sw=2 sts=2 cc=75 :
"""
nn.py : treatmint's nearest neighbours: one view, some views, kernels
(c) 2026 Tim Menzies <timm@ieee.org>, MIT license

one  : `nearest`. A row's y is its nearest labelled row's. Enough when
       labels are few (the optimizer's 50); needs no index.
some : `classify`, `regress`. When labels are many, ask the.voters
       views, and average. Each view has its own columns (sqrt(|x|) of
       them, drawn in proportion to what their bins say about y), its
       own half of the rows, and its own index over those rows: pick a
       row as a pole, sort by distance to it, cut at the median, recurse.
       A row walks each index to a leaf. Classify: the leaf's class
       shares. Regress: the y of the leaf's nearest row, near now being
       over all columns, weighted.

Tried on 98 + 79 data sets (balsa-dev/fmap.py), and not worth retrying:
one index shared by all views (as bad as one tree); two far poles from
20 random pairs, not one random pole; columns drawn uniformly; Hamming
distance; stopping on distance not size; a leaf's mean y, or a kernel
mean, not its nearest row's y (regression needs the sharp answer).
Seen there: classifying, some views tie 100 boosted trees at like cost;
regressing, they tie in rank but take seven times as long.

Options:
  voters=30        views asked, by `some`
  cuts=16          bins per numeric x, inside a view
  cap=200          rows kept per class, when classifying
  rcap=1000        rows kept, when regressing
"""
from core import *
from math import ceil

the = settings(__doc__)

def nearest(lab):
  "Model: guess a row's y as that of its nearest labelled row."
  return lambda r: disty(lab, min(lab.rows, key=lambda l: distx(lab,r,l)))

KERNELS = dict(                 # weight of a neighbour d away; h = cut-off
  u = lambda d,h: 1,                       # uniform: plain mean
  t = lambda d,h: max(0, 1 - d/(h+1e-32)), # triangular
  w = lambda d,h: 1/(d+1e-32))             # inverse distance

def knn(near, k, kernel=KERNELS["u"]):
  "near=(d,y)s, nearest 1st: kernel mean of k nearest; h=d of (k+1)th."
  ds = near[:k]; h = near[min(k, len(near)-1)][0]
  ws = [kernel(d,h) for d,_ in ds]
  if sum(ws) <= 0: return mean(v for _,v in ds)  # all at the cut-off
  return sum(w*v for w,(_,v) in zip(ws,ds)) / sum(ws)

def vote(near, k, kernel=KERNELS["u"]):
  "near=(d,class)s, nearest 1st: top kernel vote of k; h=d of (k+1)th."
  ds = near[:k]; h = near[min(k, len(near)-1)][0]; tally = {}
  for d,v in ds: tally[v] = tally.get(v,0) + kernel(d,h)
  if max(tally.values()) <= 0: return ds[0][1]   # all at cut-off
  return max(tally, key=tally.get)

def test_knn():
  "knn: kernel-weighted means of the k nearest numbers."
  near = [(0.1, 10), (0.2, 20), (0.4, 40)]
  for kern,fn in KERNELS.items():
    print(kern, [round(knn(near, k, fn), 2) for k in [1,2]])
  assert knn(near, 1, KERNELS["u"]) == knn(near, 1, KERNELS["w"]) == 10
  assert knn(near, 2, KERNELS["u"]) == 15
  assert knn(near, 2, KERNELS["w"]) < 15 > knn(near, 2, KERNELS["t"])

# -------------------------------------------------------------------
def binned(tbl, rows):
  "({x col: its scale; 0 if symbolic}, row -> {x col: its bin})."
  cut = {at: borders(tbl.cols.all[at], [r[at] for r in rows], the.cuts)
         for at in tbl.cols.x}
  z = {at: 1/max(1, len(b)-1) if b else 0 for at,b in cut.items()}
  return z, lambda r: {at: max(0, bisect_right(b, r[at]) - 1)
                           if b and r[at] != "?" else r[at]
                       for at,b in cut.items()}

def distance(cols):
  "cols = (x col, scale, weight)s. Returns a distance over two binneds."
  def dist(u, v):
    d = 0
    for at,z,w in cols:
      a, b = u[at], v[at]
      x = w if a == "?" or b == "?" else w*(abs(a-b)*z if z else a != b)
      d += x*x if x < 1 else 1
    return d
  return dist

def mutual(items, at):
  "Bits that column at's bin tells about the class."
  b, y, both = {}, {}, {}
  for u,k in items: count(b, u[at]); count(y, k); count(both, (u[at],k))
  return entropy(b) + entropy(y) - entropy(both)

def explained(items, at):
  "Share of y's variance that column at's bins explain."
  g = {}
  for u,y in items: g[u[at]] = welford(g.get(u[at], Num()), y)
  return max(0, 1 - sum(m2 for _,_,m2 in g.values())
                    / (adds(y for _,y in items)[2] + 1e-32))

def grow(items, dist, stop, leaf):
  "Index of (binned, y) items: (pole, cut, near, far), or leaf(items)."
  pole = random.choice(items)[0]
  d = lambda it: dist(pole, it[0])
  items = sorted(items, key=d); cut = d(items[len(items)//2])
  if len(items) <= stop or cut == d(items[0]): return leaf(items)
  return (pole, cut, grow([i for i in items if d(i) <  cut], dist,stop,leaf),
                     grow([i for i in items if d(i) >= cut], dist,stop,leaf))

def some(z, w, items, stop, leaf):
  "the.voters views of items. Returns: binned -> its leaf in each view."
  def view():
    cols = sorted(z, key=lambda at: random.random() ** (1/w[at]))
    dist = distance([(at,z[at],1) for at in cols[-ceil(sqrt(len(z))):]])
    return dist, grow(random.sample(items, max(1, len(items)//2)),
                      dist, stop, leaf)
  views = [view() for _ in range(the.voters)]
  def leaves(u):
    for dist, node in views:
      while type(node) is tuple:
        node = node[2] if dist(node[0], u) < node[1] else node[3]
      yield node
  return leaves

def classify(tbl, rows=None):
  "Model: row -> its class, by the mean class shares of its leaves."
  at = tbl.cols.klass
  rows = capped([r for r in rows or tbl.rows if r[at] != "?"],
                the.cap, lambda r: r[at])
  z, bins = binned(tbl, rows)
  items = [(bins(r), r[at]) for r in rows]
  share = lambda its: {k: n/len(its)
                       for k,n in adds((y for _,y in its), Sym()).items()}
  leaves = some(z, {c: mutual(items,c) + 1e-3 for c in z}, items, 4, share)
  def guess(row):
    votes = {}
    for leaf in leaves(bins(row)):
      for k,v in leaf.items(): votes[k] = votes.get(k, 0) + v
    return max(votes, key=votes.get)
  return guess

def regress(tbl, y, rows=None):
  "Model: row -> a number, the mean y of its leaves' nearest rows."
  rows = capped(rows or tbl.rows, the.rcap)
  z, bins = binned(tbl, rows)
  items = [(bins(r), y(r)) for r in rows]
  w = {c: explained(items,c) + 1e-3 for c in z}; top = max(w.values())
  near = distance([(c, z[c], sqrt(w[c]/top)) for c in z])
  few = lambda its: random.sample(its, min(16, len(its)))  # ties: big leaf
  leaves = some(z, w, items, 16, few)
  def guess(row):
    u = bins(row)
    return mean(min(leaf, key=lambda it: near(it[0], u))[1]
                for leaf in leaves(u))
  return guess

# -------------------------------------------------------------------
CLASSIFY = ["iris", "diabetes", "car", "breast.w", "credit.g", "vote",
            "glass", "ecoli", "soybean", "kc1"]

def test_vote():
  "kNN, kernels u,t,w x k=1,2,3,10, on 10 data; 5x5 accuracy (bigger)."
  near = [(0.1, "a"), (0.2, "b"), (0.3, "b"), (0.9, "c")]
  assert vote(near, 1, KERNELS["u"]) == "a"
  assert vote(near, 3, KERNELS["u"]) == "b"
  rxs = [(kern,k) for kern in KERNELS for k in [1,2,3,10]]
  def one(t, train, test):
    at, pairs = t.cols.klass, {rx: [] for rx in rxs}
    for r in test:
      near = sorted(((distx(t,r,s), s[at]) for s in train),
                    key=lambda p: p[0])[:11]
      for kern,k in rxs:
        pairs[(kern,k)] += [(vote(near, k, KERNELS[kern]), r[at])]
    for (kern,k),ps in pairs.items():
      yield f"{kern}{k}", mean(g == w for g,w in ps)
  known = lambda t: [r for r in t.rows if r[t.cols.klass] != "?"]
  wins = xrank(one, CLASSIFY, rows=lambda t: shuffle(known(t))[:500])
  assert sum(wins.values()) >= 100        # every set has a 1st

def test_classify():
  "some views vs one view (1nn), on 10 data; 5x5 accuracy (bigger)."
  def one(t, train, test):
    at = t.cols.klass; f = classify(t, train)
    yield "some", mean(f(r) == r[at] for r in test)
    yield "one", mean(min(train, key=lambda s: distx(t,r,s))[at] == r[at]
                      for r in test)
  known = lambda t: [r for r in t.rows if r[t.cols.klass] != "?"]
  wins = xrank(one, CLASSIFY, rows=lambda t: shuffle(known(t))[:500])
  assert wins["some"] >= wins["one"]

def test_regress():
  "some vs one vs always-the-mean, on disty; mean abs error / mean's."
  for f in ["misc/auto93", "config/SS-M", "process/pom3a"]:
    t = data(f"~/gits/moot/optimize/{f}.csv")
    all_ = clone(t, shuffle(t.rows)[:1000]); y = lambda r: disty(all_, r)
    train, test = halves(all_); mu = mean(map(y, train.rows))
    err = lambda g: (mean(abs(g(r) - y(r)) for r in test)
                     / mean(abs(mu - y(r)) for r in test))
    s = err(regress(train, y)); n = err(lambda r: y(nearest1(train, r)))
    print(f"some {s:.2f}  one {n:.2f}  (mean = 1.00)  {f}")
    assert s < 1

def nearest1(t, r): return min(t.rows, key=lambda s: distx(t, r, s))

if __name__ == "__main__": cli(sys.argv[1:], globals())
