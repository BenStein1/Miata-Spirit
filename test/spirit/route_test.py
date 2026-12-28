"""Offline I-10 to SR 143 regression. Supply a local road PBF and admin.sqlite."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

APP = Path(__file__).resolve().parents[2] / 'app/spirit'
sys.path.insert(0, str(APP))
import engine
import route

# Public road geometry, © OpenStreetMap contributors, ODbL 1.0.
# https://www.openstreetmap.org/copyright
START = (33.3685311, -111.9680032)
END = (33.4166866, -111.9781478)
# Synthetic positions along the mainline past the first collector entrance.
TRACE = [(33.3788863, -111.9678056), (33.3791044, -111.9677987),
         (33.3793225, -111.9677918), (33.3795406, -111.9677849),
         (33.3797587, -111.9677781), (33.3799768, -111.9677712)]
REFERENCE = '5611fe876fa4f509703908c6b321bbc56748622b3e229d0cde3b3a9a24fee30b'


def exercise(source, admin, cache):
    cmd = [sys.executable, '-B', APP/'route.py', source, admin, cache,
           '--start', *map(str, START), '--end', *map(str, END)]
    run = subprocess.run(cmd, capture_output=True, text=True, timeout=320)
    assert run.returncode == 0, run.stderr[-1000:]
    default = json.loads(run.stdout)
    assert '154B' in default['steps'][1]['text'] and 'OpenStreetMap' in default['attribution']
    tiles = route.graph(source, admin, cache)
    router = engine.actor(tiles)
    view, xy = route.local_view(START, END)
    req = {'from': xy(START), 'to': xy(END), 'shortest': True}
    plan = engine.route(router, view, req)
    assert '154A' in plan['steps'][1]['text']
    fixes = list(map(xy, TRACE))
    req.update({'trace': fixes, 'from': fixes[-1], 'planned': plan['planned']})
    missed = engine.route(router, view, req)
    assert '154B' in missed['steps'][1]['text']
    assert missed['planned'][0] not in plan['planned']
    matched = router.trace_attributes({'costing': 'auto', 'shape_match': 'map_snap',
                                       'shape': [{'lat': a, 'lon': b} for a, b in TRACE]})
    assert matched['edges'] and all(e['drive_on_right'] for e in matched['edges'])
    assert matched['admins'] and all(a['country_code'] == 'US' and a['state_code'] == 'AZ'
                                     for a in matched['admins'])
    if engine.digest(source) == REFERENCE:
        assert (default['metres'], plan['metres'], missed['metres']) == (5837, 5829, 4563)
    print('PASS Arizona, right-hand traffic, normal 154B, shortest 154A, missed to 154B',
          default['metres'], plan['metres'], missed['metres'])
    del router
    with next(tiles.rglob('*.gph')).open('ab') as stream:
        stream.write(b'corrupt')
    try:
        route.graph(source, admin, cache)
    except ValueError as err:
        assert 'Damaged graph' in str(err)
    else:
        raise AssertionError('Changed tile accepted')
    print('PASS damaged temporary tile refused')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('admin', type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        exercise(args.source.resolve(), args.admin.resolve(), Path(tmp))
