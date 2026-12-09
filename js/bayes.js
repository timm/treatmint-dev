#!/usr/bin/env node
// vim: set et ts=2 sw=2 sts=2 cc=75 :
// bayes.js : treatmint's Naive Bayes classifier
// (c) 2026 Tim Menzies <timm@ieee.org>, MIT license
// Style: see CONTRIBUTE.md.
let C = require("./core")
let {the, data, clone, halves, add, adds, mid, div, size, mean, keys,
     acc, xrank, isNum, Sym, cli} = C
let {exp, log, sqrt, PI} = Math

Object.assign(the, C.settings(`
bayes.js : Naive Bayes

Options:
  k=1              Bayes smoothing, sym values
  m=2              Bayes smoothing, priors`))

// P(v | col): a smoothed frequency (Sym) or a bell curve (Num). ---
function like(col,v,prior) {
  if (!isNum(col))
    return ((col[v] || 0) + the.k*prior) / (size(col) + the.k)
  let sd = div(col) + 1e-32, z = 2*sd*sd
  return exp(-((v - mid(col))**2) / z) / sqrt(PI*z) }

// log P(table) + the logs of P(x | table), over the known x values.
function likes(tbl,row,nall,nh) {
  let prior = (tbl.rows.length + the.m) / (nall + the.m*nh)
  let out = log(prior)
  for (let at of tbl.cols.x)
    if (row[at] !== "?") {
      let l = like(tbl.cols.all[at], row[at], prior)
      if (l > 0) out += log(l) }
  return out }

// A classifier for the class column: row -> its likeliest class.
function nb(tbl,rows) {
  let at = tbl.cols.klass, ks = {}
  for (let r of rows) {
    if (!(r[at] in ks)) ks[r[at]] = clone(tbl)
    add(ks[r[at]], r) }
  let n = keys(ks).length
  return function(r) {
    let best = keys(ks)[0]
    for (let k of keys(ks))
      if (likes(ks[k],r,rows.length,n) > likes(ks[best],r,rows.length,n))
        best = k
    return best } }

// Tests ----------------------------------------------------------
let eg = {}

eg.nb = function() {
  for (let f of ["iris", "diabetes"]) {
    let t = data("~/gits/moot/classify/" + f + ".csv")
    let at = t.cols.klass, two = halves(t)
    let guess = nb(t, two[0].rows)
    let most = mid(adds(two[0].rows.map(r => r[at]), Sym()))
    let got = mean(two[1], r => String(guess(r)) === String(r[at]) ? 1:0)
    let base = mean(two[1], r => String(most) === String(r[at]) ? 1 : 0)
    console.log(f, "accuracy", got.toFixed(2),
                "(always " + most + " " + base.toFixed(2) + ")")
    if (!(got > base)) throw new Error(f + ": no better than the mode") } }

eg.nbmk = function() {
  let one = function(t,train,test) {
    let out = []
    for (let m of [1,2,3])
      for (let k of [1,2,3]) {
        the.m = m; the.k = k
        out.push(["m" + m + "k" + k,
                  acc(t, test, nb(t, C.clone(t,train).rows))]) }
    return out }
  let wins = xrank(one)
  let best = 0
  for (let k of keys(wins)) best = Math.max(best, wins[k])
  if (!(best > 0)) throw new Error("no firsts") }

if (require.main === module) cli(process.argv.slice(2), eg)
module.exports = {like, likes, nb, eg}
