#!/usr/bin/env -S python3 -B
# vim: set et ts=2 sw=2 sts=2 cc=75 :
"""
skills_eg.py : treatmint's races of each skill's options
(c) 2026 Tim Menzies <timm@ieee.org>, MIT license

Options:
  repeats=10       evals per (option, data)
"""
from skills import *

DATA = ["misc/auto93", "config/SS-M", "process/nasa93dem"]
the = settings(__doc__)

def race_skill(name):
  "One report line per data set, one column per option."
  s = SKILLS[name]; got = []
  def one(t):
    got.append([])
    for k,m in s.opts.items():
      for _ in range(the.repeats):
        got[-1].append((k, s.eval(t,m))); yield got[-1][-1]
  def fair(kvs): return (kv for kv in kvs if kv[0] not in s.ceilings)
  print(f"\n{name}: {s.eval.__doc__}")
  wins = rank(one, csvs(DATA, "optimize"), s.more, round, eps=1)
  if s.ceilings:
    print("without ceilings:")
    wins = rank(fair, zip(DATA, got), s.more, round, eps=1)
  assert wins[s.best] == max(wins.values()), f"best is not {s.best}"
  return wins

def test_rand():
  "rand: one helper, any signature, floats in 0..1."
  g = rand(1, 2, 3); xs = [g(), g("a"), g(1, 2)]
  assert all(0 <= x <= 1 for x in xs)

def test_ceiling():
  "Ceilings are options, but never a skill's best."
  s = up(remember) | ceiling(truth) | best(rand)
  assert "truth" in s.opts and s.ceilings == {"truth"}
  assert s.best == "rand"

def test_plan():
  "label >> model: a labeller, then a learner, as one sentence."
  t = data(); p = labels(centroid) >> tree
  lab = p.label(t); g = p.learn(clone(t, lab), Y(t))
  assert len(lab) == the.budget and type(g(t.rows[0])) in (int, float)
  assert len(every.label(t)) == len(t.rows) and nobody.label(t) == []

def test_learners():
  "Every learner gives a number per row; shallow restores the.leaf."
  t = data(); y = Y(t); leaf0 = the.leaf
  for f in [tree, average, rand, truth, near(1,"u"), shallow(1/8)]:
    g = f(t, y)
    assert all(type(g(r)) in (int, float) for r in t.rows[:5])
  assert the.leaf == leaf0

def test_noleak():
  "truth scores 0 on guess (the ceiling); tree does not."
  t = data(); assert guess(t, truth) == 0 and guess(t, tree) > 0

def test_truth():
  "remember with every >> truth = ORDER BY y LIMIT 10, labels free."
  t = data(); w = win(t); top = sorted(t.rows, key=Y(t))[:10]
  assert remember(t, every >> truth) == mean(map(w, top))

def test_acquire():
  "Guided labelling is no worse than random (median of 9, auto93)."
  t = data()
  mid9 = lambda p: sorted(choose(t, p) for _ in range(9))[4]
  assert mid9(labels(centroid)) >= mid9(labels(rand))

def test_baselines():
  "spot's floor is rand; blame keeps coin (rand would blame all rows)."
  assert SKILLS["spot"].opts["random"] is rand
  assert SKILLS["blame"].opts["random"] is coin

def test_remember():
  "remember: find the unusually great rows."
  race_skill("remember")
def test_guess():
  "guess: predict y for unseen rows."
  race_skill("guess")
def test_certify():
  "certify: say when 'better' is real."
  race_skill("certify")
def test_flow():
  "flow: decide on the spot, as rows stream in."
  race_skill("flow")
def test_blame():
  "blame: why are the bad rows bad?"
  race_skill("blame")
def test_justify():
  "justify: short, faithful explanations."
  race_skill("justify")
def test_choose():
  "choose: find the best, labelling few."
  race_skill("choose")
def test_fix():
  "fix: the change that most improves a row."
  race_skill("fix")
def test_spot():
  "spot: find the typos and the scams."
  race_skill("spot")
def test_race():
  "race: our chooser against the field."
  race_skill("race")

if __name__ == "__main__": cli(sys.argv[1:], globals())
