---
title: Client UI
subtitle: Build menus and player-facing controls inside Minecraft
---

# Client UI

Client UI capabilities let a client script present interactive controls without
requiring a separate Fabric mod for each server feature.

A UI surface belongs to the script that creates it. The script creates,
populates, opens, closes, and eventually destroys it.

| Operation | Wrapper |
| --- | --- |
| Create a surface | `pjb.ui.create(options)` |
| Show or hide it | `pjb.ui.open(handle)` / `pjb.ui.close(handle)` |
| Remove it | `pjb.ui.destroy(handle)` |
| Ask for confirmation | `pjb.ui.prompt.confirm(options)` |

## Create a UI surface

~~~javascript
pjb.capabilities([
    "ui.create",
    "ui.open",
    "ui.close",
    "ui.destroy"
]);

const menu = pjb.ui.create({
    title: "Waypoint settings",
    width: 0.5,
    height: 0.6,
    modal: true,
    components: [
        {
            id: "title",
            type: "label",
            text: "Choose an action",
            x: 0.05, y: 0.05, w: 0.9, h: 0.1
        },
        {
            id: "confirm",
            type: "button",
            text: "Save",
            x: 0.1, y: 0.8, w: 0.35, h: 0.12
        }
    ]
});

pjb.ui.open(menu.handle);
~~~

Creation returns a handle for the surface and identities for its components.
Retain these identities rather than searching internal renderer state.

## Positioning and layout

A menu uses a parent rectangle and child components positioned relative to it.
Coordinates use the units defined by the component API. Keep proportional
coordinates separate from logical GUI units when converting layouts.

Prefer proportional layout for controls that should preserve their relative
position. Use logical GUI units for exact spacing where supported.

Do not mix physical monitor pixels, framebuffer coordinates, logical GUI
coordinates, and normalized values without an explicit conversion.

## Components

The target UI component set includes:

| Component | Purpose |
| --- | --- |
| `button` | Trigger an action |
| `label` | Display text |
| `checkbox` | Represent an enabled/disabled value |
| `toggle` | Compact boolean control |
| `slider` | Choose a numeric value from a range |
| `spinner` | Increment or decrement a numeric value |
| `textbox` | Accept text input |
| `dropdown` | Choose one item from a list |
| `listbox` | Display a selectable list |
| `progress` | Display progress |
| `image` | Display a texture |
| `iconbutton` | Trigger an action with an icon |
| `colorpicker` | Choose a color |
| `tabs` | Switch between content groups |
| `panel` | Group related content |
| `canvas` | Provide a custom drawing surface |

Each component type has its own fields and interaction result. An unknown
component type produces a validation error rather than silently creating a
different control.

## Handling interactions

Use the menu event to react to player interaction:

~~~javascript
pjb.on("menu_click", event => {
    if (event.component === "confirm") {
        saveSettings();
    }
});
~~~

The event should identify the menu and component and include the value
associated with the interaction where relevant. A slider, checkbox, or
dropdown should report its new value; a button should report activation.

Do not infer a player's selection from a click coordinate when the component
can provide the actual value.

## Opening, closing, and destroying

Opening makes a created surface visible. Closing hides it while preserving
its state. Destroying removes the surface and its component resources.

~~~javascript
pjb.ui.close(menu.handle);

// Reopen with its previous state:
pjb.ui.open(menu.handle);

// End the feature:
pjb.ui.destroy(menu.handle);
~~~

Closing a menu keeps its event handlers when the menu may be reopened.
Destroying it invalidates its component handles and removes callbacks tied
to those components.

A stopped script cannot leave an invisible but active menu behind. Cleanup
must destroy all surfaces owned by that execution.

## Mouse capture and modal surfaces

A modal surface may take focus while it is open. The API should make mouse
capture behavior explicit so that a feature does not unexpectedly leave the
player unable to look around.

Use modal UI only when the player must complete an interaction before
continuing. Non-modal HUD controls should not capture input unnecessarily.

When the menu closes, the input state returns to what it was before the
surface opened.

## Confirmation prompts

A confirmation prompt is appropriate for a small decision rather than a
full custom menu.

~~~javascript
pjb.capabilities(["ui.prompt.confirm"]);

const result = pjb.ui.prompt.confirm({
    title: "Enable voice chat?",
    message: "This feature will capture microphone audio.",
    remember_option: true,
    timeout_ms: 60000
});

if (result.accepted) {
    enableVoiceFeature();
}
~~~

Server-side Python can also ask the client to confirm an action:

~~~python
result = await client.session(player).ui.confirm(
    "Delete waypoint?",
    "This cannot be undone.",
    remember_option=False,
)

if result.accepted:
    await delete_waypoint()
~~~

A timeout is distinct from an explicit denial. The UI result should preserve
whether the prompt timed out and whether the player selected a remember
option.

## Sharing UI state

A component's state is owned by the client. If the server needs the current
value, send it through a defined application message or a capability result.
Do not assume the server can read arbitrary local UI state without a request.

For settings that need to survive client reconnects, use the appropriate
storage or preference API. See [Storage](storage.md).

## Usability

A custom surface should have clear labels, predictable focus order, and a
usable close action. Do not communicate state only through color.

Keep interactive components large enough to use at the supported GUI scales.
Avoid opening a modal menu for a feature that can be presented as a compact
HUD indicator.

## Cleanup and errors

A failed component creation doesn't leave a partially registered surface.
Invalid handles fail clearly, and UI errors are attributed to the script that
owns the surface.

Destroy UI resources on script stop, failure, unregister, disconnect, and
when the permission that authorizes their creation is revoked.
