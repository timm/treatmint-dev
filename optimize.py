#!/usr/bin/env -S python3 -B
# vim: set et ts=2 sw=2 sts=2 cc=75 :
"""
optimize.py : treatmint's active search: label few rows, find the best
(c) 2026 Tim Menzies <timm@ieee.org>, MIT license

Options:
  start=4          first random labels
  budget=45        all labels
  pool=256         pool size
  check=5          top to check
"""
from core import *
from nn import nearest
from bayes import likes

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

def validate(tbl, model=nearest):
  "Label half; model; label top the.check of other half; return best."
  train, test = halves(tbl)
  lab = clone(tbl, seek(tbl, train.rows))
  top = sorted(test, key=model(lab))[:the.check]
  lab = clone(tbl, lab.rows + top)
  return min(top, key=lambda r: disty(lab,r))

# -------------------------------------------------------------------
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
