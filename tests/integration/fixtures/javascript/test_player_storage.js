// PJBClient Integration Test - Player, Inventory, Storage, Logger fixture

(function() {
    'use strict';

    var results = {};

    // Test pjb.Player properties
    try {
        var player = new pjb.Player();
        results.player_name = { status: "ok", value: player.name };
        results.player_health = { status: "ok", value: player.health };
        results.player_uuid = { status: "ok", value: player.uuid };
        results.player_pos = { status: "ok", value: player.pos };
        results.player_yaw = { status: "ok", value: player.yaw };
        results.player_pitch = { status: "ok", value: player.pitch };

        // Test setters
        player.setYaw(45);
        results.player_setYaw = { status: "ok" };
        player.setPitch(10);
        results.player_setPitch = { status: "ok" };
    } catch (e) {
        results.player = { status: "fail", error: String(e), code: e.code };
    }

    // Test pjb.inventory
    try {
        var inv = new pjb.Inventory();
        var listResult = inv.list();
        results.inventory_list = { status: "ok", value: listResult };
        var getResult = inv.get(0);
        results.inventory_get = { status: "ok", value: getResult };
        var setResult = inv.set(0, { item: "test" });
        results.inventory_set = { status: "ok", value: setResult };
        var clearResult = inv.clear();
        results.inventory_clear = { status: "ok", value: clearResult };
    } catch (e) {
        results.inventory = { status: "fail", error: String(e), code: e.code };
    }

    // Test pjb.storage
    try {
        var setResult = pjb.storage.set("test_storage_key", "test_storage_value");
        results.storage_set = { status: "ok", value: setResult };
        var getResult = pjb.storage.get("test_storage_key");
        results.storage_get = { status: "ok", value: getResult };
        var delResult = pjb.storage.delete("test_storage_key");
        results.storage_delete = { status: "ok", value: delResult };
        var listResult = pjb.storage.list();
        results.storage_list = { status: "ok", value: listResult };
    } catch (e) {
        results.storage = { status: "fail", error: String(e), code: e.code };
    }

    // Test pjb.logger
    try {
        var log = pjb.logger("test_logger");
        log.info("Info message");
        log.warn("Warn message");
        log.error("Error message");
        results.logger = { status: "ok" };
    } catch (e) {
        results.logger = { status: "fail", error: String(e), code: e.code };
    }

    if (typeof exports !== 'undefined') {
        exports.results = results;
    }

    return results;
})();
