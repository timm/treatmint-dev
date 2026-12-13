#!/usr/bin/env -S python3 -B
# vim: set et ts=2 sw=2 sts=2 cc=75 :
"""
skills.py : treatmint's ten skills: queries where reading y costs a label
(c) 2026 Tim Menzies <timm@ieee.org>, MIT license
"""
from core import *
from tree import Tree, leaf, cuts, selects
from optimize import seek, centroid, bayesian
from plan import treat
from nn   import knn, KERNELS
from bayes import likes
from rivals import sa, ls, de, last, oracle
from functools import partial

def Y(t):
  "disty on t, cached per row."
  d = {id(r): disty(t,r) for r in t.rows}
  return lambda r: d[id(r)] if id(r) in d else disty(t,r)

class Skill:
  "eval, more (bigger=better?), opts. `| f` or `| (name, f, args..)`."
  def __init__(i, eval, more):
    "Start with an eval, a direction, and no options."
    i.eval, i.more, i.best = eval, more, None
    i.opts, i.ceilings = {}, set()
  def __or__(i, x):
    "Add option x; note if it is marked best or a ceiling."
    mark = type(x); x = x.x if mark in (Best, Ceiling) else x
    name, f, *args = x if type(x) is tuple else (x.__name__, x)
    if args: f = partial(f, *args)        # (name,f,a,b) => f(a,b,...)
    i.opts[name] = f
    if mark is Best: i.best = name
    if mark is Ceiling: i.ceilings.add(name)
    return i

class Best:
  "Marks the option a skill uses by default: `| best(f)`."
  def __init__(i, *x): i.x = x if len(x) > 1 else x[0]

class Ceiling(Best):
  "Marks an option that reads every label: shown, but never the best."

best, ceiling = Best, Ceiling
def up(f):
  "Start a skill where bigger scores are better."
  return Skill(f, True)

def down(f):
  "Start a skill where smaller scores are better."
  return Skill(f, False)

# --- slots: label >> model (each skill's eval then scores and picks) -
class Plan:
  "A sentence: which rows to label, then what to learn from them."
  def __init__(i, label, learn=None): i.label, i.learn = label, learn
  def __rshift__(i, learn): return Plan(i.label, learn)

def labels(acquire):
  "Label the.budget rows: a few at random, then those acquire likes."
  def f(t): return seek(t, acquire=acquire)
  return Plan(f)

def _every(t): return t.rows
def _nobody(t): return []
every, nobody = Plan(_every), Plan(_nobody)     # all labels; no labels

def rand(*_):
  "Fits any slot: an acquirer, a learner or a scorer that knows nothing."
  def f(*_): return random.random()
  return f

# Learners: f(train, y) -> (row -> predicted y). Only truth may read y
# outside train.
def truth(train, y):
  "The ceiling: the real y, as if every label were free."
  return y

def seen(train, y):
  "No model: a labelled row's own y; unlabelled rows rank last."
  ids = {id(r) for r in train.rows}
  def f(r): return y(r) if id(r) in ids else 1e32
  return f

def tree(train, y):
  "Regression tree on the labelled rows; predict the leaf's mid."
  T = Tree(train, y)
  def f(r): return mid(leaf(T,r).y)
  return f

def near(k, kern):
  "k nearest labelled rows, kernel-weighted."
  def learn(train, y):
    def f(r):
      rs = sorted((distx(train,r,s), y(s)) for s in train.rows)
      return knn(rs[:k+1], k, KERNELS[kern])
    return f
  return learn

def average(train, y):
  "Predict the mean y of the labelled rows, for every row."
  mu = mean(map(y, train.rows))
  def f(r): return mu
  return f

def shallow(frac):
  "Tree, leaves >= frac of rows (smaller frac = longer explanations)."
  def learn(train, y):
    keep, the.leaf = the.leaf, max(2, int(frac * len(train.rows)))
    try: return tree(train, y)
    finally: the.leaf = keep
  return learn

# --- remember: find the unusually great rows -----------------------
def remember(t, p):
  "Mean win of the 10 rows ranked best by plan p's labels and model."
  g = p.learn(clone(t, p.label(t)), Y(t)); w = win(t)
  return mean(map(w, sorted(t.rows, key=g)[:10]))

