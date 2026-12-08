#!/usr/bin/env -S python3 -B
# vim: set et ts=2 sw=2 sts=2 cc=75 :
"skills_eg.py: for each skill, race its options on the three task-table"
"data sets (cars, database, projects); `report` ranks them. The winner"
"should be that skill's .best in skills.py."
from skills import *

DATA = ["misc/auto93", "config/SS-M", "process/nasa93dem"]
the.repeats = 10                # evals per (option, data)

def race_skill(name):
  "One report line per data set, one column per option."
  s = SKILLS[name]
  def each():
    for f in DATA:
      t = data(f"~/gits/moot/optimize/{f}.csv")
      R = range(the.repeats)
      yield f.split("/")[-1], {k: [s.eval(t,m) for _ in R]
                               for k,m in s.opts.items()}
  print(f"\n{name}: {s.eval.__doc__}")
  wins = report(each, more=s.more, f=round, eps=1)
  assert wins[s.best] == max(wins.values()), f"best is not {s.best}"
  return wins

def test_remember(): race_skill("remember")
def test_guess():    race_skill("guess")
def test_certify():  race_skill("certify")
def test_flow():     race_skill("flow")
def test_blame():    race_skill("blame")
def test_justify():  race_skill("justify")
def test_choose():   race_skill("choose")
def test_fix():      race_skill("fix")
def test_spot():     race_skill("spot")
def test_race():     race_skill("race")

if __name__ == "__main__": cli(sys.argv[1:], globals())
