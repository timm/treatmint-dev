#!/usr/bin/env -S python3 -B
# vim: set et ts=2 sw=2 sts=2 cc=75 :
"core.py: tables, summaries, distances, and the command line."
from types import SimpleNamespace as o
import re, sys, random, os, math, traceback
from math import sqrt
from bisect import bisect_left, bisect_right

the = o(p=2, seed=1234567891, cliffs=0.195, ks=1.36, eps=0.01,
        file="~/gits/moot/optimize/misc/auto93.csv")

def coerce(s):
  for f in [int,float]:
    try: return f(s)
    except ValueError as _: pass
  return s.strip()

def csv(f):
  f = os.path.expanduser(os.path.expandvars(f))
  with open(f, encoding="utf-8") as fp:
    for line in fp:
      line = re.sub(r'([\n\t\r"\' ]|#.*)', '', line)
      if line: yield [coerce(cell) for cell in line.split(",")]

def data(f=None): return TbL(csv(f or the.file))

CLASSIFY10 = ["iris", "column3C", "ecoli", "dermatology", "colic",
              "vote", "soybean", "credit.a", "breast.w", "diabetes"]

def mean(xs): xs = list(xs); return sum(xs) / len(xs)

def shuffle(xs): xs = xs[:]; random.shuffle(xs); return xs  # a copy

# -------------------------------------------------------------------
Sym = dict
Num = lambda: (0,0,0) # n,mu,m2

def Col(s): return (Num if s[0].isupper() else Sym)()

def TbL(src):
  src = iter(src)
  i = o(rows=[], cols=Cols(next(src)))
  for row in src: add(i, row)
  return i

def Cols(names):
  i = o(names=names, all=[], x={}, y={}, klass=None)
  for at,s in enumerate(names):
    i.all += [Col(s)]
    if s[-1] not in "+-!X": i.x[at] = 1
    if s[-1]     in "+-"  : i.y[at] = s[-1] != "-"
    if s[-1] == "!"       : i.klass = at
  return i

def clone(tbl, rows=[]): return TbL([tbl.cols.names] + rows)

# -------------------------------------------------------------------
def adds(xs, i=None, f=lambda x:x):
  i = Num() if i is None else i
  for x in xs: i = add(i,f(x))
  return i

def add(i,v):
  if v == "?": return i
  match i:
    case (n,mu,m2): n+=1; d=v-mu; mu+=d/n; return n,mu,m2+d*(v-mu)
    case dict():    i[v] = i.get(v,0) + 1
    case o(rows=_): i.rows += [v]; add(i.cols, v)
    case o(all=_):  i.all = [add(col,x) for col,x in zip(i.all, v)]
  return i

def size(i): return i[0] if type(i) is tuple else sum(i.values())

def mid(i):
  match i:
    case (_,mu,_) : return mu
    case dict()   : return max(i, key=i.get)
    case o(cols=_): return mid(i.cols)
    case o(all=_) : return [mid(col) for col in i.all]

def div(i):
  match i:
    case (n,_,m2) : return 0 if n<2 else (m2/(n-1))**.5
    case dict()   : N = sum(i.values()); return sum(
                      v/N * math.log2(N/v) for v in i.values() if v>0)
    case o(cols=_): return div(i.cols)
    case o(all=_) : return [div(col) for col in i.all]

def norm(i,v):
  if v=="?": return v
  z = (v - mid(i)) / (div(i) + 1e-32)
  return 1 / (1 + math.exp(-1.7 * max(-3, min(3, z))))

def fold(a,b,inc=1):
  "a + b (inc=1) or a - b (inc=-1), for Num or Sym. Returns new."
  if type(a) is dict:
    return {k:n for k in a | b if (n := a.get(k,0) + inc*b.get(k,0)) > 0}
  (na,ma,va),(nb,mb,vb) = a,b
  n = na + inc*nb
  if n <= 0: return (0,0,0)
  mu = ma + inc*nb*(mb-ma)/n
  d  = mb - (mu if inc<0 else ma)
  return n, mu, max(0, va + inc*(vb + d*d*min(n,na)*nb/max(n,na)))

# -------------------------------------------------------------------
def minkowski(xs):
  n,d = 0,0
  for x in xs: n += 1; d += x**the.p
  return (d/n)**(1/the.p)

def disty(tbl,row):
  return minkowski(abs(norm(tbl.cols.all[at],row[at]) - goal)
                   for at,goal in tbl.cols.y.items())

def distx(tbl,r1,r2):
  return minkowski(dist1(tbl.cols.all[at],r1[at],r2[at])
                   for at in tbl.cols.x)

def dist1(col,a,b):
  if a==b=="?": return 1
  if type(col) is dict: return a != b
  a,b = norm(col,a), norm(col,b)
  a = a if a!="?" else (0 if b>.5 else 1)
  b = b if b!="?" else (0 if a>.5 else 1)
  return abs(a-b)

# -------------------------------------------------------------------
def cliffs(xs, ys):
  "Cliff's delta, 0..1: 0 = neither list tends to be bigger. ys sorted."
  m = len(ys)
  gt = sum(bisect_left(ys, x)      for x in xs)
  lt = sum(m - bisect_right(ys, x) for x in xs)
  return abs(gt - lt) / (len(xs) * m)

def ks(xs, ys):
  "KS: biggest CDF gap / 95% critical value (> the.ks: differ). Sorted."
  n, m = len(xs), len(ys)
  gap = lambda v: abs(bisect_right(xs,v)/n - bisect_right(ys,v)/m)
  return max(map(gap, xs + ys)) / sqrt((n + m) / (n * m))

