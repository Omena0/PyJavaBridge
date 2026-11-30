// PJBClient Integration Test - UI API fixture
// Tests: pjb.ui.create/open/close/destroy, pjb.ui.prompt.confirm, pjb.menu builder

(function() {
    'use strict';

    var results = {};

    // Test pjb.ui.create
    try {
        var createResult = pjb.ui.create({ title: "Test Menu", width: 200, height: 150 });
        results.ui_create = { status: "ok", value: createResult };
    } catch (e) {
        results.ui_create = { status: "fail", error: String(e), code: e.code };
    }

    // Test pjb.ui.open
    try {
        var openResult = pjb.ui.open("test_handle");
        results.ui_open = { status: "ok", value: openResult };
    } catch (e) {
        results.ui_open = { status: "fail", error: String(e), code: e.code };
    }

    // Test pjb.ui.close
    try {
        var closeResult = pjb.ui.close("test_handle");
        results.ui_close = { status: "ok", value: closeResult };
    } catch (e) {
        results.ui_close = { status: "fail", error: String(e), code: e.code };
    }

    // Test pjb.ui.destroy
    try {
        var destroyResult = pjb.ui.destroy("test_handle");
        results.ui_destroy = { status: "ok", value: destroyResult };
    } catch (e) {
        results.ui_destroy = { status: "fail", error: String(e), code: e.code };
    }

    // Test pjb.ui.prompt.confirm
    try {
        var promptResult = pjb.ui.prompt.confirm({
            title: "Test Prompt",
            message: "Confirm?",
            remember_option: false
        });
        results.prompt_confirm = { status: "ok", value: promptResult };
    } catch (e) {
        results.prompt_confirm = { status: "fail", error: String(e), code: e.code };
    }

    // Test pjb.menu builder
    try {
        var menu = pjb.menu("Builder Test", 300, 200, false);
        menu.add_button("Click Me", 10, 10, 50, 20);
        menu.add_label("Label", 10, 40);
        menu.add_checkbox("Check", 10, 70, true);
        menu.add_slider(10, 100, 100, 0, 100, 50);
        menu.add_textbox(10, 140, 100, "default");
        menu.add_progress(10, 180, 100, 75);
        results.menu_builder = { status: "ok" };
    } catch (e) {
        results.menu_builder = { status: "fail", error: String(e), code: e.code };
    }

    if (typeof exports !== 'undefined') {
        exports.results = results;
    }

    return results;
})();
