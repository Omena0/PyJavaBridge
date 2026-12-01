---
title: Client Protocol & Security
subtitle: Frames, handshake, permissions, and limits
---

# Client Protocol & Security

The client mod communicates with the Paper plugin over one Minecraft plugin
messaging channel and uses a versioned binary frame with a MessagePack body.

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
| Config | `client-mod.transport`, `client-mod.tcp.*` |

`client-mod.transport: plugin_message` keeps the legacy v1 channel for
migration. The logical packet types and bodies are unchanged by the transport.
Admins must allow the TCP port through their firewall/NAT as well as the game
port. If the port is occupied, startup logs a failure; set
`client-mod.tcp.port` explicitly.

## Server-list status (proto-v2)

The client probes `server-port + 1` once per normalized address and caches the
result:

| State | Behavior |
| --- | --- |
| `SUPPORTED` | Suppress vanilla status, show the custom status |
| `CLOSED` | Fall back to vanilla ping; no reprobe until negative TTL |
| `INCOMPATIBLE` | Show incompatibility; fall back to vanilla ping until TTL |
| `UNKNOWN` | Probe now |

`STATUS_REQUEST` → `STATUS_RESPONSE` includes protocol, features, server name,
MOTD (vanilla component), `motd_lines` (up to 4 rich components), `favicon`
(PNG ≤ 256×256), players, TTL, and a single-use `nonce` for later session
binding. The custom icon/MOTD are configured under `client-mod.server-list`.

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

Unknown packet types receive an `ERROR`/`UNKNOWN_PACKET` response.

## Handshake

On join, the client sends `HELLO_ACK` with `{status: "ok", protocol: 1}` and
re-announces until the server observes the session. The server treats the client
as available only after the handshake completes; do not send capability calls to
a player whose session is not ready.

A protocol mismatch or missing client means the session is unavailable, not that
calls should be buffered indefinitely.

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
2. The client applies the requested set as the session's active set and presents
   the list in chat with accept/reject actions and `/pjbperm <req> accept|deny`.
3. The decision is returned in `PERMISSION_DECISION` with `allowed`, `remember`,
   and `granted_capabilities` (empty when denied).
4. The server reads the active list with `session.get_permissions()` and must stop
   invoking revoked capabilities.

The server is trusted to request only needed capabilities; the client checks every
call against the active set. Capabilities are session-scoped and must be
re-requested after reconnect. Scripts
that declare metadata capabilities remain pending until all declared names are
granted. Test mode (`PJB_TEST_MODE=1` / `-Dpjb.testMode`) auto-accepts; normal
gameplay must not.

## Script flow

`SCRIPT_REGISTER` carries:

| Field | Meaning |
| --- | --- |
| `name` | Script identifier |
| `source` | JavaScript source or base64 WASM |
| `auto_start` | Start immediately if permitted |
| `metadata` | Map with `format`/`kind`/`language` and `capabilities` |
| `wasm` | Optional binary WASM payload |

The client responds with `SCRIPT_RESULT` including `status`, `name`,
`registered`, `started`, and `kind`. Registration can succeed while start is
deferred for missing capabilities.

## Custom data

`CUSTOM_DATA` carries server payloads to scripts and client payloads back to the
server. Channel conventions include:

- `audio_stream_control` — `{cmd: "start"|"stop", stream_id, sample_rate, channels}`
- `audio_stream_chunk` — `{stream_id, data}`; data is bytes or a byte list

Audio chunks are capped at 1,000,000 bytes. Invalid/missing stream IDs are
dropped. Unknown custom channels are available to subscribed scripts; they do not
cross into Java/Minecraft objects.

## Security model

- **Server trust boundary:** the server chooses script sources and requested
  capabilities. Do not request capabilities your server does not need.
- **Player consent:** the permission prompt exposes exactly what is requested;
  the server must honor the decision and not invoke revoked capabilities.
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
