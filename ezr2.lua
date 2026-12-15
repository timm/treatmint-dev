-- vim: set ts=2 sw=2 sts=2 et cc=75:
local _ENV = setmetatable({},{__index = _G or _ENV})
if setfenv then setfenv(1,_ENV) end
help = [[
ezr2: just enough to regress, classify, optimize, plan, and explain
(c) 2027 Tim Menzies <timm@ieee.org>, MIT license
usage: luajit ezr2.lua [options] [actions]

Options:
  -s --seed=1234567891  random number seed (Park-Miller)
  -p --p=2              distance coefficient
  -B --bins=5           bins per column (planner)
  -S --start=4          rows labelled at start (acquire)
  -b --budget=45        max rows labelled (acquire)
  -P --pool=256         unlabelled rows considered (acquire)
  -c --check=5          test rows checked (validate)
  -t --testRatio=.5     fraction of rows for testing
  -v --voters=30        trees per ensemble
  -C --cuts=16          labels per binned column
  -k --cap=200          rows kept per class (classify)
  -r --rcap=1000        rows kept (regress)
  -f --file=~/gits/moot/optimize/misc/auto93.csv

Actions:
  --all                 run every test, in the order written
  --the --tbl --dist --classify --regress --acquire --planner
]]
abs,ceil,exp,floor = math.abs, math.ceil, math.exp, math.floor
log,max,min,sqrt   = math.log, math.max, math.min, math.sqrt
fmt = string.format

function new(mt,t)  mt.__index = mt; return setmetatable(t,mt) end

function coerce(s)  return tonumber(s) or s=="true" or (s~="false" and s) end

function settings(s,  u)
  u = {}
  for k,v in s:gmatch("%-%-(%w+)=(%S+)") do u[k] = coerce(v) end
  return u end

the = settings(help)

-- NUM, SYM ---------------------------------------------------------------
-- Columns. Uppercase name = Num, else Sym. Name ends in "-" = minimize.
NUM, SYM, TBL = {}, {}, {}

function Num(  s,at)
  s = s or ""
  return new(NUM,{at=at, n=0, mu=0, m2=0, goal=s:find"-$" and 0 or 1}) end

function Sym(  s,at)  return new(SYM,{at=at, n=0, has={}}) end

function NUM.add(i,v,  d)
  if v=="?" then return i end
  i.n = i.n + 1; d = v - i.mu; i.mu = i.mu + d/i.n
  i.m2 = i.m2 + d*(v - i.mu); return i end

function SYM.add(i,v)
  if v~="?" then i.n = i.n + 1; i.has[v] = (i.has[v] or 0) + 1 end
  return i end

function NUM.mid(i)  return i.mu end

function SYM.mid(i,  most,out)
  most = 0
  for v,n in pairs(i.has) do if n > most then most,out = n,v end end
  return out or "?" end

function NUM.div(i)  return i.n < 2 and 0 or sqrt(i.m2/(i.n - 1)) end

function SYM.div(i,  e)
  e = 0; for _,n in pairs(i.has) do e = e - n/i.n*log(n/i.n,2) end
  return e end

function NUM.norm(i,v)
  if v=="?" then return v end
  return 1/(1 + exp(-1.7*max(-3,min(3,(v - i.mu)/(i:div() + 1e-32))))) end

-- Distance per column. Unknowns are assumed maximally far.
function SYM.dist(i,a,b)  return (a=="?" and b=="?" or a~=b) and 1 or 0 end

function NUM.dist(i,a,b)
  if a=="?" and b=="?" then return 1 end
  a,b = i:norm(a), i:norm(b)
  if a=="?" then a = b > .5 and 0 or 1 end
  if b=="?" then b = a > .5 and 0 or 1 end
  return abs(a - b) end

