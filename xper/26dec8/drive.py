#!/usr/bin/env python3 -B
"drive.py: run one chain of tasks with `claude -p`, log per-task metrics."
"Usage: drive.py RUN TABLE ORDER LABELS BACKGROUND"
import json, os, re, subprocess as sp, sys, time, shutil
HERE = os.path.dirname(os.path.abspath(__file__))
SRC  = os.path.abspath(f"{HERE}/../..")
SBOX = os.environ.get("SBOX", "/private/tmp/claude-502/s/256493640877"
                      "/scratchpad/xper")
DATA = dict(cars="misc/auto93", dbms="config/SS-M",
            projects="process/nasa93dem")
LIBS = "core.py core_eg.py tree.py plan.py knn.py bayes.py opt.py".split()
CLAUDE = os.path.expanduser("~/.local/bin/claude")
FLAGS = ["-p", "--output-format", "stream-json", "--verbose",
  "--model", "claude-opus-5-5", "--permission-mode", "acceptEdits",
  "--allowedTools", *[f"Bash({c}:*)" for c in
    "pypy3 python3 ls cat head tail wc grep timeout".split()],
  "--disallowedTools", "Agent", "WebFetch", "WebSearch", "Skill",
  "--strict-mcp-config", "--setting-sources", "project",
  "--no-session-persistence", "--max-budget-usd", "3"]

def sh(cmd, cwd, **kw):
  return sp.run(cmd, cwd=cwd, capture_output=True, text=True, **kw)

def names(f):
  "Top-level defs and assignments in f."
  if not os.path.exists(f): return set()
  return set(re.findall(r"^(?:def\s+)?([A-Za-z_]\w*)\s*[(=]",
                        open(f).read(), re.M))

def main(run, table, order, labels, bg):
  box = f"{SBOX}/{run}"; logs = f"{HERE}/logs/{run}"
  shutil.rmtree(box, ignore_errors=True); os.makedirs(box)
  os.makedirs(logs, exist_ok=True)
  if bg == "treatmint":
    for f in LIBS: shutil.copy(f"{SRC}/{f}", box)
  sh(["git", "init", "-q"], box)
  sh(["git", "add", "-A"], box); sh(["git","commit","-qm","base",
     "--allow-empty"], box)
  tasks = [l.rstrip("\n").split("\t") for l in open(f"{HERE}/tasks.tsv")]
  tasks = [t for t in tasks[1:] if t[0] == table]
  if order == "rev": tasks = tasks[::-1]
  tmpl = open(f"{HERE}/prompt.txt").read()
  for pos, (_, n, skill, ask) in enumerate(tasks, 1):
    prior = names(f"{box}/{table}.py")
    prompt = tmpl.format(table=table, n=n, skill=skill, ask=ask,
      labels=labels, data=f"~/gits/moot/optimize/{DATA[table]}.csv")
    t0 = time.time()
    p = sh([CLAUDE, *FLAGS, prompt], box, timeout=1800)
    wall = time.time() - t0
    log = f"{logs}/{pos:02}-{skill}.jsonl"; open(log, "w").write(p.stdout)
    ev = [json.loads(l) for l in p.stdout.splitlines() if l.startswith("{")]
    res = next((e for e in ev if e.get("type") == "result"), {})
    tools = {}; errs = 0
    for e in ev:
      m = e.get("message")
      for c in (m.get("content") if isinstance(m, dict) else None) or []:
        if not isinstance(c, dict): continue
        if c.get("type") == "tool_use":
          tools[c["name"]] = tools.get(c["name"], 0) + 1
        if c.get("type") == "tool_result" and c.get("is_error"): errs += 1
    sh(["git", "add", "-A"], box)
    sh(["git", "commit", "-qm", f"task {n} {skill}"], box)
    add = dele = 0
    for l in sh(["git","diff","--numstat","HEAD~1","HEAD","--","*.py"],
                box).stdout.splitlines():
      a, d, _ = l.split("\t"); add += int(a); dele += int(d)
    diff = sh(["git","diff","-U0","HEAD~1","HEAD","--","*.py"], box).stdout
    new = [l[1:] for l in diff.splitlines()
           if l.startswith("+") and not l.startswith("+++")
           and not re.match(r"\+\s*def ", l)]
    used = {x for x in prior if any(re.search(rf"\b{x}\b", l) for l in new)}
    t1 = time.time()
    tst = sh(["timeout", "600", "pypy3", "-B", f"{table}_eg.py",
              f"-{skill}"], box)
    u = res.get("usage", {})
    row = dict(run=run, table=table, order=order, labels=labels, bg=bg,
      pos=pos, n=int(n), skill=skill, usd=res.get("total_cost_usd"),
      secs=round(wall), turns=res.get("num_turns"),
      out=u.get("output_tokens"), inp=u.get("input_tokens"),
      cread=u.get("cache_read_input_tokens"),
      cwrite=u.get("cache_creation_input_tokens"),
      added=add, deleted=dele, reused=len(used), prior=len(prior),
      tools=tools, errs=errs, agent_err=res.get("is_error"),
      passed=("failure(s)" in tst.stdout and
              "# 0 failure(s)" in tst.stdout) or tst.returncode == 0,
      test_secs=round(time.time() - t1, 1),
      answer=(res.get("result") or "").strip().splitlines()[-1:])
    with open(f"{HERE}/results.jsonl", "a") as f:
      f.write(json.dumps(row) + "\n")
    print(json.dumps(row), flush=True)

if __name__ == "__main__": main(*sys.argv[1:])
