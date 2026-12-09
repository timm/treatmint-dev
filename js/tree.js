#!/usr/bin/env node
// vim: set et ts=2 sw=2 sts=2 cc=75 :
// tree.js : treatmint's trees, cut at quantiles
// (c) 2026 Tim Menzies <timm@ieee.org>, MIT license
// Style: see CONTRIBUTE.md.
let C = require("./core")
let {the, data, clone, halves, add, adds, fold, mid, div, size, mean,
     keys, sort, sorted, acc, disty, isNum, xrank, Num, Sym, pad,
     cli} = C
let {abs, floor, max} = Math

Object.assign(the, C.settings(`
tree.js : classification and regression trees

Options:
  leaf=12          no node splits below 2*leaf rows
  bins=2           numeric cuts at each 1/bins quantile`))

// A cut is [at, value, isSym]; a row is on its yes side if it is
// equal (Sym) or below (Num). An unknown value is on neither. -----
function selects(cut,row) {
  let x = row[cut[0]]
  return x !== "?" && (cut[2] ? x === cut[1] : x < cut[1]) }

// Every cut of one column, with the two summaries it would make.
function cuts(col,at,rows,y,total,mk) {
  let out = []
  if (!isNum(col)) {
    let has = {}
    for (let r of rows)
      if (r[at] !== "?") has[r[at]] = add(has[r[at]] || mk(), y(r))
    for (let v of sorted(keys(has)))
      out.push([[at, C.coerce(v), true], has[v],
                fold(total, has[v], -1)])
    return out }
  let xs = sorted(rows.filter(r => r[at] !== "?").map(r => r[at]))
  if (!xs.length) return out
  let q = function(i) {
    for (let x of xs.slice(floor(xs.length*i/the.bins)))
      if (x > xs[0]) return x
    return xs[0] }
  let seen = {}
  for (let i = 1; i < the.bins; i++) seen[q(i)] = 1
  for (let c of sorted(keys(seen).map(Number))) {
    let yes = adds(rows.filter(r => r[at] !== "?" && r[at] < c), mk(), y)
    out.push([[at, c, false], yes, fold(total, yes, -1)]) }
  return out }

// Grow: take the cut whose two sides have the least spread.
function grow(top,rows,y,mk) {
  let here = {n:rows.length, y:adds(rows, mk(), y), cut:null}
  let best = null, least = div(here.y)
  if (rows.length >= 2*the.leaf)
    for (let at of top.cols.x)
      for (let three of cuts(top.cols.all[at], at, rows, y, here.y, mk)) {
        let yes = three[1], no = three[2]
        if (size(yes) && size(no)) {
          let e = (size(yes)*div(yes) + size(no)*div(no)) / rows.length
          if (e < least) { best = three[0]; least = e } } }
  if (best) {
    let yes = [], no = []
    for (let r of rows) (selects(best,r) ? yes : no).push(r)
    here.cut = best
    here.yes = grow(top,yes,y,mk)
    here.no = grow(top,no,y,mk) }
  return here }

function Tree(top,y,mk) {
  mk = mk || Num
  if (y) return grow(top, top.rows, y, mk)
  let ys = top.rows.map(r => disty(top,r))
  let at = new Map()
  top.rows.forEach((r,j) => at.set(r, ys[j]))
  return grow(top, top.rows, r => at.get(r), mk) }

function classifier(t) {
  let at = t.cols.klass
  return Tree(t, r => r[at], Sym) }

function regressor(t,y) {
  let at = t.cols.klass
  return Tree(t, y || (at === null ? null : r => r[at]), Num) }

function leaf(node,row) {
  if (!node.cut) return node
  return leaf(selects(node.cut,row) ? node.yes : node.no, row) }

function show(node,names,lvl,txt) {
  lvl = lvl || 0; txt = txt || ""
  let m = mid(node.y)
  console.log(pad(typeof m === "number" ? m.toFixed(2) : m, 10),
              pad(node.n, 4), " ", "|  ".repeat(max(0,lvl-1)) + txt)
  if (node.cut)
    for (let two of [[true,node.yes], [false,node.no]]) {
      let op = node.cut[2] ? (two[0] ? "==" : "!=")
                           : (two[0] ? "<" : ">=")
      show(two[1], names, lvl+1,
           names[node.cut[0]] + " " + op + " " + node.cut[1]) } }

// What a tree on t predicts, and how to summarize it. -------------
function target(t) {
  let at = t.cols.klass
  if (at === null) {
    let ys = new Map()
    for (let r of t.rows) ys.set(r, disty(t,r))
    return [r => ys.get(r), Num] }
  return [r => r[at], isNum(t.cols.all[at]) ? Num : Sym] }

// Tests ----------------------------------------------------------
let eg = {}

eg.cuts = function() {
  let t = data(), two = target(t), y = two[0], mk = two[1]
  let total = adds(t.rows, mk(), y)
  for (let at of t.cols.x) {
    let cs = cuts(t.cols.all[at], at, t.rows, y, total, mk)
    console.log(t.cols.names[at], cs.map(c => c[0][1]).join(" "))
    for (let c of cs)
      if (size(c[1]) + size(c[2]) > size(total))
        throw new Error("cut loses rows") } }

eg.tree = function() {
  let t = data(), two = target(t), y = two[0], mk = two[1]
  let T = Tree(t, y, mk)
  show(T, t.cols.names)
  let leaves = n => n.cut ? leaves(n.yes).concat(leaves(n.no)) : [n]
  let n = 0
  for (let l of leaves(T)) n += l.n
  if (T.n !== t.rows.length || n !== T.n) throw new Error("lost rows") }

eg.classifier = function() {
  let t = data("~/gits/moot/classify/iris.csv")
  let y = target(t)[0], two = halves(t)
  let T = classifier(two[0])
  let most = mid(adds(two[0].rows.map(y), Sym()))
  let test = two[1].filter(r => y(r) !== "?")
  let got = mean(test, r => mid(leaf(T,r).y) === y(r) ? 1 : 0)
  let base = mean(test, r => most === y(r) ? 1 : 0)
  console.log("accuracy", got.toFixed(3),
              "(always " + most + ": " + base.toFixed(3) + ")")
  if (!(got >= base)) throw new Error("tree loses to the mode") }

eg.regressor = function() {
  let t = data("~/gits/moot/regression/cpu.csv")
  let y = target(t)[0], two = halves(t)
  let T = regressor(two[0])
  let test = two[1].filter(r => y(r) !== "?")
  let mu = mean(two[0].rows, y)
  let err = mean(test, r => abs(mid(leaf(T,r).y) - y(r)))
  let base = mean(test, r => abs(mu - y(r)))
  console.log("mae", err.toFixed(3), " (always mean", base.toFixed(3),
              "; ratio", (err/base).toFixed(2) + ")")
  if (!(err < base)) throw new Error("tree loses to the mean") }

eg.leafbins = function() {
  let one = function(t,train,test) {
    let out = []
    for (let n of [4,12,24])
      for (let b of [2,4,8]) {
        the.leaf = n; the.bins = b
        let T = classifier(clone(t,train))
        out.push(["l" + n + "b" + b,
                  acc(t, test, r => mid(leaf(T,r).y))]) }
    return out }
  let wins = xrank(one)
  let best = 0
  for (let k of keys(wins)) best = max(best, wins[k])
  if (!(best > 0)) throw new Error("no firsts") }

if (require.main === module) cli(process.argv.slice(2), eg)
module.exports = {cuts, selects, grow, Tree, classifier, regressor,
                  leaf, show, target, eg}
