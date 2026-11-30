// PJBClient Integration Test - Keybinds API fixture
// Tests: pjb.keybinds.register/unregister, aliases

(function() {
    'use strict';

    var results = {};

    var keybindHandlerCalled = false;

    // Test pjb.keybinds.register
    try {
        pjb.keybinds.register("test_bind", "KEY_A", function(payload) {
            keybindHandlerCalled = true;
        });
        results.keybinds_register = { status: "ok" };
    } catch (e) {
        results.keybinds_register = { status: "fail", error: String(e), code: e.code };
    }

    // Test pjb.keybinds.unregister
    try {
        pjb.keybinds.unregister("test_bind");
        results.keybinds_unregister = { status: "ok" };
    } catch (e) {
        results.keybinds_unregister = { status: "fail", error: String(e), code: e.code };
    }

    // Test aliases
    try {
        pjb.keybind_register("test_bind_2", "KEY_B", function() {});
        results.keybind_register_alias = { status: "ok" };
    } catch (e) {
        results.keybind_register_alias = { status: "fail", error: String(e), code: e.code };
    }

    try {
        pjb.keybind_unregister("test_bind_2");
        results.keybind_unregister_alias = { status: "ok" };
    } catch (e) {
        results.keybind_unregister_alias = { status: "fail", error: String(e), code: e.code };
    }

    if (typeof exports !== 'undefined') {
        exports.results = results;
    }

    return results;
})();
