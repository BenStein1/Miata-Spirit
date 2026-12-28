// Run with node test/spirit/navigation.test.js. The exporter and editor state are synthetic.
'use strict'
const assert = require('assert').strict
const fs = require('fs')
const path = require('path')
const vm = require('vm')

function source (file) {
  return fs.readFileSync(path.join(__dirname, '../../app', file), 'utf8')
}

const main = source('views/main.htm')
const button = main.match(/<button[^>]*id="spiritExport"[^>]*>[\s\S]*?<\/button>/)
assert.ok(button && button[0].includes('Export navigation + fixes'))
assert.ok(button && button[0].includes('ng-click="exportNavigation()"'))
assert.ok(button[0].includes('ng-disabled="spirit.busy"'))
assert.ok(button[0].includes('VM package'))
assert.ok(main.indexOf('id="spiritExport"') < main.indexOf('id="compileButton"'))
assert.ok(source('controllers/home.js').includes('mainOps: [7]'))
assert.ok(main.includes('ng-click="startCompile()"'))

const home = source('controllers/home.js')
const action = home.match(/^      \$scope\.spirit = .+\n      \$scope\.exportNavigation = [\s\S]*?^      \}$/m)
assert.ok(action)

function editor (exporter) {
  const user = { options: [8, 112], mainOps: [3], colors: 17, customTheme: ['sample/jci'] }
  const saved = JSON.stringify(user)
  const calls = []
  const ordinary = () => calls.push('ordinary AIO action')
  const scope = { user, $evalAsync: fn => fn(), startCompile: ordinary, compileTweaks: ordinary, saveOps: ordinary }
  const settings = { set: ordinary }
  vm.runInNewContext(action[0], {
    $scope: scope,
    window: { spiritExport: exporter },
    settings,
    lastView: settings,
    buildTweakFile: ordinary
  })
  return async (twice = false) => {
    const exportJob = scope.exportNavigation()
    assert.equal(scope.spirit.busy, true)
    assert.equal(scope.spirit.status, 'Exporting…')
    assert.equal(scope.spirit.folder, '')
    if (twice) assert.equal(scope.exportNavigation(), undefined)
    await exportJob
    assert.equal(scope.spirit.busy, false)
    assert.equal(scope.user, user)
    assert.equal(JSON.stringify(user), saved)
    assert.deepEqual(calls, [])
    return scope.spirit
  }
}

const result = { build: 'demo', original: 2, updated: 1, folder: 'output/demo' }

async function success () {
  const run = editor(() => Promise.resolve(result))
  const state = await run()
  assert.equal(state.status, 'Exported build demo')
  assert.equal(state.folder, result.folder)
}

async function failure () {
  const run = editor(() => Promise.reject(new Error('Mismatched pair')))
  const state = await run()
  assert.equal(state.status, 'Export failed. Mismatched pair')
  assert.equal(state.folder, '')
}

async function cancel () {
  const responses = [result, null]
  const run = editor(() => Promise.resolve(responses.shift()))
  await run()
  const state = await run()
  assert.equal(state.status, 'Export canceled')
  assert.equal(state.folder, '')
}

async function doubleClick () {
  let attempts = 0
  const run = editor(() => {
    attempts++
    return Promise.resolve(result)
  })
  const state = await run(true)
  assert.equal(attempts, 1)
  assert.equal(state.folder, result.folder)
}

Promise.resolve().then(success).then(failure).then(cancel).then(doubleClick)
  .then(() => console.log('PASS navigation export success, failure, cancel and double click'))
  .catch(err => { console.error(err); process.exitCode = 1 })
