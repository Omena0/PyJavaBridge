# Integration tests

This directory has two separate real-environment tiers:

- **Paper + Mineflayer** (`specs/functional_*.test.mjs`): launches one isolated Paper server and connects real Mineflayer players. Each fixture invokes the public Python API through PyJavaBridge's script runtime; assertions use Mineflayer state, actual received chat, or persisted files.
- **Paper + Fabric client**: the independent `client_mod` repository's Gradle integration suite exercises the real client handshake, capability permission denial/grant, revocation, and client runtime. It is required only for client-side capabilities.

Neither tier treats method existence, invocation without an assertion, signatures, types, or a generic success response as functional coverage. The functional inventory is in `API_COVERAGE.md`.

## Run Paper + Mineflayer

The Paper + Mineflayer suite requires Node.js 24 or newer. From the repository root, build the plugin, then:

```bash
cd tests/integration
PJB_SERVER_JAR=/path/to/paper-1.21.11.jar npm test
```

`npm test` runs Node's test runner with concurrency 1. It reuses one Paper server for the suite and starts Mineflayer bots only where needed. By default Paper 1.21.11 build 132 is downloaded/cached under `.cache`; `PJB_TEST_PORT`, `PJB_SERVER_DIR`, `PJB_MC_VERSION`, and `PJB_PAPER_BUILD` can isolate or configure a run. The functional harness does not launch Fabric and uses `/pjbprobe`, distinct from the test-mode-only Java `/pjbtest` interface.

During development, run one or more selected specs instead of the full suite to shorten the feedback loop:

```bash
npm run test:one -- specs/functional_player.test.mjs
npm run test:one -- specs/functional_world.test.mjs specs/functional_server.test.mjs
```

Selected specs run in one Node process and share a single Paper startup, avoiding repeated startup cost when checking several areas. The runner keeps the same serialized server configuration and timeout as `npm test`.
To run one named test within a spec, pass Node's `--test-name-pattern` option:

```bash
npm run test:one -- --test-name-pattern='client settings expose booleans' specs/functional_player.test.mjs
```

This skips the other test bodies in that file; Paper startup is still required.

## Run Paper + Fabric client

From the `client_mod` repository:

```bash
./gradlew integrationTest \
  -PpaperJar=/path/to/paper-1.21.11.jar \
  -PfabricLoaderJar=/path/to/fabric-loader.jar \
  -PserverPluginJar=/path/to/pyjavabridge-dev.jar
```

Headless Linux runs use Xvfb. The Fabric test instance is isolated from personal Minecraft configuration. Keep the server-authoritative HELLO_ACK readiness gate and test-mode permission isolation enabled.

## Other tests

```bash
./gradlew test
PYTHONPATH=src/main/resources/python python3 -m unittest discover -s tests/python_runtime
```

The Java JUnit tests cover frame/protocol behavior, bounded writer/backpressure, probe path safety, and client rate limits. The Python runtime tests cover bridge protocol errors and cleanup, config isolation, preservation, cooldown expiry, and menu lifecycle. These deterministic tests complement, but do not replace, the Paper/Mineflayer functional tier.

## Diagnostics

- Paper + Mineflayer logs/results: `tests/integration/.server/`
- Fabric integration logs: `client_mod/build/integration-test/logs/`
- Fabric Paper server: `client_mod/build/integration-test/server/`
- Paper + Mineflayer request/results: `.server/plugins/PyJavaBridge/test-requests/` and `test-results/`

Successful-run logs should remain concise; failure logs preserve relevant server/client output. Use a distinct `PJB_SERVER_DIR` and port when running alongside another suite.

## Manual-only behavior

Audio, microphone capture, and voice features depend on real hardware/audio devices and require manual verification. The current test inventory lists them as unverified; no functional claim is inferred from registration or invocation.
