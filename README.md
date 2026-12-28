# Miata Spirit

[![Miata Spirit sunset with a red ND roadster](app/spirit/wallpaper.png)](app/spirit/README.md)

Free community development for Mazda Connect. [Features, tests, credits and limitations](app/spirit/README.md) · [800×480 wallpaper](app/spirit/wallpaper.png) · [Audio changes](app/spirit/audio/README.md) · [Address search](app/spirit/search/README.md)

**Source preview for developers. No USB release.** The editor and panel fixes apply to Trevelopment’s MZD-AIO 2.8.6. The optional audio registry, keyboard and offline Valhalla tools can be tested separately. Integration of these components on individual cars is still under development. This repository contains the changes and their tests. Vehicle files, personal themes, prebuilt installers, map data and firmware are excluded.

## Try the AIO changes

Use a clean checkout of the [upstream fork](https://github.com/BenStein1/MZD-AIO-upstream/tree/409c724ed860497b2a34f9367cb4a019287846ea) and run these commands from the Miata Spirit root. They apply the reviewed [source patch](AIO.patch) to a new local directory and run the editor tests. They do not run Electron or any installer.

```sh
git clone --no-checkout https://github.com/BenStein1/MZD-AIO-upstream.git ../aio-spirit
git -C ../aio-spirit checkout --detach 409c724ed860497b2a34f9367cb4a019287846ea
git -C ../aio-spirit apply --check "$PWD/AIO.patch" &&
git -C ../aio-spirit apply "$PWD/AIO.patch" &&
cp -R app/spirit ../aio-spirit/app/ &&
mkdir -p ../aio-spirit/test &&
cp -R test/spirit ../aio-spirit/test/ &&
node ../aio-spirit/test/spirit/editor.test.js &&
node ../aio-spirit/test/spirit/lifetime.test.js
```

The existing background option uses the included artwork when no user image is saved. Choosing another image keeps that image local. The original background option remains opt-in. The patch also fixes repeated audio-order compilation, source reset, empty compile history, duplicate panel loading and outstanding availability checks.

The [independent tests](app/spirit/README.md#try-the-community-components) work without an AIO checkout. This is an independent community project. Credit to [Trevelopment and MZD-AIO contributors](https://github.com/Trevelopment/MZD-AIO). Code is distributed under the [GNU GPL v3](LICENSE). Map examples © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL 1.0.
