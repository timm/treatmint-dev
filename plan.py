#!/usr/bin/env -S python3 -B
# vim: set et ts=2 sw=2 sts=2 cc=75 :
"""
plan.py : treatmint's active search (seek) and treatment learning (treat)
(c) 2026 Tim Menzies <timm@ieee.org>, MIT license

Options:
  bins=5           bins per numeric x
  start=4          first random labels
  budget=45        all labels
  pool=256         pool size
  check=5          top to check
"""
from core import *
from bayes import likes
import bisect

the = settings(__doc__)

def centroid(lab, best, rest):
  "Acquire: nearer best's centroid, further from rest's, is better."
  b, r = mid(best), mid(rest)
  return lambda x: distx(lab,x,r) - distx(lab,x,b)

def bayesian(lab, best, rest):
  "Acquire: likelier under best than under rest is better."
  n = len(lab.rows)
  return lambda x: likes(best,x,n,2) - likes(rest,x,n,2)

def seek(tbl, rows=None, acquire=centroid):
  "Active search: label the.budget rows; return them, best first."
  lab, best, rest = clone(tbl), clone(tbl), clone(tbl)
  rows = shuffle(rows or tbl.rows)
  Y    = lambda r: disty(lab, r)
  def label(row):
    "New labels join lab and best; best's worst then fall to rest."
    add(lab, row)
    add(best, row)
    if len(best.rows) > sqrt(len(lab.rows)):
      add(rest, worst := max(best.rows, key=Y))
      sub(best, worst)
  for row in rows[:the.start]: label(row)
  pool = rows[the.start:][:the.pool]
  while pool and len(lab.rows) < the.budget:
    pool.sort(key=acquire(lab, best, rest))
    label(pool.pop())
  return sorted(lab.rows, key=Y)

def win(tbl):
  "Score rows on the whole table: 100 = its best row, 0 = average."
  ys = [disty(tbl,r) for r in tbl.rows]
  lo, mu = min(ys), mean(ys)
  return lambda r: round(100*(1 - (disty(tbl,r) - lo)/(mu - lo + 1e-32)))

def nearest(lab):
  "Model: guess a row's y as that of its nearest labelled row."
  return lambda r: disty(lab, min(lab.rows, key=lambda l: distx(lab,r,l)))

def validate(tbl, model=nearest):
  "Label half; model; label top the.check of other half; return best."
  train, test = halves(tbl)
  lab = clone(tbl, seek(tbl, train.rows))
  top = sorted(test, key=model(lab))[:the.check]
  lab = clone(tbl, lab.rows + top)
  return min(top, key=lambda r: disty(lab,r))

# -------------------------------------------------------------------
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

def borders(col, xs):
  "The low edge of each bin: every (n/the.bins)-th sorted value."
  xs = sorted(x for x in xs if x != "?") if type(col) is tuple else []
  return xs[::max(1, len(xs)//the.bins)]

def bin(borders, x):
  "Which bin x falls in, named by its low edge. Symbols are their own."
  if x == "?" or not borders: return x
  return borders[max(0, bisect.bisect_right(borders, x) - 1)]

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

def test_seek():
  "Win of validate's pick vs best of as many random labels, 20 repeats."
  t = data(); w = win(t); n = the.budget + the.check
  ours = sorted(w(validate(t)) for _ in range(20))
  rand = sorted(w(max(random.sample(t.rows, n), key=w)) for _ in range(20))
  print(f"win: validate {ours[10]}, random {rand[10]}",
        f" (medians; {n} labels, {len(t.rows)} rows)")
  assert max(map(w, t.rows)) == 100
  assert len(seek(t)) == the.budget

def test_lab():
  "Labels best first: y seen by seek, y from whole table, the row."
  t = data(); lab = seek(t); ys = clone(t, lab)
  print("lab y", "all y", *t.cols.names, sep="\t")
  showends(lab, lambda r: [round(disty(ys,r),2), round(disty(t,r),2)])
  assert len(set(map(id, lab))) == len(lab) == the.budget
  assert [disty(ys,r) for r in lab] == sorted(disty(ys,r) for r in lab)

if __name__ == "__main__": cli(sys.argv[1:], globals())
