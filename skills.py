#!/usr/bin/env -S python3 -B
# vim: set et ts=2 sw=2 sts=2 cc=75 :
"""
skills.py : treatmint's ten skills, each an eval(t, option) and its options
(c) 2026 Tim Menzies <timm@ieee.org>, MIT license
"""
from core import *
from tree import Tree, leaf, cuts, selects
from plan import seek, bayesian, win, treat
from knn  import knn, KERNELS
from bayes import likes
from opt  import sa, ls, de, last, oracle
from functools import partial

def Y(t):
  "disty on t, cached per row."
  d = {id(r): disty(t,r) for r in t.rows}
  return lambda r: d[id(r)] if id(r) in d else disty(t,r)

class Skill:
  "eval, more (bigger=better?), opts. `| f` or `| (name, f, args..)`."
  def __init__(i, eval, more):
    i.eval, i.more, i.best, i.opts = eval, more, None, {}
  def __or__(i, x):
    top = type(x) is Best; x = x.x if top else x
    name, f, *args = x if type(x) is tuple else (x.__name__, x)
    if args: f = partial(f, *args)        # (name,f,a,b) => f(a,b,...)
    i.opts[name] = f
    if top: i.best = name
    return i

class Best:
  "Marks the option a skill uses by default: `| best(f)`."
  def __init__(i, *x): i.x = x if len(x) > 1 else x[0]

best = Best
def up(f):   return Skill(f, True)              # bigger scores are better
def down(f): return Skill(f, False)             # smaller scores are better

# --- remember: find the unusually great rows -----------------------
def remember(t, m):
  "Mean win of the 10 rows m thinks greatest."
  w = win(t); return mean(map(w, m(t)[:10]))

def tree_rank(t):
  "Label seek's rows, grow a tree, rank every row by its leaf."
  T = Tree(clone(t, seek(t)))
  return sorted(t.rows, key=lambda r: mid(leaf(T,r).y))

# --- guess: predict y for unseen rows ------------------------------
def guess(t, m):
  "100 * mae(m) / mae(train mean) on a held-out half (smaller=better)."
  y = Y(t); train, test = halves(t); f = m(train, y)
  mu = mean(map(y, train.rows))
  err = lambda g: mean(abs(g(r) - y(r)) for r in test)
  return 100 * err(f) / (err(lambda r: mu) + 1e-32)

def treeg(train, y):
  T = Tree(train, y); return lambda r: mid(leaf(T,r).y)

def knng(k, kern):
  def learn(train, y):
    def f(r):
      near = sorted((distx(train,r,s), y(s)) for s in train.rows)
      return knn(near[:k+1], k, KERNELS[kern])
    return f
  return learn

def meang(train, y):
  mu = mean(map(y, train.rows)); return lambda r: mu

# --- certify: say when "better" is real ----------------------------
def certify(t, m):
  "100 * how often m is right on two y samples, alike or sd/2 apart."
  ys = [disty(t,r) for r in t.rows]; sd = div(adds(ys)); hits = []
  for diff in [False]*10 + [True]*10:
    a = random.sample(ys, 20)
    b = [y + diff*sd/2 for y in random.sample(ys, 20)]
    hits += [m(sorted(a), sorted(b)) != diff]
  return 100 * mean(hits)

# --- flow: decide on the spot, as rows stream in -------------------
def flow(t, m):
  "Win of the row m keeps from a stream of 100 (no going back)."
  y = Y(t); return win(t)(m(shuffle(t.rows)[:100], y))

def look(frac):
  "Secretary rule: watch frac, then take first row beating all watched."
  def f(rows, y):
    n = max(1, int(frac(len(rows))))
    lo = min(map(y, rows[:n]))
    return next((r for r in rows[n:] if y(r) < lo), rows[-1])
  return f

def below_sd(rows, y):
  "Take the first row a sd better than the running mean (after 10)."
  seen = Num()
  for i,r in enumerate(rows):
    if i >= 10 and y(r) < mid(seen) - div(seen): return r
    seen = add(seen, y(r))
  return rows[-1]

