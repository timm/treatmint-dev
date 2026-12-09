#!/usr/bin/env -S python3 -B
# vim: set et ts=2 sw=2 sts=2 cc=75 :
"""
knn.py : treatmint's k-nearest neighbours, with kernels
(c) 2026 Tim Menzies <timm@ieee.org>, MIT license
"""
from core import *

KERNELS = dict(                 # weight of a neighbour d away; h = cut-off
  u = lambda d,h: 1,                       # uniform: plain mean
  t = lambda d,h: max(0, 1 - d/(h+1e-32)), # triangular
  w = lambda d,h: 1/(d+1e-32))             # inverse distance

def knn(near, k, kernel):
  "near=(d,y)s, nearest 1st: kernel mean of k nearest; h=d of (k+1)th."
  ds = near[:k]; h = near[min(k, len(near)-1)][0]
  ws = [kernel(d,h) for d,_ in ds]
  if sum(ws) <= 0: return mean(v for _,v in ds)  # all at the cut-off
  return sum(w*v for w,(_,v) in zip(ws,ds)) / sum(ws)

def vote(near, k, kernel):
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

if __name__ == "__main__": cli(sys.argv[1:], globals())
