# proto-v2 TODO

Branch: `proto-v2`

Goal: replace the Minecraft plugin-message transport between the Paper plugin and
PJBClient with a dedicated TCP transport, and use that TCP endpoint for a custom
server-list status protocol. Python ↔ Java communication stays unchanged.

The list below is the proposed scope for review. Do not merge to `main` until the
protocol/security decisions are approved.

## Non-goals

- Do not change the Python ↔ Java bridge protocol, MessagePack schemas, Python
  public API, script lifecycle, or server-side capability checks.
- Do not change the JavaScript/WASM sandbox API in this branch unless required by
  the transport.
- Do not move capabilities or permission policy out of the plugin/client; only
  move the client-mod transport.
- Do not add a second web/Socket.IO/HTTP service. This is a small framed TCP
  service owned by the Paper plugin.

## Protocol and framing

- [x] Define protocol v2 framing: 4-byte unsigned big-endian body length followed
      by a MessagePack map. Reuse the existing packet body fields where possible
      (`type`, `request_id`, `flags`, payload).
- [x] Keep the existing logical packet IDs and semantics: HELLO, HELLO_ACK,
      COMMAND_REQUEST/RESPONSE, PERMISSION_REQUEST/DECISION, SCRIPT_REGISTER/RESULT,
      CUSTOM_DATA, ERROR, HEARTBEAT. Add STATUS_REQUEST/STATUS_RESPONSE and
      SESSION_BIND/SESSION_BIND_ACK.
- [x] Enforce max body size (default 16 MiB), minimum/maximum frame sizes,
      malformed-frame counters, per-connection request limits, and idle timeouts.
- [x] Use TCP stream framing correctly: partial reads, multiple frames per read,
      slowloris protection, and write backpressure.
- [x] Add protocol version negotiation. Reject incompatible versions with a clear
      ERROR message; do not silently drop.
- [x] Add request IDs and response timeouts equivalent to current
      `ClientModChannelBridge` behavior.
- [x] Keep MessagePack as the only body codec. No JSON fallback on this transport.
- [x] Add loopback/unit tests for framing, fragmentation, oversized bodies,
      malformed MessagePack, unknown packet types, duplicate request IDs, and
      timeout cleanup.

## TCP listener (Paper plugin)

- [x] Add `ClientModTcpServer` owned by `PyJavaBridgePlugin`, started on server
      enable and stopped on disable.
- [x] Default port: the actual Minecraft server port (`Bukkit.getServer().getPort()`)
      + 1. Never assume 25565.
- [x] Config:
      ```yaml
      client-mod:
        transport: tcp
        tcp:
          enabled: true
          port: auto          # auto = server-port + 1
          bind-address: 0.0.0.0
          max-connections: 128
          max-connections-per-ip: 8
          idle-timeout-ms: 120000
          auth-timeout-ms: 15000
          status-cache-ttl-seconds: 300
      ```
- [x] Fail startup clearly if the port is already bound; include the configured
      port and a hint to change `client-mod.tcp.port`. Do not silently disable.
- [x] Support explicit `port` override for servers where `server-port + 1` is
      occupied or for proxies.
- [x] Bind IPv4 and IPv6 according to `bind-address`; document firewall exposure.
- [x] Use non-blocking I/O/worker threads; never block the Paper main thread.
- [x] Per-connection state machine: STATUS, AUTHENTICATING, PLAY_SESSION, CLOSED.
- [x] Status connections are read-only, short-lived, unauthenticated, and only
      return public status data. They must not authorize capabilities.
- [x] Rate-limit status requests per IP; expire/cap status connection counts.
- [x] On shutdown, stop accepting, send a final ERROR/disconnect if possible,
      close all sockets, and fail pending futures with `CLIENT_DISCONNECTED`.
- [x] Remove the `pyjavabridge:client_mod` plugin-channel registration from the
      normal path after cutover; remove dead plugin-message classes/listeners.
- [x] Keep Python-facing `ClientModChannelBridge` method signatures so
      `bridge.extensions.client_mod` does not change.