# --- blame: why are the bad rows bad? ------------------------------
def blame(t, m):
  "100 * (mean y of held-out rows m blames - mean y of all held-out)."
  y = Y(t); train, test = halves(t); rule = m(train, y)
  bad = [r for r in test if rule(r)]
  return 100*(mean(map(y,bad)) - mean(map(y,test))) if bad else 0

def worst_cut(train, y):
  "The one cut (either side, >= 10% of rows) with the worst mean y."
  rows = train.rows; total = adds(rows, f=y); out = (-1, None)
  for at in train.cols.x:
    for cut,yes,no in cuts(train.cols.all[at], at, rows, y, total):
      for side,s in [(True,yes), (False,no)]:
        if size(s) >= len(rows)/10 and mid(s) > out[0]:
          out = (mid(s), (cut, side))
  if not out[1]: return lambda r: False
  cut, side = out[1]
  return lambda r: selects(cut, r) == side

def worst_leaf(train, y):
  "The tree leaf (of >= the.leaf rows) with the worst mean y."
  T = Tree(train, y)
  leaves = lambda n: [n] if not n.cut else leaves(n.yes) + leaves(n.no)
  bad = max((n for n in leaves(T) if n.n >= the.leaf),
            key=lambda n: mid(n.y), default=T)
  return lambda r: leaf(T,r) is bad

# --- justify: short, faithful explanations -------------------------
def shallow(frac):
  "Tree, leaves >= frac of rows (smaller=shorter), scored like guess."
  def learn(train, y):
    keep, the.leaf = the.leaf, max(2, int(frac * len(train.rows)))
    try: return treeg(train, y)
    finally: the.leaf = keep
  return learn

# --- choose: find the best, labelling few --------------------------
def choose(t, m):
  "Win of the best of the rows m labels."
  return win(t)(min(m(t), key=Y(t)))

# --- fix: the change that most improves a row ----------------------
def fix(t, m):
  "100 * mean (y(r)-y(fix r))/(mu-lo), 30 held-out rows, y via nearest."
  y = Y(t); train, test = halves(t)
  lab = random.sample(train.rows, min(the.budget, len(train.rows)))
  f = m(t, lab, y); ys = list(map(y, t.rows))
  mu, lo = mean(ys), min(ys)
  def ref(x, r): return y(min((s for s in test if s is not r),
                              key=lambda s: distx(t,x,s)))
  return 100 * mean((ref(r,r) - ref(f(r), r)) / (mu - lo + 1e-32)
                    for r in random.sample(test, min(30, len(test))))

def treatk(k):
  def f(t, lab, y): _, p = treat(t, lab); return lambda r: p(r, k)
  return f

def copy_better(t, lab, y):
  "Copy the x's of the nearest label better than r's nearest label."
  def f(r):
    near = min(lab, key=lambda s: distx(t,r,s))
    up = [s for s in lab if y(s) < y(near)] or [near]
    s = min(up, key=lambda s: distx(t,r,s)); new = r[:]
    for at in t.cols.x: new[at] = s[at]
    return new
  return f

# --- spot: find the typos and the scams ----------------------------
def spot(t, m):
  "100 * share of 10 corrupted rows in m's 10 oddest, of 200 rows."
  rows = [r[:] for r in shuffle(t.rows)[:200]]; bad = rows[:10]
  for r in bad:
    at = random.choice([a for a in t.cols.x if r[a] != "?"])
    r[at] = r[at]*10 + 1 if type(t.cols.all[at]) is tuple else "zz"
  tt = clone(t, rows); odd = m(tt)
  top = sorted(rows, key=odd, reverse=True)[:10]
  return 100 * len({id(r) for r in top} & {id(r) for r in bad}) / 10

def far(k, t):
  "Oddness: mean distance to the k nearest other rows (None = all)."
  def f(r):
    return mean(sorted(distx(t,r,s) for s in t.rows if s is not r)[:k])
  return f

