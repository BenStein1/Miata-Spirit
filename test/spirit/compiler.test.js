// Desktop-only compiler smoke. Templates are inert labels, never device files.
'use strict'
const assert = require('assert').strict
const { once } = require('events')
const fs = require('fs')
const os = require('os')
const path = require('path')
const { Readable } = require('stream')
const vm = require('vm')

const approot = path.resolve(__dirname, '../../app')
const source = file => fs.readFileSync(path.join(approot, 'assets/js', file), 'utf8')
const compiler = source('build-tweaks.js')
const picker = source('index.js').match(/^function spiritHomeBackground \(\) \{[\s\S]*?^}/m)[0]
const functions = ['buildTweakFile', 'buildTweaksConfig', 'checkForColorScheme', 'buildTweak',
  'addTweak', 'addTweakDir', 'writeTweaksFile', 'usbDrives'].map(name => {
  const pattern = new RegExp('^(?:async )?function ' + name + ' \\([\\s\\S]*?^}', 'm')
  return compiler.match(pattern)[0]
})
const wallpaper = path.join(approot, 'spirit/wallpaper.png')
const art = fs.readFileSync(wallpaper)
assert.deepEqual([art.readUInt32BE(16), art.readUInt32BE(20)], [800, 480])
const custom = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=', 'base64')

function checkThemeRequirements () {
  const home = fs.readFileSync(path.join(approot, 'controllers/home.js'), 'utf8')
  const start = home.match(/^      \$scope\.startCompile = function \(\) \{[\s\S]*?^      }/m)[0]
  for (const [colors, installed, expected] of [
    [17, false, 'compile'], [8, false, 'compile'], [11, false, 'download'],
    [1, false, 'download'], [1, true, 'compile']
  ]) {
    const calls = []
    const scope = { user: { mainOps: [3, 7], options: [], colors }, ConfirmCompile: () => calls.push('compile') }
    vm.runInNewContext(start, {
      $scope: scope, $: () => [], app: { getPath: () => '/profile' }, closeHelpDrop () {},
      fs: { existsSync: () => installed }, bootbox: { hideAll () {}, alert () { calls.push('download') } }
    })
    scope.startCompile()
    assert.deepEqual(calls, [expected])
  }
  assert.doesNotMatch(home, /rimraf\([^\n]*tmpdir/)
}

checkThemeRequirements()

async function compile (saved) {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'spirit-compiler-'))
  const output = path.join(root, '_copy_to_usb')
  const getBackground = path.join(root, 'chosen.png')
  const image = path.join(output, 'config/background.png')
  const text = path.join(output, 'tweaks.txt')
  const templates = ['00_intro.txt', '00_start.txt', '00_background.txt', '00_end.txt']
  let imageOpened
  const writes = []
  const user = { mainOps: [2], options: [], autorun: {}, restore: {}, casdk: {}, mzdmeter: {}, uistyle: {} }
  const before = JSON.stringify(user)
  try {
    if (saved) fs.writeFileSync(getBackground, custom)
    const context = {
      approot, getBackground, path, builddir: 'mock/', AIO_LOG: '', AIO_LOG_HTML: '',
      copySwapfile: false, app: { getPath: () => root }, persistantData: { get: () => root },
      bootbox: { dialog () {} }, langObj: { popupMsgs: [{}, {}] },
      tweakVariables () {}, saveInstallerOps () {}, addRootFiles () {},
      setTimeout (fn) { fn() },
      rimraf (dir, done) { assert.equal(dir, output); assert.ok(!fs.existsSync(dir)); done() },
      mkdirp: Object.assign((dir, done) => { fs.mkdirSync(dir); done() }, { sync: fs.mkdirSync }),
      fs: {
        existsSync: fs.existsSync,
        createReadStream (name) {
          assert.equal(name, saved ? getBackground : wallpaper)
          const stream = fs.createReadStream(name)
          imageOpened = once(stream, 'open')
          return stream
        },
        createWriteStream (name) {
          assert.ok([text, image].includes(path.resolve(name)))
          const stream = fs.createWriteStream(name)
          writes.push(once(stream, 'close'))
          return stream
        }
      },
      appender: function (files) {
        assert.deepEqual(Array.from(files), templates.map(name => 'mock/' + name))
        return Readable.from(Array.from(files, name => '# ' + name + '\n'))
      },
      aioLog (msg, err) { if (err) assert.fail(msg) },
      convert2LF () { context.discovery = context.usbDrives() },
      drivelist: { list: async () => [] },
      introJs: () => ({ hideHints () {} }),
      appendAIOlog () {},
      unzipSwapfile (drive) { assert.equal(drive, null); context.noDrives = true },
      window: { spiritExport () { assert.fail('Ordinary compile requested navigation') } }
    }
    vm.runInNewContext([picker, ...functions].join('\n'), context)
    context.buildTweakFile(user)
    // The background writer is created asynchronously when the input opens.
    await imageOpened
    assert.equal(writes.length, 2)
    await Promise.all(writes)
    await context.discovery
    assert.equal(context.noDrives, true)
    assert.equal(JSON.stringify(user), before)
    assert.deepEqual(fs.readdirSync(output).sort(), ['config', 'tweaks.txt'])
    assert.deepEqual(fs.readdirSync(path.dirname(image)), ['background.png'])
    assert.deepEqual(fs.readFileSync(image), saved ? custom : art)
    assert.equal(fs.readFileSync(text, 'utf8'), templates.map(name => '# mock/' + name + '\n').join(''))
  } finally {
    fs.rmSync(root, { recursive: true, force: true })
  }
}

compile(false).then(() => compile(true))
  .then(() => console.log('PASS ordinary AIO compile with 800x480 bundled wallpaper and custom background, no drives'))
  .catch(err => { console.error(err); process.exitCode = 1 })
