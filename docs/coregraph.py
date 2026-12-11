#!/usr/bin/env -S python3 -B
# vim: set et ts=2 sw=2 sts=2 cc=75 :
"""
coregraph.py : build docs/core.html, a call graph and tutorial of core.py
(c) 2026 Tim Menzies <timm@ieee.org>, MIT license

Usage: ./docs/coregraph.py     (rewrites docs/core.html)
"""
import ast, html, io, json, keyword, os, random, re, sys, tokenize
from statistics import mean

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

GROUPS = ["Settings and input", "Num and Sym", "Tables", "Summaries",
          "Distance", "Stats and experiments", "Tests and command line"]

GLOSS = dict(  # one-liners for names with no docstring
  Sym    = "Summary of symbols: a dict of value -> count.",
  Num    = "Summary of numbers: the tuple (n, mu, m2).",
  test_h = "Alias for test_help.",
  mean   = "Average of some numbers.",
  shuffle= "A shuffled copy of a list.",
  data   = "Load a csv file (default: the.file) into a table.",
  sub    = "Remove v: add with inc=-1.",
  size   = "How many values a Num or Sym has seen.",
  clone  = "New table with the same header, and maybe some rows.",
  Cols   = "Summaries for all columns; notes which are x, y, klass.",
  stdev  = "Standard deviation of a Num.",
  count  = "Sym after adding v (inc=1) or taking it away (inc=-1).",
  _file  = "The 'x.py' named in a docstring's header line.",
  distx    = "Distance between two rows, over the x columns.",
  minkowski= "Combine per-column distances with exponent the.p.",
  div      = "Spread: standard deviation of a Num, entropy of a Sym.",
  mid      = "Central tendency: mean of a Num, mode of a Sym.",
  adds     = "Add many values to a summary (default: a new Num).",
  TbL      = "Table: rows plus column summaries, from a header then rows.",
  Col      = "A Num if the name starts upper case, else a Sym.",
  entropy  = "Entropy (in bits) of a Sym's counts.",
  coerce   = "String to int, else float, else the stripped string.")

def paint(src, fns):
  "Python source as html, with spans for the page's syntax colours."
  spans, out = {}, []
  toks = list(tokenize.generate_tokens(io.StringIO(src).readline))
  for k, t in enumerate(toks):
    c = None
    if t.type == tokenize.COMMENT: c = "com"
    elif t.type == tokenize.STRING: c = "str"
    elif t.type == tokenize.NUMBER: c = "num"
    elif t.type == tokenize.NAME:
      if keyword.iskeyword(t.string) or t.string in ("match", "case"):
        c = "kw"
      elif k and toks[k-1].string == "def": c = "def"
      elif t.string in fns and toks[k-1].string != ".": c = "ref"
    if c and t.start[0] == t.end[0]:
      spans.setdefault(t.start[0], []).append((t.start[1], t.end[1], c))
  for n, line in enumerate(src.split("\n"), 1):
    at, s = 0, ""
    for a, b, c in spans.get(n, []):
      s += html.escape(line[at:a], quote=False)
      s += f'<span class="{c}">{html.escape(line[a:b], False)}</span>'
      at = b
    out.append(s + html.escape(line[at:], quote=False))
  return "\n".join(out)

#--------------------------------------------------------------------
def parse(file):
  "Functions of file: name -> dict(src, sig, doc, group, line, calls)."
  txt = open(file).read(); lines = txt.split("\n")
  rules = [n for n,s in enumerate(lines, 1) if s.startswith("# ----")]
  fns = {}
  for node in ast.parse(txt).body:
    if isinstance(node, ast.FunctionDef): name = node.name
    elif isinstance(node, ast.Assign) and getattr(
         node.targets[0], "id", "") in ("Sym", "Num", "test_h"):
      name = node.targets[0].id
    else: continue
    src = ast.get_source_segment(txt, node)
    fns[name] = dict(
      src=src, node=node, line=node.lineno,
      sig=src.split("\n")[0].rstrip(":") if src[:3] == "def" else src,
      doc=(isinstance(node, ast.FunctionDef) and ast.get_docstring(node))
          or GLOSS.get(name, ""),
      group=min(sum(r < node.lineno for r in rules), len(GROUPS) - 1))
  for name, f in fns.items():
    node = f.pop("node"); local, used = set(), []
    for n in ast.walk(node):
      if isinstance(n, ast.arg): local.add(n.arg)
      if isinstance(n, ast.Name):
        if isinstance(n.ctx, ast.Store): local.add(n.id)
        else: used.append(n.id)
    f["rec"] = name in used
    f["calls"] = sorted({u for u in used
                         if u in fns and u not in local and u != name},
                        key=lambda u: fns[u]["line"])
  for name, f in fns.items():
    f["callers"] = [k for k, g in fns.items() if name in g["calls"]]
  return fns

