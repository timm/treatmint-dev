# hi: source as tiny-type, N-column, colored html (a2ps for the
# browser). Rules picked by suffix: .lisp .yue .lua .py. One pass per file:
# named-group alternation, first rule wins, so strings beat comments
# beat keywords. A banner line (";;;; name ---" in lisp, "---- name"
# in yue, "-- NAME -----" in lua) starts a block with the next pale
# background.
# Usage: python3 hi.py COLS FILE... > index.html
# COLS: a number caps the columns; auto = as many 80ch as fit.
import re, sys, html

LISP_KW = ("defun defmacro defmethod defm defstruct defvar defparameter "
      "defpackage let if when unless cond case and or not loop dolist "
      "dotimes lambda setf incf push progn aif flet labels in-package "
      "load return-from destructuring-bind")
YUE_KW = ("and break continue do else elseif export false for from "
      "global if import in local nil not or return switch then true "
      "unless until when while with")
LUA_KW = ("and break do else elseif end false for function goto if in "
      "local nil not or repeat return then true until while")
FUN_KW = ("and break else elseif false for fun if in let nil not or "
      "return true while")
PY_KW = ("def class return if elif else for while in not and or is "
      "None True False import from global try except with as lambda "
      "yield pass continue break")
RULES = dict(
  py  =[("str", r'"""(?:[^\\]|\\.)*?"""|"(?:\\.|[^"\\])*"'),
        ("com", r"#.*"),
        ("fun", r"(?<=^def )\w+|(?<=^class )\w+|(?<=^  def )\w+"),
        ("kw",  r"(?<![\w.])(?:%s)(?![\w])" %
                "|".join(PY_KW.split())),
        ("num", r"(?<![\w.])\d+\.?\d*(?![\w])")],
  lisp=[("str", r'"(?:\\.|[^"\\])*"'),
        ("com", r";.*"),
        ("fun", r"(?<=\(defun )[^\s()]+|(?<=\(defm )[^\s()]+"
                r"|(?<=\(defmacro )[^\s()]+|(?<=\(defstruct )[^\s()]+"),
        ("key", r"(?<![\w-]):[\w=-]+"),
        ("kw",  r"(?<![\w-])(?:%s)(?![\w-])" %
                "|".join(map(re.escape, LISP_KW.split()))),
        ("num", r"(?<![\w-])\d+\.?\d*(?![\w-])")],
  lua =[("str", r'\[\[[\s\S]*?\]\]|"(?:\\.|[^"\\\n])*"'
                r"|'(?:\\.|[^'\\\n])*'"),
        ("com", r"--.*"),
        ("fun", r"(?<=function )[\w.:]+"),
        ("kw",  r"(?<![\w.])(?:%s)(?![\w])" %
                "|".join(LUA_KW.split())),
        ("num", r"(?<![\w.])\d+\.?\d*(?![\w])")],
  fun =[("str", r'\[\[[\s\S]*?\]\]|"(?:\\.|[^"\\\n])*"'
                r"|'(?:\\.|[^'\\\n])*'"),
        ("com", r"--.*"),
        ("key", r"(?<![\w.])[A-Z][A-Z0-9_]+(?![\w])"),
        ("fun", r"(?<=fun )[\w.:]+"),
        ("kw",  r"(?<![\w.])(?:%s)(?![\w])" %
                "|".join(FUN_KW.split())),
        ("num", r"(?<![\w.])\d+\.?\d*(?![\w])")],
  yue =[("str", r'"(?:\\.|[^"\\])*"'),
        ("com", r"--.*"),
        ("fun", r"^[A-Za-z_]\w*(?= *= *(?:\([^)]*\) *)?->)"),
        ("key", r"(?<![\w.]):\w+|\w+(?=:)"),         # :pun and key:
        ("kw",  r"(?<![\w.])(?:%s)(?![\w])" %
                "|".join(map(re.escape, YUE_KW.split()))),
        ("num", r"(?<![\w.])\d+\.?\d*(?![\w])")])
COLOR = dict(str="#a31515", com="#6a737d", fun="#795e26",
             kw="#0033b3",  num="#098658", n="#b0b0b0", key="#8250df")
# One tint, not a cycle of them. Regions alternate tint/white, so the
# white is what separates them; a hue per region would add no more and
# would fight the syntax colours. Warm gray-cream: opposite temperature
# from the (cool) syntax colours, so regions read as paper, not faded ink.
TINT = "#f3efe7"
CH   = 80          # chars per column: 75 of source, 5 for the line number

