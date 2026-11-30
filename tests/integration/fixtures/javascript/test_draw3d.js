// PJBClient Integration Test - Draw 3D API fixture
// Tests: pjb.draw_3d namespace

(function() {
    'use strict';

    var results = {};

    // Test pjb.draw_3d.line
    try {
        var lineResult = pjb.draw_3d.line({ x1: 0, y1: 0, z1: 0, x2: 10, y2: 10, z2: 10, color: 0xFF0000 });
        results.line = { status: "ok", value: lineResult };
    } catch (e) {
        results.line = { status: "fail", error: String(e), code: e.code };
    }

    // Test pjb.draw_3d.rect
    try {
        var rectResult = pjb.draw_3d.rect({ x: 0, y: 0, z: 0, w: 5, h: 5, d: 5, color: 0x00FF00 });
        results.rect = { status: "ok", value: rectResult };
    } catch (e) {
        results.rect = { status: "fail", error: String(e), code: e.code };
    }

    // Test pjb.draw_3d.ball
    try {
        var ballResult = pjb.draw_3d.ball({ x: 0, y: 0, z: 0, r: 3, color: 0x0000FF });
        results.ball = { status: "ok", value: ballResult };
    } catch (e) {
        results.ball = { status: "fail", error: String(e), code: e.code };
    }

    // Test pjb.draw_3d.text
    try {
        var textResult = pjb.draw_3d.text({ text: "3D", x: 0, y: 0, z: 0, color: 0xFFFFFF });
        results.text = { status: "ok", value: textResult };
    } catch (e) {
        results.text = { status: "fail", error: String(e), code: e.code };
    }

    // Test pjb.draw_3d.image
    try {
        var imageResult = pjb.draw_3d.image({ handle: "test_3d_img", x: 0, y: 0, z: 0, w: 4, h: 4, texture: "test" });
        results.image = { status: "ok", value: imageResult };
    } catch (e) {
        results.image = { status: "fail", error: String(e), code: e.code };
    }

    if (typeof exports !== 'undefined') {
        exports.results = results;
    }

    return results;
})();
