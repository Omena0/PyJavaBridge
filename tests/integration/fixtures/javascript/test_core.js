// PJBClient Integration Test - Core API fixture
// Tests: capabilities, declare, call, send, log, request, now, timers, on, off, emit

(function() {
    'use strict';

    var results = {};

    // Test pjb.capabilities / pjb.declare
    try {
        pjb.capabilities(["client_mod.test_capability"]);
        results.capabilities = { status: "ok" };
    } catch (e) {
        results.capabilities = { status: "fail", error: String(e) };
    }

    // Test pjb.call with a known capability
    try {
        var callResult = pjb.call("metrics.get", {});
        results.call = { status: "ok", value: callResult };
    } catch (e) {
        results.call = { status: "fail", error: String(e), code: e.code };
    }

    // Test pjb.send (alias for call)
    try {
        var sendResult = pjb.send("metrics.get", {});
        results.send = { status: "ok", value: sendResult };
    } catch (e) {
        results.send = { status: "fail", error: String(e), code: e.code };
    }

    // Test pjb.log
    try {
        pjb.log("Integration test log message");
        results.log = { status: "ok" };
    } catch (e) {
        results.log = { status: "fail", error: String(e) };
    }

    // Test pjb.pjb_log
    try {
        pjb.pjb_log("PJB log test");
        results.pjb_log = { status: "ok" };
    } catch (e) {
        results.pjb_log = { status: "fail", error: String(e) };
    }

    // Test pjb.now
    try {
        var now = pjb.now();
        results.now = { status: "ok", value: typeof now === "number" ? now : String(now) };
    } catch (e) {
        results.now = { status: "fail", error: String(e) };
    }

    // Test pjb.setTimeout / pjb.clearTimeout
    try {
        var timeoutFired = false;
        var timeoutId = pjb.setTimeout(function() {
            timeoutFired = true;
        }, 100);
        results.setTimeout = { status: "ok", id: typeof timeoutId === "number" ? timeoutId : String(timeoutId) };
        // clearTimeout before it fires
        pjb.clearTimeout(timeoutId);
        results.clearTimeout = { status: "ok", fired: timeoutFired };
    } catch (e) {
        results.setTimeout = { status: "fail", error: String(e) };
        results.clearTimeout = { status: "fail", error: String(e) };
    }

    // Test pjb.setInterval / pjb.clearInterval
    try {
        var intervalCount = 0;
        var intervalId = pjb.setInterval(function() {
            intervalCount++;
        }, 50);
        results.setInterval = { status: "ok", id: typeof intervalId === "number" ? intervalId : String(intervalId) };
        pjb.clearInterval(intervalId);
        results.clearInterval = { status: "ok", count: intervalCount };
    } catch (e) {
        results.setInterval = { status: "fail", error: String(e) };
        results.clearInterval = { status: "fail", error: String(e) };
    }

    // Test pjb.on / pjb.off / pjb.emit
    try {
        var eventReceived = null;
        var handler = function(payload) {
            eventReceived = payload;
        };
        pjb.on("test_custom_event", handler);
        pjb.emit("test_custom_event", { value: 42 });
        pjb.off("test_custom_event", handler);
        results.on_emit_off = {
            status: "ok",
            received: eventReceived,
            eventValue: eventReceived && eventReceived.value
        };
    } catch (e) {
        results.on_emit_off = { status: "fail", error: String(e) };
    }

    // Test pjb.request
    try {
        var requestResult = pjb.request("test_request_key");
        results.request = { status: "ok", value: requestResult };
    } catch (e) {
        results.request = { status: "fail", error: String(e), code: e.code };
    }

    if (typeof exports !== 'undefined') {
        exports.results = results;
    }

    return results;
})();