def banner(line, lang):
  if lang == "lisp": return line.startswith(";;;;")
  if lang == "yue":  return line.startswith("----")
  if lang == "lua":  return re.match(r"-- \S.*-{5,}$", line) is not None
  if lang == "fun":  return re.match(r"-- \S.*-{5,}$", line) is not None
  return (re.match(r"# *-- \S.*-{5,}$", line) is not None
          or (line.startswith("# ") and line[2:3].isupper()))

def title(line):
  "A banner's words, with its comment marker and trailing dashes gone."
  return re.sub(r"^[#;\-\s]+|[\-\s]+$", "", line)

# A region opens with one row: its name left, its number in a black
# square hard right against the column edge. Flex, not float -- floats
# inside a multi-column box land in the wrong column often enough to
# avoid. The number is the only loud thing on the page, sized to stay
# readable when a 4-column page is screenshotted into a slide.
def head(k, name, bg):
  return ('<span style="display:flex;align-items:baseline;'
          'justify-content:space-between;background:%s;'
          'padding:.45em 0 .35em;white-space:nowrap">'
          '<span style="font:700 3.4em/1.1 Georgia,Times New Roman,serif;'
          'letter-spacing:.01em;color:#1f2328">%s</span>'
          '<span style="background:#1f2328;color:#ffffff;'
          'font:700 7em/1 JetBrains Mono,monospace;padding:.04em .16em">'
          '%02d</span></span>') % (bg, html.escape(name), k)

def paint(path):
  lang = ("yue" if path.endswith(".yue") else
          "fun" if path.endswith(".fun") else
          "lua" if path.endswith(".lua") else
          "py" if path.endswith(".py") else "lisp")
  pat  = re.compile("|".join("(?P<%s>%s)" % kv for kv in RULES[lang]), re.M)
  src  = open(path).read()
  out, i = "", 0     # match raw text, escape after: "<=" must not hit "--.*"
  for m in pat.finditer(src):
    out += html.escape(src[i:m.start()], quote=False)
    on = '<span style="color:%s">' % COLOR[m.lastgroup or "n"]
    out += on + html.escape(m.group(), quote=False).replace(
             "\n", "</span>\n" + on) + "</span>"
    i = m.end()
  out += html.escape(src[i:], quote=False)
  print('<h1 style="font:700 20pt/1.1 JetBrains Mono,Monaco,Menlo,'
        'monospace;letter-spacing:-.01em;margin:.5em 0 .35em;'
        'padding-bottom:.2em;border-bottom:2px solid #1f2328;'
        'color:#1f2328">%s</h1>' % path.split("/")[-1])
  print('<pre style="font:6.5pt/1.4 JetBrains Mono,Monaco,Menlo,monospace;'
        'color:#1f2328;columns:%s;column-gap:2em;'
        'column-rule:1px solid #dddddd">'
        % ("%dch" % CH if cols == "auto" else "%s %dch" % (cols, CH)))
  raws, lines = src.split("\n"), out.split("\n")
  bg, k = TINT, 0
  if not banner(raws[0], lang):      # text above banner 1 is section 01
    k = 1
    print(head(k, "Setup", bg), end="")
  for n, (raw, line) in enumerate(zip(raws, lines), 1):
    if banner(raw, lang):
      k += 1
      bg = TINT if k % 2 else "#ffffff"
      print(head(k, title(raw), bg), end="")
      continue                     # the banner line becomes that heading
    print('<span style="display:block;background:%s">'
          '<span style="color:%s">%4d</span> %s</span>'
          % (bg, COLOR["n"], n, line), end="")
  print("</pre>")

cols, paths = sys.argv[1], sys.argv[2:]
print('<meta charset=utf-8><title>%s</title>'
      % paths[0].split("/")[-1].split(".")[0] +
      '<meta name=viewport content="width=device-width,initial-scale=1">'
      '<link rel=stylesheet href="https://fonts.googleapis.com/css2'
      '?family=JetBrains+Mono:wght@400&display=swap">'
      '<style>@page{size:letter landscape;margin:.4in}'
      'html{-webkit-text-size-adjust:100%;text-size-adjust:100%}'
      '@media screen and (max-width:700px){body{margin:4px}'
      'pre{columns:1!important;font-size:calc(100vw/50)!important;'
      'white-space:pre-wrap;overflow-wrap:anywhere}}</style>'
      '<body style="background:#ffffff">')
for p in paths:
  paint(p)
