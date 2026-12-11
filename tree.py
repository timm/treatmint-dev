#!/usr/bin/env -S python3 -B
# vim: set et ts=2 sw=2 sts=2 cc=75 :
"""
tree.py : treatmint's classification and regression trees, cut at quantiles
(c) 2026 Tim Menzies <timm@ieee.org>, MIT license

Options:
  leaf=12          no node splits below 2*leaf rows
  bins=2           numeric cuts at each 1/bins quantile
"""
from core import *

the = settings(__doc__)

def classifier(tbl):
  "Tree predicting the '!' class column (Sym leaves)."
  at = tbl.cols.klass
  return Tree(tbl, y=lambda r: r[at], mk=Sym)

def regressor(tbl, y=None):
  "Tree predicting y (default: the class column, else disty)."
  at = tbl.cols.klass
  if y is None and at is not None: y = lambda r: r[at]
  return Tree(tbl, y=y)

def Tree(top, y=None, mk=Num):
  "Grow a tree on top's rows; y defaults to cached disty."
  ys = {id(r): disty(top,r) for r in top.rows} if y is None else {}
  return grow(top, top.rows, y or (lambda r: ys[id(r)]), mk)

def cuts(col, at, rows, y, total, mk=Num):
  "Yield (cut, yes, no): a column's candidate splits, y summarized."
  if type(col) is dict:                     
    has = {}
    for r in rows:
      if (v := r[at]) != "?": has[v] = add(has.get(v) or mk(), y(r))
    for v in sorted(has, key=str):
      yield (at,v,True), has[v], fold(total,has[v],-1)
  elif xs := sorted(r[at] for r in rows if r[at] != "?"):  # Num
    q = lambda i: next((x for x in xs[len(xs)*i//the.bins:]
                        if x > xs[0]), xs[0])  # quantile, or next bigger
    for c in sorted({q(i) for i in range(1, the.bins)}):
      yes = adds((r for r in rows if (x := r[at]) != "?" and x < c),
                 mk(), f=y)
      yield (at,c,False), yes, fold(total, yes, -1)

def selects(cut,row):
  "Does row satisfy cut? Missing values never do."
  at,v,sym = cut; x = row[at]
  return x != "?" and (x == v if sym else x < v)

def grow(top, rows, y, mk):
  "Recursively split on the cut that most reduces y's spread."
  here = o(n=len(rows), y=adds(rows,mk(),f=y), cut=None)
  best, least = None, div(here.y)
  if len(rows) >= 2*the.leaf:
    for at in top.cols.x:
      for cut,yes,no in cuts(top.cols.all[at], at, rows, y, here.y, mk):
        if size(yes) and size(no):
          e = (size(yes)*div(yes) + size(no)*div(no)) / len(rows)
          if e < least: best, least = cut, e
  if best:
    here.cut, yes, no = best, [], []
    for r in rows: (yes if selects(best,r) else no).append(r)
    here.yes, here.no = grow(top,yes,y,mk), grow(top,no,y,mk)
  return here

def leaf(node, row):
  "The leaf that row falls into."
  if not node.cut: return node
  return leaf(node.yes if selects(node.cut,row) else node.no, row)

def show(node, names, lvl=0, txt=""):
  "Print the tree, one line per node: mid, n, then the test."
  m = mid(node.y)
  print(f"{m:8.2f}" if type(m) is float else f"{m!s:>15}",
        f"{node.n:4}  {'|  '*(lvl-1)}{txt}".rstrip())
  if node.cut:
    at,v,sym = node.cut
    for yes,kid in [(True,node.yes), (False,node.no)]:
      op = ("!=","==")[yes] if sym else (">=","<")[yes]
      show(kid, names, lvl+1, f"{names[at]} {op} {v}")

# -------------------------------------------------------------------
def target(t):
  "What trees on t predict, and its summary: the '!' column, else disty."
  at = t.cols.klass
  if at is None:
    ys = {id(r): disty(t,r) for r in t.rows}
    return (lambda r: ys[id(r)]), Num
  sym = type(t.cols.all[at]) is dict
  return (lambda r: r[at]), (Sym if sym else Num)

def fit(t, learn, y):
  "learn a tree on half t's rows; the other half (known y) to test on."
  train, test = halves(t); T = learn(train)
  show(T, t.cols.names)
  return T, train.rows, [r for r in test if y(r) != "?"]

def test_cuts():
  "cuts: each cut splits rows into yes and no, adding up to all."
  t = data(); y, mk = target(t); total = adds(t.rows, mk(), f=y)
  for at in t.cols.x:
    cs = list(cuts(t.cols.all[at], at, t.rows, y, total, mk))
    print(t.cols.names[at], [c for c,_,_ in cs])
    for _,yes,no in cs:
      assert size(yes) + size(no) <= size(total)  # "?"s go to neither

def test_tree():
  "Tree: print it; every row reaches one leaf."
  t = data(); y, mk = target(t); T = Tree(t, y, mk); r = t.rows[0]
  show(T, t.cols.names)
  rnd = lambda x: round(x,2) if type(x) is float else x
  print(r, "leaf", rnd(mid(leaf(T,r).y)), "actual", rnd(y(r)))
  leaves = lambda n: [n] if not n.cut else leaves(n.yes) + leaves(n.no)
  assert T.n == len(t.rows) == sum(n.n for n in leaves(T))

def test_classifier():
  "On iris training rows, leaf majorities never lose to one majority."
  t = data("~/gits/moot/classify/iris.csv"); y, _ = target(t)
  T, train, test = fit(t, classifier, y)
  most  = mid(adds(map(y, train), Sym()))
  guess = lambda r: mid(leaf(T,r).y)
  acc   = lambda rows, f: mean(f(r) == y(r) for r in rows)
  print(f"accuracy {acc(test, guess):.3f}",
        f" (always '{most}': {acc(test, lambda r: most):.3f})")
  assert acc(train, guess) >= acc(train, lambda r: most)

def test_regressor():
  "On cpu training rows, leaf means never lose (sq error) to one mean."
  t = data("~/gits/moot/regression/cpu.csv"); y, _ = target(t)
  T, train, test = fit(t, regressor, y)
  mu   = mean(map(y, train))
  err  = mean(abs(mid(leaf(T,r).y) - y(r)) for r in test)
  base = mean(abs(mu - y(r)) for r in test)
  print(f"mae {err:.3f}  (always mean {base:.3f}; ratio {err/base:.2f})")
  sq = lambda f: mean((f(r) - y(r))**2 for r in train)
  assert sq(lambda r: mid(leaf(T,r).y)) <= sq(lambda r: mu) + 1e-9

def test_leafbins():
  "leaf x bins, 10 data sets, 5x5 xval; rank accuracy."
  def one(t, train, test):
    for n in [4,12,24]:
      for b in [2,4,8]:
        the.leaf, the.bins = n, b; T = classifier(clone(t, train))
        yield f"l{n}b{b}", acc(t, test, lambda r: mid(leaf(T,r).y))
  assert max(xrank(one).values()) > 0

if __name__ == "__main__": cli(sys.argv[1:], globals())
