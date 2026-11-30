// PJBClient Integration Test - Commands API fixture
// Tests: pjb.command, pjb.commands.register/unregister

(function() {
    'use strict';

    var results = {};

    // Test pjb.command
    try {
        var cmdResult = pjb.command("say Integration test command");
        results.command = { status: "ok", value: cmdResult };
    } catch (e) {
        results.command = { status: "fail", error: String(e), code: e.code };
    }

    // Test pjb.commands.register
    var commandHandlerCalled = false;
    try {
        pjb.commands.register("pjb_test_cmd", function(payload) {
            commandHandlerCalled = true;
        });
        results.commands_register = { status: "ok" };
    } catch (e) {
        results.commands_register = { status: "fail", error: String(e), code: e.code };
    }

    // Test pjb.commands.unregister
    try {
        pjb.commands.unregister();
        results.commands_unregister = { status: "ok" };
    } catch (e) {
        results.commands_unregister = { status: "fail", error: String(e), code: e.code };
    }

    // Test aliases
    try {
        pjb.register_command("pjb_test_cmd_2", function() {});
        results.register_command_alias = { status: "ok" };
    } catch (e) {
        results.register_command_alias = { status: "fail", error: String(e), code: e.code };
    }

    try {
        pjb.unregister_command();
        results.unregister_command_alias = { status: "ok" };
    } catch (e) {
        results.unregister_command_alias = { status: "fail", error: String(e), code: e.code };
    }

    if (typeof exports !== 'undefined') {
        exports.results = results;
    }

    return results;
})();
