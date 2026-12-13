# UI, rendering, audio, and voice gaps

> **Scope:** Menu/component APIs, render-resource ownership, microphone capture, PCM playback, and voice relay.

This page is part of the [PJBClient target-to-implementation gap](../CLIENTMOD_GAP.md). The public API remains defined by `docs/src/client/`; these notes track what the current source still needs to do.

## 6. UI and rendering

### 6.1 Menu API and component creation

**Target:** UI surfaces have one coherent create/add/open/close/destroy model. A menu component is added to its owning surface and events identify the component and resulting value.

**Current:** The primary `ui.create` capability reads a `components` list and creates a menu plus those components. The legacy script menu helper sends `menu.add` with a `menu`, `type`, and nested `props` shape; the sandbox manager routes that through `ui.create`, whose implementation expects a different shape. The two paths are not a coherent component API.

**Work:**

- Choose one public UI creation/addition contract consistent with the target docs.
- Ensure adding a component modifies the intended menu rather than creating a second surface.
- Return stable menu and component handles.
- Define click/change payloads for all interactive component types.
- Implement open/close/destroy and modal mouse-capture restoration consistently.
- Add functional tests for every component type and for cleanup after stop.

### 6.2 Rendering resource ownership

**Target:** Drawing components, texture objects, and animations have explicit identities and are removed with their owning execution.

**Current:** The renderer consumes runtime maps for primitives, text, images, menus, and animations. Disconnect clears many maps, but a normal script stop does not comprehensively clear the owning handles.

**Work:**

- Attach ownership metadata to each render resource.
- Validate and invalidate handles on update/remove.
- Ensure texture destruction does not leave components referencing freed textures.
- Clamp/validate geometry before it enters the render path.
- Test repeated creation and cleanup, including invalid or stale handles.

## 7. Audio and voice

### 7.1 Microphone capture

**Target:** Microphone capture requires explicit permission, exposes state, supports mute and stop, and sends chunks only while authorized and unmuted.

**Current:** The client has an active `MicManager` with Java Sound capture, mute state, level subscribers, and basic RMS-based VAD. The Python microphone namespace and capability registrations are present. This is not a stub, despite older gap notes that described microphone/voice as stubs.

**Remaining work:**

- Verify end-to-end capture on supported operating systems and device configurations.
- Ensure capture stops on permission revoke, execution stop, disconnect, and unregister.
- Ensure microphone UI clearly reports active capture and mute.
- Verify chunk format, sequencing, and queue bounds.
- Add tests for device failure and cleanup.

### 7.2 Audio stream playback

**Target:** The client receives PCM chunks, plays them on the requested stream, supports pause/resume/volume, and releases playback resources on stop.

**Current:** `AudioPlaybackManager` implements a playback worker and bounded chunk queue, but the live `ClientRuntime` stream methods currently return success without delegating to that manager. Its `pushAudioStreamChunk()` method is a no-op. The custom audio receive path routes chunks into this no-op method.

**Work:**

- Wire the live runtime's start/stop/volume/pause/resume calls to the playback manager.
- Route received PCM chunks to the matching active stream.
- Make stream creation failures visible; do not report success for a no-op.
- Define chunk format, sample validation, queue backpressure, and stream cleanup.
- Test real end-to-end playback with generated PCM, pause/resume, volume, queue overflow, and shutdown.

### 7.3 Voice relay

**Target:** Python routes authorized speaker audio to listeners; listener clients play the relayed stream. Both sides have independent permission and cleanup rules.

**Current:** The Python `Voice` helper registers relay listeners and forwards base64 microphone chunks. The client voice capability creates/stops a local audio stream, but actual playback is blocked by the no-op runtime audio path. Current voice integration probes do not prove audible end-to-end playback.

**Work:**

- Complete audio stream playback first.
- Add explicit speaker/listener authorization and routing policy.
- Ensure listener cleanup on disconnect, stop, permission revoke, and route removal.
- Verify speaker mute and stop propagate to the relay.
- Add a real end-to-end voice test rather than checking only a probe marker.
