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

Everything received on `pyjavabridge:client_mod` is attacker-controlled. The
server imposes per-player frame-size, frame-rate, byte-rate, and pending-request
limits. Malformed frames are rejected and logged without dumping the payload at
normal log levels. A client cannot use these messages to read or write arbitrary
server files.

### Client-reported capabilities are consent, not authorization

`grantedCapabilities` reflects what a player consented to on **their own
client**. It is advisory state only. It must never be treated as proof that the
client is trustworthy or as authorization for server-side privileged actions.
Server-side operations must independently check real Bukkit permissions and
online player state.
