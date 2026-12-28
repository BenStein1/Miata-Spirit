"""Prepare a local Valhalla graph and show directions with no network service."""
import argparse
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile

import valhalla
import engine


def graph(source, admin, cache):
    if not source.is_file() or source.suffix.lower() != '.pbf' or not 0 < source.stat().st_size <= 64*1024*1024:
        raise ValueError('Choose a local road PBF of at most 64 MiB')
    if not admin.is_file() or not admin.stat().st_size:
        raise ValueError('Supply a Valhalla admin database covering this region')
    key = f'{engine.VERSION}-{engine.digest(source)}-{engine.digest(admin)}'
    dest = cache / key
    if dest.is_symlink():
        raise ValueError('Linked graph directory')
    if not dest.exists():
        cache.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=cache) as tmp:
            staging = Path(tmp) / 'graph'
            tiles = staging / 'tiles'
            tiles.mkdir(parents=True)
            cfg = {'mjolnir': {'tile_dir': str(tiles), 'tile_extract': '', 'admin': str(admin),
                                'data_processing': {'use_admin_db': True}}}
            tool = Path(valhalla.__file__).parent / 'bin/valhalla_build_tiles'
            subprocess.run([tool, '-j', '2', '-i', json.dumps(cfg), source],
                           stdout=sys.stderr, cwd=tmp, check=True, timeout=300)
            hashes = engine.catalog(tiles)
            if not hashes or key != f'{engine.VERSION}-{engine.digest(source)}-{engine.digest(admin)}':
                raise ValueError('Empty graph or changed input')
            (staging / 'tiles.json').write_text(json.dumps(hashes, sort_keys=True))
            staging.rename(dest)
    if any(p.is_symlink() or not (p.is_file() or p.is_dir()) for p in dest.rglob('*')):
        raise ValueError('Unexpected file in graph')
    expected = json.loads((dest / 'tiles.json').read_bytes())
    if not expected or expected != engine.catalog(dest / 'tiles'):
        raise ValueError('Damaged graph. Use a fresh cache folder.')
    return dest / 'tiles'


def local_view(start, end):
    """Project a regional trip into the same east/south metre axes as the display."""
    if any(not (-89 <= lat <= 89 and -180 <= lon <= 180) for lat, lon in (start, end)):
        raise ValueError('Invalid latitude or longitude')
    lat, lon = [(a+b)/2 for a, b in zip(start, end)]
    scale = math.radians(1) * 6371008.8
    def point(place):
        return [(place[1]-lon)*scale*math.cos(math.radians(lat)), (lat-place[0])*scale]
    return {'origin': [lon, lat], 'bounds_m': [-100000, -100000, 100000, 100000]}, point


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('roads', 'admin', 'cache'):
        parser.add_argument(name, type=Path)
    for name in ('--start', '--end'):
        parser.add_argument(name, nargs=2, type=float, required=True, metavar=('LAT', 'LON'))
    parser.add_argument('--shortest', action='store_true')
    args = parser.parse_args()
    try:
        meta, point = local_view(args.start, args.end)
        tiles = graph(args.roads.resolve(), args.admin.resolve(), args.cache.resolve())
        result = engine.route(engine.actor(tiles), meta,
                              {'from': point(args.start), 'to': point(args.end), 'shortest': args.shortest})
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError, valhalla.ValhallaError) as exc:
        parser.error(str(exc))
    print(json.dumps({'attribution': '© OpenStreetMap contributors https://www.openstreetmap.org/copyright',
                      'metres': result['metres'], 'seconds': result['seconds'],
                      'steps': [{'metres': s['metres'], 'text': s['text']} for s in result['steps']]},
                     indent=2, ensure_ascii=False))


if __name__ == '__main__':
    main()
