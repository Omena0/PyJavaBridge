---
title: Permissions and consent
subtitle: Capabilities are granted by the player to one particular server
---

# Permissions and consent

PJBClient runs server-provided programs on a player's computer. A server must
not treat the ability to send a script as permission to use every client
feature. The player is the authority that grants access.

Permissions are capability grants scoped to the server the player is using.
They are not global approvals for every server, nor are they a substitute for
explaining what a feature does.

## The permission model

A permission names an operation or family of operations that a script or
server-side request may use. A client script declares the permissions it
requires, and the server advertises the permissions needed by the features it
provides.

The client checks the active server's grants before executing a protected
operation.

~~~text
Server registration
    |
    | declares required capabilities
    v
Client receives requirements
    |
    | player reviews purpose and permissions
    v
Player grants or denies
    |
    v
Client enforces the decision for that server
~~~

Declaring a capability does not grant it. Registering a script does not grant
it. A server-side Python call does not grant it. A feature must remain
unavailable until the player's decision permits it.

## Server-scoped grants

Each grant belongs to the identity of the server that requested it. A player
may grant `microphone.start` to a trusted voice server without granting that
permission to another server they later join.

The server identity used for persistence must be stable and sufficiently
specific to distinguish unrelated servers. A permission decision must never
be keyed only by a display name supplied in an untrusted message.

When the player changes servers, the active grant set changes with the active
server. A script from the previous server must not retain access merely
because the client runtime remains open.

## Initial requirements

A server advertises its required permissions in the server-list status
response, before the player joins. This gives the player a chance to inspect
the feature requirements before establishing a session.

Denying a permission does not automatically deny the Minecraft connection.
The server may decide that a specific permission is mandatory for a feature or
for participation in a particular game mode, but that policy must be explicit.

A server should request only what its advertised features actually need.
Avoid requesting every capability at first join and then using only a small
subset.

## Runtime requests

A server-side Python script or a client script may request additional
capabilities after the player joins.

~~~python
from bridge.client_mod import client

session = client.session(player)

result = await session.permissions.request(
    ["microphone.start", "microphone.stop"],
    reason="Voice chat needs access to your microphone.",
    remember=True,
)

if result.get("accepted"):
    await session.microphone.start()
else:
    player.send_message("Voice chat was not enabled.")
~~~

Runtime requests are additive. A request asks for permissions that are not
already granted; it must not silently remove or replace an existing grant.

Avoid prompting repeatedly after a player declines. Record the denial for the
current feature flow and let the player choose when to reconsider.

## Client script requirements

A script declares the capabilities it uses:

~~~javascript
pjb.capabilities([
    "logger.info",
    "events.keydown",
    "draw.2d.text"
]);
~~~

The server registration should declare the same requirements so the client
can request consent before starting the script. The client also validates
actual capability calls at the host boundary. This protects the player when a
script's metadata is incomplete or incorrect.

A script should not request a capability merely because it might be useful
later. Keep its requirements narrow and split unrelated features into
separate registrations when that improves consent clarity.

## Remembering a decision

The player may choose to remember accepted grants for the current server.
Remembering a grant affects future sessions with that same server; it does not
grant the same capability to other servers.

A remembered grant is not permanent ownership by the server. The player must
be able to review and revoke stored grants.

When a registration begins requiring a new capability, the new requirement
must be presented to the player. A changed script hash is not permission to
expand its access silently.

## Revocation

Revoking a permission takes effect at the client enforcement boundary. Future
operations using the capability fail with a permission-denied error.

Revocation must also trigger cleanup of resources whose continued existence
depends on the revoked permission. For example, revoking microphone capture
must stop capture and prevent later chunks from being sent.

A running script must not retain an already-created privileged handle as a
way to bypass a newly revoked grant. Re-check permission when protected
operations occur, and invalidate dependent resources when a grant is
withdrawn.

## Capability denial is not a script crash

Permission denial is an expected result, not an unexpected runtime failure.
A script can handle it and disable the affected feature:

~~~javascript
try {
    pjb.call("microphone.start", { sample_rate: 16000, channels: 1 });
} catch (error) {
    if (error.code === "PERMISSION_DENIED") {
        pjb.logger("voice").warn("Microphone permission is required");
    } else {
        throw error;
    }
}
~~~

Do not hide all errors around a feature. A missing microphone device, malformed
argument, or host failure should remain distinguishable from a player's
permission decision.

## Server-side inspection

Python can inspect the permissions currently granted to a player's client:

~~~python
session = client.session(player)

granted = await session.permissions.current()
has_raycast = await session.permissions.is_granted("raycast.cast")

if not has_raycast:
    player.send_message("Enable client raycast permission to use this feature.")
~~~

A permission snapshot is useful for deciding which optional features to
offer. It is not a replacement for the client's enforcement check: grants
can change after the snapshot is read.

## Design rules

- The player grants permissions to a particular server.
- Requirements are declared clearly and requested deliberately.
- Initial requirements are visible before joining.
- Runtime requests are additive.
- A denial does not implicitly prevent joining.
- Revocation takes effect at the client boundary and cleans up dependent work.
- A cached script or resource never carries consent by itself.

For the complete set of operations and their required grants, see
[Capability reference](capabilities.md).
