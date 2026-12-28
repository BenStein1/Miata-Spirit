// In the real editor this runs in the same renderer as assets/js/index.js.
// Keep the ordinary AIO compiler, saved selections and _copy_to_usb independent.
;(function () {
  'use strict'
  const { execFile } = require('child_process')
  const packaged = path.join(process.resourcesPath, 'spirit-tools')
  const tools = fs.existsSync(packaged) ? packaged : path.resolve(approot, 'spirit')

  async function choose (title) {
    const options = { title, properties: ['openDirectory'] }
    if (dialog.showOpenDialogSync) {
      const files = dialog.showOpenDialogSync(options)
      return files && files[0]
    }
    return new Promise(resolve => dialog.showOpenDialog(options, files => resolve(files && files[0])))
  }

  window.spiritExport = async function () {
    const config = path.join(tools, 'local-pair.json')
    const profile = fs.existsSync(config) ? JSON.parse(fs.readFileSync(config, 'utf8')) : null
    const source = profile ? profile.source : await choose('Select the matched build folder containing Install and Remove')
    if (!source) return null
    const build = profile ? profile.build : path.basename(source)
    if (!/^[a-f0-9]{16}$/.test(build) || !path.isAbsolute(source) || path.basename(source) !== build) {
      throw new Error('Select a verified build folder with both Install and Remove.')
    }
    const dest = await choose('Choose a folder on this computer for both USB folders')
    if (!dest) return null
    const protectedPath = path.resolve(tmpdir)
    const candidate = path.resolve(dest, build)
    if (candidate === protectedPath || candidate.startsWith(protectedPath + path.sep)) {
      throw new Error('Choose a folder outside the regular AIO output.')
    }
    const script = path.join(tools, 'export_pair.py')
    return new Promise((resolve, reject) => {
      execFile('python3', ['-IB', script, source, dest, '--expect', build],
        { maxBuffer: 8192, windowsHide: true }, (error, stdout, stderr) => {
          if (error) return reject(new Error(stderr.trim() || error.message))
          try {
            const result = JSON.parse(stdout)
            if (result.build !== build || !result.folder || !result.original || !result.updated) {
              throw new Error('Unexpected export receipt.')
            }
            resolve(result)
          } catch (err) { reject(err) }
        })
    })
  }
})()
