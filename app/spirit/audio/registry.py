"""In-memory retirement of three audio registrations in a supported v74 layout.

Callers provide their own XML bytes and retain the originals for undo.
Validate the complete file set before applying any returned changes.
"""
import re
import xml.etree.ElementTree as ET

IDS = {'aharadio': '30', 'pandora': '10', 'stitcher': '29'}
APPS = tuple(IDS)
MMUI = 'jci/mmui/mmui_config.xml'
VOICE = {app: 'jci/vui/plugins/vui_plugin_'+app+'.xml' for app in APPS}
RADIO = {'jci/irs/'+app+'_config.xml' for app in ('pandora', 'stitcher')}
PLUGINS = 'jci/settings/configurations/cpp_offboard-system.xml'
INPUTS = {MMUI, *VOICE.values(), *RADIO, PLUGINS}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def disabled(data, tag, before, after):
    # Restrict the edit to a single switch, retaining the input encoding and whitespace.
    doc = ET.fromstring(data)
    switches = doc.findall(tag)
    require(len(switches) == 1 and switches[0].get('value') == before, 'Unexpected '+tag)
    pattern = rb'(<'+tag.encode()+rb'\s+value=")'+before.encode()+rb'(")'
    result, count = re.subn(pattern, lambda m: m[1]+after.encode()+m[2], data)
    require(count == 1 and ET.fromstring(result).find(tag).get('value') == after, 'Failed '+tag)
    return result


def registrations(data):
    entries = ET.fromstring(data).findall('Config')
    names = [n.get('name') for n in entries]
    ids = [n.get('uiaid') for n in entries]
    require(all(names) and all(ids) and len(entries) == len(set(names)) == len(set(ids)),
            'Ambiguous application registration')
    return dict(zip(names, ids))


def changes(original):
    """Return only the seven changed documents. Reject mixed or unknown layouts."""
    require(INPUTS <= original.keys(), 'Incomplete audio configuration')
    plugins = ET.fromstring(original[PLUGINS])
    expected = {'Aha': '/jci/lib/libjciahaservice.so', 'Stitcher': '/jci/lib/libjcistitcherservice.so'}
    require(plugins.tag == 'Node' and plugins.get('key') == 'offboard' and len(plugins) == 2
            and all(n.tag == 'Node' and not len(n) for n in plugins)
            and {n.get('key'): n.get('value') for n in plugins} == expected,
            'Unexpected offboard plugin set')
    kept = b''.join(line for line in original[PLUGINS].splitlines(True)
                    if not line.lstrip().startswith((b'<Node key="Stitcher"', b'<Node key="Aha"')))
    empty = ET.fromstring(kept)
    require(empty.tag == plugins.tag and empty.attrib == plugins.attrib and not len(empty),
            'Unexpected offboard layout')
    result = {PLUGINS: kept}

    doc = original[MMUI]
    remaining = registrations(doc)
    for app, number in IDS.items():
        require(remaining.pop(app, None) == number, 'Changed application ID')
        key = f'<Config uiaid="{number}" name="{app}"'.encode()
        lines = doc.splitlines(True)
        matches = [i for i, line in enumerate(lines) if line.lstrip().startswith(key)]
        require(len(matches) == 1, 'Unexpected application layout')
        index = matches[0]
        label = 'AHA' if app == 'aharadio' else app.capitalize()
        require(index > 0 and lines[index-1].strip() == f'<!-- Load {label} Library -->'.encode()
                and re.fullmatch(rb'\s*<Config [^<>]*/>\s*', lines[index]), 'Changed application block')
        doc = b''.join(lines[:index-1]+lines[index+1:])
        path = VOICE[app]
        names = ET.fromstring(original[path]).findall('Plugin_Name')
        require(len(names) == 1 and names[0].get('value') == app.upper(), 'Unexpected voice plugin')
        result[path] = disabled(original[path], 'Plugin_Enabled', 'True', 'False')
    require(registrations(doc) == remaining, 'Other application IDs changed')
    result[MMUI] = doc
    for path in RADIO:
        name = path.rsplit('/', 1)[1].split('_')[0]
        require(ET.fromstring(original[path]).tag == name.upper()+'_CONFIGURATION', 'Unexpected radio')
        result[path] = disabled(original[path], 'Radio_Enabled', '1', '0')
    return result
