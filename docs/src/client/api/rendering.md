---
title: Client rendering
subtitle: HUD components, 2D and 3D drawing, images, and animation
---

# Client rendering

Client rendering is for information and effects that belong on one player's
screen. A script can draw simple primitives, text, and images without creating
a separate Fabric mod.

Rendering resources are owned by the script execution that creates them.
Retain their handles so they can be updated or removed deliberately.

## Rendering lifecycle

A render component has an identity, state, and lifetime. Creating it adds the
component to the client renderer; updating it changes its state; removing it
releases it.

~~~javascript
pjb.capabilities([
    "draw.2d.text",
    "draw.2d.update",
    "draw.2d.remove"
]);

const label = pjb.draw_2d.text({
    text: "Ready",
    x: 0.02,
    y: 0.03,
    font_size: 16,
    color: "#ffffff"
});

// Update only the values that changed.
label.update({ text: "Target acquired", color: "#55ff55" });

// Remove the component when the feature ends.
label.remove();
~~~

Handles are scoped to their owning resource and execution. Do not persist a
handle and assume it remains valid after a disconnect, stop, unregister, or
client restart.

## 2D primitives

The 2D API supports basic geometry:

~~~javascript
pjb.capabilities([
    "draw.2d.line",
    "draw.2d.rect",
    "draw.2d.circle"
]);

pjb.draw_2d.line({
    x: 0.1, y: 0.1,
    x2: 0.9, y2: 0.9,
    width: 2,
    color: "#00aaff"
});

pjb.draw_2d.rect({
    x: 0.2, y: 0.2,
    x2: 0.4, y2: 0.35,
    width: 1,
    color: "#222222"
});

pjb.draw_2d.circle({
    x: 0.5, y: 0.5,
    radius: 0.04,
    color: "#ff8800"
});
~~~

The target API uses client GUI coordinates and explicitly documented units.
Avoid relying on accidental conversion rules or the physical resolution of
the monitor. UI scaling and window resizing must not make a component jump to
an unrelated location.

Colors should accept a documented color form, such as a hexadecimal RGB or
RGBA value. Alpha handling must be consistent across component types.

## Text components

Text components are appropriate for labels, status indicators, and
information that changes while a script is running.

~~~javascript
const label = pjb.draw_2d.text({
    text: "Health: 20",
    x: 12,
    y: 12,
    font_size: 12,
    color: "#ffffff"
});

label.update({ text: "Health: 18" });
~~~

Text updates should preserve unspecified fields. A caller that changes only
the text must not accidentally reset position, color, or font size.

## 3D projected drawing

The 3D drawing API places geometry in world coordinates and projects it into
the player's view.

~~~javascript
pjb.capabilities([
    "draw.3d.line",
    "draw.3d.rect",
    "draw.3d.ball",
    "draw.3d.text"
]);

pjb.draw_3d.line({
    x: 0, y: 64, z: 0,
    x2: 0, y2: 68, z2: 0,
    width: 2,
    color: "#ff5555"
});

pjb.draw_3d.text({
    text: "Objective",
    x: 0, y: 66, z: 0,
    font_size: 12,
    color: "#ffffff"
});
~~~

Objects outside the camera view should not produce invalid coordinates or
large render loops. The renderer must clip or discard geometry that cannot be
drawn safely.

A 3D component is an overlay, not a world entity. It does not change blocks,
collision, lighting, or server world state.

## Images and textures

Upload or fetch an image through the texture/resource APIs, then use its
handle in a drawing component.

~~~javascript
pjb.capabilities([
    "texture.upload",
    "texture.destroy",
    "draw.2d.image.show",
    "draw.2d.image.update",
    "draw.2d.image.remove"
]);

const texture = pjb.texture.upload({
    image: "data:image/png;base64,..."
});

const image = pjb.draw_2d.image.show({
    texture: texture.handle,
    x: 0.1,
    y: 0.1,
    width: 0.2,
    height: 0.2
});

image.update({ x: 0.15 });
image.remove();
pjb.texture.destroy(texture.handle);
~~~

A texture and an image component are different resources. Removing the
component does not necessarily destroy a texture that another component uses.
Destroy textures when they are no longer referenced.

Texture decoding and upload must have input-size and dimension limits. Avoid
creating a new texture every frame.

## Texture atlases

An atlas groups multiple images into one texture and provides a mapping from
the original entries to their regions.

Atlases are useful when a HUD displays many small icons. Reuse an atlas rather
than uploading duplicate images for each component.

The atlas builder should document image format, dimensions, packing behavior,
and the coordinate system of its returned regions. A caller should not need
to inspect a renderer implementation to draw one region.

## Animation

Animation changes supported component properties over time:

~~~javascript
pjb.capabilities(["animate.start", "animate.stop"]);

const animation = pjb.animate.start({
    target: label.handle,
    property: "x",
    from: 0.02,
    to: 0.08,
    duration_ms: 500,
    easing: "ease_in_out",
    loop: true,
    pingpong: true
});

// Stop it when the component is removed.
pjb.animate.stop(animation.animation_id);
~~~

An animation is execution-owned. It must stop when its target is destroyed,
when the script stops, or when the author explicitly ends it.

Invalid target handles or unsupported properties should fail clearly rather
than silently animating an unrelated value.

## Performance

Rendering code runs on a latency-sensitive client path. Avoid large nested
loops, repeated image decoding, and high-volume geometry updates.

Prefer creating a component once and updating its state. Keep the number of
active components bounded, use the lowest update frequency that satisfies
the feature, and remove components that are no longer visible or useful.

A render callback should not wait for a server response. Fetch data earlier,
store the result in script state, and render the most recent available snapshot.

## Cleanup and failure

Stop and unregister both remove the execution's render resources. A script
exception must not leave a permanent overlay behind.

The renderer must handle invalid or stale handles safely and expose a useful
diagnostic to the owning script. It must not crash the whole client render
pipeline because one script supplied invalid geometry.

For interactive menus and controls, see [Client UI](ui.md).
