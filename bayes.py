#!/usr/bin/env -S python3 -B
# vim: set et ts=2 sw=2 sts=2 cc=75 :
"""
bayes.py : treatmint's Naive Bayes classifier
(c) 2026 Tim Menzies <timm@ieee.org>, MIT license

Options:
  k=1              Bayes smoothing, sym values
  m=2              Bayes smoothing, priors
"""
from core import *

the = settings(__doc__)

def like(col, v, prior):
  "P(v | col): smoothed frequency (Sym) or Gaussian density (Num)."
  if type(col) is dict:
    return (col.get(v,0) + the.k*prior) / (size(col) + the.k)
  sd = div(col) + 1e-32; z = 2*sd*sd
  return math.exp(-(v - mid(col))**2 / z) / sqrt(math.pi*z)

def likes(tbl, row, nall, nh):
  "log P(tbl) + sum log P(x | tbl), over row's known x values."
  prior = (len(tbl.rows) + the.m) / (nall + the.m*nh)
  ls = [like(tbl.cols.all[at], row[at], prior)
        for at in tbl.cols.x if row[at] != "?"]
  return math.log(prior) + sum(math.log(l) for l in ls if l > 0)

def nb(tbl, rows):
  "Classifier for tbl's '!' column, from rows: row -> likeliest class."
  at, ks = tbl.cols.klass, {}
  for r in rows: add(ks.setdefault(r[at], clone(tbl)), r)
  return lambda r: max(ks, key=lambda k:
                       likes(ks[k], r, len(rows), len(ks)))

# -------------------------------------------------------------------
def test_nb():
  "On iris and diabetes: naive Bayes beats always guessing the mode."
  for f in ["iris", "diabetes"]:
    t = data(f"~/gits/moot/classify/{f}.csv"); at = t.cols.klass
    train, test = halves(t); guess = nb(t, train.rows)
    most = mid(adds((r[at] for r in train.rows), Sym()))
    acc  = mean(guess(r) == r[at] for r in test)
    base = mean(most == r[at] for r in test)
    print(f"{f:9} accuracy {acc:.2f} (always '{most}' {base:.2f})")
    assert acc > base

def test_nbmk():
  "m,k in 1..3, 10 data sets, 5x5 xval; rank accuracy."
  def one(t, train, test):
    for m in [1,2,3]:
      for k in [1,2,3]:
        the.m, the.k = m, k
        yield f"m{m}k{k}", acc(t, test, nb(t, train))
  assert max(xrank(one).values()) > 0

if __name__ == "__main__": cli(sys.argv[1:], globals())
