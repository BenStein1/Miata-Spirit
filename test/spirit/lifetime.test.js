// Run with node test/spirit/lifetime.test.js. Timers, DOM and sockets are in memory.
'use strict'
const assert = require('assert').strict
const fs = require('fs')
const path = require('path')
const vm = require('vm')

const base = 'aio-app/jci/gui/apps/_aiotweaks/'
const timers = new Map()
const loads = []
const sockets = []
const lists = []
const replies = []
const chain = new Proxy({}, { get: () => () => chain })
const parent = { appendChild (div) { div.parentNode = this } }
const ui = vm.createContext({
  document: { createElement: () => ({}) },
  framework: { registerTmpltLoaded () {} },
  log: { addSrcFile () {}, debug () {} },
  opera: { addEventListener () {} },
  utility: { loadScript (name, arg, done) { loads.push(done) } },
  setTimeout (fn, ms) { timers.set(fn, ms); return fn },
  clearTimeout (fn) { timers.delete(fn) },
  WebSocket: class {
    constructor () { sockets.push(this) }
    send () { this.sent = true }
    close () { this.closed = true }
  },
  $: Object.assign(() => chain, { getJSON (url, done) { lists.push(done) } })
})
ui.window = ui

function read (file) {
  const filename = path.join(__dirname, '../../app/files/tweaks/config', file)
  vm.runInContext(fs.readFileSync(filename, 'utf8'), ui, { filename })
}

function expire (ms) {
  const due = [...timers.keys()].filter(fn => timers.get(fn) === ms)
  assert.ok(due.length)
  for (const fn of due) if (timers.delete(fn)) fn()
}

read('jci/opera/opera_dir/userjs/additionalApps.js')
ui.aioPreloadSettings('test')
ui.aioPreloadSettings('test')
assert.equal(loads.length, 1)
expire(3000)
loads.shift()() // late completion of the first request
assert.equal(loads.length, 1)
expire(3000)
assert.equal(timers.size, 0)
loads.shift()()
ui.AIOlonghold = false
ui.aioPreloadSettings('test')
assert.equal(loads.length, 0)

read(base + 'templates/AIOTweaks/js/AIOTweaksTmplt.js')
const open = () => new ui.AIOTweaksTmplt('test', parent, 'panel')
const timeout = open()
expire(3000)
assert.equal(loads.length, 1)
expire(3000)
assert.equal(timers.size, 0)
const early = open()
early.cleanUp()
const superseded = open()
const current = open()
read(base + 'js/mzd.js')
loads.shift()()
assert.ok(current.started && !early.started && !timeout.started && !superseded.started)
assert.equal(lists.length, 1)
assert.equal(timers.size, 0)
current.cleanUp()
lists.shift()([])
assert.equal(sockets.length, 0)

ui.AioFileCheck = reply => replies.push(reply)
ui.hasAA = () => {}
const view = open()
assert.equal(loads.length, 0)
lists.shift()([])
assert.equal(sockets.length, 3)
assert.equal(view.aioProbes.length, 3)
const [first, second, last] = sockets
first.onopen()
assert.ok(first.sent)
first.onmessage({ data: 'AIO_FC_TEST' })
assert.deepEqual(replies, ['AIO_FC_TEST'])
second.onerror()
const late = last.onmessage
view.longClick(() => assert.fail('Stale long press'))
view.cleanUp()
late({ data: 'AIO_FC_LATE' })
assert.equal(replies.length, 1)
assert.ok(sockets.every(socket => socket.closed))
assert.equal(view.aioProbes.length, 0)
assert.equal(timers.size, 0)

const idle = open()
lists.shift()([])
expire(4000)
assert.equal(idle.aioProbes.length, 0)
assert.ok(sockets.every(socket => socket.closed))
idle.longClick(() => {})
expire(1200)
idle.cleanUp()
const next = open()
let clicks = 0
next.singleClick(() => { clicks++ })
assert.equal(clicks, 1)
next.cleanUp()
console.log('PASS bounded preload, panel startup, late callbacks, probe cleanup and timeout')
