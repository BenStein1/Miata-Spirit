"""Synthetic desktop fixtures. No deployment scripts are executed."""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import sys
import tarfile
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'app/spirit'))
from check_pair import check_pair


def index(folder):
    hashes = ''.join(f'{sha256(path.read_bytes()).hexdigest()}  {path.name}\n'
                     for path in sorted(folder.iterdir())
                     if path.name not in ('FILES.SHA', 'tweaks.sh')).encode()
    (folder / 'FILES.SHA').write_bytes(hashes)
    (folder / 'tweaks.sh').write_text(
        f'action={folder.name}\n# {folder.parent.name} {sha256(hashes).hexdigest()}\n')


def payload(folder, data, name='app/menu', mode=0o644, kind=tarfile.REGTYPE, count=1):
    with tarfile.open(folder / 'APP.TAR', 'w', format=tarfile.USTAR_FORMAT) as archive:
        entry = tarfile.TarInfo(name)
        entry.size, entry.mode, entry.type = len(data), mode, kind
        for _ in range(count):
            archive.addfile(entry, BytesIO(data))
    index(folder)


class PairTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        files = dict.fromkeys(['DIRS.LST', 'DIRS.MET', 'TREE.LST', 'OMIT.LST'], b'')
        files['BOTH.LST'] = b'app/menu\n'
        files['PARENT.LST'] = b'app\n'
        for key, data in [('ORIGINAL', b'old'), ('UPDATED', b'new')]:
            files[key + '.SHA'] = f'{sha256(data).hexdigest()}  app/menu\n'.encode()
            files[key + '.LST'] = b'app/menu\n'
            files[key + '.MET'] = b'app/menu 0:0:644:3:1\n'
        build = sha256(files['ORIGINAL.SHA'] + files['UPDATED.SHA']).hexdigest()[:16]
        self.root = Path(temp.name) / build
        self.install, self.remove = self.root / 'Install', self.root / 'Remove'
        for folder, data in [(self.install, b'new'), (self.remove, b'old')]:
            folder.mkdir(parents=True)
            for name, content in files.items():
                (folder / name).write_bytes(content)
            payload(folder, data)

    def test_pair(self):
        self.assertEqual(check_pair(self.root), (self.root.name, 1, 1))

    def test_stale_index_and_mismatched_manifests(self):
        (self.remove / 'BOTH.LST').write_bytes(b'')
        with self.assertRaisesRegex(ValueError, 'FILES.SHA'):
            check_pair(self.root)
        index(self.remove)
        with self.assertRaisesRegex(ValueError, 'Mismatched pair'):
            check_pair(self.root)

    def test_build_id(self):
        renamed = self.root.rename(self.root.with_name('0' * 16))
        for folder in renamed.iterdir():
            index(folder)
        with self.assertRaisesRegex(ValueError, 'Build ID mismatch'):
            check_pair(renamed)

    def test_swapped_payloads(self):
        for folder, data, correct in [(self.install, b'old', b'new'), (self.remove, b'new', b'old')]:
            payload(folder, data)
            with self.assertRaisesRegex(ValueError, 'Payload digest'):
                check_pair(self.root)
            payload(folder, correct)

    def test_invalid_archive(self):
        for options, reason in [({'name': '../menu'}, 'Unsafe'), ({'count': 2}, 'duplicate'),
                                ({'mode': 0o755}, 'Metadata'), ({'kind': tarfile.SYMTYPE}, 'type')]:
            with self.subTest(options=options):
                payload(self.install, b'new', **options)
                with self.assertRaisesRegex(ValueError, reason):
                    check_pair(self.root)

    def test_script_references(self):
        (self.install / 'tweaks.sh').write_bytes((self.remove / 'tweaks.sh').read_bytes())
        with self.assertRaisesRegex(ValueError, 'Script reference'):
            check_pair(self.root)

    def test_control_symlink(self):
        path = self.install / 'BOTH.LST'
        path.unlink()
        path.symlink_to(self.remove / path.name)
        with self.assertRaisesRegex(ValueError, 'regular files'):
            check_pair(self.root)


if __name__ == '__main__':
    unittest.main()
