// ES5 so the same filter works in a script tag and in the desktop tests.
var SpiritAudio = (function () {
  'use strict'

  function retired (id) {
    return typeof id === 'string' && /^(aha|aharadio|pandora|stitcher)$/i.test(id)
  }

  // A late focus message can name several apps, including warnings and camera.
  // Keep the original event and list intact for other subscribers.
  function filterEvent (event) {
    if (!event) return null
    if (event.msgType === 'focusStack' && Array.isArray(event.appIdList)) {
      var items = event.appIdList
      var kept = null
      for (var i = 0; i < items.length; ++i) {
        if (items[i] && retired(items[i].id)) {
          if (!kept) kept = items.slice(0, i)
        } else if (kept) kept.push(items[i])
      }
      if (!kept) return event
      if (!kept.length) return null
      var copy = {}
      Object.keys(event).forEach(function (key) { copy[key] = event[key] })
      copy.appIdList = kept
      return copy
    }
    if ((event.msgType === 'msg' || event.msgType === 'ctxtChg' || event.msgType === 'alert') &&
        retired(event.uiaId)) return null
    return event
  }

  // A list update may omit sourceType. Use the active source in that case.
  function filterMetadata (message, activeSource) {
    var data = message && message.params && message.params.payload
    if (!data || typeof data !== 'object' || Array.isArray(data)) return null
    var source = data.sourceType === undefined ? activeSource : data.sourceType
    return typeof source === 'string' && source && !retired(source) ? data : null
  }

  return { filterEvent: filterEvent, filterMetadata: filterMetadata }
})()

if (typeof module !== 'undefined') module.exports = SpiritAudio