#--------------------------------------------------------------------
CHAR, PAD, H, GAPX, GAPY, MARGIN = 7.3, 20, 26, 14, 78, 24

def width(fns, n): return (len(n) + 2*fns[n]["rec"]) * CHAR + PAD

def layout(fns):
  "Leaves at the bottom; callers above. Returns xy, W, H, loners."
  linked = [n for n, f in fns.items() if f["calls"] or f["callers"]]
  loners = [n for n in fns if n not in linked]
  depth = {}
  def d(n):
    if n not in depth:
      depth[n] = 1 + max([d(c) for c in fns[n]["calls"]], default=-1)
    return depth[n]
  layers = {}
  for n in linked: layers.setdefault(d(n), []).append(n)
  w = {n: width(fns, n) for n in fns}
  need = lambda ns: sum(w[n] for n in ns) + GAPX * (len(ns) - 1)
  W = max(1100, 2*MARGIN + max(map(need, [*layers.values(), loners])))
  x = {}
  def spread(ns):
    gap = (W - 2*MARGIN - sum(w[n] for n in ns)) / (len(ns) + 1)
    cur = MARGIN
    for n in ns: cur += gap; x[n] = cur + w[n]/2; cur += w[n]
  for ns in layers.values(): spread(ns)
  top = max(layers)
  for sweep in range(40):
    order = range(top + 1) if sweep % 2 else range(top, -1, -1)
    for k in order:
      ns = layers[k]
      want = {n: mean([x[m] for m in fns[n]["calls"] + fns[n]["callers"]]
                      or [x[n]]) for n in ns}
      ns.sort(key=want.get)
      cur = MARGIN - GAPX
      for n in ns:
        x[n] = max(want[n], cur + GAPX + w[n]/2); cur = x[n] + w[n]/2
      lim = W - MARGIN + GAPX
      for n in reversed(ns):
        x[n] = min(x[n], lim - GAPX - w[n]/2); lim = x[n] - w[n]/2
  y = {n: MARGIN + H/2 + (top - depth[n]) * GAPY for n in linked}
  spread(loners)
  ylone = MARGIN + H/2 + (top + 1) * GAPY + 14
  for n in loners: y[n] = ylone
  return {n: (x[n], y[n]) for n in fns}, W, ylone + H/2 + MARGIN, loners

def svg(fns):
  "The call graph as inline SVG; the page's script adds behaviour."
  xy, W, Ht, loners = layout(fns)
  out = [f'<svg viewBox="0 0 {W:.0f} {Ht:.0f}" role="img" '
         f'style="min-width:{W*.82:.0f}px" aria-label="Call graph of '
         'core.py: each arrow runs from a function down to one it calls. '
         'Leaves such as welford, stdev and entropy sit on the bottom '
         'row; xrank, which reaches most of the file, sits on top.">',
         '<defs><marker id="arrow" viewBox="0 0 8 8" refX="7" refY="4" '
         'markerWidth="7" markerHeight="7" orient="auto">'
         '<path d="M0,0.5 L7.5,4 L0,7.5 z" fill="context-stroke"/>'
         '</marker></defs>']
  for a, f in fns.items():
    for b in f["calls"]:
      (x1, y1), (x2, y2) = xy[a], xy[b]
      y1 += H/2; y2 -= H/2 + 2; m = (y2 - y1) * .5
      out += [f'<path class="edge" data-a="{a}" data-b="{b}" '
              f'marker-end="url(#arrow)" d="M{x1:.1f},{y1:.1f} '
              f'C{x1:.1f},{y1+m:.1f} {x2:.1f},{y2-m:.1f} '
              f'{x2:.1f},{y2:.1f}"/>']
  if loners:
    yl = xy[loners[0]][1] - H/2 - 12
    out += [f'<line class="rule" x1="{MARGIN}" x2="{W-MARGIN}" '
            f'y1="{yl-14:.1f}" y2="{yl-14:.1f}"/>',
            f'<text class="note" x="{MARGIN}" y="{yl:.1f}">'
            'neither call nor are called by other functions in core.py'
            '</text>']
  for n, f in fns.items():
    (x, y), w = xy[n], width(fns, n)
    lab = n + (" ↻" if f["rec"] else "")
    out += [f'<g class="node g{f["group"]}" data-fn="{n}" tabindex="0" '
            f'role="button" aria-label="{n}">'
            f'<rect x="{x-w/2:.1f}" y="{y-H/2:.1f}" width="{w:.1f}" '
            f'height="{H}" rx="5"/>'
            f'<text x="{x:.1f}" y="{y+4:.1f}" text-anchor="middle">'
            f'{lab}</text></g>']
  return "\n".join(out + ["</svg>"])

