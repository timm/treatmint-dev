#!/usr/bin/env node
// vim: set et ts=2 sw=2 sts=2 cc=75 :
// knn.js : treatmint's k-nearest neighbours, with kernels
// (c) 2026 Tim Menzies <timm@ieee.org>, MIT license
// Style: see CONTRIBUTE.md.
let C = require("./core")
let {the, data, mean, sum, keys, sort, shuffle, distx, xrank, cli} = C
let {max, min} = Math

// The weight of a neighbour d away; h is the cut-off distance. ----
let KERNELS = {
  u: function(d,h) { return 1 },                  // uniform: a mean
  t: function(d,h) { return max(0, 1 - d/(h + 1e-32)) },  // triangle
  w: function(d,h) { return 1/(d + 1e-32) } }     // inverse distance

// near = [distance, y] pairs, nearest first. Weighted mean of the
// k nearest; h is the distance of the (k+1)th.
function knn(near,k,kernel) {
  let ds = near.slice(0,k), h = near[min(k, near.length - 1)][0]
  let ws = ds.map(p => kernel(p[0], h))
  if (sum(ws, w => w) <= 0) return mean(ds, p => p[1])
  let top = 0
  for (let j = 0; j < ds.length; j++) top += ws[j] * ds[j][1]
  return top / sum(ws, w => w) }

// Same, for classes: the value with the most kernel weight.
function vote(near,k,kernel) {
  let ds = near.slice(0,k), h = near[min(k, near.length - 1)][0]
  let tally = {}
  for (let p of ds) tally[p[1]] = (tally[p[1]] || 0) + kernel(p[0], h)
  let best = keys(tally)[0]
  for (let v of keys(tally)) if (tally[v] > tally[best]) best = v
  return tally[best] <= 0 ? ds[0][1] : best }

// Tests ----------------------------------------------------------
let eg = {}

eg.knn = function() {
  let near = [[0.1,10], [0.2,20], [0.4,40]]
  for (let kern of keys(KERNELS))
    console.log(kern, [1,2].map(k => knn(near,k,KERNELS[kern]).toFixed(2)))
  if (knn(near,1,KERNELS.u) !== 10) throw new Error("k=1 uniform")
  if (knn(near,2,KERNELS.u) !== 15) throw new Error("k=2 uniform")
  if (!(knn(near,2,KERNELS.w) < 15)) throw new Error("weighted") }

let CLASSIFY = ["iris", "diabetes", "car", "breast.w", "credit.g",
                "vote", "glass", "ecoli", "soybean", "kc1"]

eg.vote = function() {
  let near = [[0.1,"a"], [0.2,"b"], [0.3,"b"], [0.9,"c"]]
  if (vote(near,1,KERNELS.u) !== "a") throw new Error("vote 1")
  if (vote(near,3,KERNELS.u) !== "b") throw new Error("vote 3")
  let rxs = []
  for (let kern of keys(KERNELS))
    for (let k of [1,2,3,10]) rxs.push([kern,k])
  let one = function(t,train,test) {
    let at = t.cols.klass, got = {}
    for (let rx of rxs) got[rx[0] + rx[1]] = []
    for (let r of test) {
      let near = sort(train.map(s => [distx(t,r,s), s[at]]),
                      p => p[0]).slice(0,11)
      for (let rx of rxs)
        got[rx[0] + rx[1]].push([vote(near, rx[1], KERNELS[rx[0]]),
                                 r[at]]) }
    let out = []
    for (let rx of keys(got))
      out.push([rx, mean(got[rx], p => p[0] === p[1] ? 1 : 0)])
    return out }
  let known = t => t.rows.filter(r => r[t.cols.klass] !== "?")
  let wins = xrank(one, CLASSIFY, t => shuffle(known(t)).slice(0,500))
  if (sum(keys(wins), k => wins[k]) < 100) throw new Error("no firsts") }

if (require.main === module) cli(process.argv.slice(2), eg)
module.exports = {KERNELS, knn, vote, eg}
