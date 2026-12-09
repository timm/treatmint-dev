#!/usr/bin/env node
// vim: set et ts=2 sw=2 sts=2 cc=75 :
// core.js : treatmint's tables, summaries, distances, command line
// (c) 2026 Tim Menzies <timm@ieee.org>, MIT license
// Style: see CONTRIBUTE.md. A Num is [n,mu,m2]; a Sym is an object
// of counts; anything else carries a tag, i.it.
let fs = require("fs")
let {abs, min, max, floor, sqrt, exp, pow, round, log2} = Math

let DOC = `
core.js : tables, summaries, distances, the command line

Options:
  cliffs=0.195     Cliff's delta: below this, a small effect
  eps=0.01         means this close are the same
  ks=1.36          KS critical value multiplier (1.36 = 95%)
  p=2              distance coefficient (2 = Euclidean)
  seed=1234567891  random number seed
  file=~/gits/moot/optimize/misc/auto93.csv`

// Helpers: the dirty bits, so nothing below has to show them. ------
function isNum(i) { return Array.isArray(i) }  // a Num is [n,mu,m2]
function isTbl(i) { return i.it === "tbl" }
function isCols(i) { return i.it === "cols" }
function least(xs) { return xs.reduce((a,b) => a < b ? a : b) }
function most(xs) { return xs.reduce((a,b) => a > b ? a : b) }
function at(d,k,v0) { return k in d ? d[k] : v0 }      // d.get(k,v0)
function up(d,k,v) { d[k] = at(d,k,0) + v; return d[k] } // d[k] += v
function keys(d) { return Object.keys(d) }
function sum(xs,f) { let n=0; for (let x of xs) n += f(x); return n }
function last(xs) { return xs[xs.length - 1] }

function sorted(xs) { return sort(xs, x => x) }

// Sort on f(x), computing it once per item (not twice per compare).
function sort(xs,f) {
  let d = xs.map(x => [f(x), x])
  d.sort((a,b) => a[0] < b[0] ? -1 : 1)
  return d.map(p => p[1]) }

// Config: every key=value in DOC is a default. --------------------
function settings(doc) {
  let out = {}
  for (let m of doc.matchAll(/\n +(\w+)=(\S+)/g))
    out[m[1]] = coerce(m[2])
  return out }

function coerce(s) {
  let n = Number(s)
  return s === "" || isNaN(n) ? s.trim() : n }

let the = settings(DOC)

// Random (Park-Miller: one seed, one answer, any runtime). --------
let _seed = the.seed

function srand(n) { _seed = n }

function rand(n) {
  _seed = (16807 * _seed) % 2147483647
  return (n || 1) * _seed / 2147483647 }

function shuffle(xs) {
  let out = xs.slice()
  for (let j = out.length - 1; j > 0; j--) {
    let k = floor(rand(j + 1))
    let tmp = out[j]; out[j] = out[k]; out[k] = tmp }
  return out }

function sample(xs,n) { return shuffle(xs).slice(0, n) }

function one(xs) { return xs[floor(rand(xs.length))] }

