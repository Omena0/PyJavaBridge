---
title: Sandbox and isolation
subtitle: Client scripts use a constrained host, not arbitrary client internals
---

# Sandbox and isolation

PJBClient executes server-provided JavaScript and WebAssembly on the player's
machine. The host must give scripts enough access to build useful Minecraft
features without turning a server connection into unrestricted access to the
player's computer.

The sandbox is part of the public security model. It is not merely an
implementation detail or a convenience wrapper.

## Trust boundaries

There are three distinct parties:

- The player owns the client computer and decides which server receives
  capability grants.
- The server provides scripts and feature-specific application data.
- PJBClient enforces the host API, permission checks, and execution boundary.

The server is not trusted simply because the player joined it. A client script
must not inherit the server's authority over the player's computer.

## Allowed interaction

A script interacts with Minecraft through PJB-owned host operations:

~~~javascript
pjb.capabilities(["draw.2d.text"]);

const label = pjb.draw_2d.text({
    text: "Connected",
    x: 0.02,
    y: 0.02,
    color: "#ffffff"
});
~~~

The host validates the operation, checks the grant, and then performs the
requested client action.

The public sandbox API is intentionally narrower than the Java APIs used to
implement the mod. Scripts do not receive Minecraft Java object references,
Fabric entry points, class loaders, or reflection APIs.

## Disallowed ambient authority

A normal client script must not gain unrestricted access to:

- The host filesystem.
- Arbitrary process creation or command execution.
- Unrestricted sockets or arbitrary network destinations.
- Java reflection, class loading, or direct Minecraft internals.
- Native code or JNI.
- Other scripts' private execution state.
- Client files belonging to unrelated servers or programs.

A capability may provide a narrowly scoped operation that uses a platform
resource internally. That does not grant the script general access to the
underlying operating-system facility.

For example, `resources.fetch` reads a resource registered by the connected
server. It must not be implemented as arbitrary filesystem or URL access.

## A shared runtime with script-owned state

Client scripts use a common PJB sandbox and host interface. Each registration
still has its own execution identity and owned resources.

The common host provides consistency: capability names, permission checks,
event semantics, and data conversion do not depend on which script language
was used.

Script-owned state remains distinct. One script must not be able to mutate
another script's globals, timers, handlers, or private storage merely by
guessing a name.

Cross-script communication or lifecycle control must use explicit PJB APIs.
Do not expose private runtime objects or internal process identifiers as a
public communication mechanism.

## JavaScript and WebAssembly

JavaScript is the host-facing integration layer. It receives the global
`pjb` API and can register event handlers, create timers, and call
capabilities.

WebAssembly modules use a constrained host ABI. They exchange values through
module memory and call the same permission-checked capability layer.

The two languages do not get different security models. A capability that is
allowed to JavaScript must be checked the same way when invoked by
WebAssembly.

## Capability checks

The host checks permission at the point where a protected operation occurs.
This is important for long-lived activities such as microphone capture,
input subscriptions, audio streams, and event handlers.

A permission check at script startup is not sufficient. A player's grant may
change while the script is running.

When access is revoked, the host must invalidate dependent resources and
reject future operations. A script cannot keep an active privileged handle
after the player removes the permission that authorizes it.

See [Permissions and consent](permissions.md) for the player-facing model.

## Resource ownership

Every host resource has an owner and a cleanup rule.

Execution-owned resources include:

- Event subscriptions.
- Timers.
- Keybind observers.
- Temporary UI surfaces and components.
- Audio streams and microphone captures.
- Drawing handles and animation handles.
- Pending requests and asynchronous host results.

Stopping a script releases its execution-owned resources. Unregistering the
script additionally removes its persistent registration and cache identity.

A cleanup failure must be visible in diagnostics, but it must not prevent
unrelated scripts from continuing.

## Runtime failures

A script may throw during initialization or when processing an event. The
host attributes the failure to the owning script.

An unexpected exception must not crash the entire PJBClient runtime or other
scripts. The failed execution transitions to a stopped/failed state, and its
resources are cleaned up.

A failure in a shared host service is different from a script error. The host
should report the affected service and fail the relevant operations without
pretending that unrelated features succeeded.

## Resource and execution limits

The sandbox must bound memory, queued messages, pending host calls, and
resource counts. Expensive operations such as image decoding, large payload
conversion, and repeated world queries must have explicit limits.

The public API should not promise a specific memory ceiling or CPU quota until
the selected runtime can enforce it consistently across supported platforms.
A WebAssembly memory limit alone does not bound JavaScript heap use or time
spent inside a host call.

Scripts must be written to avoid unbounded loops and high-frequency work that
has no game-loop purpose. The host should expose diagnostic information when
resource limits or queue bounds are reached.

## Network and data handling

Application data is untrusted input even when it comes from the current
server. Validate payload shape and length before acting on it.

Client scripts should not treat a channel name as proof of message origin or
authorization. Permission checks govern protected client operations; an
application message schema governs feature behavior.

The PJB host must keep transport parsing separate from script execution.
Malformed frames or oversized payloads must be rejected before they enter the
script runtime.

## Sandbox review checklist

When adding a host operation, ask:

1. What data or action does it expose?
2. Which capability authorizes it?
3. Can it create work that outlives the initiating call?
4. Which script owns that work?
5. How is it released on stop, unregister, disconnect, or permission revoke?
6. What input size and execution bounds apply?
7. Can a malformed result or failed operation escape into another script?

A useful sandbox is one where common feature code is easy to write, while
ambient authority stays small and explicit.
