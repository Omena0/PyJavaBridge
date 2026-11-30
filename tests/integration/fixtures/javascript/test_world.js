// PJBClient Integration Test - Raycast, Entities, Particles, Metrics fixture

(function() {
    'use strict';

    var results = {};

    // Test pjb.raycast
    try {
        var rayResult = pjb.raycast({ max_distance: 64.0 });
        results.raycast = { status: "ok", value: rayResult };
    } catch (e) {
        results.raycast = { status: "fail", error: String(e), code: e.code };
    }

    // Test pjb.entities.list
    try {
        var listResult = pjb.entities.list({});
        results.entities_list = { status: "ok", value: listResult };
    } catch (e) {
        results.entities_list = { status: "fail", error: String(e), code: e.code };
    }

    // Test pjb.entities.query
    try {
        var queryResult = pjb.entities.query({ type: "player" });
        results.entities_query = { status: "ok", value: queryResult };
    } catch (e) {
        results.entities_query = { status: "fail", error: String(e), code: e.code };
    }

    // Test pjb.particles.spawn
    try {
        var particleResult = pjb.particles.spawn({
            particle: "minecraft:smoke",
            x: 0, y: 64, z: 0,
            count: 1
        });
        results.particles = { status: "ok", value: particleResult };
    } catch (e) {
        results.particles = { status: "fail", error: String(e), code: e.code };
    }

    // Test pjb.metrics.get
    try {
        var metricsResult = pjb.metrics.get();
        results.metrics = { status: "ok", value: metricsResult };
    } catch (e) {
        results.metrics = { status: "fail", error: String(e), code: e.code };
    }

    if (typeof exports !== 'undefined') {
        exports.results = results;
    }

    return results;
})();
