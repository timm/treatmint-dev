#!/usr/bin/env -S python3 -B
# vim: set et ts=2 sw=2 sts=2 cc=75 :
"""
ten.py : ten skills, each a recipe over a few shared steps (core + plan)
(c) 2026 Tim Menzies <timm@ieee.org>, MIT license

Options:
  repeats=20       runs per way, when certifying
  fixes=4          ranges a fix may change
"""
from core import *
import plan as P
import optimize as O

the = settings(__doc__)

class Step:
  "Recipes: `a >> b` is a then b; `a | b` tries both. Steps change s."
  def __init__(i, ways, many=False, post=()):
    i.ways, i.many, i.post = ways, many, post   # ways = [(name, [fn])]
  def __rshift__(i, j):
    return Step([(f"{a} {b}".strip(), f + g) for a,f in i.ways
                                             for b,g in j.ways],
                i.many or j.many, (*i.post, *j.post))
  def __or__(i, j):
    return Step([(a or f[-1].__name__, f) for a,f in i.ways + j.ways],
                i.many or j.many, (*i.post, *j.post))
  def __call__(i, tbl):
    "Run each way (the.repeats times, if certifying): {way: [out]}."
    d = {}
    for name, fs in i.ways:
      for _ in range(the.repeats if i.many else 1):
        s = o(tbl=tbl, out=None)
        for f in fs: f(s)
        d.setdefault(name, []).append(s.out)
    for f in i.post: d = f(d)
    return d

def step(f): return Step([("", [f])])

def Y(s): return lambda r: disty(s.lab, r)

# --- which rows get labels ------------------------------------------
@step
def train(s):
  "Split the rows; only the train half may be labelled."
  s.train, s.test = halves(s.tbl); s.rows = s.train.rows

@step
def some(s):
  "Label the.budget rows, picked at random."
  n = min(the.budget, len(s.rows))
  s.lab = clone(s.tbl, random.sample(s.rows, n))

@step
def seek(s):
  "Label the.budget rows, picked by plan.py's active search."
  s.lab = clone(s.tbl, O.seek(s.tbl, s.rows))

@step
def sort(s):
  "Labelled rows, best first; the top sqrt(n) are best, others rest."
  rows = s.lab.rows; rows.sort(key=Y(s)); n = int(sqrt(len(rows)))
  s.best, s.rest = rows[:n], rows[n:]; s.out = s.best

@step
def test(s):
  "From here on, work on the unlabelled half."
  s.rows = s.test

# --- two models: both guess how good a row is (smaller = better) -----
@step
def near(s):
  "Model: a row is as good as its nearest labelled row."
  s.near  = lambda r: min(s.lab.rows, key=lambda l: distx(s.lab, r, l))
  s.model = lambda r: disty(s.lab, s.near(r))

@step
def treat(s):
  "Model: a row is as good as the ranges it sits in."
  cols = s.lab.cols
  s.bins  = {at: P.borders(cols.all[at], [r[at] for r in s.lab.rows])
             for at in cols.x}
  s.W     = P.contrasts(s.best, s.rest, Y(s), s.bins)
  s.rules = P.rules(s.W); s.out = s.rules
  s.model = lambda r: -sum(w for w,_,_ in ranges(s, r))

def ranges(s, row):
  "(weight, column, range) for each range the row sits in."
  for at,b in s.bins.items():
    v = P.bin(b, row[at]); yield s.W.get((at,v), 0), at, v

# --- tails: one small last step per skill ----------------------------
@step
def first(s):
  "No judgement: keep the first row to arrive."
  s.out = s.rows[0]

@step
def stream(s):
  "One pass, no going back: keep the first row as good as our best."
  ok = max(map(s.model, s.best))
  s.out = next((r for r in s.rows if s.model(r) <= ok), s.rows[-1])

@step
def worst(s):
  "The three ranges most to blame for bad rows."
  s.out = sorted(((w,at,v) for (at,v),w in s.W.items()),
                 key=lambda x: x[0])[:3]

@step
def match(s):
  "Why this verdict: the row's three strongest ranges, good or bad."
  s.row = s.test[0]
  s.out = sorted(ranges(s, s.row), key=lambda x: -abs(x[0]))[:3]

@step
def top(s):
  "Label the the.check rows that the model likes most."
  s.top = sorted(s.rows, key=s.model)[:the.check]
  s.lab = clone(s.tbl, s.lab.rows + s.top)

@step
def pick(s):
  "The best of the rows just labelled."
  s.out = min(s.top, key=Y(s))

