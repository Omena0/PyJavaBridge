---
title: Client Protocol & Security
subtitle: Frames, handshake, permissions, and limits
---

# Client Protocol & Security

proto-v2 uses a dedicated TCP connection with a versioned binary frame and a
MessagePack body. The v1 plugin-message transport has been removed.

## Transport

proto-v2 uses a dedicated TCP listener instead of the Minecraft plugin channel.

| Property | Value |
| --- | --- |
| Transport | TCP (`server-port + 1` by default) |
| Socket timeout | idle default 120 s |
| Frame magic | `0x504A` |
| TCP protocol version | `2` |
| Body | MessagePack map |
| Maximum body | 16,777,216 bytes |
| Config | `client-mod.tcp.*` |

The logical packet types and bodies are unchanged from v1. Admins must allow the TCP port through their firewall/NAT as well as the game
port. If the port is occupied, startup logs a failure; set
`client-mod.tcp.port` explicitly.

## Status endpoint (proto-v2)

The TCP endpoint answers `STATUS_REQUEST` with `STATUS_RESPONSE` containing
protocol/features, server name, `motd` (a single rich object: `lines`, each a
`text` or `runs` list with color/format/gradient; optional `background` PNG
drawn behind the whole entry; at most 2 lines), `favicon` (PNG ≤ 512×512), players, advertised `scripts`, and
advertised `permissions`, the requesting `username`, plus a single-use `nonce`
for session binding.
Python `client.status.on_request` handlers may return a `StatusResponse` whose
fields override the configured status for that response.

The status connection is unauthenticated, short-lived, and rate-limited per
address. It never grants capabilities or receives script data.

The client probes this endpoint from the multiplayer server-list refresh path and
when joining, caching results per normalized address. When the cache is
`SUPPORTED`, the server-list pinger skips the vanilla ping and applies the custom
MOTD/icon/protocol/ping values. `CLOSED`/`INCOMPATIBLE` use the vanilla path. The first refresh probes with a
bounded synchronous wait, so an open proto-v2 server uses the custom entry
immediately; subsequent refreshes use the cache.

`SESSION_HELLO` must present a status nonce plus the online player name/UUID;
the server also checks that the TCP source address matches the Minecraft
connection. Until bind succeeds, capability packets are rejected with
`NOT_AUTHENTICATED`/`SESSION_NOT_BOUND`.

## Frame layout

All integers are big-endian. The same header is used on TCP; the stream carries
back-to-back frames.

| Offset | Size | Field |
| --- | --- | --- |
| 0 | 2 | Magic (`0x504A`) |
| 2 | 1 | Protocol version |
| 3 | 1 | Packet type |
| 4 | 2 | Flags |
| 6 | 4 | Request ID |
| 10 | 4 | Body length |
| 14 | N | MessagePack body |

The receiver rejects short frames, mismatched magic, invalid lengths, and bodies
that do not consume exactly the declared byte count. The body must decode to a map;
other top-level values are treated as an empty map.

## Packet types

| Value | Name | Purpose |
| --- | --- | --- |
| `0x01` | `HELLO` | Server/client presence request |
| `0x02` | `HELLO_ACK` | Client is present and protocol-compatible |
| `0x03` | `COMMAND_REQUEST` | Invoke a client capability |
| `0x04` | `COMMAND_RESPONSE` | Capability result/error |
| `0x05` | `PERMISSION_REQUEST` | Request capabilities for the session |
| `0x06` | `PERMISSION_DECISION` | Player/server decision and granted list |
| `0x07` | `SCRIPT_REGISTER` | Register a JS/WASM client script |
| `0x08` | `SCRIPT_RESULT` | Script registration/start result |
| `0x09` | `CUSTOM_DATA` | Custom payloads and audio stream chunks |
| `0x0A` | `ERROR` | Protocol/operation error |
| `0x0B` | `HEARTBEAT` | Connection liveness |
| `0x0C` | `STATUS_REQUEST` | Custom server-list/status request |
| `0x0D` | `STATUS_RESPONSE` | Custom status/icon/scripts/permissions |
| `0x0E` | `SESSION_HELLO` | TCP play-session hello |
| `0x0F` | `SESSION_BIND` | Bind TCP session to an online player |

Unknown packet types receive an `ERROR`/`UNKNOWN_PACKET` response.

## Handshake

On join, the client opens the TCP endpoint and sends `SESSION_HELLO` with its
username, UUID, client version, protocol, and a status nonce. The server verifies
the nonce, online player, and source address, then answers `SESSION_BIND`. Once
bound, the bridge reader owns the socket and normal capability packets flow over
the same connection.

A missing or incompatible client means the session is unavailable; calls should
not be buffered indefinitely. Packets sent to a player without a bound TCP
session are dropped.

## Command flow