def unlikely(t):
  return lambda r: -likes(t, r, len(t.rows), 1)

# --- race: our chooser against the field ---------------------------
def race(t, m):
  "Win of m's best row (if made up, judged by its nearest real row)."
  rs = shuffle(t.rows); known = clone(t, rs[:the.known])
  best = m(t, known, rs[the.known:])
  real = min(t.rows, key=lambda r: distx(t, best, r))
  return win(t)(real)

def opt(run):
  "An optimizer, steered by an oracle of the known labels."
  return lambda t, known, rest: last(run(clone(t,rest), oracle(known)))[1]

# --- option helpers (named, so SKILLS needs no lambdas) -----------
def ranked(t):   return sorted(t.rows, key=Y(t))             # every label
def shuffled(t): return shuffle(t.rows)
def over_e(n):   return n / math.e
def first(rows, y): return rows[0]
def gap(a, b):   return abs(mean(a) - mean(b))
def under(stat, key, a, b): return stat(a, b) <= vars(the)[key]
def bayes(t):    return seek(t, acquire=bayesian)
def sampled(t):  return random.sample(t.rows, the.budget)
def seek1(t, known, rest): return seek(t, rest)[0]
def best_known(t, known, rest): return min(known.rows, key=Y(known))

def coin(train, y):
  "Blame 30% of rows, at random."
  def f(r): return random.random() < .3
  return f

def unchanged(t, lab, y):
  "Fix nothing."
  def f(r): return r
  return f

def noise(t):
  "Score oddness at random."
  def f(r): return random.random()
  return f

# -------------------------------------------------------------------
SKILLS = dict(
  # find the unusually great rows
  remember = up(remember)
    | best("sorted", ranked)                        # every label
    | seek                                          # the.budget labels
    | ("tree",   tree_rank)                         # those + a model
    | ("random", shuffled),

  # predict y for unseen rows
  guess = down(guess)
    | best("tree", treeg)
    | ("nn1",  knng(1,"u"))
    | ("tri4", knng(4,"t"))
    | ("mean", meang),

  # say when "better" is real
  certify = up(certify)
    | same
    | ("cliffs", under, cliffs, "cliffs")
    | best("ks", under, ks, "ks")
    | ("eps",    under, gap, "eps"),

  # decide on the spot, as rows stream in
  flow = up(flow)
    | best("e", look(over_e))                       # 37% rule
    | ("sqrt", look(sqrt))
    | ("sd",   below_sd)
    | first,

  # why are the bad rows bad?
  blame = up(blame)
    | ("cut",    worst_cut)
    | best("leaf", worst_leaf)
    | ("random", coin),

  # short, faithful explanations
  justify = down(guess)
    | ("n/4",  shallow(1/4))
    | ("n/8",  shallow(1/8))
    | ("n/16", shallow(1/16))
    | best("n/32", shallow(1/32)),

  # find the best, labelling few
  choose = up(choose)
    | seek
    | best(bayes)
    | ("random", sampled),

  # the change that most improves a row
  fix = up(fix)
    | ("treat1", treatk(1))
    | best("treat4", treatk(4))
    | ("copy",   copy_better)
    | ("none",   unchanged),

  # find the typos and the scams
  spot = up(spot)
    | ("knn",    far, 1)
    | ("all",    far, None)
    | best("nb", unlikely)
    | ("random", noise),

  # our chooser against the field
  race = up(race)
    | best("seek", seek1)
    | ("sa",    opt(sa))
    | ("ls",    opt(ls))
    | ("de",    opt(de))
    | ("known", best_known))

def asks(asks, repeats=5):
  "asks = {skill or (skill,n): text}. Per ask: best option, mean score."
  t = data()
  for key, ask in asks.items():
    name = key if type(key) is str else key[0]; s = SKILLS[name]
    score = mean(s.eval(t, s.opts[s.best]) for _ in range(repeats))
    print(f"{name:8} {s.best:6} {score:6.1f}{' v'[not s.more]} {ask}")

if __name__ == "__main__": cli(sys.argv[1:], globals())
