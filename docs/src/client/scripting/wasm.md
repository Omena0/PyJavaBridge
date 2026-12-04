---
title: WebAssembly scripts
subtitle: Compile other languages to a client program hosted by PJB
---

# WebAssembly scripts

WebAssembly lets a client feature be written in a language other than
JavaScript while still using the PJB client host.

A WebAssembly module is not a separate native Minecraft mod. It runs inside
the client scripting environment and reaches Minecraft functionality
through the same permission-checked PJB capability interface.

## The programming model

The module owns its application logic. PJB owns the host environment and
provides controlled imports for capabilities, logging, time, randomness, and
the module's memory interface.

The module must not assume that it can import arbitrary operating-system
functions. Filesystem access, unrestricted sockets, process creation, and
direct Minecraft Java access are not part of the WebAssembly contract.

~~~text
Compiled program
      |
      | WebAssembly module
      v
PJBClient WebAssembly host
      |
      +---- memory and value conversion
      |
      +---- permission-checked PJB capabilities
      |
      +---- client events and lifecycle
      |
      v
Minecraft client
~~~

## Use the same capability model

A WebAssembly script requests the same conceptual capability set as a
JavaScript script. Permission checks do not become weaker because the source
language is different.

The server registration should declare the required capabilities. The
module must also declare or use the host's supported declaration mechanism
so that the client can validate the actual requirements.

Do not create a second permission registry specifically for WebAssembly.

## Host interface

The client host provides a narrow ABI for capability calls and result
handling. The adapter exposes operations equivalent to:

| Import | Responsibility |
| --- | --- |
| Host memory | Buffer for arguments and returned values |
| Capability call | Invoke a named PJB capability with structured arguments |
| Result length | Read the size of a stored call result |
| Result copy | Copy result bytes into module memory |
| Result release | Release a result buffer after it has been consumed |
| Logging | Send a diagnostic message through PJB |
| Time | Read host time |
| Randomness | Obtain host-provided random values |

The exact import module names, function signatures, memory limits, and entry
point names are ABI details. They must be versioned and documented alongside
the toolchain for the PJBClient release being targeted. Do not assume that a
WASM binary compiled for one runtime ABI is automatically compatible with
a different release.

The current adapter recognizes common exported entry points such as
`pjb_main`, `main`, `run`, and `_start`. Treat that as compatibility
behavior until the versioned ABI is published as a formal compiler target.

## Value exchange

Arguments and results cross the host boundary as structured values. A module
must validate lengths and bounds before reading data from its linear memory.

A typical call follows this conceptual sequence:

1. Serialize a capability name and argument object into module memory.
2. Call the PJB host import with the pointer and byte length.
3. Receive a result identifier.
4. Query the result length.
5. Copy the result into module memory.
6. Decode the returned value.
7. Release the host-side result when finished.

Do not retain host result identifiers indefinitely. Do not read past the
returned length, and do not assume a result remains valid after it has been
released.

## Registering a WebAssembly module

The server registers the source in the same way as other client scripts. The
registration metadata identifies the format and the required capabilities:

~~~python
from bridge.client_mod import client

client.scripts.register(
    "wasm-feature",
    wasm_source,
    auto_start=True,
    capabilities=["logger.info", "raycast.cast"],
    metadata={
        "format": "wasm",
        "description": "A WebAssembly client feature",
    },
)
~~~

The value supplied as source must use the encoding and representation
expected by the compatible PJBClient release. If the build pipeline stores a
binary as base64 text, preserve it exactly; do not treat arbitrary binary
bytes as UTF-8 source code.

## Keep the host surface small

The host should expose only the operations a module needs. Do not add a
generic JNI or reflection bridge as a shortcut to missing capabilities.

When a module needs a new Minecraft operation, add a PJB-owned capability,
define its permission, and expose it consistently to JavaScript and
WebAssembly.

This keeps language choice independent of the client implementation.

## Memory and resource limits

WebAssembly linear memory is bounded by the runtime. Modules must handle
allocation failure and avoid retaining buffers that are no longer needed.

The public design does not currently define a universal CPU-time quota or a
hard preemption guarantee for arbitrary client code. Do not write a program
that assumes the host can interrupt an infinite loop safely. Keep entry
points bounded and yield through supported event-driven work rather than
blocking the host.

Numeric memory limits are runtime-version details, not a promise that every
release permits the same maximum allocation.

## Errors

A failed host call must be surfaced as a result or error that the module can
inspect. Permission denial, invalid input, unavailable client state, and
capability execution failure should remain distinguishable.

Do not collapse every failure into a zero return value. A zero value may be a
valid pointer, count, or numeric result depending on the ABI.

## Toolchain workflow

A practical build workflow is:

1. Write the feature in a language with a WebAssembly target.
2. Compile to the module format supported by PJBClient.
3. Validate imports and exports against the PJBClient ABI version.
4. Register the module from Python with its required capabilities.
5. Test it on a client with the matching PJBClient release.
6. Test denial and missing-capability behavior, not only the successful path.

Keep the generated module and its source under version control where
appropriate. The server should distribute a reproducible source revision, not
a module that changes without a new content identity.
