#!/usr/bin/env -S python3 -B
# vim: set et ts=2 sw=2 sts=2 cc=75 :
"""
projects.py : treatmint's project estimation: ten asks, on nasa93dem
(c) 2026 Tim Menzies <timm@ieee.org>, MIT license
"""
from skills import *

ASKS = dict(                    # skill = its ask
  remember = 'From 93 past projects, find the unusually productive',
  guess    = 'Guess effort and defects before the project starts',
  certify  = 'Say when one practice really beats another',
  flow     = 'Assess new project proposals as they arrive',
  blame    = 'Say why the troubled projects blew their budgets',
  justify  = 'Justify an estimate to a skeptical manager',
  choose   = 'Find project settings giving most code for least pain',
  fix      = 'Find the cheapest process change rescuing a risky project',
  spot     = 'Spot a project record that is a typo, or a lie',
  race     = "Race our estimator against the field's best")

def test_asks():
  "Each ask: its skill, the best option, that option's score."
  the.file = "~/gits/moot/optimize/process/nasa93dem.csv"
  asks(ASKS)

if __name__ == "__main__": cli(sys.argv[1:], globals())
