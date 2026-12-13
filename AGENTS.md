
# Repository Guide for Coding Agents

This file is the entry point for agents working in PyJavaBridge. Read it before changing code. It describes the repository as it exists on the default branch and points to the sources of truth for implementation details.

## 1. Project identity

**PyJavaBridge (PJB)** is a Minecraft server plugin that lets server owners write Python scripts which interact with the Minecraft server through a Python API. It also provides server-to-client functionality through the separate **PJBClient** Fabric mod and a client scripting runtime.

The repository is a multi-runtime project:

- A Java 21 Paper plugin owns server integration, script processes, event dispatch, object serialization, and client connectivity.
- A Python runtime is bundled as resources inside the plugin and provides the script-facing API.
- Client-side JavaScript/WebAssembly scripting and its protocol are integrated on the server side; the Fabric client implementation is maintained in the separate PJBClient repository.
- Documentation, Python stubs, examples, and several layers of tests live alongside the implementation.

Do not mistake the current API for the intended final API. The project is undergoing a deliberate API/backend redesign. The design documents describe the target; source code describes what currently exists. Keep those two states distinct when implementing or reviewing changes.

## 2. Read these first

Read in this order when entering the project:

1. `README.md` — project overview, supported versions, basic usage, build/deployment notes.
2. `design_docs/zen.md` — non-negotiable product/API principles.
3. `design_docs/design.md` — working specification. It distinguishes settled contracts from open design questions.
4. `design_docs/todo.md` — implementation work derived from the specification.
5. `.github/instructions/codebase-info.instructions.md` — existing repository-specific coding and documentation guidance.
6. `tests/integration/README.md` and `tests/integration/API_COVERAGE.md` — test architecture and the observable behavior currently covered.
7. Relevant pages under `docs/src/` and the implementation files named below.

The Zen document is the concise statement of direction. The design document is more detailed and may contain unresolved decisions. The TODO is a work list, not proof that a feature exists. Verify implementation claims in source and tests.

## 2.5. How to acquire knowledge

### When you know what you want to know

For quick docs search for a specific API use `./pjb search <query>` or for event names `./pjb events <query>`.

For example, to search for a class, the query is just the name of the class. For a field or method, `class.field`.

Examples:

- Well defined: `./pjb search Player`,
- Well defined but returns other matches: `./pjb search Player.name`
- Loosely defined: `./pjb search Player.set`
- Unscoped search: `./pjb search break`

The pjb script searches the entire public API documentation, and returns well-formatted markdown.
It is often very accurate when you know what you are looking for.

### When you don't

You can search the documentation manually at `docs/src/**` or look at the source code.

You can also use web search for questions about something that isn't about PyJavaBridge.

## 3. Product principles and design constraints

These are important when making API or architecture decisions:

- **Python-first API:** users should write Python, not Java/Bukkit translated into Python syntax. PJB owns the abstractions; Paper/Bukkit and client internals are implementation backends.
- **Low ceremony:** a typical script should need little more than `from bridge import *`. Common APIs belong in the root namespace; specialist functionality belongs in focused modules or extensions.
- **Pythonic surface:** prefer properties, decorators, context managers, useful exceptions, iterators, and accurate typing. Use runtime annotation inspection only when behavior needs it (for example command parsing).
- **Synchronous properties:** property access must return a current, valid value without requiring `await`. PJB is responsible for making the data valid. A user-created copy is only a snapshot and cannot retain the live property's validity guarantee.
- **Asynchronous operations:** bridge operations start when called and return awaitables representing their eventual result or exception. A caller may await immediately, retain and await later, or intentionally discard the awaitable. Do not confuse this with property access.
- **Faithful events:** every registered handler is invoked unless that registration explicitly opts into rate limiting. Do not introduce silent event dropping as an overload strategy.
- **Synchronous event waits:** events whose outcome needs a Python decision may delay the server main thread. The global wait limit and per-event/handler override govern how long Java waits; timeout means Java stops waiting, not that Python execution is cancelled.
- **Tick lifecycle:** expose actual vanilla tick phases through PJB-owned types. Do not expose Bukkit-shaped scheduling concepts as the user API. The full phase inventory is version-sensitive and must be researched against the supported vanilla lifecycle.
- **Script ownership:** PJB-managed registrations and work belong to the server script that created them and are cleaned up on unload. Loading is execution of the module body, not a transactional plugin-install process. External world changes are not rolled back.
- **Independent client lifetimes:** client scripts are separate from server-side Python scripts. Stopping a client script and unregistering it are distinct operations. A Python script unloading must not implicitly unregister client scripts it previously registered.
- **Explicit permissions:** client capabilities are granted to a server by the player, scoped to that server. Runtime requests should request missing permissions rather than silently broaden grants.
- **Performance must preserve correctness:** coherent state and event delivery take priority over hiding latency with stale values or lossy throttling. Measure the actual bottleneck before changing transports or scheduling.

