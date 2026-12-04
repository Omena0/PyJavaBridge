---
title: Server-list client status
subtitle: Advertise capabilities and provide rich status before a player joins
---

# Server-list client status

The status registry customizes the information a PJBClient-aware server can
advertise in the multiplayer server list. It can provide rich MOTD text,
graphics, player counts, feature flags, and client-script requirements.

This status exchange happens before a player joins. It is not a client
execution session and must not be used to send private data.

## Register advertised permissions

Use `client.status.register_permissions` to advertise the capabilities a
player may be asked to grant when they connect:

~~~python
from bridge.client_mod import client

client.status.register_permissions([
    "script.run",
    "draw.2d.text",
    "events.keydown",
])
~~~

The advertised requirements should reflect the features the server actually
provides. A broad list of optional capabilities makes the consent prompt
harder to understand.

## Advertise a client script

A status script is a script included in server-list feature advertisement:

~~~python
client.status.register_script(
    "server-preview",
    PREVIEW_SOURCE,
    capabilities=["logger.info"],
    metadata={"description": "Server preview"},
)
~~~

Use the regular script registry for the full script distribution lifecycle.
Status advertisement and script registration have related purposes but are
different operations.

## Respond to status requests

A server can register a handler to customize each status response:

~~~python
from bridge.client_mod import RichLine, RichMotdText, RichSpan, StatusResponse, client

@client.status.on_request
def on_status(event):
    return StatusResponse(
        motd=RichMotdText(lines=[
            RichLine(spans=[
                RichSpan("PyJavaBridge", color="#55aaff", bold=True),
                RichSpan(" — Python on Minecraft", color="#ffffff"),
            ]),
            "Client scripts available",
        ]),
        server_name="Example Server",
        features=["client-scripts", "rich-status"],
    )
~~~

A handler receives the remote address and client-reported status data in its
event. It should be fast and should not perform blocking network or disk work
for every ping.

Return `None` to preserve the default status. Return a
`StatusResponse` or compatible mapping to replace the custom fields for that
request.

## Rich MOTD types

The status API provides structured classes for formatted text:

| Type | Purpose |
| --- | --- |
| `RichGradient` | Horizontal color gradient between two colors |
| `RichSpan` | Text run with color and formatting |
| `RichLine` | Plain text line or a sequence of styled spans |
| `RichMotdText` | Up to two MOTD lines and an optional background image |
| `StatusResponse` | Full set of custom server-list fields |

A span can specify color, gradient, bold, italic, underlined,
strikethrough, or obfuscated formatting. A gradient takes precedence over a
solid color for that run.

## Images

A rich MOTD may include a PNG background banner. The server-list icon may
also be customized with a PNG favicon. Respect the documented dimension and
encoded-size limits before registering images.

Do not provide image data that is larger than the client is expected to decode.
Invalid or oversized images should fall back cleanly to the normal server-list
presentation.

## Status fields

The response may include:

- MOTD lines and rich text runs.
- A background banner image.
- A server-list icon.
- Server name.
- Online and maximum player counts.
- Feature flags.
- Additional JSON-compatible values.

Use `extra` only for documented extensions understood by the client. A field
unknown to an older client should not break the rest of the response.

## Status scripts and permissions

Status registration is a pre-join advertisement. It does not prove that the
client will later connect, accept a permission, download the script, or run
the source successfully.

Do not put per-player state or private server data in an unauthenticated
status response. Status metadata is visible to anyone who can query the
server-list endpoint.

## Remove advertisements

Remove a status script or permission set when the corresponding feature is
no longer offered:

~~~python
client.status.unregister_script("server-preview")
client.status.unregister_permissions(["draw.2d.text"])
~~~

This does not automatically unregister a normal client-script registration
created through `client.scripts`. Keep the two registries' ownership clear.

## Design and operational rules

- Advertise only capabilities that a player may reasonably be asked to grant.
- Keep status handlers fast and deterministic.
- Do not expose private player data in a pre-join response.
- Validate encoded image size and dimensions.
- Preserve the vanilla server-list experience when the client does not
  understand a custom field.
- Treat status data as discovery metadata, not as a connected client session.
