// PJBClient Integration Test - Texture, Animate, Voice, ClientPref fixture

(function() {
    'use strict';

    var results = {};

    // Test pjb.texture.upload
    try {
        var uploadResult = pjb.texture.upload({ handle: "test_tex", data: "base64data" });
        results.texture_upload = { status: "ok", value: uploadResult };
    } catch (e) {
        results.texture_upload = { status: "fail", error: String(e), code: e.code };
    }

    // Test pjb.texture.destroy
    try {
        var destroyResult = pjb.texture.destroy("test_tex");
        results.texture_destroy = { status: "ok", value: destroyResult };
    } catch (e) {
        results.texture_destroy = { status: "fail", error: String(e), code: e.code };
    }

    // Test pjb.texture.atlas.create
    try {
        var atlasResult = pjb.texture.atlas.create({ name: "test_atlas" });
        results.texture_atlas = { status: "ok", value: atlasResult };
    } catch (e) {
        results.texture_atlas = { status: "fail", error: String(e), code: e.code };
    }

    // Test pjb.animate.start
    try {
        var animStart = pjb.animate.start({ id: "test_anim", duration: 1000 });
        results.animate_start = { status: "ok", value: animStart };
    } catch (e) {
        results.animate_start = { status: "fail", error: String(e), code: e.code };
    }

    // Test pjb.animate.stop
    try {
        var animStop = pjb.animate.stop("test_anim");
        results.animate_stop = { status: "ok", value: animStop };
    } catch (e) {
        results.animate_stop = { status: "fail", error: String(e), code: e.code };
    }

    // Test pjb.voice.subscribe / unsubscribe
    try {
        var voiceReceived = null;
        pjb.voice.subscribe(function(payload) {
            voiceReceived = payload;
        });
        results.voice_subscribe = { status: "ok", received: voiceReceived };
    } catch (e) {
        results.voice_subscribe = { status: "fail", error: String(e), code: e.code };
    }

    try {
        pjb.voice.unsubscribe(function() {});
        results.voice_unsubscribe = { status: "ok" };
    } catch (e) {
        results.voice_unsubscribe = { status: "fail", error: String(e), code: e.code };
    }

    // Test pjb.client.pref.set / get
    try {
        var prefSet = pjb.client.pref.set("test_pref_key", "test_pref_value");
        results.pref_set = { status: "ok", value: prefSet };
    } catch (e) {
        results.pref_set = { status: "fail", error: String(e), code: e.code };
    }

    try {
        var prefGet = pjb.client.pref.get("test_pref_key");
        results.pref_get = { status: "ok", value: prefGet };
    } catch (e) {
        results.pref_get = { status: "fail", error: String(e), code: e.code };
    }

    if (typeof exports !== 'undefined') {
        exports.results = results;
    }

    return results;
})();
