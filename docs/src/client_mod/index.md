---
title: Client Mod Overview
subtitle: Fabric client capability bridge
---

# Client Mod

PJBClient is an independent Fabric client mod that lets a PyJavaBridge server
run limited, permission-checked scripts on a connected player's real Minecraft
client. Use it only when server-side Python cannot provide the behavior: input,
client HUD/rendering, client audio and voice, client preferences, textures, and
true client-visible UI.

The client mod source and releases live in the separate
[PJBClient](https://github.com/Omena0/PJBClient) repository. The nested checkout
in this repository is `client_mod/` and is not a Git submodule.

## Status

**Early alpha.** Behavior and capability names may change. Treat the client side
as an extension of the server API, not as a trusted environment.

## Architecture

```text
Python script
    └── bridge.extensions.client_mod (server-side session)
            └── Paper plugin client_mod service
                    └── TCP transport (server-port + 1, MessagePack)
                            └── Fabric client mod
                                    └── JavaScript/WASM sandbox process
```

- The server identifies a player's client session and sends capability commands,
  script registrations, permission requests, and custom data.
- The Fabric mod validates every capability call against the permissions granted
  for that server/player.
- JavaScript scripts run in a separate sandbox host process using Javet/V8 and a
  SES-hardened compartment.
- WASM scripts run with only the imports the host exposes.
- The sandbox talks to the client over length-delimited JSON on stdio; scripts
  never receive filesystem, Node.js, or arbitrary network access.

## Requirements

- A Paper server running PyJavaBridge.
- A Fabric client with the matching PJBClient build installed.
- The server-side Python extension `bridge.extensions.client_mod`.
- Client script sources supplied by the server (not loaded from the player's
  filesystem). Scripts and accepted permissions persist locally per server.
- TCP `server-port + 1` exposed by the server firewall/NAT (or an explicit
  `client-mod.tcp.port` override).
- Client resources are synchronized alongside scripts and fetched with
  `pjb.resources.fetch(name)`.

The client uses proto-v2 TCP by default and probes the custom status endpoint on
server-list refresh/join. Set `client-mod.transport: plugin_message` only for
legacy fallback. Match the client build to the Minecraft version used by the server. The client
and server exchange a protocol version during the hello handshake; mismatched or
missing clients are simply unavailable.

## Quick start

Register client scripts once from server script initialization; the server syncs
them automatically on every join:

```python
from bridge.extensions.client_mod import client as client_mod

SOURCE = """
pjb.capabilities(["draw.2d.text", "draw.2d.update"]);
const label = pjb.draw_2d.text({
  text: "Hello from the client",
  pos: [0.5, 0.1],
  font_size: 24,
  color: 0xffffffff
});
"""

await client_mod.register_script(
    "hello-hud",
    SOURCE,
    auto_start=True,
    metadata={"format": "js", "capabilities": ["draw.2d.text", "draw.2d.update"]},
)
```

On join the server sends a manifest with content hashes. The client reuses its
persistent cached copy when the hash matches; it requests source only when the
script is missing or changed. Capabilities are requested automatically from script
metadata and shown in the custom consent screen. Accepted grants are persisted per
server when “Remember” is enabled.

Per-player status is still available through
`client_mod.session(player).is_available()`; the session check is a direct
connection check.

See [Scripting](scripting.md) for the full JavaScript API, [Capabilities](capabilities.md)
for permission names, and [Server API](python_api.md) for the Python session API.

## Custom status and advertised scripts

The TCP endpoint also serves a proto-v2 status response. Python can advertise
scripts/permissions and react to status requests:

```python
@client_mod.on_status_request
def status(event):
    ...

await client_mod.register_status_script(name, source, capabilities, metadata)
await client_mod.register_status_permissions(["chat.send.client"])
```

The response includes the configured icon/MOTD, protocol/features, advertised
`scripts`, and `permissions`. Status requests are unauthenticated and rate-limited;
they never authorize capability traffic.

## Permissions

Permission is managed per client session, not globally:

1. The server requests/sets the active capability set.
2. The client opens a full-screen consent UI with the requested names and optional
   reason. A “Remember” toggle persists accepted grants for that server.
3. The player accepts or denies. `/pjbperm <id> accept|deny` remains a fallback.
4. The decision and active granted list are returned to the server.
5. The server can query the active list with `session.get_permissions()`.

The server is trusted to request only the capabilities it needs and to honor the
player's decision. Revoking a capability removes it from the active set for
subsequent calls; the server must not continue invoking a revoked capability.

The consent screen and `/pjbperm` are client features. Remembered grants bypass
the screen on later joins and can be revoked by requesting a different set. In automated test mode
(`-Dpjb.testMode` / `PJB_TEST_MODE=1`) the client auto-accepts permission requests;
normal gameplay never does.

A script's `metadata.capabilities` gates auto-start. `pjb.capabilities([...])`
declares capabilities from inside the script. Both must be satisfied by the
currently granted set.

## Developer mode

Client diagnostics always go to the Minecraft console/log. Additional diagnostic
chat messages are shown only when developer mode is enabled in the client config
file:

`config/pjb_client.json`

```json
{
  "developer_mode": true
}
```

The client creates this file with `developer_mode: false` on first launch; restart
the client after changing it. Permission-request prompts are functional UI and are
not gated by developer mode.

Developer logging includes packet types, capability invocations and results,
permission requests, script registration/startup, sandbox calls, and connection
lifecycle. Keep it disabled during normal play to avoid chat noise.

## Safety boundaries

- Scripts cannot call arbitrary Java or Minecraft classes.
- Scripts cannot read the player's files or access the network directly.
- Capability calls are checked against the active granted set; a call outside it
  fails instead of silently succeeding.
- Disconnecting destroys all client sandboxes, scripts, menus, draw state, and
  pending requests for that session.
- Server-supplied custom data is size-limited. Audio stream chunks are limited to
  1,000,000 bytes per chunk.

## Pages

| Page | Contents |
| ---- | -------- |
| [Scripting](scripting.md) | JavaScript runtime, `pjb` core API, lifecycle, WASM |
| [Capabilities](capabilities.md) | All registered capability names and permission model |
| [UI & Rendering](ui.md) | 2D/3D drawing, menus, textures, animation, HUD |
| [Events](events.md) | Tick/frame/chat/command/input/network events and payloads |
| [Audio & Voice](audio.md) | Sounds, audio streaming, microphone, voice, manual checks |
| [Server API](python_api.md) | Python `ClientModSession` methods and data flow |
| [Protocol & Security](protocol.md) | Frames, packets, handshake, permission and limits |
