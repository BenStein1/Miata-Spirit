// Run with node test/spirit/editor.test.js. No Electron, local settings or USB writes.
'use strict'
const assert = require('assert').strict
const fs = require('fs')
const path = require('path')
const vm = require('vm')

function source (file) {
  return fs.readFileSync(path.join(__dirname, '../../app', file), 'utf8')
}

function checkAudioOrder () {
  const outputs = []
  const editor = {
    tmpdir: '/mock',
    mkdirp: { sync () {} },
    fs: { writeFileSync (file, data) { outputs.push(data) } }
  }
  vm.runInNewContext(source('assets/js/audioSourceList.js'), editor)
  const defaults = editor.entertainmentItems
  assert.equal(new Set(defaults.map(item => item.menuItem)).size, 17)
  const reordered = defaults.map(item => ({ ...item, pos: 18 - item.pos }))
  for (const items of [defaults, reordered, defaults]) {
    const expected = items.map(item => 'var ' + item.menuItem + ' = ' + item.pos + ';\n').join('')
    editor.buildEntList({ entertainmentItems: items })
    assert.equal(outputs.pop(), expected)
  }
}

function checkReset () {
  const home = source('controllers/home.js')
  const scope = { user: { other: 'unchanged' } }
  const context = vm.createContext({ $scope: scope, angular: { copy: value => JSON.parse(JSON.stringify(value)) } })
  vm.runInContext(source('assets/js/audioSourceList.js'), context)
  const initial = home.match(/^\s*entertainmentItems: (.+)$/m)
  const reset = home.match(/^\s*\$scope\.reset_entertainmentItems = function \(\) \{[\s\S]*?^      \}$/m)
  scope.user.entertainmentItems = vm.runInContext(initial[1], context)
  vm.runInContext(reset[0], context)
  for (let i = 0; i < 2; ++i) {
    scope.user.entertainmentItems[0].pos = 9
    scope.reset_entertainmentItems()
    assert.equal(scope.user.entertainmentItems[0].pos, 1)
    assert.equal(scope.user.other, 'unchanged')
  }
}

function checkWallpaper () {
  const bytes = fs.readFileSync(path.join(__dirname, '../../app/spirit/wallpaper.png'))
  assert.equal(bytes.subarray(0, 8).toString('hex'), '89504e470d0a1a0a')
  assert.deepEqual([bytes.readUInt32BE(16), bytes.readUInt32BE(20)], [800, 480])
  const code = source('assets/js/index.js')
  const resolve = code.match(/^function spiritHomeBackground \(\) \{[\s\S]*?^}/m)
  assert.ok(resolve)
  for (const approot of ['./app/', path.resolve('bundle/app.asar')]) {
    for (const saved of [false, true]) {
      const ctx = { fs: { existsSync: f => saved && f === 'chosen.png' }, getBackground: 'chosen.png', approot, path }
      vm.runInNewContext(resolve[0], ctx)
      const expected = path.resolve(approot, 'spirit', 'wallpaper.png')
      assert.equal(ctx.spiritHomeBackground(), saved ? 'chosen.png' : expected)
    }
  }
  assert.ok(code.includes("$('#infotnmtBG,#modalimg').attr('src', spiritHomeBackground())"))
  assert.ok(source('assets/js/build-tweaks.js').includes('fs.createReadStream(spiritHomeBackground())'))
}

function checkLoadLast () {
  const sourceText = source('controllers/home.js')
  const handler = sourceText.match(/^\s*\$scope\.loadLast = function \(\) \{[\s\S]*?^      \}$/m)
  assert.ok(handler)
  const current = { options: [9] }
  const saved = { options: [20, 25] }
  const notices = []
  const scope = { user: current, $apply () {} }
  const lastView = { size: 0, set () { assert.fail('Loading wrote to saved settings') } }
  vm.runInNewContext(handler[0], {
    $scope: scope,
    lastView,
    snackbar (text) { notices.push(text) },
    closeHelpDrop () {},
    updateBgModal () {},
    setTimeout (fn) { fn() }
  })
  scope.loadLast()
  assert.equal(scope.user, current)
  assert.deepEqual(notices, ['No previous compile found.'])
  lastView.size = 1
  lastView.store = saved
  scope.loadLast()
  assert.equal(scope.user, saved)
  assert.equal(notices[1], 'Loaded Last Compiled Options!')
}

function checkDesktopIdentity () {
  const main = source('main.js')
  const init = main.slice(main.indexOf('const desktopName ='), main.indexOf('const BrowserWindow ='))
  const parent = path.resolve('profiles')
  const current = path.join(parent, 'KandaiCMU')
  const previous = path.join(parent, main.match(/const previousName = '([^']+)'/)[1])
  const app = {
    getPath: () => parent,
    setName: name => assert.equal(name, 'KandaiCMU'),
    setPath (key, value) { assert.equal(key, 'userData'); this.profile = value }
  }
  for (const [folders, expected] of [[[], current], [[previous], previous], [[previous, current], current]]) {
    const files = folders.map(folder => path.join(folder, 'aio-persist.json'))
    app.profile = null
    vm.runInNewContext(init, { app, path, fs: { existsSync: name => files.includes(name) } })
    assert.equal(app.profile, expected)
  }
  assert.ok(source('index.html').includes('<title>KandaiCMU</title>'))
  assert.ok(source('views/main.htm').includes('KandaiCMU · VM package'))
}

checkDesktopIdentity()
checkAudioOrder()
checkWallpaper()
checkReset()
checkLoadLast()
console.log('PASS wallpaper selection and size, repeated audio builds, source reset and compile history')
