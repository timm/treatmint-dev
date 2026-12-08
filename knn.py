#!/usr/bin/env -S python3 -B
# vim: set et ts=2 sw=2 sts=2 cc=75 :
"knn.py: k-nearest neighbours, with kernels, for numbers and classes."
from core import *

KERNELS = dict(                 # weight of a neighbour d away; h = cut-off
  u = lambda d,h: 1,                       # uniform: plain mean
  t = lambda d,h: max(0, 1 - d/(h+1e-32)), # triangular
  w = lambda d,h: 1/(d+1e-32))             # inverse distance

def knn(near, k, kernel):
  "near = (d,y) pairs, nearest first. Kernel-weighted mean of k nearest;"
  "h = distance to the (k+1)th."
  ds = near[:k]; h = near[min(k, len(near)-1)][0]
  ws = [kernel(d,h) for d,_ in ds]
  if sum(ws) <= 0: return mean(v for _,v in ds)  # all at the cut-off
  return sum(w*v for w,(_,v) in zip(ws,ds)) / sum(ws)

def vote(near, k, kernel):
  "near = (d,class) pairs, nearest first. Class with most kernel weight"
  "among the k nearest; h = distance to the (k+1)th."
  ds = near[:k]; h = near[min(k, len(near)-1)][0]; tally = {}
  for d,v in ds: tally[v] = tally.get(v,0) + kernel(d,h)
  if max(tally.values()) <= 0: return ds[0][1]   # all at cut-off
  return max(tally, key=tally.get)

def test_knn():
  near = [(0.1, 10), (0.2, 20), (0.4, 40)]
  for kern,fn in KERNELS.items():
    print(kern, [round(knn(near, k, fn), 2) for k in [1,2]])
  assert knn(near, 1, KERNELS["u"]) == knn(near, 1, KERNELS["w"]) == 10
  assert knn(near, 2, KERNELS["u"]) == 15
  assert knn(near, 2, KERNELS["w"]) < 15 > knn(near, 2, KERNELS["t"])

# -------------------------------------------------------------------
CLASSIFY = ["iris", "diabetes", "car", "breast.w", "credit.g", "vote",
            "glass", "ecoli", "soybean", "kc1"]

def test_vote():
  "kNN classifiers on 10 data sets: kernels u,t,w x k=1,2,3,10, voting"
  "for the '!' class. Score: accuracy per fold, 5x5 cross-val (bigger"
  "is better)."
  near = [(0.1, "a"), (0.2, "b"), (0.3, "b"), (0.9, "c")]
  assert vote(near, 1, KERNELS["u"]) == "a"
  assert vote(near, 3, KERNELS["u"]) == "b"
  rxs = [(kern,k) for kern in KERNELS for k in [1,2,3,10]]
  def each():
    for f in CLASSIFY:
      t = TbL(csv(f"~/gits/moot/classify/{f}.csv")); at = t.cols.klass
      rows, got = [r for r in t.rows if r[at] != "?"], {}
      for train,test in xval(shuffle(rows)[:500]):
        pairs = {rx: [] for rx in rxs}
        for r in test:
          near = sorted(((distx(t,r,s), s[at]) for s in train),
                        key=lambda p: p[0])[:11]
          for kern,k in rxs:
            pairs[(kern,k)] += [(vote(near, k, KERNELS[kern]), r[at])]
        for (kern,k),ps in pairs.items():
          got.setdefault(f"{kern}{k}", []).append(
            mean(g == w for g,w in ps))
      yield f, got
  wins = report(each, f=lambda x: round(100*x))
  assert sum(wins.values()) >= 100        # every set has a 1st

if __name__ == "__main__": cli(sys.argv[1:], globals())
