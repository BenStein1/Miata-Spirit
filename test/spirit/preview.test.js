// Run with node test/spirit/preview.test.js. No Electron windows or real files.
'use strict'
const assert = require('assert').strict
const EventEmitter = require('events')
const fs = require('fs')
const path = require('path')
const vm = require('vm')

function handler (file, pattern) {
  const source = fs.readFileSync(path.join(__dirname, '../../app', file), 'utf8')
  return source.match(pattern)[0]
}

function frame () {
  return {
    textContent: 'old',
    appendChild (image) {
      assert.equal(this.textContent, '')
      this.image = image
    }
  }
}

const ipc = new EventEmitter()
const frames = { imgframe: frame(), imgmodal: frame() }
let clicks = 0
vm.runInNewContext(handler('assets/js/events.js', /^ipc.on\('set-bg'[\s\S]*?^}\)/m), {
  ipc,
  spiritHomeBackground: () => "owner's background.png",
  document: { getElementById: id => frames[id], createElement: tag => ({ tag }) },
  $ (selector) {
    assert.equal(selector, '#imgframe')
    return { click () { clicks++ } }
  }
})
ipc.emit('set-bg')
assert.ok(/^owner's background\.png\?\d+$/.test(frames.imgframe.image.src))
assert.equal(frames.imgframe.image.src, frames.imgmodal.image.src)
assert.notEqual(frames.imgframe.image, frames.imgmodal.image)
const original = frames.imgframe.image
ipc.emit('set-bg', {}, false)
assert.notEqual(frames.imgframe.image, original)
ipc.emit('set-bg', {}, 'true')
ipc.emit('set-bg', true)
assert.equal(clicks, 0)
delete frames.imgmodal
ipc.emit('set-bg', {}, true)
assert.equal(clicks, 1)

const messages = []
const mainWindow = {
  isDestroyed: () => false,
  webContents: { isDestroyed: () => false, send (...args) { messages.push(args) } }
}
const context = {
  ipc, mainWindow, path, __dirname, favicon: '', pjson: { config: {} },
  imageJoin: null,
  BrowserWindow: class extends EventEmitter {
    constructor () { super(); this.webContents = {} }
    show () {}
    loadURL () {}
  }
}
vm.runInNewContext(handler('main.js', /^  ipc.on\('open-joiner-window'[\s\S]*?^  }\)/m), context)
ipc.on('bg-prev', () => {}) // unrelated listener must survive
for (let i = 0; i < 12; i++) {
  ipc.emit('open-joiner-window')
  const joiner = context.imageJoin
  ipc.emit('open-joiner-window')
  assert.equal(ipc.listenerCount('bg-prev'), 2)
  const preview = i % 2 === 0
  ipc.emit('bg-prev', { sender: preview ? joiner.webContents : {} })
  joiner.emit('closed')
  assert.equal(context.imageJoin, null)
  assert.equal(ipc.listenerCount('bg-prev'), 1)
  assert.deepEqual(messages.pop(), ['set-bg', preview])
}
ipc.emit('open-joiner-window')
mainWindow.webContents.isDestroyed = () => true
context.imageJoin.emit('closed')
assert.equal(ipc.listenerCount('bg-prev'), 1)
assert.equal(messages.length, 0)
console.log('PASS background refresh, explicit preview and repeated joiner listener cleanup')
