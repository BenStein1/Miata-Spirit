'use strict'
const assert = require('assert').strict
const audio = require('./events')
const fs = require('fs')
const vm = require('vm')

const stack = (...ids) => ({ msgType: 'focusStack', appIdList: ids.map(id => ({ id })) })
const metadata = sourceType => ({ params: { payload: { sourceType } } })

for (const id of ['AHA', 'ahaRadio', 'Pandora', 'STITCHER']) {
  for (const msgType of ['msg', 'ctxtChg', 'alert']) {
    assert.equal(audio.filterEvent({ msgType, uiaId: id }), null)
  }
  assert.equal(audio.filterEvent(stack(id)), null)
  assert.equal(audio.filterMetadata(metadata(id), 'FM'), null)
  assert.equal(audio.filterMetadata(metadata(), id), null)
}

const mixed = stack('stitcher', 'warning', 'Pandora', 'camera', 'carplay', 'aharadio')
mixed.sequence = 7
Object.freeze(mixed.appIdList)
Object.freeze(mixed)
const filtered = audio.filterEvent(mixed)
assert.deepEqual(filtered, { ...stack('warning', 'camera', 'carplay'), sequence: 7 })
assert.equal(mixed.appIdList.length, 6)
assert.equal(audio.filterEvent(filtered), filtered)
assert.equal(audio.filterEvent(stack()).appIdList.length, 0)

for (const id of ['FM', 'CarPlay', 'AndroidAuto', 'SiriusXM', 'AhaStation']) {
  const event = { msgType: 'msg', uiaId: id, label: 'Pandora' }
  assert.equal(audio.filterEvent(event), event)
  const track = metadata(id)
  assert.equal(audio.filterMetadata(track), track.params.payload)
  const list = metadata()
  assert.equal(audio.filterMetadata(list, id), list.params.payload)
}
assert.equal(audio.filterMetadata(metadata()), null)
assert.equal(audio.filterMetadata(null, 'FM'), null)
assert.equal(audio.filterMetadata({ params: { payload: [] } }, 'FM'), null)

// Exercise the script-tag entry point without a CommonJS runtime.
const context = {}
vm.runInNewContext(fs.readFileSync(require.resolve('./events'), 'utf8'), context)
assert.equal(context.SpiritAudio.filterEvent(stack('stitcher')), null)
console.log('PASS audio event dispatch, mixed focus stacks and Now Playing metadata')
