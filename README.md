# KandaiCMU

[![KandaiCMU sunset with a red ND roadster](app/spirit/wallpaper.png)](app/spirit/README.md)

Independent software for Mazda Connect. This project has no affiliation with Mazda. [Features, tests, credits and limitations](app/spirit/README.md) · [800×480 wallpaper](app/spirit/wallpaper.png) · [Audio changes](app/spirit/audio/README.md) · [Address search](app/spirit/search/README.md)

## Run the AIO desktop

KandaiCMU uses the original MZD-AIO 2.8.6 theme picker, tweak list and USB compiler. Build a separate Linux desktop using your installed MZD-AIO-TI 2.8.6, Git and Python 3.11 or newer. From this checkout run

```sh
python3 -IB build_desktop.py
./local/desktop/KandaiCMU
```

**Start Compilation** builds the selected AIO tweaks in `Desktop/KandaiCMU/_copy_to_usb` by default. The original editor and its preferences stay in place.

**Export navigation + fixes** checks and copies both halves of an existing matched VM build. It assumes an already authorized rooted system with a working AIO handoff. The public checkout contains no vehicle-specific Install or Remove payload. The export stays separate from ordinary compilation to preserve the original files needed for recovery. Physical installation and recovery remain unverified. [Build options and USB workflow](app/spirit/README.md#build-the-desktop-editor).

## Test the source patch separately

Use a clean checkout of the [upstream fork](https://github.com/BenStein1/MZD-AIO-upstream/tree/409c724ed860497b2a34f9367cb4a019287846ea) and run these commands from the KandaiCMU root. They apply the reviewed [source patch](AIO.patch) to a new local directory and run the editor tests. They do not run Electron or any installer.

```sh
git clone --no-checkout https://github.com/BenStein1/MZD-AIO-upstream.git ../aio-spirit
git -C ../aio-spirit checkout --detach 409c724ed860497b2a34f9367cb4a019287846ea
git -C ../aio-spirit apply --check "$PWD/AIO.patch" &&
git -C ../aio-spirit apply "$PWD/AIO.patch" &&
cp -R app/spirit ../aio-spirit/app/ &&
mkdir -p ../aio-spirit/test &&
cp -R test/spirit ../aio-spirit/test/ &&
node ../aio-spirit/test/spirit/editor.test.js &&
node ../aio-spirit/test/spirit/lifetime.test.js &&
node ../aio-spirit/test/spirit/preview.test.js &&
node ../aio-spirit/test/spirit/compiler.test.js &&
node ../aio-spirit/test/spirit/navigation.test.js
```

The existing background option uses the included artwork when no user image is saved. Choosing another image keeps that image local. The original background option remains opt-in. The patch also fixes repeated audio-order compilation, source reset, empty compile history, duplicate panel loading and outstanding availability checks.

The [independent tests](app/spirit/README.md#try-the-community-components) work without an AIO checkout. This is an independent community project. Credit to [Trevelopment and MZD-AIO contributors](https://github.com/Trevelopment/MZD-AIO). Code is distributed under the [GNU GPL v3](LICENSE). Map examples © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL 1.0.
