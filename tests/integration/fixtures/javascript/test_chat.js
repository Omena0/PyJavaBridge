// PJBClient Integration Test - Chat API fixture
// Tests: pjb.chat.send, pjb.chat.sendClient, pjb.send (alias)

(function() {
    'use strict';

    var results = {};

    // Test pjb.chat.send
    try {
        var chatResult = pjb.chat.send("Integration test chat message");
        results.chat_send = { status: "ok", value: chatResult };
    } catch (e) {
        results.chat_send = { status: "fail", error: String(e), code: e.code };
    }

    // Test pjb.chat.sendClient
    try {
        var clientResult = pjb.chat.sendClient("Client-side chat message");
        results.chat_sendClient = { status: "ok", value: clientResult };
    } catch (e) {
        results.chat_sendClient = { status: "fail", error: String(e), code: e.code };
    }

    // Test pjb.send (alias for chat.send)
    try {
        var aliasResult = pjb.send("Alias chat message");
        results.send_alias = { status: "ok", value: aliasResult };
    } catch (e) {
        results.send_alias = { status: "fail", error: String(e), code: e.code };
    }

    if (typeof exports !== 'undefined') {
        exports.results = results;
    }

    return results;
})();