## Session authentication / player binding

- [x] Keep the accepted socket alive after handing it to the bridge reader.
- [x] Treat a bound TCP socket as available during join, with a Python retry.
- [x] Expose advertised status scripts and permissions from Python.
- [x] Emit a status-request notification and include registered entries in the response.

This is the highest-risk design item. Decide before implementation.

- [x] Status connections must never grant capabilities or receive script data.
- [x] After the player joins the Minecraft server, the client opens a TCP session
      and sends `SESSION_HELLO` with username, UUID, client-mod version, and a
      status-issued nonce/token.
- [x] Server binds the TCP session to an online `Player` UUID only after:
      - the player is online/connected, and
      - the session nonce was issued by this server and not already used, and
      - the TCP source address matches the player connection address (best effort),
      - and, in online mode, optional Minecraft session-server verification.
- [x] Do not send Minecraft access tokens over TCP.
- [x] Reject commands/scripts/data before SESSION_BIND succeeds with
      `NOT_AUTHENTICATED`.
- [ ] Define offline-mode limitations explicitly. IP + nonce is not a strong
      account identity; document the residual spoofing risk and/or require an
      admin-configured shared secret for offline-mode protection.
- [x] Re-authenticate/re-bind on client reconnect. Never reuse a TCP session after
      the Minecraft player quits.
- [x] On player quit/plugin shutdown, close the bound TCP session and clear
      permissions, scripts, pending requests, and UI/sandbox state.
- [ ] Add tests for: unauthenticated command rejection, reused nonce, spoofed
      username, wrong source IP, offline player, quit during request, reconnect.

## Custom server-list status

### Client behavior

- [x] Hook the server-list ping path (Mixin into the multiplayer server list /
      pinger; no current mixin infrastructure exists, so add mixin config and
      mixin registration).
- [x] Cache results per normalized server address (`host:port`, lower-case host)
      in `config/pjb_client_servers.json`.
- [x] Cache states: `UNKNOWN`, `SUPPORTED`, `CLOSED`, `INCOMPATIBLE`.
- [x] Positive cache TTL: configured (default 300 s).
- [x] Negative cache TTL: configured (default 300 s). While negative TTL is valid,
      do not probe the custom port again; use the vanilla ping.
- [x] On refresh/manual invalidation or TTL expiry, probe only once per refresh.
- [x] Probe timeout: short (default 500 ms). Timeout is treated as CLOSED for the
      negative TTL.
- [x] If the custom port is closed/refused/times out: record CLOSED and fall back
      to the normal Minecraft server-list ping exactly as vanilla.
- [x] If the custom port is open and protocol-compatible: record SUPPORTED,
      suppress the vanilla status ping, and use the custom status response.
- [x] If open but protocol/version incompatible: record INCOMPATIBLE, show a clear
      compatibility marker, and fall back to vanilla ping.
- [x] The status connection announces `client_mod_installed`/client version to the
      server. Server records the observation (IP + version + timestamp) for
      diagnostics; do not treat it as authentication.
- [x] Custom status displays without a vanilla ping: custom icon, MOTD, ping
      latency measured from the TCP exchange, player counts/sample from the TCP
      response.
- [x] Preserve vanilla list behavior for servers not running PJB or with TCP
      disabled.

### Server behavior

- [x] Add STATUS_REQUEST/STATUS_RESPONSE handling on the TCP listener.
- [x] Response fields:
      - `protocol` and supported protocol range
      - `server_name` / `motd` standard JSON text component (vanilla-compatible)
      - `motd_lines`: up to 4 rich components (advanced formatting, gradients,
        hover/click where supported)
      - `favicon`: base64 PNG up to 256×256 (recommended 128×128); vanilla 64×64
        fallback for non-mod clients
      - `players`: online/max and sample list
      - `version`: server version string/protocol
      - `features`: `["proto-v2", "tcp-status", "custom-status"]`
      - `mod_required`/`mod_optional` policy
      - `status_ttl_seconds`
      - `nonce` for later session binding
