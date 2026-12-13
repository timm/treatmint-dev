#!/usr/bin/env -S python3 -B
# vim: set et ts=2 sw=2 sts=2 cc=75 :
"""
plan.py : treatmint's treatment learning: what to change, to do better
(c) 2026 Tim Menzies <timm@ieee.org>, MIT license

Options:
  bins=5           bins per numeric x
"""
from core import *
import optimize                        # for the.budget

the = settings(__doc__)

def treat(tbl, lab=None):
  "Treatment learning: what to change, and how to change one row."
  lab   = lab or tbl.rows
  t     = clone(tbl, lab)
  y     = lambda r: disty(t,r)
  lab   = sorted(lab, key=y)
  n     = int(len(lab)**.5)
  best, rest = lab[:n], lab[n:]
  # xbins has one key per x column: that column's bin borders.
  xbins = {at: borders(t.cols.all[at], [r[at] for r in lab])
           for at in t.cols.x}
  out   = rules(contrasts(best, rest, y, xbins))
  return out, lambda row, k: plan(row, out, xbins, k)

def contrasts(best, rest, y, xbins):
  "Score each (x column, bin) by how much better than average it is."
  W = {}
  for rows, others in [(best, rest), (rest, best)]:
    mu = mid(adds(others, f=y))
    for r in rows:
      w = len(others) * (mu - y(r))
      for at in xbins:
        if r[at] != "?":
          k = (at, bin(xbins[at], r[at]))
          W[k] = W.get(k, 0) + w
  return W

def rules(W):
  "The bins worth asking for, best first."
  return sorted(((s,at,v) for (at,v),s in W.items() if s > 0),
                key=lambda rule: -rule[0])

def plan(row, rules, xbins, k):
  "Walk the rules, spending k of them, to make a new row."
  new, done = row[:], set()
  for _,at,v in rules:
    if len(done) == k: break
    if at in done: continue
    done.add(at)
    if bin(xbins[at], new[at]) != v: new[at] = v
  return new

# -------------------------------------------------------------------
def test_treat():
  "treat: treated test rows beat the untreated mean."
  t = data(); y = lambda r: disty(t,r); train, test = halves(t)
  mu, lo = mean(map(y, t.rows)), min(map(y, t.rows))
  lab = random.sample(train.rows, min(the.budget, len(train.rows)))
  out, plan = treat(t, lab)
  k = 4 if len(t.cols.x) <= 11 else 8
  alts = {}                                 # attr -> its bins, best first
  for _,at,v in out: alts.setdefault(at, []).append(str(v))
  for at in list(alts)[:k]:
    print(t.cols.names[at], "=", " or ".join(alts[at]))
  assert [s for s,_,_ in out] == sorted((s for s,_,_ in out), reverse=True)
  for r in test:                            # plans only change x columns
    new = plan(r,k)
    assert len(new) == len(r)
    assert all(new[at] == r[at] for at in t.cols.y)
  def gain(r):
    near = random.sample([s for s in test if s is not r],
                         min(128, len(test)-1))
    ref  = lambda x: y(min(near, key=lambda s: distx(t,x,s)))
    return (ref(r) - ref(plan(r,k))) / (mu - lo + 1e-32)
  g = mean(map(gain, random.sample(test, min(100, len(test)))))
  print(f"win gain {g:.2f}  (k={k}, labels={len(lab)})")

if __name__ == "__main__": cli(sys.argv[1:], globals())