@step
def asis(s):
  "Thirty rows, unchanged."
  s.out = s.rows[:30]

@step
def plan(s):
  "Thirty rows, each moved into the the.fixes best ranges."
  s.out = [P.plan(r, s.rules, s.bins, the.fixes) for r in s.rows[:30]]

@step
def far(s):
  "The three rows furthest from anything labelled."
  gap = lambda r: distx(s.lab, r, s.near(r))
  s.out = sorted(s.rows, key=gap)[-3:]

# --- referees: these read labels the analyst never paid for ----------
@step
def err(s):
  "100 * the model's error / the error of always guessing the mean."
  y = Y(s); mu = mean(map(y, s.lab.rows))
  e = lambda g: mean(abs(g(r) - y(r)) for r in s.rows)
  s.out = 100 * e(s.model) / (e(lambda r: mu) + 1e-32)

@step
def win(s):
  "Mean win of out's rows; a made-up row scores as its nearest real."
  w = P.win(s.tbl); ids = set(map(id, s.tbl.rows))
  rows = s.out if type(s.out[0]) is list else [s.out]
  real = lambda r: r if id(r) in ids else min(
                     s.tbl.rows, key=lambda x: distx(s.tbl, r, x))
  s.out = mean(w(real(r)) for r in rows)

def sames(d):
  "{way: scores} -> {way: (median, ranked first?)}, using core's same."
  first = firsts(d, eps=1)
  return {k: (sorted(v)[len(v)//2], k in first) for k,v in d.items()}

certify = Step([("", [])], many=True, post=(sames,))

# --- the ten skills ---------------------------------------------------
remember = train >> seek >> sort

SKILLS = dict(
  remember = remember,
  guess    = remember >> test >> near >> err,
  certify  = train >> (some | seek) >> sort >> win >> certify,
  flow     = remember >> test >> near >> (first | stream) >> win
                      >> certify,
  blame    = remember >> treat >> worst,
  justify  = remember >> treat >> match,
  choose   = remember >> test >> near >> top >> pick,
  fix      = remember >> treat >> test >> (asis | plan) >> win >> certify,
  spot     = remember >> test >> near >> far,
  race     = train >> (some | seek) >> sort >> test >> (near | treat)
                   >> top >> pick >> win >> certify)

# -------------------------------------------------------------------
def say(t, x):
  "Text for one result: a score, a row, some rows, or some ranges."
  if type(x) is tuple: return f"{x[0]:.0f}{'!' if x[1] else ''}"
  if type(x) is not list: return f"{x:.1f}"
  if type(x[0]) is tuple:
    return ", ".join(f"{t.cols.names[at]}={v} ({w:+.2f})" for w,at,v in x)
  w = P.win(t)
  rows = x if type(x[0]) is list else [x]
  return "".join(f"\n    win {w(r):4} {r}" for r in rows)

def show(name):
  "Run one skill on the.file; print each way's result; return them."
  t = data(); d = SKILLS[name](t)
  for way, x in d.items():
    print(f"{name:8} {way:12}", say(t, x if type(x) is tuple else x[0]))
  return d

def test_remember():
  "From 400 cars, find unusually great buys."
  assert len(show("remember")[""][0]) == int(sqrt(the.budget))

def test_guess():
  "Guess the fuel use before we see the sticker. (100 = no skill)"
  assert show("guess")[""][0] < 100

def test_certify():
  "Say when 'better' is real, and when it is noise. (! = ranked first)"
  assert set(show("certify")) == {"some", "seek"}

def test_flow():
  "Decide on the spot as cars arrive one at a time."
  d = show("flow"); assert d["stream"][0] >= d["first"][0]

def test_blame():
  "Say why the bad cars are slow, or thirsty."
  assert all(w < 0 for w,_,_ in show("blame")[""][0])

def test_justify():
  "Justify any verdict to a skeptical buyer."
  assert len(show("justify")[""][0]) == 3

def test_choose():
  "Find the best car, test-driving very few."
  t = data(); assert show("choose")[""][0] in t.rows

def test_fix():
  "Find the cheapest change that fixes this car."
  d = show("fix"); assert d["plan"][0] > d["asis"][0]

def test_spot():
  "Spot a strange car: a typo, or a scam."
  assert len(show("spot")[""][0]) == 3

def test_race():
  "Race our skills against the field's best."
  assert len(show("race")) == 4

if __name__ == "__main__": cli(sys.argv[1:], globals())
