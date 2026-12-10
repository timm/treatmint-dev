#!/usr/bin/env node
// vim: set et ts=2 sw=2 sts=2 cc=75 :
// plan.js : treatmint's active search (seek) and treatment learning
// (c) 2026 Tim Menzies <timm@ieee.org>, MIT license
// Style: see CONTRIBUTE.md.
let C = require("./core")
let {the, data, clone, halves, mid, adds, mean, keys, sort, sorted,
     up, isNum, least, coerce, distx, disty, shuffle, sample, cli} = C
let {min, max, floor, sqrt, round} = Math

Object.assign(the, C.settings(`
plan.js : active search and treatment learning

Options:
  bins=5           bins per numeric x
  start=4          first random labels
  budget=45        all labels
  pool=256         pool size
  check=5          top to check`))

// Seek: label a few at random, then let acquire pick the rest. ----
function centroid(lab,best,rest) {
  let b = mid(best), r = mid(rest)
  return x => distx(lab,x,r) - distx(lab,x,b) }

function seek(t,rows,acquire) {
  rows = shuffle(rows || t.rows)
  acquire = acquire || centroid
  let lab = clone(t, rows.slice(0,the.start))
  let pool = rows.slice(the.start, the.start + the.pool)
  while (true) {
    lab.rows = sort(lab.rows, r => disty(lab,r))
    if (lab.rows.length >= the.budget || !pool.length) return lab.rows
    let n = floor(sqrt(lab.rows.length))
    let best = clone(lab, lab.rows.slice(0,n))
    let rest = clone(lab, lab.rows.slice(n))
    pool = sort(pool, acquire(lab,best,rest))
    C.add(lab, pool.pop()) } }

function win(t) {
  let ys = t.rows.map(r => disty(t,r))
  let lo = least(ys), mu = mean(ys)
  return r => round(100*(1 - (disty(t,r) - lo)/(mu - lo + 1e-32))) }

function nearest(lab) {
  return r => disty(lab, sort(lab.rows, l => distx(lab,r,l))[0]) }

function validate(t,model) {
  let two = halves(t)
  let lab = clone(t, seek(t, two[0].rows))
  let top = sort(two[1], (model || nearest)(lab)).slice(0,the.check)
  lab = clone(t, lab.rows.concat(top))
  return sort(top, r => disty(lab,r))[0] }

// Treat: score each bin, then move a row into the best ones. -----
function treat(t,lab) {
  lab = lab || t.rows
  let tbl = clone(t, lab)
  let y = r => disty(tbl,r)
  lab = sort(lab, y)
  let n = floor(sqrt(lab.length))
  // xbins has one key per x column: that column's bin borders.
  let xbins = {}
  for (let a of tbl.cols.x)
    xbins[a] = borders(tbl.cols.all[a], lab.map(r => r[a]))
  let out = rules(contrasts(lab.slice(0,n), lab.slice(n), y, xbins))
  return [out, (row,k) => plan(row,out,xbins,k)] }

function borders(col,xs) {
  if (!isNum(col)) return []
  let u = sorted(xs.filter(x => x !== "?")), out = []
  for (let j = 0; j < u.length; j += max(1, u.length/the.bins | 0))
    out.push(u[j])
  return out }

function bin(bs,x) {
  if (x === "?" || !bs.length) return x
  let j = 0
  while (j < bs.length && bs[j] <= x) j++
  return bs[max(0, j - 1)] }

// Score each (x column, bin) by how much better than average it is.
function contrasts(best,rest,y,xbins) {
  let W = {}
  for (let two of [[best,rest], [rest,best]]) {
    let mu = mid(adds(two[1], null, y))
    for (let r of two[0]) {
      let w = two[1].length * (mu - y(r))
      for (let a of keys(xbins))
        if (r[a] !== "?") {
          if (!(a in W)) W[a] = {}
          up(W[a], bin(xbins[a], r[a]), w) } } }
  return W }

function rules(W) {
  let out = []
  for (let a of keys(W))
    for (let v of keys(W[a]))
      if (W[a][v] > 0) out.push([W[a][v], Number(a), coerce(v)])
  return sort(out, rule => -rule[0]) }

// Walk the rules, spending k of them, to make a new row.
function plan(row,rules,xbins,k) {
  let out = row.slice(), done = {}
  for (let rule of rules) {
    if (keys(done).length === k) break
    let a = rule[1]
    if (a in done) continue
    done[a] = 1
    if (bin(xbins[a], out[a]) !== rule[2]) out[a] = rule[2] }
  return out }

// How near the goals a plan takes rows; 1 = average row to best.
function gains(t,test,plan,k) {
  let y = r => disty(t,r)
  let mu = mean(t.rows, y), lo = least(t.rows.map(y))
  let gain = function(r) {
    let near = sample(test.filter(s => s !== r), min(128, test.length-1))
    let ref = x => y(sort(near, s => distx(t,x,s))[0])
    return (ref(r) - ref(plan(r,k))) / (mu - lo + 1e-32) }
  return mean(sample(test, min(100, test.length)), gain) }

// Tests ----------------------------------------------------------
let eg = {}

eg.treat = function() {
  let t = data(), two = halves(t), train = two[0], test = two[1]
  let lab = sample(train.rows, min(the.budget, train.rows.length))
  let both = treat(t,lab), out = both[0], plan = both[1]
  let k = t.cols.x.length <= 11 ? 4 : 8
  show(t, out, k)
  let g = gains(t, test, plan, k)
  console.log("win gain " + g.toFixed(2) + "  (k=" + k +
              ", labels=" + lab.length + ")")
  if (!(g > 0)) throw new Error("no gain") }

// One line per attribute: its bins, best first.
function show(t,rules,k) {
  let alts = {}
  for (let rule of rules) {
    if (!(rule[1] in alts)) alts[rule[1]] = []
    alts[rule[1]].push(rule[2]) }
  for (let a of keys(alts).slice(0,k))
    console.log(t.cols.names[a], "=", alts[a].join(" or ")) }

eg.seek = function() {
  let t = data(), w = win(t), n = the.budget + the.check
  let ours = [], rand = []
  for (let j = 0; j < 20; j++) {
    ours.push(w(validate(t)))
    rand.push(w(sort(sample(t.rows,n), r => -w(r))[0])) }
  console.log("win: validate " + sorted(ours)[10] +
              ", random " + sorted(rand)[10] +
              "  (medians; " + n + " labels, " + t.rows.length + " rows)")
  if (seek(t).length !== the.budget) throw new Error("budget") }

eg.lab = function() {
  let t = data(), lab = seek(t), ys = clone(t, lab)
  let got = lab.map(r => disty(ys,r))
  console.log("labels " + lab.length + ", best y " + got[0].toFixed(2) +
              ", worst " + got[got.length-1].toFixed(2))
  if (String(got) !== String(sorted(got))) throw new Error("unsorted") }

if (require.main === module) cli(process.argv.slice(2), eg)
module.exports = {seek, win, nearest, validate, treat, borders, bin,
                  contrasts, rules, plan, gains, show, eg}
