#!/usr/bin/env -S python3 -B
# vim: set et ts=2 sw=2 sts=2 cc=75 :
"""
projects.py : treatmint's project estimation: ten asks, on nasa93dem
(c) 2026 Tim Menzies <timm@ieee.org>, MIT license
"""
from skills import *

ASKS = [                        # one per skill, in SKILLS order
  'From 93 past projects, find the unusually productive',
  'Guess effort and defects before the project starts',
  'Say when one practice really beats another',
  'Assess new project proposals as they arrive',
  'Say why the troubled projects blew their budgets',
  'Justify an estimate to a skeptical manager',
  'Find project settings giving most code for least pain',
  'Find the cheapest process change rescuing a risky project',
  'Spot a project record that is a typo, or a lie',
  "Race our estimator against the field's best",
]

def test_asks():
  "Each ask: its skill, the best option, that option's score."
  the.file = "~/gits/moot/optimize/process/nasa93dem.csv"
  asks(ASKS)

if __name__ == "__main__": cli(sys.argv[1:], globals())
