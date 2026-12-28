"""Exercise the audio migration on synthetic XML in memory."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'app/spirit/audio'))
import registry


def fixture():
    rows = ['<Test>', '<Config uiaid="90" name="Camera"/>']
    docs = {}
    for app, num, label in [('aharadio', '30', 'AHA'), ('stitcher', '29', 'Stitcher'),
                            ('pandora', '10', 'Pandora')]:
        rows.extend([f'<!-- Load {label} Library -->', f'<Config uiaid="{num}" name="{app}"/>'])
        docs[registry.VOICE[app]] = (
            f'<Test><Plugin_Name value="{app.upper()}"/><Plugin_Enabled value="True"/></Test>').encode()
    rows.extend(['<Config uiaid="91" name="XM"/>', '</Test>'])
    docs[registry.MMUI] = '\n'.join(rows).encode()
    docs[registry.PLUGINS] = b'''<Node key="offboard">
<Node key="Aha" value="/jci/lib/libjciahaservice.so"/>
<Node key="Stitcher" value="/jci/lib/libjcistitcherservice.so"/>
</Node>'''
    for name in ('pandora', 'stitcher'):
        tag = name.upper()+'_CONFIGURATION'
        docs['jci/irs/'+name+'_config.xml'] = f'<{tag}><Radio_Enabled value="1"/></{tag}>'.encode()
    return docs


class Migration(unittest.TestCase):
    def test_only_selected_applications(self):
        original = fixture()
        delta = registry.changes(original)
        self.assertEqual(original, fixture())
        self.assertEqual(delta.keys(), registry.INPUTS)
        self.assertEqual(registry.registrations(delta[registry.MMUI]), {'Camera':'90', 'XM':'91'})
        self.assertEqual(delta[registry.PLUGINS], b'<Node key="offboard">\n</Node>')
        for path in registry.VOICE.values():
            self.assertIn(b'Plugin_Enabled value="False"', delta[path])
        for path in registry.RADIO:
            self.assertIn(b'Radio_Enabled value="0"', delta[path])
        with self.assertRaises(ValueError):
            registry.changes(delta)

    def test_reject_additional_clients_or_changed_ids(self):
        for path, before, after in [
                (registry.PLUGINS, b'</Node>', b'<Node key="Radio"/>\n</Node>'),
                (registry.MMUI, b'uiaid="30"', b'uiaid="88"'),
                (registry.MMUI, b'uiaid="91"', b'uiaid="90"'),
                (registry.VOICE['pandora'], b'PANDORA', b'OTHER')]:
            original = fixture()
            self.assertIn(before, original[path])
            original[path] = original[path].replace(before, after)
            with self.assertRaises(ValueError):
                registry.changes(original)


if __name__ == '__main__':
    unittest.main()
