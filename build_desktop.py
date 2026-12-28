"""Build a side-by-side Linux desktop from an existing MZD-AIO-TI 2.8.6 install.

Only the named UI members change. Original vehicle resources remain opaque.
This does not run the editor, execute installers, scan drives or touch a car.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
BASE = '409c724ed860497b2a34f9367cb4a019287846ea'
ARCHIVE = 'f50469be96a742961aba1dee7baaebc30ae5b4fe3b2cd738984ae83603f3b382'
EDIT = (
    'assets/js/audioSourceList.js',
    'assets/js/build-tweaks.js',
    'assets/js/events.js',
    'assets/js/index.js',
    'controllers/home.js',
    'files/tweaks/config/aio-app/jci/gui/apps/_aiotweaks/js/mzd.js',
    'files/tweaks/config/aio-app/jci/gui/apps/_aiotweaks/templates/AIOTweaks/js/AIOTweaksTmplt.js',
    'files/tweaks/config/jci/opera/opera_dir/userjs/additionalApps.js',
    'index.html',
    'main.js',
    'views/main.htm',
)
ASSETS = ('spirit/navigation.js', 'spirit/wallpaper.png')
HELPERS = ('check_pair.py', 'export_pair.py')


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read_header(stream):
    prefix, header, payload, size = struct.unpack('<4I', stream.read(16))
    require(prefix == 4 and 0 < size <= payload <= header < 2_000_000, 'Unexpected ASAR header')
    return json.loads(stream.read(size)), 8 + header


def locate(root, name):
    for part in name.split('/'):
        root = root['files'][part]
    require(set(root) == {'size', 'offset'}, 'Unsupported ASAR entry '+name)
    return root


def read(stream, root, start, name):
    entry = locate(root, name)
    stream.seek(start + int(entry['offset']))
    value = stream.read(entry['size'])
    require(len(value) == entry['size'], 'Bad ASAR member')
    return value


def editor_patch():
    patch = HERE/'AIO.patch'
    if patch.is_file():
        return patch.read_bytes()
    # Developer checkout of the full upstream tree.
    return subprocess.check_output(['git', '--no-lazy-fetch', 'diff', '--no-ext-diff', '--no-color',
                                    '--no-textconv', '--no-renames', '-U2', BASE, '--',
                                    *('app/'+name for name in EDIT)], cwd=HERE)


def patched_members(stream, root, start, work):
    for name in EDIT:
        target = work/'app'/name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(read(stream, root, start, name))
    patch = editor_patch()
    paths = [line.split(b' ')[2].decode() for line in patch.splitlines() if line.startswith(b'diff --git ')]
    require(sorted(paths) == sorted('a/app/'+name for name in EDIT), 'Unexpected AIO patch file set')
    # Linux 2.8.6 has extra renderer code before updateBgModal. Apply by context.
    # A staging folder may be inside the source checkout. Do not let Git treat
    # patch paths as belonging to that parent and silently skip all edits.
    subprocess.run(['git', 'init', '--quiet', '--template=', '.'], cwd=work, check=True)
    for extra in (['--check'], []):
        subprocess.run(['git', 'apply', *extra, '-'], input=patch, cwd=work, check=True)
    members = {name: (work/'app'/name).read_bytes() for name in EDIT}
    for name, data in members.items():
        require(data != read(stream, root, start, name), 'Patch was skipped: '+name)
    require(b'id="spiritExport"' in members['views/main.htm'] and
            b'spirit/navigation.js' in members['index.html'] and
            b'window.spiritExport()' in members['controllers/home.js'], 'Missing export action')
    metadata = json.loads(read(stream, root, start, 'package.json'))
    require(metadata['version'] == '2.8.6', 'Unexpected editor version')
    metadata['productName'] = 'Miata Spirit'
    metadata['name'] = 'miata-spirit'
    members['package.json'] = json.dumps(metadata, ensure_ascii=False, indent=2).encode()
    for name in ASSETS:
        members[name] = (HERE/'app'/name).read_bytes()
    return members


def build_archive(archive, dest, work):
    with archive.open('rb') as source:
        require(hashlib.file_digest(source, 'sha256').hexdigest() == ARCHIVE,
                'Expected the supported Linux MZD-AIO-TI 2.8.6 archive. Original unchanged.')
        source.seek(0)
        tree, start = read_header(source)
        members = patched_members(source, tree, start, work)
        offset = source.seek(0, os.SEEK_END) - start
        require('spirit' not in tree['files'], 'Already modified')
        tree['files']['spirit'] = {'files': {}}
        for name, data in members.items():
            if name in ASSETS:
                entry = {}
                tree['files']['spirit']['files'][Path(name).name] = entry
            else:
                entry = locate(tree, name)
            entry.update(size=len(data), offset=str(offset))
            offset += len(data)
        raw = json.dumps(tree, ensure_ascii=False, separators=(',', ':')).encode()
        padded = (len(raw)+3) & ~3
        with dest.open('xb') as out:
            out.write(struct.pack('<4I', 4, padded+8, padded+4, len(raw)))
            out.write(raw.ljust(padded, b'\x00'))
            source.seek(start)
            shutil.copyfileobj(source, out, 1024*1024)
            for data in members.values():
                out.write(data)
    with dest.open('rb') as stream:
        tree, start = read_header(stream)
        for name, data in members.items():
            require(read(stream, tree, start, name) == data, 'Failed desktop readback: '+name)
    return len(members)


def prepare(base, output, pair=None):
    require(sys.platform.startswith('linux'), 'This runtime adapter is for the Linux package.')
    require(not output.exists() and not output.is_symlink(), 'Choose a fresh output directory')
    require(not output.is_relative_to(base), 'Choose a destination outside the original editor')
    require((base/'AIO').is_file(), 'No existing AIO runtime found')
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        work = Path(tmp)
        stage = work/'build'
        resources = stage/'resources'
        helpers = resources/'spirit-tools'
        helpers.mkdir(parents=True)
        for name in HELPERS:
            shutil.copyfile(HERE/'app/spirit'/name, helpers/name)
        if pair:
            require(not pair.is_symlink(), 'Choose an original pair directory')
            pair = pair.resolve(strict=True)
            require(not output.is_relative_to(pair), 'Keep the desktop outside the package')
            subprocess.run([sys.executable, '-IB', helpers/'check_pair.py', pair], check=True)
            (helpers/'local-pair.json').write_text(json.dumps({'source': str(pair), 'build': pair.name}))
        count = build_archive(base/'resources/app.asar', resources/'app.asar', work)
        # Electron resolves resources relative to its executable. Share libraries
        # and stock backgrounds with the installed runtime, without modifying it.
        for item in ('chrome-sandbox', 'chrome_100_percent.pak', 'chrome_200_percent.pak',
                     'icudtl.dat', 'libEGL.so', 'libGLESv2.so', 'libffmpeg.so', 'locales',
                     'natives_blob.bin', 'resources.pak', 'snapshot_blob.bin', 'swiftshader',
                     'v8_context_snapshot.bin', 'icon.icns', 'icon.ico',
                     'resources/electron.asar', 'resources/background-images'):
            require((base/item).exists(), 'Missing runtime component '+item)
            (stage/item).symlink_to(base/item)
        executable = stage/'Miata-Spirit'
        shutil.copyfile(base/'AIO', executable)
        executable.chmod(0o700)
        require(not output.exists() and not output.is_symlink(), 'Output exists')
        stage.rename(output)
    print('Verified', count, 'desktop members. Launch', output/'Miata-Spirit')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', type=Path, default=Path('/opt/MZD-AIO-TI'))
    parser.add_argument('--output', type=Path, default=HERE/'local/desktop')
    parser.add_argument('--pair', type=Path, help='Optional local matched development build ID directory')
    args = parser.parse_args()
    os.umask(0o077)
    try:
        prepare(args.base.resolve(), args.output.absolute(), args.pair)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f'Build failed: {error}\n')
