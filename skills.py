#!/usr/bin/env -S python3 -B
# vim: set et ts=2 sw=2 sts=2 cc=75 :
"skills.py: the ten skills of the uproj.md task tables (remember, guess,"
"certify, flow, blame, justify, choose, fix, spot, race). Each skill has"
"an eval procedure, eval(t, option) -> score in 0..100ish, and options"
"(other ways to do it). skills_eg.py races the options; .best is the"
"winner. The domain files (cars, dbms, projects) just name the asks."
from core import *
from tree import Tree, leaf, cuts, selects
from plan import seek, bayesian, win, treat
from knn  import knn, KERNELS
from bayes import likes
from opt  import sa, ls, de, last, oracle

def Y(t):
  "disty on t, cached per row."
  d = {id(r): disty(t,r) for r in t.rows}
  return lambda r: d[id(r)] if id(r) in d else disty(t,r)

def Skill(more, eval, best, **opts):
  return o(more=more, eval=eval, best=best, opts=opts)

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
  "100 * how often m is right: two samples of y, alike or shifted"
  "by sd/2."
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
  "Secretary rule: watch frac of the stream, then take the first row"
  "better than all watched."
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
  "Tree whose leaves hold at least frac of the rows (smaller=shorter"
  "explanations), scored like guess."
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
  "100 * mean gain over 30 held-out rows: (y(r) - y(fixed r)) / (mu -"
  "lo), y of a row = y of its nearest held-out neighbour."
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
  "100 * share of 10 corrupted rows (one x * 10, or 'zz') in m's 10"
  "oddest, among 200 rows."
  rows = [r[:] for r in shuffle(t.rows)[:200]]; bad = rows[:10]
  for r in bad:
    at = random.choice([a for a in t.cols.x if r[a] != "?"])
    r[at] = r[at]*10 + 1 if type(t.cols.all[at]) is tuple else "zz"
  tt = clone(t, rows); odd = m(tt)
  top = sorted(rows, key=odd, reverse=True)[:10]
  return 100 * len({id(r) for r in top} & {id(r) for r in bad}) / 10

def far_knn(t):
  return lambda r: min(distx(t,r,s) for s in t.rows if s is not r)

def far_mid(t):
  c = mid(t); return lambda r: distx(t,r,c)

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

# -------------------------------------------------------------------
SKILLS = dict(
  remember = Skill(True, remember, "sorted",
    sorted = lambda t: sorted(t.rows, key=Y(t)),     # every label
    seek   = lambda t: seek(t),                      # the.budget labels
    tree   = tree_rank,                              # those + a model
    random = lambda t: shuffle(t.rows)),
  guess = Skill(False, guess, "tree",
    tree = treeg, nn1 = knng(1,"u"), tri4 = knng(4,"t"), mean = meang),
  certify = Skill(True, certify, "ks",
    same   = same,
    cliffs = lambda a,b: cliffs(a,b) <= the.cliffs,
    ks     = lambda a,b: ks(a,b) <= the.ks,
    eps    = lambda a,b: abs(mean(a) - mean(b)) <= the.eps),
  flow = Skill(True, flow, "e",
    e    = look(lambda n: n/math.e),                 # 37% rule
    sqrt = look(lambda n: sqrt(n)),
    sd   = below_sd,
    first = lambda rows, y: rows[0]),
  blame = Skill(True, blame, "leaf",
    cut = worst_cut, leaf = worst_leaf,
    random = lambda train, y: lambda r: random.random() < .3),
  justify = Skill(False, guess, "n/32",
    **{"n/4": shallow(1/4), "n/8": shallow(1/8), "n/16": shallow(1/16),
       "n/32": shallow(1/32)}),
  choose = Skill(True, choose, "bayes",
    seek   = lambda t: seek(t),
    bayes  = lambda t: seek(t, acquire=bayesian),
    random = lambda t: random.sample(t.rows, the.budget)),
  fix = Skill(True, fix, "treat4",
    treat1 = treatk(1), treat4 = treatk(4), copy = copy_better,
    none   = lambda t, lab, y: lambda r: r),
  spot = Skill(True, spot, "nb",
    knn = far_knn, mid = far_mid, nb = unlikely,
    random = lambda t: lambda r: random.random()),
  race = Skill(True, race, "seek",
    seek  = lambda t, known, rest: seek(t, rest)[0],
    sa    = opt(sa), ls = opt(ls), de = opt(de),
    known = lambda t, known, rest: min(known.rows, key=Y(known))))

def asks(asks, repeats=5):
  "For a domain's ten asks (in SKILLS order): ask, skill, best option,"
  "and its mean score over repeats (v = smaller is better)."
  t = data()
  for ask,(name,s) in zip(asks, SKILLS.items()):
    score = mean(s.eval(t, s.opts[s.best]) for _ in range(repeats))
    print(f"{name:8} {s.best:6} {score:6.1f}{' v'[not s.more]} {ask}")