1. Server sends `COMMAND_REQUEST` with `capability`, `args`, and a request ID.
2. Client copies the current permission snapshot into its command context.
3. The capability registry looks up the operation.
4. Missing/denied permissions produce an error result.
5. Client sends `COMMAND_RESPONSE` with the same request ID.

`COMMAND_RESPONSE` bodies use `status: "ok"` with `result`, or `status: "fail"`
with `code` and `message`. A timeout means no response arrived; it does not imply
the operation failed or succeeded.

## Permission flow

1. Server sends `PERMISSION_REQUEST` with `capabilities`, optional `reason`, and
   `remember_prompt`.
2. The client opens the full-screen consent UI (capabilities, reason, Remember,
   Accept/Deny). Remembered grants bypass the UI.
3. The decision is returned in `PERMISSION_DECISION` with `allowed`, `remember`,
   and `granted_capabilities` (empty when denied).
4. The server reads the active list with `session.permissions.current()`; the client will not respond to capabilities the player has not granted.

The server is trusted to request only needed capabilities; the client checks every
call against the active set. Capabilities are session-scoped and must be
re-requested after reconnect. Scripts
that declare metadata capabilities remain pending until all declared names are
granted. Test mode (`PJB_TEST_MODE=1` / `-Dpjb.testMode`) auto-accepts; normal
gameplay must not.

## Script flow

The server owns a global script registry. On join it sends `SCRIPT_MANIFEST` with
`scripts[]` entries (`name`, `hash`, `auto_start`, `metadata`, `capabilities`), but
not source.

- Client cache hash matches: the client loads the persisted script locally.
- Missing/changed hash: client sends `SCRIPT_SOURCE_REQUEST {names}`; server
  replies with `SCRIPT_REGISTER` for those names.
- Client persists source/metadata/hash per normalized server address.
- Capability requests are issued automatically from the manifest’s script
  capabilities; the consent UI can remember grants per server.
- `auto_start` starts scripts after their declared capabilities are granted.
- `script.run` is always requested when the server has registered scripts; it is
  the separate permission to execute scripts on the client.

`SCRIPT_REGISTER` carries source/metadata and is retained for source responses
and compatibility. Registration can succeed while start is deferred for missing
capabilities.

## Custom data

`CUSTOM_DATA` carries server payloads to scripts and client payloads back to the
server. Channel conventions include:

- `audio_stream_control` — `{cmd: "start"|"stop", stream_id, sample_rate, channels}`
- `audio_stream_chunk` — `{stream_id, data}`; data is bytes or a byte list

Audio chunks are capped at 1,000,000 bytes. Invalid/missing stream IDs are
dropped. Unknown custom channels are available to subscribed scripts; they do not
cross into Java/Minecraft objects.

## Migration from v1 (plugin messages)

proto-v2 is a hard cutover. The `pyjavabridge:client_mod` plugin-message channel
is no longer sent or registered, and there is no `client-mod.transport` option.
Clients built for v1 do not speak the TCP protocol: they get the vanilla
server-list ping and no client-mod features. Upgrade both the server plugin and
the PJBClient mod together, and open `server-port + 1` (or the configured
`client-mod.tcp.port`) on the server firewall/NAT.

## Identity and offline mode

Client-mod sessions require an online-mode server (`online-mode=true`). An
offline-mode server refuses `SESSION_HELLO` with `OFFLINE_MODE_UNSUPPORTED`.

The only exception is a proxy that requires offline-mode backends and forwards
valid player identities (for example BungeeCord or Velocity legacy forwarding).
Enable it explicitly with `client-mod.tcp.allow-offline-mode: true`. The proxy
must supply valid UUIDs, and usernames must match the connecting user. Do not
enable it on a directly exposed offline-mode server.

A TCP session is bound to a player only when:

- the status nonce was issued by this server and has not been used,
- the player is online with the given name and UUID,
- the session source address matches the player's connection address (best effort).

Mojang session-server verification is not implemented. Online-mode binding relies
on the server's authenticated UUID; the nonce and source address are additional
checks, not account credentials.

## Security model

- **Server trust boundary:** the server chooses script sources and requested
  capabilities. Do not request capabilities your server does not need.
- **Player consent:** the permission prompt exposes exactly what is requested;
  the server cannot invoke permissions the client has not granted.
- **Sandbox isolation:** scripts run in a separate host process with a SES
  compartment. No Node.js, filesystem, arbitrary network, Java reflection, or
  module loading is exposed.
- **Capability validation:** the registry validates operation names and argument
  shapes; unknown operations fail.
- **State cleanup:** disconnect destroys sandbox processes, menus, draw state,
  textures, animations, and pending requests.
- **Bounds:** frame bodies are capped at 16 MiB and audio chunks at 1 MB. Menu and
  draw handles are validated; stale handles fail rather than mutating unrelated
  state.

## Test-mode isolation

Test mode exists only for automated integration tests. It auto-accepts permission
prompts and must never be enabled on a production server or client. The server
test-mode command surface is gated separately; see the server security regression
tests.
