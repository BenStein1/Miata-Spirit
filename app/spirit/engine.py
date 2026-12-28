"""Offline regional tile preparation and routing via Valhalla."""
import hashlib
import json
import math

import valhalla
from valhalla.midgard.utils import decode_polyline

VERSION = '3.9.3'
if valhalla.__version__ != VERSION:
    raise RuntimeError('Expected pyvalhalla ' + VERSION)


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def catalog(folder):
    return {str(p.relative_to(folder)): digest(p) for p in sorted(folder.rglob('*.gph'))}


def config(tiles):
    cfg = valhalla.get_config(tile_extract='', tile_dir=tiles, verbose=False)
    cfg['mjolnir'].update(max_cache_size=32*1024*1024, use_lru_mem_cache=True,
                          lru_mem_cache_hard_control=True, traffic_extract='', admin='', timezone='')
    return cfg


def actor(tiles):
    return valhalla.Actor(config(tiles))


def route(router, meta, req):
    """Translate displayed metre coordinates to the local Actor API and back."""
    lon, lat = meta['origin']
    north = math.radians(1) * 6371008.8
    east = north * math.cos(math.radians(lat))
    l, t, r, b = meta['bounds_m']

    def location(point):
        if (type(point) is not list or len(point) != 2 or
                any(type(v) not in (float, int) for v in point) or
                not l-10 <= point[0] <= r+10 or not t-10 <= point[1] <= b+10):
            raise ValueError('Pick a point inside the displayed map.')
        return {'lon': lon + point[0]/east, 'lat': lat - point[1]/north}

    if type(req) is not dict or type(req.get('shortest', False)) is not bool:
        raise ValueError('Invalid route request.')
    start, end = location(req.get('from')), location(req.get('to'))
    auto = {'include_hov2': False, 'include_hov3': False}
    trace = req.get('trace')
    last_edge = None
    if trace is not None:
        if type(trace) is not list or not 3 <= len(trace) <= 10 or trace[-1] != req['from']:
            raise ValueError('Wait for a fresh GPS trace.')
        match = router.trace_attributes({'costing':'auto', 'costing_options':{'auto':auto},
                    'shape_match':'map_snap', 'shape':list(map(location,trace)),
                    'trace_options':{'gps_accuracy':5,'search_radius':30}})
        fixes = match['matched_points']
        if len(fixes) != len(trace) or any(p['type']!='matched' or p.get('begin_route_discontinuity')
                    or p.get('end_route_discontinuity') for p in fixes):
            raise ValueError('GPS trace is ambiguous. Waiting for a clearer position.')
        start = {k:fixes[-1][k] for k in ('lon','lat')}
        recent = [match['edges'][p['edge_index']]['id'] for p in fixes[-3:]]
        last_edge = recent[-1]
        if 'planned' in req:
            if type(req['planned']) is not list or any(type(k) is not int for k in req['planned']):
                raise ValueError('Invalid road list.')
            # Valhalla edge IDs distinguish parallel roads even when both fit the GPS error.
            planned = set(req['planned'])
            if last_edge in planned:
                return {'match':'on-route','edge':last_edge,'fraction':fixes[-1]['distance_along_edge']}
            if any(k in planned for k in recent):
                return {'match':'uncertain'}
    opts = {'costing':'auto','costing_options':{'auto':dict(auto,shortest=req.get('shortest',False))}}
    trip = router.route({**opts,'locations':[start,end], 'units':'kilometers'})['trip']
    leg = trip['legs'][0]
    walk = router.trace_attributes({**opts,'shape_match':'edge_walk','encoded_polyline':leg['shape']})
    edges = [e['id'] for e in walk['edges']]
    if last_edge is not None and edges[0] != last_edge:
        raise ValueError('Route start is on another road. Waiting for a clearer position.')
    points = [[(x-lon)*east,(lat-y)*north] for x,y in decode_polyline(leg['shape'])]
    if len(points) < 2 or trip['summary']['length'] <= 0:
        raise ValueError('Choose two distinct points.')
    if any(not (l-10 <= x <= r+10 and t-10 <= y <= b+10) for x,y in points):
        raise ValueError('Route leaves the displayed map. Use a wider extract.')
    if any(math.dist(points[i],req[k]) > 110 for i,k in [(0,'from'),(-1,'to')]):
        raise ValueError('Choose points closer to a vehicle road.')
    steps, metres = [], 0
    for m in leg['maneuvers']:
        steps.append({'text':m['instruction'],'at':m['begin_shape_index'],'metres':metres})
        metres += round(1000*m['length'])
    summary = trip['summary']
    # Valhalla trims the first and last edges when the pins are between junctions.
    spans = [[round(e['length']*1000),e.get('source_percent_along',0),e.get('target_percent_along',1)]
             for e in walk['edges']]
    return {'points':points,'spans':spans,'planned':edges,'metres':round(summary['length']*1000),'seconds':summary['time'],'steps':steps}
