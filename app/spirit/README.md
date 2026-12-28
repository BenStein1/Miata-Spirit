# Miata Spirit

![Red ND roadster beside a bay at sunset](wallpaper.png)

A free community project for Mazda Connect. We’re building on [Trevelopment’s MZD-AIO 2.8.6](https://github.com/Trevelopment/MZD-AIO/tree/409c724ed860497b2a34f9367cb4a019287846ea) to keep the controls owners know, retire unwanted audio services and run navigation with offline OpenStreetMap data.

**Development source only.** No ready-to-install USB image is distributed here. The work so far targets one North American 74.00.324A application layout. A version number alone cannot establish that another unit has the same files, optional equipment, AIO choices or storage behavior.

## What works today

- The editor creates one audio list per compile, resets source order correctly and leaves current choices intact when compile history is empty. The settings panel reuses loaded code, bounds retries and cancels outstanding checks when closed.
- [The 800×480 ND wallpaper](wallpaper.png) is original AI-generated artwork. When the existing background option is selected, a saved user image takes priority. The [red keyboard stylesheet](keyboard.css) preserves the existing key layout and hit areas. It is supplied separately.
- [Audio cleanup](audio/README.md) removes three app registrations in memory and filters stale events. It refuses an unexpected shared plugin configuration. Native service changes require a separate device-specific integration.
- [Destination search](search/README.md) accepts partial streets and optional directions. [Regional routing](route.py) builds a local graph and asks [Valhalla](https://github.com/valhalla/valhalla) for directions and map matching. Both run offline. Map files, address indexes, the complete display and the vehicle-specific adapter are separate.
- [Pair verification](check_pair.py) reads the matching development Install and Remove folders without executing them. It checks contents, metadata and internal consistency. It cannot authenticate an author or predict vehicle compatibility.

## Try the community components

Run from the repository root on Linux with Python 3.11+, Node.js, a C++17 compiler and SQLite development headers. These checks need no car, downloaded maps or desktop installer.

```sh
node app/spirit/audio/events.test.js
python3 -IB test/spirit/registry_test.py
python3 -IB test/spirit/check_pair_test.py
python3 -IB app/spirit/search/test_search.py
```

To check an existing development pair, run `python3 -IB app/spirit/check_pair.py PATH_TO_BUILD_ID_FOLDER`. It expects this project’s paired manifest format on clean media.

## Offline routing

Install `pyvalhalla==3.9.3` in a Python environment with the Valhalla tile builder. Supply a local, padded road extract of at most 64 MiB and a matching administrative database built with Valhalla’s `valhalla_build_admins`. Include country and state boundaries so the graph has driving-side information. Keep personal map data outside the checkout. The regional tool hashes both inputs, publishes completed tiles together and verifies them on reuse. Its 32 MiB tile cache is only one part of process memory.

```sh
python3 -B app/spirit/route.py ROADS.osm.pbf admin.sqlite spirit-cache \
  --start 33.3685311 -111.9680032 --end 33.4166866 -111.9781478 --shortest
python3 -B test/spirit/route_test.py ROADS.osm.pbf admin.sqlite
```

The optional test uses westbound I-10 approaching Baseline Road and northbound SR 143 in Arizona. The reference road crop spans west −112.052, south 33.333, east −111.933 and north 33.454. It comes from the [Geofabrik Arizona extract](https://download.geofabrik.de/north-america/us/arizona.html) dated 2026-12-19. All 967 referenced restriction members were present. Two source relations had incomplete roles. The test pins the road checksum for exact distance checks. On the reference graph, default routing takes exit 154B, shortest takes 154A and a synthetic mainline trace after missing 154A reroutes via 154B. [ADOT documented the two entrances](https://content.govdelivery.com/accounts/AZDOT/bulletins/3bb86f4). Data and road conditions can change. No personal tracks are included.

## Validation limits

A separate ARM VM test used simulated GPS and audio, disposable FAT32 media and writable test storage. It restored all 200 original application files and metadata after a simulated navigation failure. The VM supplied USB dispatch. This does not establish physical startup, recovery on a real filesystem, GPS quality, memory under sustained use or compatibility with another vehicle. The parts of that test requiring vehicle files stay outside this distribution.

## Credits

MZD-AIO by Trevor G. Martin and contributors. GPL v3, see the repository license. Valhalla is a separately installed MIT-licensed dependency. Map data and public road examples © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL 1.0. No Mazda firmware, navigation cards, proprietary artwork or third-party game assets are included in the community changes. Independent community project.
