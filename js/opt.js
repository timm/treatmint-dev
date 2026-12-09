#!/usr/bin/env node
// vim: set et ts=2 sw=2 sts=2 cc=75 :
// opt.js : treatmint's optimizers that minimize an oracle: sa, ls, de
// (c) 2026 Tim Menzies <timm@ieee.org>, MIT license
// Style: see CONTRIBUTE.md. Python's optimizers yield every step;
// these return only the last one, which is all any caller wanted.
let C = require("./core")
let {the, data, clone, adds, mid, div, keys, mean, sort, rank, csvs,
     distx, disty, isNum, shuffle, sample, one, rand, Sym, cli} = C
let {exp, floor, min, max} = Math

Object.assign(the, C.settings(`
opt.js : optimizers that minimize an oracle

Options:
  evals=1000       oracle calls per optimizer run
  known=50         labelled rows behind the oracle`))

// A value like this column's: a Sym by frequency, a Num near v and
// inside mean +- 3 sd. ------------------------------------------
function pick(col,v) {
  if (!isNum(col)) {
    let n = rand(1) * C.size(col), k = null
    for (let key of keys(col)) {
      k = key
      n -= col[key]
      if (n <= 0) return key }
    return k }
  let mu = (v === undefined || v === "?") ? mid(col) : v
  let u3 = rand(1) + rand(1) + rand(1)          // about normal
  return wrap(col, mu + div(col)*2*(u3 - 1.5)) }

function wrap(col,v) {
  let lo = mid(col) - 3*div(col), hi = mid(col) + 3*div(col)
  return lo + (v - lo) % (hi - lo + 1e-32) }

function picks(t,row,n) {
  let out = row.slice()
  for (let at of sample(t.cols.x, min(n || 1, t.cols.x.length)))
    out[at] = pick(t.cols.all[at], out[at])
  return out }

// Mutate, maybe accept, keep the best, maybe restart. ------------
function oneplus1(t,mutate,accept,oracle,restart) {
  let h = 0, best = null, bestE = 1e32
  let s = one(t.rows).slice(), e = 1e32, imp = 0
  while (h < the.evals)
    for (let sn of mutate(s)) {
      h++
      let en = oracle(sn)
      if (accept(e,en,h)) { s = sn; e = en }
      if (en < bestE) { best = sn.slice(); bestE = en; imp = h }
      if (h >= the.evals) break
      if (restart && h - imp > restart) {
        s = one(t.rows).slice(); e = 1e32; imp = h
        break } }
  return [bestE, best] }

// Simulated annealing: re-pick half the x columns; accept worse
// less and less often.
function sa(t,oracle,restart,m) {
  let n = max(1, floor((m || 0.5) * t.cols.x.length))
  let accept = function(e,en,h) {
    return en < e ||
      rand(1) < exp(min(0, (e - en)/(1 - h/the.evals + 1e-32))) }
  return oneplus1(t, s => [picks(t,s,n)], accept, oracle, restart) }

// Local search: re-pick one column, sometimes sweeping it; greedy.
function ls(t,oracle,restart,p,tries) {
  restart = restart === undefined ? 100 : restart
  let mutate = function(s) {
    let at = one(t.cols.x), out = []
    for (let j = 0; j < (rand(1) < (p || 0.5) ? (tries || 20) : 1); j++) {
      s = s.slice()
      s[at] = pick(t.cols.all[at], s[at])
      out.push(s) }
    return out }
  return oneplus1(t, mutate, (e,en,h) => en < e, oracle, restart) }

function interpolate(col,a,b,c,f) {
  if (a === "?" || b === "?" || c === "?") return a
  if (!isNum(col)) return one([a,b,c])
  return wrap(col, a + f*(b - c)) }

// Differential evolution (rand/1/bin): keep a trial if no worse.
function de(t,oracle,np,f,cr) {
  np = np || 20; f = f === undefined ? 0.5 : f; cr = cr || 0.9
  let pop = sample(t.rows, min(np, t.rows.length)).map(r => r.slice())
  let es = pop.map(oracle), h = pop.length
  while (h < the.evals)
    for (let i = 0; i < pop.length; i++) {
      let three = sample(pop.filter((_,j) => j !== i), 3)
      let now = pop[i].slice(), keep = one(t.cols.x)
      for (let at of t.cols.x)
        if (at === keep || rand(1) <= cr)
          now[at] = interpolate(t.cols.all[at], three[0][at],
                                three[1][at], three[2][at], f)
      h++
      let e = oracle(now)
      if (e <= es[i]) { pop[i] = now; es[i] = e }
      if (h >= the.evals) break }
  let j = 0
  for (let i = 0; i < es.length; i++) if (es[i] < es[j]) j = i
  return [es[j], pop[j]] }

// Score a row by copying the goals of its nearest known row. -----
function oracle(known) {
  return function(row) {
    let near = sort(known.rows, r => distx(known,row,r))[0]
    for (let at of keys(known.cols.y)) row[at] = near[at]
    return disty(known,row) } }

// Tests ----------------------------------------------------------
let eg = {}

eg.pick = function() {
  let num = adds([...Array(100).keys()])
  let sym = adds("aaab".split(""), Sym())
  let ns = [], ss = []
  for (let j = 0; j < 500; j++) {
    ns.push(pick(num,50)); ss.push(pick(sym)) }
  let as = ss.filter(s => s === "a").length / 500
  console.log(mean(ns).toFixed(1), as.toFixed(2))
  for (let n of ns)
    if (n < mid(num) - 3*div(num) || n > mid(num) + 3*div(num))
      throw new Error("out of range")
  if (!(Math.abs(mean(ns) - 50) < 5 && as > .65 && as < .85))
    throw new Error("bad spread") }

eg.opt = function() {
  let t = data(), rs = shuffle(t.rows)
  let known = clone(t, rs.slice(0,the.known)), f = oracle(known)
  let mu = mean(known.rows, r => f(r.slice()))
  for (let two of [["sa",sa], ["ls",ls], ["de",de]]) {
    let got = two[1](clone(t, rs.slice(the.known)), f)
    console.log(two[0], got[0].toFixed(3), "(mean", mu.toFixed(3) + ")")
    if (!(got[0] < mu)) throw new Error(two[0] + " lost to the mean") } }

let OPT6 = ["misc/auto93", "config/SS-A", "config/SS-M", "process/pom3a",
            "config/Apache_AllMeasurements", "process/nasa93dem"]

eg.opts = function() {
  let run = function(t) {
    let out = []
    for (let j = 0; j < 10; j++) {
      let rs = shuffle(t.rows)
      let f = oracle(clone(t, rs.slice(0,the.known)))
      let rest = clone(t, rs.slice(the.known))
      let lo = 1e32
      for (let r of rest.rows.slice(0,the.evals))
        lo = min(lo, f(r.slice()))
      out.push(["rand", lo])
      let runs = [["sa",sa], ["sa100",(t,f) => sa(t,f,100)],
                  ["ls",ls], ["de",de]]
      for (let two of runs) out.push([two[0], two[1](rest,f)[0]]) }
    return out }
  let wins = rank(run, fn => csvs(OPT6, "optimize", fn), false,
                  x => (100*x).toFixed(0))
  let n = 0
  for (let k of keys(wins)) n += wins[k]
  if (n < 100) throw new Error("not every set has a first") }

if (require.main === module) cli(process.argv.slice(2), eg)
module.exports = {pick, wrap, picks, oneplus1, sa, ls, de, interpolate,
                  oracle, eg}
