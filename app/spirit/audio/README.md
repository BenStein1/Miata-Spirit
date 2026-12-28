# Audio cleanup

`registry.changes(original)` accepts an in-memory mapping of application paths to XML bytes. It returns seven replacement documents for an explicitly matched layout. The changes remove Aha, Pandora and Stitcher application entries and the shared Aha and Stitcher plugin registrations. They turn off corresponding voice and internet radio switches. The input remains untouched. A third plugin, changed IDs, ambiguous entries, swapped voice plugins or missing files stop the migration.

Run `python3 -IB test/spirit/registry_test.py` on the invented fixture. No system files are needed. This module has no installer or service manager. It cannot by itself retire native processes on a car.

## Event filter

Run `node app/spirit/audio/events.test.js` from the repository root. The test uses synthetic messages and Node’s built-in modules.

The host can load `events.js` as a script exposing `SpiritAudio` or import it with CommonJS.

- Call `filterEvent(event)` before application dispatch. Skip a null result. Dispatch the returned event, which may have a shorter focus stack. Aha, Pandora and Stitcher are removed by exact application ID. Other apps keep their original order, including camera and warnings.
- Call `filterMetadata(message)` before accepting a Now Playing source change. For a list update, pass the known active source as the second argument in case the update omits it. Use the returned payload and ignore null results.

A label mentioning a service in another app has no effect. The filter is a standalone component. It makes no changes to installed services, linked libraries, saved audio preferences or device files. Tests cover message handling only. They do not establish that a native process has stopped or that memory usage has changed.