-- Quantile cuts (Syms have none, so `bin` leaves them as is).
function NUM.borders(i,rows,n,  vs,u,v)
  vs,u = {},{}
  for _,row in ipairs(rows) do
    if row[i.at]~="?" then push(vs,row[i.at]) end end
  table.sort(vs)
  for j=0,n-1 do
    v = vs[1 + floor(j*#vs/n)]
    if v and v~=u[#u] then push(u,v) end end
  return u end

function SYM.borders()  return {} end

function bin(vs,v)
  return (v=="?" or #vs==0) and v or vs[max(1,bisect(vs,v,true))] end

-- Binned labels: Num = its quantile; Sym = rank of commonest n-1.
NUM.labels = NUM.borders

function SYM.labels(i,rows,n,  vs)
  vs = {}; for v in pairs(i.has) do push(vs,v) end
  table.sort(vs,function(a,b) return i.has[a] > i.has[b] or
    i.has[a]==i.has[b] and tostring(a) < tostring(b) end)
  return slice(vs,1,n-1) end

function NUM.label(i,vs,v)  return v=="?" and 0 or max(1,bisect(vs,v,true)) end

function SYM.label(i,vs,v)
  if v=="?" then return 0 end
  for j,x in ipairs(vs) do if x==v then return j end end
  return #vs + 1 end

function NUM.scale()  return 1/(the.cuts - 1) end

function SYM.scale()  return 1 end

-- TBL --------------------------------------------------------------------
-- Rows, and columns summarizing them. Name ends in "+-" = goal (y),
-- "!" = class, "X" = skip; the rest are x.
function Tbl(names,  rows,i)
  i = new(TBL,{names=names, rows={}, cols={}, x={}, y={}})
  for at,s in ipairs(names) do
    push(i.cols,(s:find"^[A-Z]" and Num or Sym)(s,at))
    if not s:find"[+%-!X]$" then push(i.x,i.cols[at]) end
    if s:find"[+%-]$" then push(i.y,i.cols[at]) end
    if s:find"!$" then i.klass = i.cols[at] end end
  for _,row in ipairs(rows or {}) do i:add(row) end
  return i end

function data(  file,rows)
  rows = csv(file or the.file)
  return Tbl(table.remove(rows,1),rows) end

function TBL.add(i,row)
  push(i.rows,row)
  for _,col in ipairs(i.cols) do col:add(row[col.at]) end
  return i end

function TBL.clone(i,  rows)  return Tbl(i.names,rows) end

function TBL.mid(i)  return map(i.cols,function(col) return col:mid() end) end

function TBL.distx(i,r1,r2,  d)
  d = 0
  for _,col in ipairs(i.x) do
    d = d + col:dist(r1[col.at],r2[col.at])^the.p end
  return (d/#i.x)^(1/the.p) end

function TBL.disty(i,row,  d)
  d = 0
  for _,col in ipairs(i.y) do
    d = d + abs(col:norm(row[col.at]) - col.goal)^the.p end
  return (d/#i.y)^(1/the.p) end

-- Score rows 0..100 (best = 100); predict disty from the nearest row.
function TBL.win(i,  ys,lo,mu)
  ys = map(i.rows,function(row) return i:disty(row) end)
  lo,mu = math.huge, mean(ys)
  for _,y in ipairs(ys) do lo = min(lo,y) end
  return function(row)
    return floor(.5 + 100*(mu - i:disty(row))/(mu - lo + 1e-32)) end end

function TBL.nearestY(i)
  return function(row)
    return i:disty(argmin(i.rows,function(r) return i:distx(row,r) end)) end end

-- Each x value as its label, so distance is cheap arithmetic.
function TBL.binned(i,  cuts)
  cuts = {}
  for _,col in ipairs(i.x) do cuts[col.at] = col:labels(i.rows,the.cuts) end
  return function(row,  u)
    u = {}
    for _,col in ipairs(i.x) do
      u[col.at] = col:label(cuts[col.at],row[col.at]) end
    return u end end

-- ws: list of {at, weight}.
function distb(ws)
  return function(u,v,  d)
    d = 0
    for _,w in ipairs(ws) do
      d = d + min(1,((u[w[1]] - v[w[1]])*w[2])^2) end
    return d end end

-- Trees ------------------------------------------------------------------
-- `tree` splits rows at the median distance to a random pole until
-- `stop` rows remain; `some` grows `the.voters` trees, each on half the
-- rows and sqrt(|x|) columns, and returns every tree's leaf for a row.
-- An `it` is {binned row, y}.
function tree(its,dist,stop,leaf,  pole,ds,cut,j)
  pole = any(its)[1]
  its,ds = keysort(its,function(it) return dist(pole,it[1]) end)
  cut = ds[floor(#ds/2) + 1]
  if #its <= stop or cut==ds[1] then return {leaf=leaf(its)} end
  j = bisect(ds,cut)
  return {pole=pole, cut=cut, lo=tree(slice(its,1,j),dist,stop,leaf),
          hi=tree(slice(its,j + 1),dist,stop,leaf)} end

function some(ws,its,stop,leaf,  key,trees,dist)
  trees = {}
  for j=1,the.voters do
    dist = distb(slice(keysort(ws,key or rand),#ws - ceil(sqrt(#ws)) + 1))
    trees[j] = {dist,
      tree(slice(shuffle(its),1,max(1,floor(#its/2))),dist,stop,leaf)} end
  return function(u,  out,node)
    out = {}
    for j,t in ipairs(trees) do
      node = t[2]
      while node.pole do
        node = t[1](node.pole,u) < node.cut and node.lo or node.hi end
      out[j] = node.leaf end
    return out end end

-- Learners ---------------------------------------------------------------
-- nn(30): `classify` sums 30 leaves' class shares; `regress` averages the
-- y of each leaf's nearest row, columns weighted by `corr`.
function TBL.capAndBin(i,y,rows,n,  key,bins)
  bins = i:binned()
  rows = capped(filter(rows,function(r) return y(r)~="?" end),n,key)
  return map(i.x,function(col) return {col.at,col:scale()} end), bins,
         map(rows,function(r) return {bins(r),y(r)} end) end

function corr(its,at,  g,all,sse)
  g,all,sse = {},Num(),0
  for _,it in ipairs(its) do
    g[it[1][at]] = (g[it[1][at]] or Num()):add(it[2]); all:add(it[2]) end
  for _,num in pairs(g) do sse = sse + num.m2 end
  return max(0,1 - sse/(all.m2 + 1e-32)) end

function TBL.regress(i,y,rows,  ws,bins,its,w,top,near,vote)
  ws,bins,its = i:capAndBin(y,rows,the.rcap)
  w,top = {},0
  for _,at in ipairs(ws) do
    w[at[1]] = corr(its,at[1]) + 1e-3; top = max(top,w[at[1]]) end
  near = distb(map(ws,function(at)
                 return {at[1],at[2]*sqrt(w[at[1]]/top)} end))
  vote = some(ws,its,16,function(t) return slice(shuffle(t),1,16) end,
              function(at) return rand()^(1/w[at[1]]) end)
  return function(row,  u)
    u = bins(row)
    return mean(vote(u),function(leaf)
      return argmin(leaf,function(it) return near(it[1],u) end)[2] end) end end

function TBL.classify(i,rows,  y,ws,bins,its,vote)
  y = function(r) return r[i.klass.at] end
  ws,bins,its = i:capAndBin(y,rows,the.cap,y)
  vote = some(ws,its,4,function(t,  u)
    u = {}; for _,it in ipairs(t) do u[it[2]] = (u[it[2]] or 0) + 1/#t end
    return u end)
  return function(row,  votes,most,out)
    votes,most = {},0
    for _,leaf in ipairs(vote(bins(row))) do
      for k,n in pairs(leaf) do votes[k] = (votes[k] or 0) + n end end
    for k,n in pairs(votes) do if n > most then most,out = n,k end end
    return out end end

-- Acquire ----------------------------------------------------------------
-- Label `the.start` rows, then, until `the.budget`, label the pool row
-- nearest the best rows' centroid and furthest from the rest's.
function TBL.acquire(i,  rows,lab,pool,t,n,best,rest)
  rows = shuffle(rows or i.rows)
  lab,pool = slice(rows,1,the.start), slice(rows,the.start+1,the.start+the.pool)
  while #pool > 0 and #lab < the.budget do
    t = i:clone(lab)
    lab = keysort(lab,function(r) return t:disty(r) end)
    n = floor(sqrt(#lab))
    best,rest = i:clone(slice(lab,1,n)):mid(), i:clone(slice(lab,n+1)):mid()
    pool = keysort(pool,function(r) return t:distx(r,rest) - t:distx(r,best) end)
    push(lab,table.remove(pool)) end
  t = i:clone(lab)
  return (keysort(lab,function(r) return t:disty(r) end)) end

-- Planner ----------------------------------------------------------------
-- Score each (column, bin) by how far rows holding it beat the other
-- group's mean y (best vs rest, both ways); `plan(row,k)` sets k
-- columns to their top-scored bins.
function TBL.planner(i,  lab,t,y,n,cuts,W,mu,v,rules)
  t = i:clone(lab or i.rows); y = function(r) return t:disty(r) end
  lab = keysort(t.rows,y); n = floor(sqrt(#lab))
  cuts,W,rules = {},{},{}
  for _,col in ipairs(t.x) do
    cuts[col.at], W[col.at] = col:borders(lab,the.bins), {} end
  for _,p in ipairs{{slice(lab,1,n),slice(lab,n+1)},
                    {slice(lab,n+1),slice(lab,1,n)}} do
    mu = mean(p[2],y)
    for _,r in ipairs(p[1]) do
      for _,col in ipairs(t.x) do
        if r[col.at]~="?" then
          v = bin(cuts[col.at],r[col.at])
          W[col.at][v] = (W[col.at][v] or 0) + #p[2]*(mu - y(r)) end end end end
  for at,vs in pairs(W) do
    for v,s in pairs(vs) do if s > 0 then push(rules,{s,at,v}) end end end
  rules = keysort(rules,function(r) return -r[1] end)
  return rules, function(row,k,  u,done)
    u,done = map(row,function(v) return v end),{}
    for _,r in ipairs(rules) do
      if k==0 then break end
      if not done[r[2]] then
        done[r[2]],k = true,k - 1
        if bin(cuts[r[2]],u[r[2]])~=r[3] then u[r[2]] = r[3] end end end
    return u end end

-- Validate: acquire on train, check `the.check` test rows the model
-- ranks best; return the best of those.
function TBL.validate(i,  train,test,lab,top)
  train,test = trainTest(i.rows,the.testRatio)
  lab = i:clone(i:acquire(train))
  top = slice(keysort(test,lab:nearestY()),1,the.check)
  for _,r in ipairs(top) do lab:add(r) end
  return argmin(top,function(r) return lab:disty(r) end) end

-- Utilities --------------------------------------------------------------
function csv(file,  rows,row)
  rows = {}
  for line in io.lines((file:gsub("^~",os.getenv"HOME"))) do
    if line:find"%S" then
      row = {}
      for s in line:gmatch"[^,]+" do push(row,coerce(s:match"^%s*(.-)%s*$")) end
      push(rows,row) end end
  return rows end

function trainTest(rows,n,  u,c)
  u = shuffle(rows); c = floor(#u*(1 - n))
  return slice(u,1,c), slice(u,c + 1) end

function capped(rows,n,  key,seen,u,k)
  seen,u = {},{}
  for _,row in ipairs(shuffle(rows)) do
    k = key and key(row) or 0
    seen[k] = (seen[k] or 0) + 1
    if seen[k] <= n then push(u,row) end end
  return u end

-- Park-Miller: one seed, one answer, any interpreter.
function srand(n)  Seed = n end

function rand()  Seed = (16807*Seed) % 2147483647; return Seed/2147483647 end

function any(t)  return t[1 + floor(rand()*#t)] end

function shuffle(t,  u,k)
  u = map(t,function(v) return v end)
  for j=#u,2,-1 do k = 1 + floor(rand()*j); u[j],u[k] = u[k],u[j] end
  return u end

function push(t,v)  t[#t + 1] = v; return v end

function map(t,fn,  u)
  u = {}; for j,v in ipairs(t) do u[j] = fn(v) end; return u end

function filter(t,fn,  u)
  u = {}; for _,v in ipairs(t) do if fn(v) then push(u,v) end end
  return u end

function slice(t,  lo,hi,u)
  u = {}; for j=lo or 1,min(hi or #t,#t) do push(u,t[j]) end; return u end

function mean(t,  fn,n)
  n = 0; for _,v in ipairs(t) do n = n + (fn and fn(v) or v) end
  return n/#t end

function argmin(t,fn,  lo,out,n)
  lo = math.huge
  for _,v in ipairs(t) do n = fn(v); if n < lo then lo,out = n,v end end
  return out end

-- Sort on fn(v), called once per item. Returns items, then their keys.
function keysort(t,fn,  u)
  u = map(t,function(v) return {fn(v),v} end)
  table.sort(u,function(a,b) return a[1] < b[1] end)
  return map(u,function(p) return p[2] end), map(u,function(p) return p[1] end) end

-- How many items in sorted t are < v (or <= v, if le).
function bisect(t,v,  le,lo,hi,mid)
  lo,hi = 1,#t + 1
  while lo < hi do
    mid = floor((lo + hi)/2)
    if t[mid] < v or le and t[mid]==v then lo = mid + 1 else hi = mid end end
  return lo - 1 end

function o(t,  u)
  if type(t)=="number" then return t%1==0 and tostring(t) or fmt("%.2f",t) end
  if type(t)~="table" then return tostring(t) end
  if #t > 0 then return "{"..table.concat(map(t,o),", ").."}" end
  u = {}; for k,v in pairs(t) do push(u,k.."="..o(v)) end
  table.sort(u); return "{"..table.concat(u,", ").."}" end

-- Tests ------------------------------------------------------------------
-- Each `--x` on the command line runs eg["--x"]; `--all` runs them in
-- the order written. Flags (e.g. -b 8) come before actions.
eg, order = {}, {}
function Eg(s,fn)  push(order,s); eg[s] = fn end

Eg("--the", function() print(o(the)) end)

Eg("--tbl", function(  t,num)
  t = data()
  print(#t.rows.." rows; "..#t.x.." x; "..#t.y.." y"); print(o(t:mid()))
  num = Num(); for _,v in ipairs{1,2,3,4,5} do num:add(v) end
  assert(num:mid()==3 and abs(num:div() - 1.58) < .01) end)

Eg("--dist", function(  t,r,near)
  t = data(); r = t.rows[1]
  near = keysort(t.rows,function(s) return t:distx(r,s) end)
  assert(t:distx(r,r)==0 and t:distx(r,near[1])==0)
  for _,s in ipairs(t.rows) do assert(t:distx(r,s)<=1 and t:disty(s)<=1) end
  for _,j in ipairs{1,2,3,#near-2,#near-1,#near} do
    print(fmt("%.2f",t:distx(r,near[j])),o(near[j])) end end)

Eg("--classify", function(  t,at,train,test,f1,one,hit)
  for _,f in ipairs{"iris","diabetes","soybean"} do
    t = data("~/gits/moot/classify/"..f..".csv"); at = t.klass.at
    train,test = trainTest(t.rows,the.testRatio); f1 = t:classify(train)
    one = function(r)
      return argmin(train,function(q) return t:distx(r,q) end)[at] end
    hit = function(fn) return mean(test,function(r)
            return fn(r)==r[at] and 1 or 0 end) end
    print(fmt("some %.2f  one %.2f  %s",hit(f1),hit(one),f)) end end)

Eg("--regress", function(  t,y,train,test,mu,err,s)
  for _,f in ipairs{"misc/auto93","config/SS-M","process/pom3a"} do
    t = data("~/gits/moot/optimize/"..f..".csv")
    t = t:clone(slice(shuffle(t.rows),1,1000))
    y = function(r) return t:disty(r) end
    train,test = trainTest(t.rows,the.testRatio); mu = mean(train,y)
    err = function(fn)
      return mean(test,function(r) return abs(fn(r) - y(r)) end) /
             mean(test,function(r) return abs(mu - y(r)) end) end
    s = err(t:regress(y,train))
    print(fmt("some %.2f  one %.2f  (mean = 1.00)  %s", s,
      err(function(r)
        return y(argmin(train,function(q) return t:distx(r,q) end)) end), f))
    assert(s < 1) end end)

Eg("--acquire", function(  t,w,n,ours,rnd)
  t = data(); w = t:win(); n = the.budget + the.check; ours,rnd = {},{}
  for j=1,20 do ours[j] = w(t:validate()) end
  for j=1,20 do
    rnd[j] = w(argmin(slice(shuffle(t.rows),1,n),function(r) return -w(r) end)) end
  table.sort(ours); table.sort(rnd)
  print(fmt("win: validate %s, random %s  (%s labels)",ours[11],rnd[11],n))
  assert(#t:acquire()==the.budget) end)

Eg("--planner", function(  t,y,train,test,mu,lo,rules,plan,gain)
  t = data(); y = function(r) return t:disty(r) end
  train,test = trainTest(t.rows,the.testRatio)
  mu,lo = mean(t.rows,y), y(argmin(t.rows,y))
  rules,plan = t:planner(t:acquire(train))
  for j=1,min(6,#rules) do
    print(fmt("%8.2f  %s = %s",rules[j][1],t.names[rules[j][2]],o(rules[j][3]))) end
  gain = function(r,  ref)
    ref = function(x) return y(argmin(test,function(s)
            return s~=r and t:distx(x,s) or math.huge end)) end
    return (ref(r) - ref(plan(r,4)))/(mu - lo + 1e-32) end
  print(fmt("win gain %.2f",mean(slice(test,1,100),gain))) end)

-- Main -------------------------------------------------------------------
function cli(t,  short)
  short = {}
  for s,k in help:gmatch("(%-%a)%s+%-%-(%w+)=") do short[s] = k end
  for j,s in ipairs(t) do
    if short[s] then the[short[s]] = coerce(t[j + 1]) end
    if s=="--all" then
      for _,k in ipairs(order) do print("\n# "..k); srand(the.seed); eg[k]() end end
    if eg[s] then srand(the.seed); eg[s]() end end end

srand(the.seed)
if arg and arg[0] and arg[0]:match"ezr2" then cli(arg) end
return _ENV
