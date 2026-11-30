// PJBClient Integration Test - Microphone API fixture
// Tests: pjb.microphone.* namespace

(function() {
    'use strict';

    var results = {};

    // Test pjb.microphone.start
    try {
        var startResult = pjb.microphone.start({});
        results.mic_start = { status: "ok", value: startResult };
    } catch (e) {
        results.mic_start = { status: "fail", error: String(e), code: e.code };
    }

    // Test pjb.microphone.stop
    try {
        var stopResult = pjb.microphone.stop("test_mic");
        results.mic_stop = { status: "ok", value: stopResult };
    } catch (e) {
        results.mic_stop = { status: "fail", error: String(e), code: e.code };
    }

    // Test pjb.microphone.setMute
    try {
        var muteResult = pjb.microphone.setMute(true);
        results.mic_setMute = { status: "ok", value: muteResult };
    } catch (e) {
        results.mic_setMute = { status: "fail", error: String(e), code: e.code };
    }

    // Test pjb.microphone.getState
    try {
        var stateResult = pjb.microphone.getState();
        results.mic_getState = { status: "ok", value: stateResult };
    } catch (e) {
        results.mic_getState = { status: "fail", error: String(e), code: e.code };
    }

    // Test pjb.microphone.level.subscribe / unsubscribe
    try {
        var levelReceived = null;
        pjb.microphone.level.subscribe(function(payload) {
            levelReceived = payload;
        });
        pjb.microphone.level.unsubscribe(function() {});
        results.mic_level = { status: "ok", received: levelReceived };
    } catch (e) {
        results.mic_level = { status: "fail", error: String(e), code: e.code };
    }

    // Test pjb.microphone.vad.set
    try {
        var vadResult = pjb.microphone.vad.set({ enabled: true, threshold: 0.02 });
        results.mic_vad = { status: "ok", value: vadResult };
    } catch (e) {
        results.mic_vad = { status: "fail", error: String(e), code: e.code };
    }

    if (typeof exports !== 'undefined') {
        exports.results = results;
    }

    return results;
})();
