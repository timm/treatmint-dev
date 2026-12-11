#!/usr/bin/env -S python3 -B
# vim: set et ts=2 sw=2 sts=2 cc=75 :
"""
cars.py : treatmint's car yard: ten asks, on 398 cars
(c) 2026 Tim Menzies <timm@ieee.org>, MIT license
"""
from skills import *

ASKS = dict(                    # skill = its ask
  remember = 'From 400 cars, find unusually great buys.',
  guess    = 'Guess the fuel use before we see the sticker',
  certify  = 'Say when "better" is real, and when it is noise',
  flow     = 'Decide on the spot as cars arrive one at a time',
  blame    = 'Say why the bad cars are slow, or thirsty',
  justify  = 'Justify any verdict to a skeptical buyer',
  choose   = 'Find the best car, test-driving very few',
  fix      = 'Find the cheapest change that fixes this car',
  spot     = 'Spot a strange car: a typo, or a scam',
  race     = "Race our skills against the field's best")

def test_asks():
  "Each ask: its skill, the best option, that option's score."
  the.file = "~/gits/moot/optimize/misc/auto93.csv"
  asks(ASKS)

if __name__ == "__main__": cli(sys.argv[1:], globals())
