// PJBClient Integration Test - Script Control, HUD fixture

(function() {
    'use strict';

    var results = {};

    // Test pjb.script.control.start
    try {
        var startResult = pjb.script.control.start("test_script");
        results.script_start = { status: "ok", value: startResult };
    } catch (e) {
        results.script_start = { status: "fail", error: String(e), code: e.code };
    }

    // Test pjb.script.control.stop
    try {
        var stopResult = pjb.script.control.stop("test_script");
        results.script_stop = { status: "ok", value: stopResult };
    } catch (e) {
        results.script_stop = { status: "fail", error: String(e), code: e.code };
    }

    // Test pjb.script.control.reload
    try {
        var reloadResult = pjb.script.control.reload("test_script");
        results.script_reload = { status: "ok", value: reloadResult };
    } catch (e) {
        results.script_reload = { status: "fail", error: String(e), code: e.code };
    }

    // Test pjb.hud.text
    try {
        var hudText = pjb.hud.text({ text: "HUD Test", x: 10, y: 10 });
        results.hud_text = { status: "ok", value: hudText };
    } catch (e) {
        results.hud_text = { status: "fail", error: String(e), code: e.code };
    }

    // Test pjb.hud.update
    try {
        var hudUpdate = pjb.hud.update("hud_handle", { text: "Updated" });
        results.hud_update = { status: "ok", value: hudUpdate };
    } catch (e) {
        results.hud_update = { status: "fail", error: String(e), code: e.code };
    }

    // Test pjb.hud.remove
    try {
        var hudRemove = pjb.hud.remove("hud_handle");
        results.hud_remove = { status: "ok", value: hudRemove };
    } catch (e) {
        results.hud_remove = { status: "fail", error: String(e), code: e.code };
    }

    if (typeof exports !== 'undefined') {
        exports.results = results;
    }

    return results;
})();
