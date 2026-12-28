"""Verify a clean Install/Remove pair without extracting files or running scripts.

Consistency checks cannot authenticate the author or establish vehicle compatibility.
"""
import argparse
import hashlib
from pathlib import Path, PurePosixPath
import re
import tarfile


SHARED = {
    'ORIGINAL.SHA', 'ORIGINAL.MET', 'ORIGINAL.LST',
    'UPDATED.SHA', 'UPDATED.MET', 'UPDATED.LST',
    'DIRS.MET', 'DIRS.LST', 'BOTH.LST', 'OMIT.LST', 'PARENT.LST', 'TREE.LST',
}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(stream):
    result = hashlib.sha256()
    for chunk in iter(lambda: stream.read(1024 * 1024), b''):
        result.update(chunk)
    return result.hexdigest()


def lines(rows):
    return ''.join(row + '\n' for row in rows).encode('ascii')


def read_side(folder, build):
    require(folder.is_dir() and not folder.is_symlink(), 'Invalid action directory')
    names = SHARED | {'APP.TAR'}
    expected = names | {'FILES.SHA', 'tweaks.sh'}
    require({p.name for p in folder.iterdir()} == expected, 'Unexpected or missing file')
    hashes = []
    for name in sorted(expected):
        path = folder / name
        require(path.is_file() and not path.is_symlink(), 'Expected regular files')
        if name != 'APP.TAR':
            require(path.stat().st_size <= 8 * 1024 * 1024, 'Oversized control file')
        if name in names:
            with path.open('rb') as stream:
                hashes.append(digest(stream) + '  ' + name)
    index = (folder / 'FILES.SHA').read_bytes()
    require(index == lines(hashes), 'FILES.SHA mismatch in ' + folder.name)
    script = (folder / 'tweaks.sh').read_bytes()
    action = b'action=' + folder.name.encode('ascii')
    checksum = hashlib.sha256(index).hexdigest().encode('ascii')
    require(action in script.splitlines() and checksum in script and build.encode() in script,
            'Script reference mismatch in ' + folder.name)
    normalized = script.replace(action, b'action=@').replace(checksum, b'@')
    return {key: (folder / key).read_bytes() for key in SHARED}, normalized


def check_archive(path, records, inventory):
    files, directories = {}, {}
    with tarfile.open(path, 'r:') as archive:
        for entry in archive:
            name = entry.name
            require(re.fullmatch(r'[-a-zA-Z0-9_./+]+', name) and not name.startswith(('/', '-'))
                    and not set(name.split('/')) & {'', '.', '..'}
                    and name not in files and name not in directories, 'Unsafe or duplicate path')
            metadata = f'{name} {entry.uid}:{entry.gid}:{entry.mode:o}'
            if entry.isdir():
                require(inventory == 'UPDATED' and not entry.size, 'Unexpected directory')
                directories[name] = metadata
                continue
            require(entry.type == tarfile.REGTYPE and entry.sparse is None, 'Unexpected member type')
            with archive.extractfile(entry) as stream:
                files[name] = (digest(stream), f'{metadata}:{entry.size}:1')
    names = sorted(files)
    require(names and lines(names) == records[inventory + '.LST'], 'File list mismatch')
    require(lines(files[k][0] + '  ' + k for k in names) == records[inventory + '.SHA'],
            'Payload digest mismatch')
    require(lines(files[k][1] for k in names) == records[inventory + '.MET'], 'Metadata mismatch')
    if inventory == 'UPDATED':
        require(lines(sorted(directories)) == records['DIRS.LST'], 'Directory list mismatch')
        require(lines(directories[k] for k in sorted(directories)) == records['DIRS.MET'],
                'Directory metadata mismatch')
    return set(files), set(directories)


def check_pair(root):
    root = Path(root)
    require(not root.is_symlink() and re.fullmatch('[a-f0-9]{16}', root.name),
            'Select the build ID folder containing Install and Remove')
    records, script = read_side(root / 'Install', root.name)
    require(read_side(root / 'Remove', root.name) == (records, script), 'Mismatched pair')
    build = hashlib.sha256(records['ORIGINAL.SHA'] + records['UPDATED.SHA']).hexdigest()[:16]
    require(build == root.name, 'Build ID mismatch')
    old, _ = check_archive(root / 'Remove/APP.TAR', records, 'ORIGINAL')
    new, dirs = check_archive(root / 'Install/APP.TAR', records, 'UPDATED')
    parents = {str(d) for k in old for d in PurePosixPath(k).parents if str(d) != '.'}
    for key, expected in [('BOTH', old & new), ('OMIT', old - new),
                          ('PARENT', parents), ('TREE', dirs | (new - old))]:
        require(sorted(records[key + '.LST'].splitlines()) == sorted(s.encode() for s in expected),
                key + ' inventory mismatch')
    return build, len(old), len(new)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    args = parser.parse_args()
    try:
        identity, original, updated = check_pair(args.folder)
    except (OSError, ValueError, tarfile.TarError) as error:
        parser.exit(1, f'FAIL {error}\n')
    print(f'PASS {identity}, {original} originals, {updated} updated files. Integrity only.')
