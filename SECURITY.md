# Security Policy

## Supported versions

PyJavaBridge is developed and tested against **Paper 1.21.11 / Minecraft 1.21.11**
with **Java 21**. The Fabric client mod is tested with **Fabric Loader 0.17.3**.
Backports are not provided; if you need an older server version, backport the
latest code yourself and open a pull request.

## Reporting a Vulnerability

DM @Omena0 on Discord with an explanation and reproduction steps.

Running arbitrary Python scripts with system access is intended behaviour and is
not considered a vulnerability. Scripts are server-operator-installed code; the
bridge does not sandbox them.

## Trust boundaries

### Test mode

The Java test probe command `/pjbtest` is **not registered** unless the server
JVM is started with `-Dpjb.testMode=true`. There is no client-supplied way to
enable it, and even in test mode it is restricted to the console/test harness.
The test request poller is likewise disabled unless that property is set.

`/pjbperm` is part of the client permission-consent flow. It only accepts a
decision for a permission request that is currently pending for the calling
player's own client session; unknown, stale, or other players' request ids are
rejected and never reported as successful.

### Client mod messages are untrusted input

Everything received over the client-mod TCP transport is attacker-controlled.
The server enforces a configured frame-size cap, per-player frame and byte-rate
limits, a connection cap, and pending-request limits. Repeated malformed frames
and rate-limit violations close the affected session. Rejected frames are logged
without dumping their payloads at normal log levels. A client cannot use
these messages to read or write arbitrary server files. Client-originated event
data and replies to client requests are passed to Python as plain application
data; reserved bridge markers such as `__handle__`, `__uuid__`, and
`__enum__` are never interpreted inside them.

The TCP status endpoint rate-limits connection attempts before parsing frames.
Unauthenticated handshake frames are capped at 64 KiB before body allocation;
bound-session frames are capped by both the configured frame limit and the
per-player byte-rate budget. Status-window and one-time token registries are
bounded and expire old entries.
TCP bind tokens are requested and delivered over the authenticated Minecraft
player connection, then checked against the player name, UUID, and source
address. Tokens are single-use and expire after 60 seconds. The
`pyjavabridge:session` plugin-message channel accepts only an empty token
request and returns the token; it does not forward arbitrary plugin-message
data to Python.

The transport also enforces the configured maximum frame size and per-player
frame/byte rates; repeated malformed frames close the session. Keep Minecraft
online-mode enabled and `client-mod.tcp.allow-offline-mode` disabled. Enabling
offline-mode binding removes the account-authentication guarantee.

### Client-reported capabilities are consent, not authorization

`grantedCapabilities` reflects what a player consented to on **their own client**.
It is what the **server is allowed** to do, it doesn't give the client permissions
to do anything on the server.
