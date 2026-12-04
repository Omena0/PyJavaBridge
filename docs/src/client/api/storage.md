---
title: Client storage and resources
subtitle: Persistent script state, preferences, and server-provided assets
---

# Client storage and resources

Client-side features often need data that outlives a single event handler.
PJB provides distinct surfaces for script-private storage, player preferences,
and resources distributed by the server.

Do not mix these concepts into one unstructured key/value namespace.

## Script storage

Script storage belongs to a registered client script. It is suitable for
small pieces of state such as dismissed hints, local UI settings, and cached
feature choices.

~~~javascript
pjb.capabilities([
    "storage.get",
    "storage.set",
    "storage.list",
    "storage.delete"
]);

pjb.storage.set("hud-visible", true);

const visible = pjb.storage.get("hud-visible");
const keys = pjb.storage.list();

pjb.storage.delete("hud-visible");
~~~

Storage is namespaced by server and script identity. One server must not read
or overwrite another server's values, and one script must not gain access to
another script's private storage by guessing a key.

Keep values small and serializable. Storage is not a substitute for a database
or an unbounded cache.

## Persistence behavior

Script storage survives client disconnects and reconnects. Stopping a script
does not delete it. Unregistering the script follows the registration's
documented data-retention policy and should not leave orphaned data that can
never be accessed or removed.

A changed script source revision does not automatically erase user settings.
Migrations should be explicit and versioned by the script.

~~~javascript
const version = pjb.storage.get("schema-version") || 0;

if (version < 2) {
    migrateSettingsV2();
    pjb.storage.set("schema-version", 2);
}
~~~

A storage operation must either succeed or return an observable error. Do not
silently report success after a failed write.

## Client preferences

Client preferences are a separate convenience for user-facing settings that
are not private implementation details of one script.

~~~javascript
pjb.client.pref.set("theme", "dark");
const theme = pjb.client.pref.get("theme");
~~~

The Python session exposes the same preference surface:

~~~python
session = client.session(player)

await session.prefs.set("theme", "dark")
theme = await session.prefs.get("theme")
~~~

The preference namespace and server scope must be documented. Do not use
preferences to store secrets or server authorization tokens.

## Server resources

A server may register named resources for client scripts to fetch:

~~~python
from bridge.client_mod import client

client.resources.register(
    "ui/theme.json",
    b'{"accent":"#55aaff","scale":1.0}',
    content_type="application/json",
)
~~~

A client fetches the resource by its registered name:

~~~javascript
pjb.capabilities(["resources.fetch"]);

const resource = pjb.resources.fetch("ui/theme.json");
const encoded = resource.data;
~~~

The response includes the resource identity, content hash, content type, and
data representation. Binary data should be decoded according to the response
format rather than treated as arbitrary UTF-8 text.

## Content hashes and cache validation

Resources are owned and registered by the server. Cached resource instances
are stored and managed by the client.

The client uses a content hash to determine whether its local copy is current.
When the server advertises the same hash, the client can reuse the cached
resource. When the hash changes or the client has no copy, it fetches the new
content.

A server-provided time-to-live controls when the client revalidates the
resource identity. The TTL is a validation interval, not an instruction to
delete the resource immediately when the time expires.

## Updating and removing resources

When a resource changes, register the new content under the same stable name.
The changed hash signals that the old cached bytes should be replaced on the
next synchronization or revalidation.

Unregistering a resource removes it from future manifests. The client must
not treat a resource that is no longer registered as permanently available
server data.

Do not reuse one resource name for unrelated data formats. Use a stable
namespace such as `feature-name/config.json` or
`feature-name/textures/icons.png`.

## Size and validation

Resources are server-provided input. Validate names, lengths, content types,
and decoded dimensions before using them.

The client should enforce resource-size limits before allocating large
buffers or decoding image data. Scripts should handle a missing or invalid
resource without crashing the entire runtime.

Do not use resource fetching as a generic URL loader. A named resource is
available only because the connected server registered it.

## Choose the correct storage surface

| Need | Use |
| --- | --- |
| Small values private to one script | Script storage |
| Player-facing settings | Client preferences |
| Static data distributed by the server | Named resources |
| Shared game state or authoritative records | Server-side Python and server storage |
| Large external content | An application-specific, authenticated distribution design |

A client-side copy is a cache or local setting, not proof that the server's
authoritative state has changed.
