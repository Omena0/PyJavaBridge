---
title: Installation and connection
subtitle: Preparing a player client and a PyJavaBridge server
---

# Installation and connection

Client scripts require PJBClient on the player's Minecraft installation. The
server plugin alone cannot execute code on a vanilla client.

This page describes the installation relationship and the checks to make
before debugging a script.

## Player requirements

The player needs:

- A Minecraft version supported by the PJBClient release being used.
- A compatible Fabric Loader installation.
- The matching PJBClient Fabric mod in that installation's `mods` directory.
- A connection to a server running a compatible PyJavaBridge release.

Use a PJBClient build intended for the same project release as the server
plugin. Do not assume that any arbitrary client-mod build is wire-compatible
with any server-plugin build.

The client mod is installed once by the player. A server does not distribute
or install Fabric mods automatically.

## Server requirements

The server needs PyJavaBridge installed and its client-mod integration
enabled. The server must be able to establish the configured client
connection to players.

The exact transport and endpoint configuration are deployment details. Use
the server configuration reference and release notes for the release you have
installed. Do not copy a port or protocol value from an older deployment
guide into a newer release without checking it.

A server can continue to run ordinary Python scripts when a particular player
does not have PJBClient. Client functionality is available only when that
player has a compatible client session.

## First connection

When a player joins, the server and client establish a PJB client session.
The server can then synchronize registered scripts and resources and make
client capabilities available subject to the player's grants.

A script should not treat a player being online as proof that the PJB client
is connected. Check the client session before attempting optional client
work:

~~~python
from bridge.client_mod import client

session = client.session(player)

if await session.is_available():
    await session.sync_scripts()
else:
    player.send_message(
        "Install or enable PJBClient to use this feature."
    )
~~~

A session object is a handle for a player. It is inexpensive to create; it
does not establish a network connection or install the client mod.

## Permissions on first use

The server advertises the capabilities its features require. The player can
review and grant those permissions for that server.

A denied permission does not automatically mean that the player cannot
join. A feature that requires a denied capability must remain unavailable,
and the server may choose to refuse or end the session when a permission is
genuinely mandatory.

Runtime permission requests are additive. They ask for capabilities that are
not already granted and must not silently revoke permissions the player
previously accepted.

Read [Permissions](../security/permissions.md) before designing a client
feature that reads player data, captures input, accesses the microphone, or
changes the client.

## Verify the installation

Use a small client script before debugging more complex features:

~~~python
from bridge.client_mod import client

client.scripts.register(
    "installation-check",
    'pjb.logger("install").info("PJBClient connected")',
    auto_start=True,
    capabilities=["logger.info"],
)
~~~

The script should run after the player has accepted the required grant. The
server-side API can also inspect the session:

~~~python
session = client.session(player)
available = await session.is_available()

if not available:
    player.send_message("PJBClient session is not available.")
~~~

A successful registration call alone does not prove that the client accepted
the grant or that the script reached its ready state.

## Common failure categories

| Symptom | What to check |
| --- | --- |
| No client session | Mod installation, loader compatibility, client connection, and server integration settings |
| Permission denied | Capability name, server requirements, and the player's saved grant |
| Script never starts | Startup mode, required capabilities, source revision, and client diagnostics |
| Script starts then stops | Script errors and the failing capability call |
| Script works only after reconnect | Whether a changed registration is intentionally applied on the next join |
| Custom messages time out | Whether both sides use the same channel and payload schema |

Do not fix a permission error by removing the capability check. Fix the
registration, consent flow, or feature behavior.

## Updating the client mod

When updating the server plugin, update PJBClient to a compatible release as
well. Keep a known-good pair of artifacts for diagnosing regressions.

A client update should not erase a player's explicit permission decisions
without a deliberate migration policy. Registration caches and permission
stores are separate concepts: changing script source should not imply
consenting to new capabilities.

## Operational security

Only install PJBClient from a source you trust. Client scripts are supplied by
the server, and the player is the authority that grants their capabilities.

Do not tell players that a script is harmless merely because it runs in a
sandbox. Explain the requested capabilities in terms they can understand,
especially for input observation, player data, inventory access, microphone
capture, and client-side actions.
