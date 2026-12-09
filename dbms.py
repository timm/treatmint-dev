#!/usr/bin/env -S python3 -B
# vim: set et ts=2 sw=2 sts=2 cc=75 :
"""
dbms.py : treatmint's database tuning: ten asks, on SS-M
(c) 2026 Tim Menzies <timm@ieee.org>, MIT license
"""
from skills import *

ASKS = [                        # one per skill, in SKILLS order
  'From 800+ configs, find the unusually green ones',
  'Guess the energy bill before running the benchmark',
  'Say when "faster" is real, and when it is noise',
  'Judge configs as benchmark results stream in',
  'Say why the slow configs burn so much cpu',
  'Justify a recommended config to a skeptical admin',
  'Find the best config, benchmarking very few',
  'Find the smallest settings change that fixes a slow box',
  'Spot a benchmark run that looks like a glitch',
  "Race our tuner against the field's best",
]

def test_asks():
  "Each ask: its skill, the best option, that option's score."
  the.file = "~/gits/moot/optimize/config/SS-M.csv"
  asks(ASKS)

if __name__ == "__main__": cli(sys.argv[1:], globals())
