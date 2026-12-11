#!/usr/bin/env -S python3 -B
# vim: set et ts=2 sw=2 sts=2 cc=75 :
"""
dbms.py : treatmint's database tuning: ten asks, on SS-M
(c) 2026 Tim Menzies <timm@ieee.org>, MIT license
"""
from skills import *

ASKS = dict(                    # skill = its ask
  remember = 'From 800+ configs, find the unusually green ones',
  guess    = 'Guess the energy bill before running the benchmark',
  certify  = 'Say when "faster" is real, and when it is noise',
  flow     = 'Judge configs as benchmark results stream in',
  blame    = 'Say why the slow configs burn so much cpu',
  justify  = 'Justify a recommended config to a skeptical admin',
  choose   = 'Find the best config, benchmarking very few',
  fix      = 'Find the smallest settings change that fixes a slow box',
  spot     = 'Spot a benchmark run that looks like a glitch',
  race     = "Race our tuner against the field's best")

def test_asks():
  "Each ask: its skill, the best option, that option's score."
  the.file = "~/gits/moot/optimize/config/SS-M.csv"
  asks(ASKS)

if __name__ == "__main__": cli(sys.argv[1:], globals())
