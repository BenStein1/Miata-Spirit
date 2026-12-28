"""Publish one verified Install/Remove pair to a local desktop folder."""
import argparse
import ctypes
import json
import os
from pathlib import Path
import shutil
import sys
import tarfile
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_pair import check_pair, digest, require


def directory(path):
    path = Path(path).absolute()
    require(all(part.casefold() != '_copy_to_usb' for part in path.parts),
            'Keep both folders outside regular AIO output')
    require(path.is_dir() and path.resolve(strict=True) == path,
            'Select an existing directory without links or parent traversal')
    return path


def snapshot(root):
    directory(root)
    require({p.name for p in root.iterdir()} == {'Install', 'Remove'},
            'Only Install and Remove are allowed in the build folder')
    info = check_pair(root)
    # The build ID covers the payload inventories. Compare every byte of both
    # scripts and all control files as well, including on a repeat export.
    hashes = {}
    for side in ('Install', 'Remove'):
        for path in (root / side).iterdir():
            require(path.is_file() and not path.is_symlink(), 'Expected regular files')
            with path.open('rb') as stream:
                hashes[side, path.name] = digest(stream)
    require(len(hashes) == 30, 'Unexpected media file count')
    return info, hashes


def publish(staged, target):
    # Plain POSIX rename can overwrite an empty folder created during copying.
    if os.name == 'nt':
        os.rename(staged, target)
        return
    libc = ctypes.CDLL(None, use_errno=True)
    src, dst = os.fsencode(staged), os.fsencode(target)
    if hasattr(libc, 'renameat2'):
        rc = libc.renameat2(-100, src, -100, dst, 1)  # AT_FDCWD, RENAME_NOREPLACE
    elif hasattr(libc, 'renamex_np'):
        rc = libc.renamex_np(src, dst, 4)  # macOS RENAME_EXCL
    else:
        raise ValueError('Atomic no-replace rename is unavailable')
    if rc:
        error = ctypes.get_errno()
        raise OSError(error, os.strerror(error), target)


def export_pair(source, parent, expect=None):
    source, parent = directory(source), directory(parent)
    require(source != parent and source not in parent.parents and parent not in source.parents,
            'Select separate source and output folders')
    require(expect is None or source.name == expect, 'Unexpected build ID')
    reference = snapshot(source)
    (build, original, updated), _ = reference
    target = parent / build
    if os.path.lexists(target):
        require(snapshot(target) == reference, 'Existing output differs from source')
    else:
        with TemporaryDirectory(prefix='.pair-', dir=parent) as work:
            staged = Path(work) / build
            shutil.copytree(source, staged, symlinks=True)
            require(snapshot(staged) == reference, 'Staged output differs from source')
            publish(staged, target)
    return dict(folder=str(target), build=build, original=original, updated=updated)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('parent', type=Path)
    parser.add_argument('--expect', metavar='BUILD')
    args = parser.parse_args()
    try:
        print(json.dumps(export_pair(args.source, args.parent, args.expect)))
    except (OSError, ValueError, tarfile.TarError, shutil.Error) as error:
        parser.exit(1, f'Export failed: {str(error).splitlines()[0][:240]}\n')
