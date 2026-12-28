# KandaiCMU

![Red ND roadster beside a bay at sunset](wallpaper.png)

KandaiCMU is an independent community project for Mazda Connect. It has no affiliation with Mazda. We’re building on [Trevelopment’s MZD-AIO 2.8.6](https://github.com/Trevelopment/MZD-AIO/tree/409c724ed860497b2a34f9367cb4a019287846ea) to keep the controls owners know, retire unwanted audio services and run navigation with offline OpenStreetMap data.

## Build the desktop editor

On Linux, keep the original MZD-AIO-TI 2.8.6 installed. From the KandaiCMU repository root, use Python 3.11 or newer and Git.

```sh
python3 -IB build_desktop.py
./local/desktop/KandaiCMU
```

The builder checks the installed archive in `/opt/MZD-AIO-TI`, applies the changes to a local copy and reads back every changed member. Pass `--base PATH` for a different location of the same Linux build. Use `--output PATH` to choose a fresh destination. The app shares runtime libraries and stock backgrounds with the original installation. It disables stock automatic updates and crash uploads.

KandaiCMU keeps its settings separate from the original AIO editor. If you used the previous community build, KandaiCMU can reuse that profile in place. New compilations use a KandaiCMU folder under the same output location. Earlier exports stay where they are.

### Which button to use

- **Start Compilation** uses AIO’s theme picker, selected tweaks and USB compiler. It rebuilds `KandaiCMU/_copy_to_usb` under Desktop by default. Keep your only copies of themes and exports outside that scratch folder. Bundled and custom themes can be selected without downloading the color pack. Some color schemes still require the original assets.
- **Export navigation + fixes** verifies and copies an existing matched development package to a new folder on the computer. Select the build ID folder containing both `Install` and `Remove`, then choose a separate destination. Build the desktop with `--pair PATH_TO_BUILD_ID_FOLDER` to remember a trusted local source. That setting records its absolute path. Keep the generated desktop private.

The navigation package assumes existing authorized root and a working AIO USB handoff. It contains a fixed set of application changes against an already configured system. It does not incorporate new checkbox selections. Keep the two outputs separate. Combining them could replace an entry script or change files required for rollback. Map data goes on a separate SD card.

**Vehicle validation is still open.** The development pair targets one North American 74.00.324A application layout. The public project provides the exporter and components. It excludes the donor’s vehicle files and paired recovery data. A version number alone cannot establish that another unit has the same files, optional equipment, AIO choices or storage behavior.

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
python3 -IB test/spirit/export_pair_test.py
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