- [x] Limit status response size and icon size; validate PNG/base64.
- [x] Rate-limit per IP; do not leak player IPs, permissions, script names, or
      other sensitive state in status.
- [x] Status must remain available when no players are online.
- [x] Document how to use a custom icon/MOTD and what falls back to vanilla.

### List-ping acceptance criteria

- [ ] With TCP open: client sends custom status, no vanilla status ping is sent,
      128/256 icon and multi-line/rich MOTD render, custom latency is shown.
- [ ] With TCP closed: client sends exactly the normal vanilla ping and caches
      CLOSED; subsequent refreshes within TTL do not attempt TCP.
- [ ] Reopening TCP after TTL is detected without a client restart.
- [ ] Port/protocol mismatch falls back cleanly and does not break player join.
- [ ] Cache survives client restart; delete the cache entry when the server
      address changes.
- [ ] No custom status data is requested/used before the client has decided the
      server is SUPPORTED.

## Client TCP transport

- [x] Add a TCP client connection manager using the same framed MessagePack codec.
- [x] Connect after Minecraft `JOIN` for the play session; close on disconnect.
- [x] Retry with bounded exponential backoff while the player remains online;
      stop retrying on quit or after the configured attempt cap.
- [x] Reuse the current `ClientPacketRouter` and sandbox dispatch after the
      transport delivers a decoded message; keep capability/permission logic
      unchanged.
- [x] Preserve developer diagnostics:
      - console: connection state, framing, auth, packet types/args/results,
        stack traces, retry/backoff, cache decisions
      - developer-chat: script lifecycle, waiting permissions, actionable
        capability errors, connection summary; no per-call spam
- [x] Add client config:
      ```json
      {
        "developer_mode": false,
        "server_list": {
          "probe_timeout_ms": 500,
          "cache_ttl_seconds": 300,
          "negative_cache_ttl_seconds": 300
        },
        "tcp": {
          "connect_timeout_ms": 3000,
          "max_retries": 5
        }
      }
      ```
- [x] Ensure status probing never blocks the render thread; use async I/O/futures.
- [x] Handle IPv6 addresses, SRV/host names, proxies, and server-port changes.
- [x] Remove the client plugin-channel receiver/sender after cutover.

## Server-list UI / advanced formatting

- [x] Define the exact rich-text schema before implementation:
      - `motd_lines` entries may be strings or maps with `text`, `runs`, `color`,
        `format`, `gradient: {from,to,angle}`, and optional `font`
      - per-character RGB and gradient colors; vanilla bold/italic/underline/
        strikethrough/obfuscated flags
      - resource-font identifiers with default-font fallback; system TTF fonts
        are not supported by the vanilla text renderer
- [x] Custom icon:
      - base64 PNG, max 512x512, max encoded size limit
      - client validates dimensions/format; fall back to vanilla on invalid data
      - preserve 64×64 vanilla favicon for servers without proto-v2
- [x] Rendering must not break narrow GUI scales; truncate/wrap long lines.
- [x] Define unavailable/empty fields behavior (missing icon, no players, no MOTD).
- [x] Document that this is a client-mod feature; vanilla clients see vanilla
      status only.

## Rich-text remaining

- [x] Vanilla formatting flags, RGB colors, and per-character angle gradients.
- [ ] Custom system-font rendering (vanilla text only supports resource fonts; default-font fallback is implemented).
- [ ] Full-item custom background image rendering; the status field and cache can carry it, but the vanilla entry renderer needs a dedicated overlay widget.
- [ ] Per-character background spans/layout if backgrounds become span-based rather than item-wide.

## Configuration and deployment

- [x] Add server config defaults and comments for TCP/status.
- [x] Add startup log line with intended bind address/port, and a warning when the
      port is not publicly reachable only if the admin opts into a check.
- [x] Document firewall/NAT: expose `server-port + 1` TCP as well as the game port.
- [x] Document `port: auto` and the explicit override.
- [ ] Update Docker/compose examples and integration test server setup to open the
      extra port.
