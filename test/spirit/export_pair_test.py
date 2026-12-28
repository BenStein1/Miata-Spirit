"""Desktop publication tests using only synthetic pair fixtures."""
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_pair_test
import export_pair as exporter


class ExportTest(unittest.TestCase):
    def setUp(self):
        check_pair_test.PairTest.setUp(self)
        self.parent = self.root.parent / 'desktop'
        self.parent.mkdir()
        self.target = self.parent / self.root.name

    def run_cli(self, expected):
        return subprocess.run([sys.executable, '-IB', exporter.__file__, self.root,
                               self.parent, '--expect', expected], capture_output=True, text=True)

    def test_publish_and_repeat(self):
        before = exporter.snapshot(self.root)
        report = self.run_cli(self.root.name)
        self.assertEqual(report.returncode, 0, report.stderr)
        self.assertEqual(json.loads(report.stdout), dict(folder=str(self.target),
                         build=self.root.name, original=1, updated=1))
        self.assertEqual(exporter.snapshot(self.target), before)
        self.assertEqual(exporter.snapshot(self.root), before)
        inode = self.target.stat().st_ino
        self.assertEqual(self.run_cli(self.root.name).stdout, report.stdout)
        self.assertEqual(self.target.stat().st_ino, inode)
        self.assertEqual(list(self.parent.iterdir()), [self.target])

    def test_invalid_sources_and_wrong_id(self):
        report = self.run_cli('wrong')
        self.assertNotEqual(report.returncode, 0)
        self.assertEqual(report.stdout, '')
        self.assertIn('Unexpected build ID', report.stderr)
        extra = self.root / 'extra'
        extra.touch()
        with self.assertRaises(ValueError):
            exporter.export_pair(self.root, self.parent)
        extra.unlink()
        (self.install / 'UPDATED.MET').write_text('changed')
        with self.assertRaisesRegex(ValueError, 'FILES.SHA'):
            exporter.export_pair(self.root, self.parent)
        self.assertFalse(any(self.parent.iterdir()))

    def test_compiler_scratch_folders(self):
        scratch = self.parent / '_copy_to_usb' / 'nested'
        scratch.mkdir(parents=True)
        for src, dst in ((self.root, scratch), (scratch, self.parent)):
            with self.assertRaisesRegex(ValueError, 'regular AIO output'):
                exporter.export_pair(src, dst)
        self.assertFalse(any(scratch.iterdir()))

    def test_overlap(self):
        for parent in (self.root, self.root.parent, self.install):
            with self.subTest(parent=parent), self.assertRaises(ValueError):
                exporter.export_pair(self.root, parent)

    @unittest.skipIf(os.name == 'nt', 'Requires POSIX links and FIFOs')
    def test_links_and_special_files(self):
        link = self.root.parent / 'alias'
        link.symlink_to(self.root.parent, target_is_directory=True)
        for source, parent in ((link / self.root.name, self.parent), (self.root, link / 'desktop')):
            with self.assertRaises(ValueError):
                exporter.export_pair(source, parent)
        self.target.symlink_to(self.root, target_is_directory=True)
        with self.assertRaises(ValueError):
            exporter.export_pair(self.root, self.parent)
        self.target.unlink()
        path = self.install / 'BOTH.LST'
        path.unlink()
        path.symlink_to(self.remove / path.name)
        with self.assertRaises(ValueError):
            exporter.export_pair(self.root, self.parent)
        path.unlink()
        os.mkfifo(path)
        with self.assertRaises(ValueError):
            exporter.export_pair(self.root, self.parent)
        self.assertFalse(any(self.parent.iterdir()))

    def test_conflicting_scripts(self):
        exporter.export_pair(self.root, self.parent)
        for side in ('Install', 'Remove'):
            with (self.target / side / 'tweaks.sh').open('ab') as stream:
                stream.write(b'# changed\n')
        previous = exporter.snapshot(self.target)
        with self.assertRaisesRegex(ValueError, 'Existing output differs'):
            exporter.export_pair(self.root, self.parent)
        self.assertEqual(exporter.snapshot(self.target), previous)

    def test_staged_corruption_and_cleanup(self):
        snapshot = exporter.snapshot
        def corrupt(path):
            if path != self.root:
                (path / 'Install/APP.TAR').write_bytes(b'broken')
            return snapshot(path)
        with patch.object(exporter, 'snapshot', side_effect=corrupt), self.assertRaises(ValueError):
            exporter.export_pair(self.root, self.parent)
        self.assertFalse(any(self.parent.iterdir()))

    def test_no_clobber_on_race(self):
        publish = exporter.publish
        def collide(staged, target):
            target.mkdir()
            publish(staged, target)
        with patch.object(exporter, 'publish', side_effect=collide), self.assertRaises(OSError):
            exporter.export_pair(self.root, self.parent)
        self.assertEqual(list(self.parent.iterdir()), [self.target])
        self.assertFalse(any(self.target.iterdir()))


if __name__ == '__main__':
    unittest.main()