When the implementation conflicts with these principles, do not silently treat the implementation as the intended design. Identify the discrepancy, consult the specification/TODO, and make the scope of the change explicit.

## 4. Repository layout

### Root

- `build.gradle`, `settings.gradle`, `gradle.properties`: Gradle build, Paper dependency, Java toolchain, shading, integration task, and optional composite inclusion of PJBClient.
- `gradlew`, `gradlew.bat`, `gradle/wrapper/`: Gradle wrapper.
- `src/`: production Java and bundled runtime resources, plus Java unit tests.
- `tests/`: Python runtime tests and Paper/Mineflayer integration tests.
- `docs/src/`: documentation source.
- `docs/config.json`: configuration for the external fr-docs documentation builder.
- `docs/site/`: generated documentation output/cache. Do not hand-edit generated files; edit `docs/src/`.
- `design_docs/`: project design documents and TODOs.
- `examples/`: example server scripts and dungeon room assets.
- `pjb`: small Python CLI for searching documentation and listing event names.
- `releases/`: historical release JARs. Do not update these during ordinary development.
- `.github/workflows/`: CI and documentation deployment.
- `.github/instructions/`: repository-specific instructions.
- `client_mod/`: optional, independent PJBClient checkout. It is gitignored and is not part of this repository's ordinary source tree.

### Java plugin

Production Java is under `src/main/java/com/pyjavabridge/`:

- `PyJavaBridgePlugin.java`: Bukkit plugin entry point; configuration, runtime setup, script lifecycle, main-thread task pump, commands, client bridge startup/shutdown.
- `BridgeInstance.java`: per-script Java bridge instance; process management, message handling, dispatch, registrations, pending events, and script lifecycle.
- `BridgeSerializer.java`: Java/Python value conversion, proxy metadata, and object-handle serialization.
- `BridgeWriter.java`: bounded ordered writer for the Python process pipe. Its backpressure/failure behavior is part of protocol correctness.
- `EventDispatcher.java`: event payload extraction, event result/cancellation handling, and wait/timeout behavior.
- `event/`: event subscription and pending-event state.
- `facade/`: focused Java-side API handlers/facades for common operations.
- `client/`: client-mod transport, protocol, session binding, permission and capability forwarding.
- `util/`: registries, task helpers, debug support, entity spawning, enum conversion, UUID resolution, and probe path validation.

The Java side uses Paper APIs and contains reflective compatibility/dispatch paths. Reflection in this backend does not imply that users should need Java reflection through the public Python API.

### Bundled Python runtime

The runtime is shipped from `src/main/resources/python/`:

- `runner.py`: process entry point. Reads runtime/script paths from environment and starts the bridge bootstrap.
- `bridge/__init__.py`: package initialization, curated imports, print redirection, bootstrap, and script-level globals.
- `bridge/__init__.pyi`: root public type stub. Keep it synchronized with the runtime exports.
- `bridge/connection.py`: stdin/stdout framing, serialization negotiation, pending calls, responses, event delivery, batching, and connection lifecycle.
- `bridge/decorators.py`: `@event`, `@command`, `@task`, `on_tick`, and `@preserve` registration.
- `bridge/wrappers.py`: proxy objects for Bukkit/Paper values and entities.
- `bridge/types.py`: shared type primitives, enum values, bridge-call abstractions, and event types.
- `bridge/errors.py`: Python exception hierarchy and Java error conversion.
- `bridge/helpers.py` / `bridge/utils.py`: higher-level helpers and conversion/parsing utilities.
- `bridge/api.py`: public helper APIs such as inter-script messaging and raycast.
- `bridge/client_mod/`: Python-facing API for registering, controlling, and communicating with client functionality.
- `bridge/extensions/`: optional high-level gameplay and utility systems. Import them from `bridge.extensions`, not by making the root namespace indiscriminately larger.

The runtime is a resource package rather than a separately installed PyPI package. For local Python tests and type checking, use `PYTHONPATH=src/main/resources/python`.

### Client integration

The server-side client integration is under `src/main/java/com/pyjavabridge/client/` and the Python-facing surface is under `src/main/resources/python/bridge/client_mod/`.