- [x] Ensure plugin shutdown/restart releases the port and active connections.
- [x] Update `docs/src/client_mod/*` and root README for the transport change,
      status cache, port exposure, and security model.
- [ ] Add a migration note for v1: plugin messages are removed on proto-v2; old
      clients are unsupported or fall back to vanilla with a clear message.
- [ ] Decide whether to keep a temporary `transport: plugin_message` fallback.
      Recommendation: keep it behind an off-by-default branch flag only during
      migration, then delete.

## Python extension cleanup (separate commit/phase)

Current `src/main/resources/python/bridge/extensions/client_mod.py` is a large
mixed module. Refactor without changing its public import surface:

- [ ] Split into a package:
      `client_mod/__init__.py`, `session.py`, `capabilities.py`, `scripts.py`,
      `audio.py`, `ui.py`, `validation.py`, `events.py`, `transport.py`.
- [ ] Re-export the existing names (`client`, `session`, `ClientModSession`, etc.)
      from `__init__.py` for compatibility.
- [ ] Move the capability allowlist/validation into one module and generate the
      registry list from a shared manifest or keep a single reviewed constant.
- [ ] Replace ad-hoc dicts with typed result wrappers/dataclasses where it does
      not break user code.
- [ ] Make timeout defaults/units consistent; validate every public argument.
- [ ] Remove dead aliases/duplicated wrappers and document each public method.
- [ ] Add unit tests for validation, result/error conversion, script metadata,
      audio chunking, and session availability.
- [ ] Keep the Python↔Java `ClientModChannelBridge` method names/semantics; only
      the transport implementation below that layer changes.

## Testing

- [ ] Java unit: TCP framing, auth state machine, status response validation,
      rate limits, timeouts, backpressure, port-conflict startup, shutdown.
- [ ] Python unit: unchanged public API plus transport error mapping and validation.
- [ ] Client unit: status cache TTL/negative TTL, address normalization, probe
      timeout, fallback, protocol mismatch, rich status parsing/icon validation.
- [ ] Paper integration: start plugin with TCP port+1, verify status open/closed,
      session bind, commands, permission changes, scripts, custom data, disconnect.
- [ ] Fabric integration: real client joins and uses TCP; no client_mod plugin
      channel is registered/sent; status probe suppresses vanilla ping when open.
- [ ] CI: expose second TCP port in the Paper container/host; add a closed-port
      test; verify no leaked sockets/processes.
- [ ] Manual: firewall/NAT, proxy, IPv6, server-port change, port conflict, TCP
      reconnect after client reload, vanilla-client fallback.

## Rollout / acceptance

- [ ] Branch is review-only until TODO/security decisions are approved.
- [ ] Phase 1: protocol codec + loopback tests.
- [ ] Phase 2: server TCP listener + status + auth (no client cutover yet).
- [ ] Phase 3: client TCP transport + status cache/mixin, dual-test with v1.
- [ ] Phase 4: remove plugin-message transport, update docs/config/CI.
- [ ] Phase 5: Python extension cleanup.
- [ ] Full suite green; manual port/security checks recorded; then merge.

## Decisions needed before implementation

1. Session auth: status nonce + source IP + online UUID only, or add Minecraft
   session-server verification in online mode?
2. Offline-mode policy: accept documented IP/nonce risk or require a shared
   secret in server/client config?
3. Default bind address: `0.0.0.0` (max compatibility) or `127.0.0.1`?
4. Status icon maximum: 128×128 or 256×256?
5. Rich MOTD schema: standard JSON components only, or allow the proposed
   multi-line/gradient extensions?
6. TTL defaults for positive/negative status cache.
7. Keep a temporary plugin-message fallback flag, or hard cutover?
8. Port+1 conflict behavior: hard fail startup or auto-skip to another port?
   (Auto-skip requires server advertisement, so recommendation: hard fail with
   explicit override.)
