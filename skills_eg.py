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
  s = SKILLS[name]
  R = range(the.repeats)
  one = lambda t: ((k, s.eval(t,m)) for k,m in s.opts.items() for _ in R)
  print(f"\n{name}: {s.eval.__doc__}")
  wins = rank(one, csvs(DATA, "optimize"), s.more, round, eps=1)
  assert wins[s.best] == max(wins.values()), f"best is not {s.best}"
  return wins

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