The actual Fabric mod is in the separate repository [Omena0/PJBClient](https://github.com/Omena0/PJBClient). CI checks it out into `client_mod/`. To run the unified integration task locally, clone it into that exact directory:

```bash
git clone https://github.com/Omena0/PJBClient client_mod
```

Do not add PJBClient source to this repository or make ordinary Paper plugin builds depend on that checkout. The root `settings.gradle` includes it as a composite build only when the directory and its `settings.gradle` exist.

### Tests

- `src/test/java/`: JUnit tests for Java utilities, writer behavior, and client transport/protocol logic.
- `tests/python_runtime/`: deterministic Python runtime tests.
- `tests/integration/`: Node.js + Mineflayer functional tests against a real Paper server. Python fixtures exercise the public API through the actual plugin process.
- `tests/integration/fixtures/`: JavaScript, Python, and WebAssembly fixtures.
- `tests/integration/scripts/`: scripts installed into the test server.
- `tests/integration/specs/`: functional and regression assertions.
- `tests/state.md`: a recorded test-state snapshot; treat it as historical evidence, not live CI status.
- `tests/integration/API_COVERAGE.md`: behavior-level test inventory. Update it when functional coverage changes.

## 5. Runtime architecture and protocol

### Server scripts and processes

The plugin creates its data directory and runtime under `plugins/PyJavaBridge/`, including `scripts/`, `scripts/client/`, and `runtime/`. Server Python scripts are discovered from the scripts directory. Each server script runs in its own Python OS process / bridge instance.

The process is launched through `runner.py`. Python stderr is inherited for console output. **Python stdout is reserved for the bridge protocol.** The runtime overrides `print()` to write to stderr. Do not use raw `sys.stdout.write`, logging handlers targeting stdout, or subprocess output forwarding to stdout from runtime code.

### Python ↔ Java pipe

The current server bridge uses framed stdin/stdout IPC:

- Each frame has a 4-byte big-endian unsigned payload length followed by the serialized payload.
- The initial format handshake is JSON. The Python side prefers MessagePack when `msgpack` is installed and otherwise uses standard-library JSON (with a console performance warning). Do not add `orjson` as a fallback.
- Java uses the shaded `msgpack-core` implementation when MessagePack is negotiated and Gson for JSON.
- Python has a reader thread for inbound frames and an asyncio event loop for user code/coroutine completion. Java has a per-script bridge reader/dispatch thread and queues work that must execute on the server thread.
- Calls that are safe off the main thread may execute on the bridge thread; most Bukkit/Paper operations must be marshalled to the server thread.
- Object proxies refer to Java objects through integer handles managed by the Java object registry. Handle lifetime/release behavior matters; avoid introducing unbounded registries or retaining large server objects unnecessarily.
- `server.frame()` and `atomic()` are explicit batching/transaction-like contexts in the current runtime. Do not assume ordinary calls are automatically grouped by an arbitrary small timeout; inspect `connection.py` and the Java writer before changing batching.
- The Java `BridgeWriter` is bounded and ordered. Critical frames and non-critical notifications have different overflow behavior. Review the writer implementation before changing event delivery, deadlines, or queue limits.

The pipe transport is an implementation detail, not a public API commitment. The design documents explicitly leave room for replacing serialization/IPC (including shared-memory approaches) without changing the user-facing API.

### Client transport

Client communication is a distinct protocol from the server Python pipe. The server implementation includes plugin-channel handling and a proto-v2 TCP transport. The TCP framing header contains magic, transport version, packet type, flags, request ID, body length, and a MessagePack body. Protocol constants and codecs are centralized in `ClientModProtocol`, `ClientModTcpCodec`, and `ClientModFrameCodec`.

The server config exposes client TCP binding, connection/frame/rate limits, idle timeout, and server-list status customization. Read `src/main/resources/config.yml` and the client protocol documentation before changing any wire behavior. Changes to client packet types or compatibility must be coordinated with the separate PJBClient repository and its tests.

## 6. Important current implementation details

These are observations about the current code, not necessarily the final intended design:

- The README currently describes Paper/Minecraft 1.21.11, Java 21, Fabric Loader 0.17.3, and Python 3.12+. The integration workflow currently sets up Python 3.11. Treat this as a version-policy discrepancy to resolve deliberately; do not casually change one side.
- The Gradle build compiles against Paper API `1.21.11-R0.1-SNAPSHOT` by default, with `-PpaperVersion` override support.
- `build.gradle` sets the Java toolchain and bytecode release to Java 21. The distributable is the Shadow JAR; the plain JAR task is disabled and MessagePack classes are relocated under `com.pyjavabridge.libs.msgpack`.
- Project version defaults to `dev`; release automation can supply `-PprojectVersion` or `PJB_VERSION`.
- `build` has a `copyPluginJar` finalizer. That task only deploys for local OS user `omena0`; use `shadowJar` for a build that should not trigger the local deployment hook.
- The integration task requires Paper and Fabric Loader JAR paths and a PJBClient checkout under `client_mod/`. Ordinary plugin builds do not require PJBClient.
- The configuration currently defines a 30,000 ms async event timeout, a 10 ms synchronous event wait timeout, a 100 ms explosion batch timeout with a 10 ms synchronous cap, and a 16 MiB maximum bridge message size. Defaults and comments are in `src/main/resources/config.yml`; runtime validation/loading is in `PyJavaBridgePlugin.java`.
- Current `@event` implementation supports priority, `once_per_tick`, `throttle_ms`, and `non_blocking`. The design spec's per-handler synchronous timeout override (including `None`) is a target contract; do not assume it is already implemented.
- Current Python wrappers and documentation contain a mixture of synchronous properties, awaitable methods, and older API conventions. The intended state-validity guarantee in `design_docs/zen.md` is stronger than simply caching serialized fields. Do not claim that guarantee is already satisfied without tracing all mutation/invalidation paths.
- The current event writer has a drop policy for non-critical notifications when its bounded queue is full. This must be considered against the no-silent-event-loss design contract. Do not "fix" overload by adding rate limiting unless explicitly requested by the API/user.
- The docs describe reflection fallback and expose a `reflect` helper. Reflection is an existing low-level escape hatch, but the intended product direction is that normal users should not need it. Missing high-level coverage should be treated as an API gap.
- The root repository contains the server-side client protocol implementation, but not the PJBClient Fabric source. Never infer client behavior solely from the server-side adapter.

## 7. Build, test, and development commands

Run commands from the repository root unless noted.

### Java plugin build and unit tests

```bash
# Build the distributable plugin JAR (Java 21, Paper 1.21.11 API)
./gradlew shadowJar --console=plain

# Java unit tests
./gradlew test --console=plain

# General Gradle verification/build (may run the local copyPluginJar finalizer)
./gradlew build --console=plain
```

The output JAR is under `build/libs/`. The plain JAR is disabled; use the Shadow JAR.

### Python runtime tests

```bash
PYTHONPATH=src/main/resources/python \
  python3 -m unittest discover -s tests/python_runtime -v
```

### Paper + Mineflayer integration tests

Requirements: Node.js, npm, a built plugin JAR, and a Paper server JAR (the harness can download/cache a configured Paper build when not explicitly supplied).

```bash
cd tests/integration
PJB_SERVER_JAR=/path/to/paper-1.21.11.jar npm test
```

The Node test runner is deliberately serialized: `--test-isolation=none --test-concurrency=1`. The suite reuses one Paper server and uses Mineflayer to inspect actual game state. See `tests/integration/README.md` for environment variables, diagnostics, and setup details.

### Unified Paper + Fabric client integration

Requirements: PJBClient checkout in `client_mod/`, Paper JAR, Fabric Loader JAR, and the dependencies described in the integration README.

```bash
./gradlew integrationTest \
  -PpaperJar=/path/to/paper-1.21.11.jar \
  -PfabricLoaderJar=/path/to/fabric-loader.jar
```

The task builds the server plugin and PJBClient mod, then delegates to the client repository's integration test task. On headless Linux, the client test environment uses Xvfb.

### Type checking and docs search

```bash
# Search documentation for a symbol or API member
./pjb search Player
./pjb search Player.health

# List/filter known event names
./pjb events
./pjb events player
```

Pyright configuration is in `pyrightconfig.json`: the Python version is currently set to 3.12, the general mode is `standard`, and the client_mod Python package is configured as strict. There is no root pyproject/requirements file defining a universal formatter or linter command. Follow adjacent code style and do not invent a project-wide formatting command.

## 8. Documentation and type-stub maintenance

The documentation source is `docs/src/`. The generated site is built by the external [Omena0/fr-docs](https://github.com/Omena0/fr-docs) workflow configured by `docs/config.json`; this repository does not contain a local documentation build script. The GitHub Pages workflow delegates to that documentation tooling.

When changing public API behavior:

1. Update runtime implementation.
2. Update the matching type stubs (`.pyi`), especially `bridge/__init__.pyi` and the client_mod/extension stubs.
3. Update the relevant `docs/src/` page and examples.
4. Add or update tests at the appropriate layer.
5. Update `tests/integration/API_COVERAGE.md` if observable integration coverage changed.
6. Update design docs/TODO only when the intended contract or implementation status changed.

Do not edit `docs/site/` by hand. Do not treat generated docs or caches as implementation source.

## 9. Testing expectations

Prefer tests that prove externally observable behavior over tests that merely prove a method exists or returns without throwing.

- Java unit tests should isolate pure protocol, codec, queue, and utility behavior.
- Python runtime tests should cover framing, response/error handling, cleanup, type conversions, helper behavior, and client API validation without requiring Minecraft.
- Paper/Mineflayer tests should assert real world/player/inventory/entity state, actual packets/messages, or persisted files.
- Client integration tests should cover real client handshake, session binding, capability permissions, script/resource delivery, and runtime behavior in the PJBClient repository.
- Keep the integration suite serialized unless its shared-server state is made safely isolated.
- Preserve security regression tests and the test-mode boundary. The `/pjbtest` command is only registered when the server JVM is explicitly started with `-Dpjb.testMode=true`; a client argument must never enable test mode.
- Audio, microphone, and voice functionality may require hardware/audio devices; do not claim automated coverage where tests only exercise registration or protocol plumbing.

Read the test fixture and assertion together. `tests/state.md` can become stale; current test results come from running CI/tests.

## 10. Security and reliability rules

- Read `SECURITY.md` before changing trust boundaries, client transport, authentication/session binding, permissions, script loading, or filesystem paths.
- Treat client-supplied names, UUIDs, packet fields, request IDs, file paths, script identifiers, and payloads as untrusted.
- Client-mod event data, the client-supplied fields in `client_mod_status_request`, and results returned from client requests must remain plain application data; never pass them through the trusted bridge-marker decoder for `__handle__`, `__uuid__`, or `__enum__`.
- Preserve the authenticated TCP session binding flow and nonce checks. Do not bind a client socket to a player based only on a claimed username/UUID.
- Preserve message/frame/connection/rate/pending-request limits. Avoid unbounded queues, maps, registries, or executor growth.
- Keep test probes gated by server-side configuration/JVM state and validate probe paths before file access.
- Avoid running Bukkit/Paper APIs from arbitrary worker/bridge threads unless the specific operation is known to be thread-safe.
- Do not let malformed frames, one client script failure, one Python script exception, or a stale entity handle crash unrelated sessions/scripts.
- Keep protocol output isolated from user stdout. A stray byte on the Python protocol stream can corrupt the connection.
- Do not log secrets, permission tokens, raw credentials, or unnecessarily large user payloads.

## 11. Change workflow for agents

Before editing:

1. Identify whether the task changes the public Python API, Java backend, Python runtime, client protocol, docs, or tests.
2. Read the relevant design contract and current implementation.
3. Trace the full path across runtimes where applicable. A Python wrapper change may require Java dispatch, serialization, stubs, docs, and integration tests.
4. Check whether PJBClient must change in its separate repository.
5. Establish the current behavior with focused tests or source inspection before refactoring.

While editing:

- Keep Java and Python wire contracts synchronized.
- Preserve backward compatibility unless the task explicitly authorizes a breaking redesign.
- Prefer PJB-level abstractions over leaking Bukkit/Paper types.
- Avoid speculative architecture and unrelated cleanup.
- Do not weaken event delivery, property freshness, security boundaries, or failure visibility to improve benchmarks.
- Do not add a dependency without checking whether the existing standard library or current dependencies suffice.
- Keep changes localized, typed, documented, and covered by tests.

Before finishing:

1. Run the narrowest relevant tests, then broader tests where practical.
2. Report tests that were not run and why (missing Paper/Fabric artifacts, missing PJBClient checkout, hardware requirement, etc.).
3. Update docs, stubs, examples, and coverage inventory when the public API or observable behavior changes.
4. Summarize changed files, behavior, test results, and any unresolved design decisions.

## 12. Useful source references

- [Repository](https://github.com/Omena0/PyJavaBridge)
- [Project documentation](https://omena0.github.io/PyJavaBridge/)
- [PJBClient repository](https://github.com/Omena0/PJBClient)
- [Design specification](design_docs/design.md)
- [Zen](design_docs/zen.md)
- [Implementation TODO](design_docs/todo.md)
- [Integration test guide](tests/integration/README.md)
- [Functional coverage inventory](tests/integration/API_COVERAGE.md)