#--------------------------------------------------------------------
def examples():
  "Real numbers from auto93, quoted by the tutorial."
  import core
  from core import data, mid, div, disty, distx, same
  t = data(); names = t.cols.names
  col = lambda s: t.cols.all[names.index(s)]
  rows = sorted(t.rows, key=lambda r: disty(t, r))
  g = lambda v: f"{v:.3g}"
  random.seed(1)
  a, b, c = [[random.gauss(mu, 2) for _ in range(50)]
             for mu in (10, 10, 12)]
  return dict(
    file=core.the.file.split("/")[-1], header=",".join(names),
    row1=",".join(map(str, t.rows[0])), nrows=len(t.rows),
    ncols=len(names), nx=len(t.cols.x), ny=len(t.cols.y),
    mpg=str(tuple(round(v, 2) for v in col("Mpg+"))),
    mpg_mid=g(mid(col("Mpg+"))), mpg_div=g(div(col("Mpg+"))),
    origin=str(col("origin")), origin_mid=str(mid(col("origin"))),
    origin_div=g(div(col("origin"))),
    best=str(rows[0]), best_d=g(disty(t, rows[0])),
    worst=str(rows[-1]), worst_d=g(disty(t, rows[-1])),
    dx=g(distx(t, rows[0], rows[-1])),
    same1=str(same(a, b)), same2=str(same(a, c)))

def page(fns):
  "Fill the template: graph, function data, sources, chips, numbers."
  s = open(os.path.join(HERE, "coregraph.tmpl.html")).read()
  for f in fns.values(): f["html"] = paint(f["src"], fns)
  ex = examples()
  def src(m):
    return '<pre class="src"><code>' + "\n\n".join(
      fns[n]["html"] for n in m[1].split(",")) + "</code></pre>"
  def chip(m):
    assert m[1] in fns, m[1]
    return f'<button class="fn" data-fn="{m[1]}">{m[1]}</button>'
  s = re.sub(r"\{\{src:([\w,]+)\}\}", src, s)
  s = re.sub(r"@@(\w+)@@", chip, s)
  s = re.sub(r"\{\{out:(\w+)\}\}", lambda m: html.escape(str(ex[m[1]])), s)
  legend = "".join(f'<button class="key g{k}" data-group="{k}">'
                   f'<i></i>{g}</button>' for k, g in enumerate(GROUPS))
  edges = sum(len(f["calls"]) for f in fns.values())
  blob = json.dumps(fns).replace("</", "<\\/")
  for k, v in dict(GRAPH=svg(fns), LEGEND=legend, DATA=blob,
                   NFNS=str(len(fns)), NEDGES=str(edges)).items():
    s = s.replace("{{" + k + "}}", v)
  assert "{{" not in s.split("<script>")[0], "unfilled placeholder"
  return s

if __name__ == "__main__":
  out = os.path.join(HERE, "core.html")
  open(out, "w").write(page(parse(os.path.join(ROOT, "core.py"))))
  print("wrote", out)
