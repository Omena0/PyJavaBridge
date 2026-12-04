---
title: Events — Network Custom Data
subtitle: Receive custom data from the server
---

# Events — Network Custom Data

Incoming custom data requires `events.network.custom_recv`.

```js
pjb.call("event.subscriptions.on", { event: "network.custom_recv" });
pjb.on("network.custom_recv", payload => {
  // payload.channel, payload.payload
});
```

The client also handles `audio_stream_control` and `audio_stream_chunk` channels internally for stream playback; those chunks are not delivered as ordinary custom events.
