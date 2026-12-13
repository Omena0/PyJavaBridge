# PJBClient target-to-implementation gap

> **Purpose:** This is the implementation checklist for bringing the current client integration into line with the target behavior documented under `docs/src/client/`.
>
> The public documentation describes the target contract. It is not a snapshot of the current code. Do not weaken the documentation to match an incomplete implementation; implement the target or record a deliberate specification change here first.

## Audit basis

The source comparison for this document used:

- PyJavaBridge server repository, `main` at `c8bba5839261ca27416ad82633a5a5b42d67fff7`.
- PJBClient repository, `main` at `85aa28b250b65dbd4bfe9d6ecb16ee801964e839`.
- The Python client package under `src/main/resources/python/bridge/client_mod/`.
- Server-side client adapter and TCP protocol under `src/main/java/com/pyjavabridge/client/`.
- PJBClient Fabric source, sandbox wrapper, runtime, capabilities, and unit/integration tests.

This is a source audit, not a claim that every integration test was run during the documentation change.

## Scope and status

| Area | Current status |
| --- | --- |
| Python client package split | Completed; not an outstanding task |
| Dynamic script registration | Partially implemented |
| Static `scripts/client/` registration | Missing |
| Script stop | Present, but cleanup is incomplete |
| Script unregister and removal propagation | Missing |
| Per-server client script cache | Partially implemented |
| Shared client sandbox | Does not match the target architecture |
| JavaScript capability surface | Broadly present, but wrapper and capability behavior is inconsistent |
| WebAssembly execution | Present; distribution and caching are incomplete |
| Permission consent | Present; grant semantics and revocation need work |
| Resource caching | Present; invalidation and TTL semantics are incomplete |
| Custom client/server messages | Present; request correlation and lifecycle need work |
| Microphone capture | Implemented at a basic level |
| Audio stream playback | Not wired into the live runtime |
| Voice relay | Python routing and capability shells exist; end-to-end playback is blocked by audio playback |
| UI and menus | Partial; wrapper and handler shapes disagree |
| Server-list status | Substantially present |

Status descriptions distinguish code that exists from behavior that satisfies the target contract. The existence of a Java method, API wrapper, or integration test is not by itself proof that the full feature works.

## Detailed gap reports

The original source audit is split into focused reports. Each page records the target behavior, current source evidence, and implementation work.

| Report | Contents |
| --- | --- |
| [Registration, execution, and cleanup](clientmod_gap/lifecycle.md) | Static and dynamic registrations, cache reconciliation, sandbox structure, stop/unregister, and owned-resource cleanup |
| [Permissions and capabilities](clientmod_gap/security.md) | Additive grants, revocation, permission enforcement, wrapper parity, and host operations |
| [UI, rendering, audio, and voice](clientmod_gap/ui_audio.md) | UI component shape, render handles, microphone capture, PCM playback, and voice relay |
| [Storage, resources, and communication](clientmod_gap/storage_transport.md) | Resource TTL, persistent storage, request correlation, message schemas, and protocol boundaries |
| [Test coverage and implementation order](clientmod_gap/verification.md) | Regression tests, recommended implementation order, completed Python work, and historical notes |

## Event API boundary

`./pjb events` indexes concrete Bukkit/Paper classes that participate in the
standard `org.bukkit.event.Event` and `HandlerList` listener system. Paper's
plugin lifecycle and registry callbacks (for example, `LifecycleEvent` and
`RegistryComposeEvent`) use a separate lifecycle registration API. They are
not Bukkit `Event` subclasses and cannot be made subscribable by adding
another key to this catalogue; supporting them requires a separate event
subscription backend and API.

The Paper class-coverage test intentionally checks the Bukkit/Paper
`Event` hierarchy and its static `HandlerList` contract. It does not claim
coverage of Paper's independent plugin-lifecycle callback system.

## How to use this checklist

1. Read the corresponding target API page under `docs/src/client/`.
2. Read the relevant gap report for source-specific behavior and outstanding work.
3. Preserve the target contract unless a design decision is explicitly changed in `design_docs/design.md` and `design_docs/zen.md`.
4. Update the implementation and its tests; then update the gap report to reflect verified behavior.
5. Keep the public documentation focused on stable behavior rather than internal packet, process, or class names.

The server-side Python client package refactor is complete. It must not be re-opened as an outstanding task; the remaining Python-side gaps are specific public semantics such as ordinary client-script unregister and target lifecycle support.

## Status definitions

- **Missing** means there is no complete path implementing the documented behavior.
- **Partial** means a public method or internal subsystem exists, but important target semantics are absent or inconsistent.
- **Implemented at a basic level** means a feature path exists, but cleanup, failure handling, or end-to-end behavior still requires verification.
- **Complete** should be used only after the target contract has regression coverage and the implementation passes the relevant integration checks.

A feature is not complete merely because its capability class, Python wrapper, or UI entry exists. The test should exercise the behavior through the same public path used by a real server script.

## Updating the reports

After an implementation change, update the relevant detailed report and its status in this index. Keep unresolved items visible until their target behavior is verified through the public API and the relevant regression tests.
