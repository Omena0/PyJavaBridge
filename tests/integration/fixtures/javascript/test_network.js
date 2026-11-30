// PJBClient Integration Test - Network API fixture
// Tests: pjb.network.send, pjb.network.custom.send

(function() {
    'use strict';

    var results = {};

    // Test pjb.network.send
    try {
        var netResult = pjb.network.send("test_channel", { message: "hello", number: 42 });
        results.network_send = { status: "ok", value: netResult };
    } catch (e) {
        results.network_send = { status: "fail", error: String(e), code: e.code };
    }

    // Test pjb.network.custom.send
    try {
        var customResult = pjb.network.custom.send("custom_channel", { data: "test" });
        results.network_custom_send = { status: "ok", value: customResult };
    } catch (e) {
        results.network_custom_send = { status: "fail", error: String(e), code: e.code };
    }

    // Test network with nested payload
    try {
        var nestedResult = pjb.network.send("nested_channel", {
            string: "value",
            number: 3.14,
            boolean: true,
            array: [1, 2, 3],
            object: { nested: "object" },
            null_value: null
        });
        results.network_nested = { status: "ok", value: nestedResult };
    } catch (e) {
        results.network_nested = { status: "fail", error: String(e), code: e.code };
    }

    if (typeof exports !== 'undefined') {
        exports.results = results;
    }

    return results;
})();