def same(xs, ys, eps=None):
  "Same if means within eps, or small Cliff's effect and KS alike."
  eps = the.eps if eps is None else eps
  if abs(mid(adds(xs)) - mid(adds(ys))) <= eps: return True
  xs, ys = sorted(xs), sorted(ys)          # cliffs and ks need sorted
  return cliffs(xs, ys) <= the.cliffs and ks(xs, ys) <= the.ks

def firsts(d, more=True, eps=None):
  "rx -> nums. Rxs ranked 1st: best mean, plus any rx `same` as it."
  best = (max if more else min)(d, key=lambda rx: mid(adds(d[rx])))
  return {rx for rx in d if same(d[rx], d[best], eps)}

def report(each, more=True, f=lambda x: f"{x:.3g}", eps=None, w=4):
  "Print each (data,{rx:nums}) line, '!' on 1sts; return % 1st per rx."
  out = lambda cells, txt: print(*[f"{s:>{max(w, len(rx))}}" +
                                   ("!," if top else " ,")
                                   for rx,(s,top) in zip(rxs, cells)],
                                 txt, flush=True)
  rxs, wins, n = None, {}, 0
  for data, got in each():
    if rxs is None:
      rxs = list(got); wins = {rx: 0 for rx in rxs}
      out([(rx, False) for rx in rxs], "data")
    one = firsts({rx: got[rx] for rx in rxs if rx in got}, more, eps)
    for rx in one: wins[rx] += 1
    n += 1
    out([(str(f(mid(adds(got[rx])))) if rx in got else "?", rx in one)
         for rx in rxs], data)
  wins = {rx: round(100*k/n) for rx,k in wins.items()}
  out([(str(wins[rx]), False) for rx in rxs], "totals")
  return wins

def abcd(pairs):
  "(got, want) pairs -> per class: tp fp fn tn, pd pf prec acc."
  pairs = list(pairs); out = {}
  p = lambda x, y: x / (y or 1e-32)
  for k in {v for pair in pairs for v in pair}:
    tp = fp = fn = tn = 0
    for got,want in pairs:
      if want == k: tp += got == k; fn += got != k
      else:         fp += got == k; tn += got != k
    out[k] = o(tp=tp, fp=fp, fn=fn, tn=tn,
               pd=p(tp, tp+fn), pf=p(fp, fp+tn), prec=p(tp, tp+fp),
               acc=p(tp+tn, tp+fp+fn+tn))
  return out

def auc(pts):
  "ROC area under (pf, pd) points, joined to (0,0) and (1,1)."
  pts = sorted([(0,0)] + list(pts) + [(1,1)])
  return sum((x2-x1)*(y1+y2)/2 for (x1,y1),(x2,y2) in zip(pts, pts[1:]))

def xval(rows, m=5, n=5):
  "m times: shuffle, cut n ways, yield each (train, test). 5x5 = 25."
  for _ in range(m):
    rs = shuffle(rows)
    for i in range(n):
      yield [r for j,r in enumerate(rs) if j % n != i], rs[i::n]

def acc(t, rows, guess):
  "Fraction of rows where guess(row) matches t's '!' column."
  at = t.cols.klass; return mean(guess(r) == r[at] for r in rows)

def csvs(fs, dir="classify"):
  "(name, table) per moot data set in fs, each loaded when needed."
  for f in fs: yield f.split("/")[-1], data(f"~/gits/moot/{dir}/{f}.csv")

def rank(one, datas, more=True, f=lambda x: f"{x:.3g}", eps=None):
  "Rank rxs per (name,x) in datas, via one(x) -> (rx,score)s. Keeps `the`."
  old = dict(vars(the))
  def each():
    for name, x in datas:
      got = {}
      for rx, s in one(x): got.setdefault(rx, []).append(s)
      yield name, got
  try: return report(each, more, f, eps)
  finally: vars(the).update(old)

def xrank(one, fs=CLASSIFY10, rows=None, f=lambda x: f"{100*x:.0f}",
          **kw):
  "rank csvs(fs), 5x5 xval of rows(t); one(t,train,test) -> (rx,score)s."
  def cv(t):
    for train, test in xval(rows(t) if rows else t.rows):
      yield from one(t, train, test)
  return rank(cv, csvs(fs), f=f, **kw)

def showends(rows, cells, n=3):
  "Print the first and last n rows, each after cells(row); '...' between."
  for r in rows[:n] + ["..."] + rows[-n:]:
    print(r) if r == "..." else print(*cells(r), *r, sep="\t")

def halves(t):
  rs = t.rows[:]; random.shuffle(rs); n = len(rs)//2
  return clone(t, rs[:n]), rs[n:]

# -------------------------------------------------------------------
def test_all():
  "Run this module's tests (reseeding each); on error, show the trace."
  bad = 0
  for k,fn in list(vars(sys.modules["__main__"]).items()):
    if k.startswith("test_") and k != "test_all":
      print(f"\n# {k}"); random.seed(the.seed)
      try: fn()
      except Exception: bad += 1; traceback.print_exc(file=sys.stdout)
  print(f"\n# {bad} failure(s)")

# -------------------------------------------------------------------
def cli(args, funs):
  "-x runs funs's test_x; -key val sets the.key."
  while args:
    random.seed(the.seed)
    k = re.sub(r"^-+", "", args.pop(0))
    if fn := funs.get(f"test_{k}"): fn()
    elif k in vars(the): vars(the)[k] = coerce(args.pop(0))
    else: print("unknown?", k)

if __name__ == "__main__": cli(sys.argv[1:], globals())
