---
title: Capabilities — Network
subtitle: network.custom.* capability reference
---

# Capabilities — Network

| Capability | `pjb` entry point | Allows |
|---|---|---|
| `network.custom.send` | `pjb.network.send(channel, payload)` | Send custom data to the server |
| `events.network.custom_recv` | `pjb.call("event.subscriptions.on", { event: "network.custom_recv" })` | Receive custom server data |

```js
pjb.network.send("my_channel", { hello: true });
```

Incoming custom data additionally requires `events.network.custom_recv`.
