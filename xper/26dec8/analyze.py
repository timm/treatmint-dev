#!/usr/bin/env python3 -B
"analyze.py: reuse hypothesis. Per position: median over runs of cost,"
"tokens, LOC, reuse. Then rank correlation of position vs each metric."
import json, sys, statistics as st
rs = [json.loads(l) for l in open(sys.argv[1] if sys.argv[1:] else
                                   "results.jsonl")]
M = dict(usd=lambda r: r["usd"] or 0, model_s=lambda r: r["secs"],
         out_tok=lambda r: r["out"] or 0, turns=lambda r: r["turns"] or 0,
         added=lambda r: r["added"], deleted=lambda r: r["deleted"],
         reused=lambda r: r["reused"],
         reads=lambda r: sum(v for k,v in r["tools"].items()
                             if k in ("Read","Grep","Glob")),
         writes=lambda r: sum(v for k,v in r["tools"].items()
                              if k in ("Write","Edit")),
         bash=lambda r: r["tools"].get("Bash", 0),
         passed=lambda r: int(r["passed"]))
def ranks(xs):
  s = sorted(range(len(xs)), key=lambda i: xs[i]); r = [0]*len(xs); i = 0
  while i < len(s):
    j = i
    while j+1 < len(s) and xs[s[j+1]] == xs[s[i]]: j += 1
    for k in range(i, j+1): r[s[k]] = (i+j)/2
    i = j+1
  return r
def spearman(xs, ys):
  a, b = ranks(xs), ranks(ys); ma, mb = st.mean(a), st.mean(b)
  num = sum((x-ma)*(y-mb) for x,y in zip(a,b))
  den = (sum((x-ma)**2 for x in a) * sum((y-mb)**2 for y in b))**.5
  return num/den if den else 0
pos = sorted({r["pos"] for r in rs})
print(f"{'pos':>3} {'skill':8}" + "".join(f"{k:>8}" for k in M))
for p in pos:
  g = [r for r in rs if r["pos"] == p]
  print(f"{p:>3} {g[0]['skill']:8}" + "".join(
    f"{st.median(map(f,g)):8.2f}" if k=="usd" else
    f"{st.median(map(f,g)):8.0f}" for k,f in M.items()))
print(f"{'':12}" + "".join(f"{'-'*7:>8}" for _ in M))
print(f"{'rho(pos)':12}" + "".join(
  f"{spearman([r['pos'] for r in rs], [f(r) for r in rs]):8.2f}"
  for f in M.values()))
runs = sorted({r["run"] for r in rs})
print("\nper run: $", {k: round(sum(M['usd'](r) for r in rs
      if r['run']==k),2) for k in runs},
      " LOC+", {k: sum(r['added'] for r in rs if r['run']==k) for k in runs})
print("total $%.2f, tasks %d, passed %d" % (sum(M['usd'](r) for r in rs),
      len(rs), sum(r['passed'] for r in rs)))
