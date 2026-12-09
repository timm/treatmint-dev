#!/usr/bin/env -S python3 -B
# vim: set et ts=2 sw=2 sts=2 cc=75 :
"""
compare.py : treatmint's races of learners, on the same folds
(c) 2026 Tim Menzies <timm@ieee.org>, MIT license
"""
from bayes import *
from tree import *

def test_nbtree():
  "nb vs trees vs always-the-mode; 10 data sets, 5x5 xval; accuracy."
  def one(t, train, test):
    at = t.cols.klass
    most = mid(adds((r[at] for r in train), Sym()))
    yield "mode", acc(t, test, lambda r: most)
    yield "nb", acc(t, test, nb(t, train))
    for b in [2,4]:
      the.bins = b; T = classifier(clone(t, train))
      yield f"tree{b}", acc(t, test, lambda r: mid(leaf(T,r).y))
  wins = xrank(one)
  assert wins["mode"] < max(wins["nb"], wins["tree4"])

def test_grid():
  "All nb m,k and tree leaf,bins options, one line per data set."
  def one(t, train, test):
    for m in [1,2,3]:
      for k in [1,2,3]:
        the.m, the.k = m, k
        yield f"m{m}k{k}", acc(t, test, nb(t, train))
    for n in [4,12,24]:
      for b in [2,4,8]:
        the.leaf, the.bins = n, b; T = classifier(clone(t, train))
        yield f"l{n}b{b}", acc(t, test, lambda r: mid(leaf(T,r).y))
  assert len(xrank(one)) == 18

if __name__ == "__main__": cli(sys.argv[1:], globals())