// Data: the header names the columns. Uppercase first letter = Num,
// else Sym. Last char: + or - a goal, ! the class, X skip. --------
function csv(f) {
  let out = []
  f = f.replace(/^~/, process.env.HOME)
  for (let s of fs.readFileSync(f, "utf8").split("\n")) {
    s = s.replace(/[\t\r\x22\x27 ]|#.*/g, "")  // x22 x27 = quotes
    if (s) out.push(s.split(",").map(coerce)) }
  return out }

function data(f) { return Tbl(csv(f || the.file)) }

function Num() { return [0,0,0] }      // n, mu, m2
function Sym() { return {} }           // value -> count

function Col(s) { return /[A-Z]/.test(s[0]) ? Num() : Sym() }

function Cols(names) {
  let i = {it:"cols", names, all:[], x:[], y:{}, klass:null}
  names.forEach((s,at) => {
    i.all.push(Col(s))
    let c = last(s)
    if (!"+-!X".includes(c)) i.x.push(at)
    if ("+-".includes(c)) i.y[at] = c === "+" ? 1 : 0
    if (c === "!") i.klass = at })
  return i }

function Tbl(src) {
  let i = {it:"tbl", rows:[], cols:Cols(src[0])}
  for (let row of src.slice(1)) add(i,row)
  return i }

function clone(t,rows) { return Tbl([t.cols.names].concat(rows || [])) }

function halves(t) {
  let rs = shuffle(t.rows), n = floor(rs.length / 2)
  return [clone(t, rs.slice(0,n)), rs.slice(n)] }

// Summaries: add to one, ask it its middle and its spread. --------
function add(i,v) {
  if (v === "?") return i
  if (isNum(i)) {
    let n = i[0] + 1, d = v - i[1], mu = i[1] + d/n
    return [n, mu, i[2] + d*(v - mu)] }
  if (isTbl(i)) { i.rows.push(v); add(i.cols,v); return i }
  if (isCols(i)) {
    i.all = i.all.map((col,at) => add(col, v[at])); return i }
  up(i,v,1); return i }

function adds(xs,i,f) {
  let out = i || [0,0,0]
  for (let x of xs) out = add(out, f ? f(x) : x)
  return out }

// a + b (inc=1) or a - b (inc=-1), for a Num or a Sym. New thing out.
function fold(a,b,inc) {
  inc = inc === undefined ? 1 : inc
  if (!isNum(a)) {
    let out = {}
    for (let k of keys(a).concat(keys(b)))
      if (at(a,k,0) + inc*at(b,k,0) > 0) out[k] = at(a,k,0) + inc*at(b,k,0)
    return out }
  let n = a[0] + inc*b[0]
  if (n <= 0) return [0,0,0]
  let mu = a[1] + inc*b[0]*(b[1] - a[1])/n
  let d = b[1] - (inc < 0 ? mu : a[1])
  return [n, mu,
          max(0, a[2] + inc*(b[2] + d*d*min(n,a[0])*b[0]/max(n,a[0])))] }

function size(i) {
  return isNum(i) ? i[0] : sum(keys(i), k => i[k]) }

function mid(i) {
  if (isNum(i)) return i[1]
  if (isTbl(i)) return mid(i.cols)
  if (isCols(i)) return i.all.map(mid)
  return last(sort(keys(i), k => i[k])) }

function div(i) {
  if (isNum(i)) return i[0] < 2 ? 0 : sqrt(i[2]/(i[0]-1))
  if (isTbl(i)) return div(i.cols)
  if (isCols(i)) return i.all.map(div)
  let n = size(i)
  return sum(keys(i), k => i[k]/n * log2(n/i[k])) }

function norm(i,v) {
  if (v === "?") return v
  let z = (v - mid(i)) / (div(i) + 1e-32)
  return 1 / (1 + exp(-1.7 * max(-3, min(3, z)))) }

function mean(xs,f) { return sum(xs, f || (x => x)) / xs.length }

// Distance: 0 is near, 1 is far, "?" is as far as it can be. ------
function minkowski(xs) {
  return pow(sum(xs, x => pow(x,the.p)) / xs.length, 1/the.p) }

function dist1(col,a,b) {
  if (a === "?" && b === "?") return 1
  if (!isNum(col)) return a === b ? 0 : 1
  a = norm(col,a); b = norm(col,b)
  if (a === "?") a = b > .5 ? 0 : 1
  if (b === "?") b = a > .5 ? 0 : 1
  return abs(a - b) }

function distx(t,r1,r2) {
  return minkowski(t.cols.x.map(at =>
    dist1(t.cols.all[at], r1[at], r2[at]))) }

function disty(t,row) {
  return minkowski(keys(t.cols.y).map(at =>
    abs(norm(t.cols.all[at], row[at]) - t.cols.y[at]))) }

// Stats: are two lists of numbers the same? Both lists sorted. ---
function bisect(xs,v,right) {
  let lo = 0, hi = xs.length
  while (lo < hi) {
    let mid = (lo + hi) >> 1
    if (right ? xs[mid] <= v : xs[mid] < v) lo = mid + 1; else hi = mid }
  return lo }

// Cliff's delta, 0..1: 0 = neither list tends to be bigger.
function cliffs(xs,ys) {
  let m = ys.length
  let gt = sum(xs, x => bisect(ys,x,false))
  let lt = sum(xs, x => m - bisect(ys,x,true))
  return abs(gt - lt) / (xs.length * m) }

// KS: biggest gap between the two CDFs, over its 95% critical value.
function ks(xs,ys) {
  let n = xs.length, m = ys.length
  let gap = v => abs(bisect(xs,v,true)/n - bisect(ys,v,true)/m)
  return most(xs.concat(ys).map(gap)) / sqrt((n + m)/(n * m)) }

// Same if the means are within eps, or if both tests say alike.
function same(xs,ys,eps) {
  eps = eps === undefined ? the.eps : eps
  if (abs(mid(adds(xs)) - mid(adds(ys))) <= eps) return true
  xs = sorted(xs); ys = sorted(ys)
  return cliffs(xs,ys) <= the.cliffs && ks(xs,ys) <= the.ks }

// The treatments ranked first: the best mean, and all alike to it.
function firsts(d,more,eps) {
  let rxs = keys(d)
  let best = rxs[0]
  for (let rx of rxs) {
    let a = mid(adds(d[rx])), b = mid(adds(d[best]))
    if (more === false ? a < b : a > b) best = rx }
  let out = {}
  for (let rx of rxs) if (same(d[rx], d[best], eps)) out[rx] = 1
  return out }

// Reporting: one line per data set, '!' marks the treatments that
// rank first there; the last line is each one's win rate. --------
function pad(s,n) {
  s = String(s); return " ".repeat(max(0, n - s.length)) + s }

function report(each,more,f,eps) {
  f = f || (x => x.toPrecision(3))
  let rxs = null, wins = {}, n = 0
  let say = function(cells,txt) {
    let out = []
    for (let j = 0; j < rxs.length; j++)
      out.push(pad(cells[j][0], max(4, rxs[j].length)) +
               (cells[j][1] ? "!," : " ,"))
    console.log(out.join(" "), txt) }
  each(function(data,got) {
    if (rxs === null) {
      rxs = keys(got)
      for (let rx of rxs) wins[rx] = 0
      say(rxs.map(rx => [rx,false]), "data") }
    let seen = {}
    for (let rx of rxs) if (rx in got) seen[rx] = got[rx]
    let one = firsts(seen, more, eps)
    for (let rx of keys(one)) wins[rx]++
    n++
    say(rxs.map(rx => [rx in got ? f(mid(adds(got[rx]))) : "?",
                       rx in one]), data) })
  for (let rx of rxs) wins[rx] = round(100 * wins[rx] / n)
  say(rxs.map(rx => [wins[rx], false]), "totals")
  return wins }

// Rank treatments over many data sets; one(x) gives [rx,score]s.
function rank(one,datas,more,f,eps) {
  let old = {}
  for (let k of keys(the)) old[k] = the[k]
  try {
    return report(function(fn) {
      datas(function(name,x) {
        let got = {}
        for (let pair of one(x)) {
          if (!(pair[0] in got)) got[pair[0]] = []
          got[pair[0]].push(pair[1]) }
        fn(name, got) }) }, more, f, eps) }
  finally { for (let k of keys(old)) the[k] = old[k] } }

let CLASSIFY10 = ["iris", "column3C", "ecoli", "dermatology", "colic",
  "vote", "soybean", "credit.a", "breast.w", "diabetes"]

// Experiments: m shuffles, each cut n ways; every row tested once. -
function xval(rows,m,n) {
  m = m || 5; n = n || 5
  let out = []
  for (let j = 0; j < m; j++) {
    let rs = shuffle(rows)
    for (let i = 0; i < n; i++)
      out.push([rs.filter((_,k) => k % n !== i),
                rs.filter((_,k) => k % n === i)]) }
  return out }

// Fraction of rows where guess(row) matches the class column.
function acc(t,rows,guess) {
  let at = t.cols.klass
  return mean(rows, r => guess(r) === r[at] ? 1 : 0) }

// Each moot data set in fs, loaded only when it is wanted.
function csvs(fs,dir,fn) {
  for (let f of fs)
    fn(last(f.split("/")), data("~/gits/moot/" + (dir || "classify") +
                                "/" + f + ".csv")) }

// rank over 5x5 cross-validations of many data sets.
function xrank(one,fs,rows,f,more) {
  return rank(function(t) {
    let out = []
    for (let two of xval(rows ? rows(t) : t.rows))
      for (let pair of one(t, two[0], two[1])) out.push(pair)
    return out },
    fn => csvs(fs || CLASSIFY10, "classify", fn),
    more, f || (x => (100*x).toFixed(0))) }

// Per class: tp fp fn tn, and the rates read off them.
function abcd(pairs) {
  let out = {}, all = {}
  for (let p of pairs) { all[p[0]] = 1; all[p[1]] = 1 }
  let over = (x,y) => x / (y || 1e-32)
  for (let k of keys(all)) {
    let tp = 0, fp = 0, fn = 0, tn = 0
    for (let p of pairs) {
      let got = String(p[0]), want = String(p[1])
      if (want === k) { if (got === k) tp++; else fn++ }
      else { if (got === k) fp++; else tn++ } }
    out[k] = {tp, fp, fn, tn, pd:over(tp, tp+fn), pf:over(fp, fp+tn),
              prec:over(tp, tp+fp), acc:over(tp+tn, tp+fp+fn+tn)} }
  return out }

// Area under the (pf,pd) points, joined to (0,0) and (1,1).
function auc(pts) {
  let ps = sort([[0,0]].concat(pts).concat([[1,1]]), p => p[0])
  let out = 0
  for (let j = 1; j < ps.length; j++)
    out += (ps[j][0] - ps[j-1][0]) * (ps[j-1][1] + ps[j][1]) / 2
  return out }

// Print the first and last n rows, with '...' between.
function showends(rows,cells,n) {
  n = n || 3
  let show = r => console.log(cells(r).concat(r).join("\t"))
  rows.slice(0,n).forEach(show)
  console.log("...")
  rows.slice(-n).forEach(show) }

// Command line: --x runs eg.x, --key val sets the.key. ------------
function cli(args,eg) {
  let bad = 0
  for (let j = 0; j < args.length; j++) {
    let k = args[j].replace(/^-+/, "")
    srand(the.seed)
    if (k === "all") { bad += all(eg) }
    else if (eg[k]) { console.log("\n# " + k); bad += run(eg,k) }
    else if (k in the) the[k] = coerce(args[++j])
    else console.log(DOC) }
  process.exit(bad > 0 ? 1 : 0) }

function run(eg,k) {
  try { eg[k](); return 0 }
  catch (e) { console.log(e.stack); return 1 } }

function all(eg) {
  let bad = 0
  for (let k of keys(eg)) {
    console.log("\n# " + k); srand(the.seed); bad += run(eg,k) }
  console.log("\n# " + bad + " failure(s)")
  return bad }

module.exports = {the, settings, coerce, csv, data, Col, Cols, Tbl,
  clone, halves, add, adds, size, mid, div, norm, mean, sum, keys,
  last, sort, sorted, at, up, isNum, least, most, minkowski,
  dist1, distx, disty, srand, rand, shuffle, sample, cli,
  fold, bisect, cliffs, ks, same, firsts, report, rank, xrank, xval,
  acc, csvs, abcd, auc, showends, pad, Num, Sym, one, CLASSIFY10}