# --- guess: predict y for unseen rows ------------------------------
def guess(t, m):
  "100 * mae(m) / mae(train mean) on a held-out half (smaller=better)."
  y = Y(t); train, test = halves(t); f = m(train, y)
  mu = mean(map(y, train.rows))
  err = lambda g: mean(abs(g(r) - y(r)) for r in test)
  return 100 * err(f) / (err(lambda r: mu) + 1e-32)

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
# (its options are shallow trees; it is scored like guess)
# --- choose: find the best, labelling few --------------------------
def choose(t, p):
  "Win of the best of the rows plan p labels."
  return win(t)(min(p.label(t), key=Y(t)))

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
  "Fix a row with the k-th plan from plan.py's treat."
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
  "Oddness: minus the row's Naive Bayes log likelihood."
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
def over_e(n): return n / math.e

def first(rows, y): return rows[0]

def gap(a, b): return abs(mean(a) - mean(b))

def under(stat, key, a, b):
  "True if stat(a, b) is at most the setting named key."
  return stat(a, b) <= vars(the)[key]

def seek1(t, known, rest):
  "The best row that seek finds among rest."
  return seek(t, rest)[0]

def best_known(t, known, rest): return min(known.rows, key=Y(known))

def coin(train, y):
  "Blame 30% of rows, at random."
  def f(r): return random.random() < .3
  return f

def unchanged(t, lab, y):
  "Fix nothing."
  def f(r): return r
  return f

# -------------------------------------------------------------------
# Each skill is a SQL query made hard because reading y costs a label.
# Options fill the slots (label >> model); the skill scores and picks.
SKILLS = dict(
  # SELECT * FROM rows ORDER BY y LIMIT 10
  #   -- y is costly: label a few, model them, order by the guess
  remember = up(remember)
    | ceiling("sorted", every >> truth)             # labels are free
    | best("seek",  labels(centroid) >> seen)       # no model
    | ("tree",   labels(centroid) >> tree)
    | ("nn1",    labels(centroid) >> near(1,"u"))
    | ("rtree",  labels(rand) >> tree)              # random labels
    | ("random", nobody >> rand),

  # SELECT y FROM rows WHERE unseen
  #   -- label half; a model's guess stands in for y
  guess = down(guess)
    | ceiling(truth)
    | best(tree)
    | ("nn1",    near(1,"u"))
    | ("tri4",   near(4,"t"))
    | ("mean",   average)
    | ("random", rand),

  # SELECT avg(y) FROM a;  SELECT avg(y) FROM b
  #   -- is the gap between the two real, or noise?
  certify = up(certify)
    | same
    | ("cliffs", under, cliffs, "cliffs")
    | best("ks", under, ks, "ks")
    | ("eps",    under, gap, "eps"),

  # SELECT * FROM stream ORDER BY y LIMIT 1
  #   -- one pass: take a row or lose it, no going back
  flow = up(flow)
    | best("e", look(over_e))                       # 37% rule
    | ("sqrt", look(sqrt))
    | ("sd",   below_sd)
    | first,

  # SELECT * FROM rows WHERE rule
  #   -- learn the rule that selects the rows with bad y
  blame = up(blame)
    | ("cut",    worst_cut)
    | best("leaf", worst_leaf)
    | ("random", coin),

  # SELECT y FROM rows WHERE unseen
  #   -- as guess, but the model must be short enough to read
  justify = down(guess)
    | ("n/4",  shallow(1/4))
    | ("n/8",  shallow(1/8))
    | ("n/16", shallow(1/16))
    | best("n/32", shallow(1/32)),

  # SELECT * FROM rows ORDER BY y LIMIT 1
  #   -- with only the.budget labels: which rows to label?
  choose = up(choose)
    | ("seek",   labels(centroid))
    | best("bayes", labels(bayesian))
    | ("random", labels(rand)),

  # UPDATE rows SET x = better_x
  #   -- learn which change to a row's x improves its y
  fix = up(fix)
    | ("treat1", treatk(1))
    | best("treat4", treatk(4))
    | ("copy",   copy_better)
    | ("none",   unchanged),

  # SELECT * FROM rows ORDER BY oddness DESC LIMIT 10
  #   -- no y at all: what makes a row odd?
  spot = up(spot)
    | ("knn",    far, 1)
    | ("all",    far, None)
    | best("nb", unlikely)
    | ("random", rand),

  # EXPLAIN SELECT * FROM rows ORDER BY y LIMIT 1
  #   -- many plans for one query: which finds the better row?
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
