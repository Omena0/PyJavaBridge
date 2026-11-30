// PJBClient Integration Test - Draw 2D API fixture
// Tests: pjb.draw_2d namespace

(function() {
    'use strict';

    var results = {};

    // Test pjb.draw_2d.line
    try {
        var lineResult = pjb.draw_2d.line({ x1: 0, y1: 0, x2: 100, y2: 100, color: 0xFF0000 });
        results.line = { status: "ok", value: lineResult };
    } catch (e) {
        results.line = { status: "fail", error: String(e), code: e.code };
    }

    // Test pjb.draw_2d.rect
    try {
        var rectResult = pjb.draw_2d.rect({ x: 10, y: 10, w: 50, h: 50, color: 0x00FF00 });
        results.rect = { status: "ok", value: rectResult };
    } catch (e) {
        results.rect = { status: "fail", error: String(e), code: e.code };
    }

    // Test pjb.draw_2d.circle
    try {
        var circleResult = pjb.draw_2d.circle({ x: 50, y: 50, r: 25, color: 0x0000FF });
        results.circle = { status: "ok", value: circleResult };
    } catch (e) {
        results.circle = { status: "fail", error: String(e), code: e.code };
    }

    // Test pjb.draw_2d.text
    try {
        var textResult = pjb.draw_2d.text({ text: "Hello", x: 10, y: 10, font_size: 16, color: 0xFFFFFF });
        results.text = { status: "ok", value: textResult };
    } catch (e) {
        results.text = { status: "fail", error: String(e), code: e.code };
    }

    // Test pjb.draw_2d.update (needs a handle first)
    try {
        var updateResult = pjb.draw_2d.update("nonexistent_handle", { text: "Updated" });
        results.update = { status: "ok", value: updateResult, note: "handle not found is expected" };
    } catch (e) {
        results.update = { status: "fail", error: String(e), code: e.code };
    }

    // Test pjb.draw_2d.remove
    try {
        var removeResult = pjb.draw_2d.remove("nonexistent_handle");
        results.remove = { status: "ok", value: removeResult };
    } catch (e) {
        results.remove = { status: "fail", error: String(e), code: e.code };
    }

    // Test pjb.draw_2d.image.show
    try {
        var imageResult = pjb.draw_2d.image.show({ handle: "test_img", x: 0, y: 0, w: 32, h: 32, texture: "test" });
        results.image_show = { status: "ok", value: imageResult };
    } catch (e) {
        results.image_show = { status: "fail", error: String(e), code: e.code };
    }

    if (typeof exports !== 'undefined') {
        exports.results = results;
    }

    return results;
})();
