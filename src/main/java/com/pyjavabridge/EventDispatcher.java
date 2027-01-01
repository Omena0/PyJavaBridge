package com.pyjavabridge;

import com.pyjavabridge.event.CancelMode;
import com.pyjavabridge.event.PendingEvent;

import com.google.gson.Gson;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.serializer.plain.PlainTextComponentSerializer;
import org.bukkit.Bukkit;
import org.bukkit.event.Event;
import org.bukkit.event.block.BlockExplodeEvent;
import org.bukkit.event.entity.EntityDamageEvent;
import org.bukkit.event.entity.EntityExplodeEvent;
import org.bukkit.event.entity.EntityTargetEvent;
import org.bukkit.event.inventory.InventoryClickEvent;
import org.bukkit.inventory.InventoryView;

import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.concurrent.ConcurrentHashMap;
import java.util.function.Consumer;

/**
 * Dispatches Bukkit events to a Python script over the bridge.
 * Handles event serialization, cancellation, and timeout management.
 */
public class EventDispatcher {
    private final PyJavaBridgePlugin plugin;
    private final BridgeSerializer serializer;
    private final String name;
    private final Map<Integer, PendingEvent> pendingEvents;
    private final Consumer<JsonObject> sender;
    private final Consumer<JsonObject> criticalSender;
    private final Gson gson;

    // Cache: (eventClass, methodName) -> Optional<Method> (empty = known-missing)
    private final ConcurrentHashMap<String, Optional<Method>> methodCache = new ConcurrentHashMap<>();

    EventDispatcher(PyJavaBridgePlugin plugin, BridgeSerializer serializer, String name,
                    Map<Integer, PendingEvent> pendingEvents, Consumer<JsonObject> sender,
                    Consumer<JsonObject> criticalSender, Gson gson) {
        this.plugin = plugin;
        this.serializer = serializer;
        this.name = name;
        this.pendingEvents = pendingEvents;
        this.sender = sender;
        this.criticalSender = criticalSender;
        this.gson = gson;
    }

    /** Sends a pre-built event payload to the Python script. */
    public void sendEvent(String eventName, JsonObject payload) {
        sendEvent(eventName, payload, false);
    }

    private void sendEvent(String eventName, JsonObject payload, boolean critical) {
        JsonObject message = new JsonObject();
        message.addProperty("type", "event");
        message.addProperty("event", eventName);
        message.add("payload", payload);
        (critical ? criticalSender : sender).accept(message);
    }

    /** Serializes and sends a Bukkit event to the Python script. */
    public void sendEvent(Event event, String eventName) {
        sendEvent(event, eventName, null);
    }

    /** Serializes and sends a Bukkit event to the Python script with an override
     * that controls whether the dispatcher should wait for the script to
     * complete handling (non-blocking = true => do not wait).
     */
    public void sendEvent(Event event, String eventName, Boolean nonBlockingOverride) {
        sendEvent(event, eventName, nonBlockingOverride, null);
    }

    public void sendEvent(Event event, String eventName, Boolean nonBlockingOverride, Long syncTimeoutOverrideMs) {
        if (eventName.equalsIgnoreCase("block_explode")) {
            if (event instanceof BlockExplodeEvent blockExplodeEvent) {
                handleBlockExplode(blockExplodeEvent.blockList(), event, eventName, syncTimeoutOverrideMs);
                return;
            }
            if (event instanceof EntityExplodeEvent entityExplodeEvent) {
                handleBlockExplode(entityExplodeEvent.blockList(), event, eventName, syncTimeoutOverrideMs);
                return;
            }
            return;
        }
        if (event instanceof EntityExplodeEvent && eventName.equalsIgnoreCase("entity_explode")) {
            JsonObject payload = baseEventPayload(event, eventName);
            dispatchCancellableEvent(event, eventName, payload, CancelMode.EVENT, plugin.getEventTimeoutMs(),
                    nonBlockingOverride, syncTimeoutOverrideMs);
            return;
        }
        JsonObject payload = baseEventPayload(event, eventName);
        dispatchCancellableEvent(event, eventName, payload, CancelMode.EVENT, plugin.getEventTimeoutMs(),
                nonBlockingOverride, syncTimeoutOverrideMs);
    }

    private JsonObject baseEventPayload(Event event, String eventName) {
        JsonObject payload = new JsonObject();
        payload.add("event", serializer.serialize(event));
        tryAddPayload(payload, event, "player", "getPlayer", "getWhoClicked");
        tryAddPayload(payload, event, "block", "getBlock", "getClickedBlock");
        tryAddPayload(payload, event, "entity", "getEntity");
        tryAddPayload(payload, event, "damager", "getDamager");
        if (event instanceof EntityDamageEvent damageEvent) {
            payload.addProperty("damage", damageEvent.getDamage());
            payload.addProperty("final_damage", damageEvent.getFinalDamage());
            payload.add("damage_cause", serializer.serialize(damageEvent.getCause()));
        }
        tryAddPayload(payload, event, "location", "getLocation");
        tryAddPayload(payload, event, "world", "getWorld");
        tryAddPayload(payload, event, "item", "getItem");
        tryAddPayload(payload, event, "inventory", "getInventory");
        tryAddPayload(payload, event, "chunk", "getChunk");
        // Common event-specific fields
        tryAddPayload(payload, event, "action", "getAction");
        tryAddPayload(payload, event, "hand", "getHand");
        tryAddPayload(payload, event, "from", "getFrom");
        tryAddPayload(payload, event, "to", "getTo");
        tryAddPayload(payload, event, "cause", "getCause");
        tryAddPayload(payload, event, "velocity", "getVelocity");
        tryAddPayload(payload, event, "reason", "getReason");
        tryAddPayload(payload, event, "message", "getMessage");
        tryAddPrimitive(payload, event, "new_slot", "getNewSlot");
        tryAddPrimitive(payload, event, "previous_slot", "getPreviousSlot");
        tryAddPrimitive(payload, event, "amount", "getAmount");
        tryAddPrimitive(payload, event, "slot", "getSlot");
        if (event instanceof EntityTargetEvent targetEvent) {
            payload.add("target", serializer.serialize(targetEvent.getTarget()));
            payload.add("reason", serializer.serialize(targetEvent.getReason()));
        }
        if (event instanceof InventoryClickEvent clickEvent) {
            InventoryView view = clickEvent.getView();
            String title = view != null ? getInventoryViewTitle(view) : "";
            org.bukkit.inventory.Inventory inventory = clickEvent.getClickedInventory();
            if (inventory == null && view != null) {
                inventory = view.getTopInventory();
            }
            if (inventory != null) {
                payload.add("inventory", serializeInventoryWithTitle(inventory, title));
            }
            payload.addProperty("slot", clickEvent.getSlot());
            payload.add("item", serializer.serialize(clickEvent.getCurrentItem()));
        }
        return payload;
    }

    private boolean dispatchCancellableEvent(Event event, String eventName, JsonObject payload,
            CancelMode cancelMode, long timeoutMs, Boolean nonBlockingOverride, Long syncTimeoutOverrideMs) {
        boolean cancellable = event instanceof org.bukkit.event.Cancellable;
        // Only cancellable events require a synchronous decision before Bukkit
        // resumes. Non-cancellable notifications are dispatched asynchronously;
        // a late reply cannot affect an event that has already returned.
        boolean waitForCompletion;
        if (nonBlockingOverride != null) {
            waitForCompletion = !nonBlockingOverride && cancellable;
        } else {
            waitForCompletion = cancellable;
        }

        int eventId = -1;
        if (waitForCompletion) {
            eventId = plugin.nextEventId();
            payload.addProperty("id", eventId);
            PendingEvent pending = new PendingEvent();
            if (cancellable) {
                pending.cancellable = (org.bukkit.event.Cancellable) event;
            }
            pending.event = event;
            pending.id = eventId;
            pendingEvents.put(eventId, pending);
        }

        // Cancellable decisions are protocol-critical and must not be dropped
        // under backpressure; ordinary notifications may be dropped.
        sendEvent(eventName, payload, waitForCompletion);
        if (!waitForCompletion) {
            return false;
        }

        PendingEvent pending = pendingEvents.get(eventId);
        if (pending != null) {
            long effectiveTimeoutMs = syncTimeoutOverrideMs != null
                    ? syncTimeoutOverrideMs
                    : Bukkit.isPrimaryThread() ? plugin.getSyncEventTimeoutMs() : timeoutMs;
            boolean completed = false;
            boolean interrupted = false;
            try {
                completed = awaitCompletion(pending.latch, effectiveTimeoutMs, plugin::drainMainThreadQueue);
            } catch (InterruptedException ignored) {
                Thread.currentThread().interrupt();
                interrupted = true;
                completed = pending.latch.getCount() == 0;
            }
            boolean noTimeout = effectiveTimeoutMs < 0;
            if (!completed) {
                pendingEvents.remove(eventId, pending);
            }
            if (!noTimeout && !completed && !interrupted) {
                plugin.getLogger().warning("[" + name + "] Event handler timed out for " + eventName
                        + " after " + effectiveTimeoutMs + "ms");
            }
            try {
                if (completed) {
                    boolean cancelRequested = pending.cancelRequested.get();
                    if (pending.chatOverride != null && isChatEvent(pending.event)) {
                        if (pending.cancellable != null) {
                            pending.cancellable.setCancelled(true);
                        }
                        String message = pending.chatOverride;
                        Bukkit.getScheduler().runTask(plugin,
                                () -> Bukkit.getServer().broadcast(net.kyori.adventure.text.Component.text(message)));
                    }
                    if (pending.damageOverride != null && pending.event instanceof EntityDamageEvent damageEvent) {
                        damageEvent.setDamage(pending.damageOverride);
                    }
                    if (pending.respawnOverride != null && pending.event instanceof org.bukkit.event.player.PlayerRespawnEvent respawnEvent) {
                        respawnEvent.setRespawnLocation(pending.respawnOverride);
                    }
                    if (pending.targetOverrideSet && pending.event instanceof EntityTargetEvent targetEvent) {
                        targetEvent.setTarget(pending.targetOverride instanceof org.bukkit.entity.LivingEntity le ? le : null);
                    }
                    if (cancelRequested && cancelMode == CancelMode.EVENT && pending.cancellable != null) {
                        pending.cancellable.setCancelled(true);
                    }
                }
            } finally {
                pendingEvents.remove(eventId);
            }
        }

        if (cancellable) {
            return ((org.bukkit.event.Cancellable) event).isCancelled();
        }
        return false;
    }

    @SuppressWarnings("deprecation")
    private boolean isChatEvent(Event event) {
        return event instanceof org.bukkit.event.player.AsyncPlayerChatEvent
                || event instanceof org.bukkit.event.player.PlayerChatEvent
                || event instanceof io.papermc.paper.event.player.AsyncChatEvent;
    }

    private void handleBlockExplode(List<org.bukkit.block.Block> blocks, Event event, String eventName,
            Long syncTimeoutOverrideMs) {
        if (blocks.isEmpty()) {
            return;
        }
        List<PendingEvent> batch = new ArrayList<>(blocks.size());
        List<JsonObject> payloads = new ArrayList<>(blocks.size());
        java.util.concurrent.CountDownLatch batchLatch = new java.util.concurrent.CountDownLatch(blocks.size());
        // Compute the base event payload once and clone per-block
        JsonObject basePayload = baseEventPayload(event, eventName);
        for (org.bukkit.block.Block block : blocks) {
            JsonObject payload = new JsonObject();
            for (Map.Entry<String, JsonElement> e : basePayload.entrySet()) {
                payload.add(e.getKey(), e.getValue());
            }
            int eventId = plugin.nextEventId();
            payload.addProperty("id", eventId);
            payload.add("block", serializer.serialize(block));
            PendingEvent pending = new PendingEvent();
            pending.block = block;
            pending.id = eventId;
            pending.batchLatch = batchLatch;
            pendingEvents.put(eventId, pending);
            batch.add(pending);
            payloads.add(payload);
        }
        sendBatch(eventName, payloads);
        long effectiveTimeoutMs = syncTimeoutOverrideMs != null
                ? syncTimeoutOverrideMs
                : Bukkit.isPrimaryThread() ? plugin.getSyncExplosionTimeoutMs() : plugin.getExplosionTimeoutMs();
        boolean completed = false;
        boolean interrupted = false;
        try {
            completed = awaitCompletion(batchLatch, effectiveTimeoutMs, plugin::drainMainThreadQueue);
        } catch (InterruptedException ignored) {
            Thread.currentThread().interrupt();
            interrupted = true;
            completed = batchLatch.getCount() == 0;
        }
        if (!completed) {
            for (PendingEvent pending : batch) {
                if (pending.latch.getCount() > 0) {
                    pendingEvents.remove(pending.id, pending);
                }
            }
            if (effectiveTimeoutMs >= 0 && !interrupted) {
                plugin.getLogger().warning("[" + name + "] Explosion handler timed out for " + eventName
                        + " after " + effectiveTimeoutMs + "ms (" + batchLatch.getCount() + " pending blocks)");
            }
        }
        java.util.Iterator<org.bukkit.block.Block> iterator = blocks.iterator();
        // Build identity map for O(1) lookup instead of O(n*m) nested loop
        java.util.IdentityHashMap<org.bukkit.block.Block, PendingEvent> blockToPending = new java.util.IdentityHashMap<>();
        for (PendingEvent pending : batch) {
            if (pending.block != null) {
                blockToPending.put(pending.block, pending);
            }
        }
        while (iterator.hasNext()) {
            org.bukkit.block.Block block = iterator.next();
            PendingEvent pending = blockToPending.get(block);
            if (pending != null && pending.cancelRequested.get()) {
                iterator.remove();
            }
        }
        for (PendingEvent pending : batch) {
            pendingEvents.remove(pending.id);
        }
    }

    static boolean awaitCompletion(java.util.concurrent.CountDownLatch latch, long timeoutMs,
            Runnable mainThreadPump) throws InterruptedException {
        long deadline = timeoutMs < 0 ? Long.MAX_VALUE : System.currentTimeMillis() + timeoutMs;
        while (latch.getCount() > 0 && (timeoutMs < 0 || System.currentTimeMillis() < deadline)) {
            mainThreadPump.run();
            long waitMs = timeoutMs < 0 ? 2L : Math.min(2L, Math.max(1L, deadline - System.currentTimeMillis()));
            latch.await(waitMs, java.util.concurrent.TimeUnit.MILLISECONDS);
        }
        return latch.getCount() == 0;
    }

    private void sendBatch(String eventName, List<JsonObject> payloads) {
        JsonObject message = new JsonObject();
        message.addProperty("type", "event_batch");
        message.addProperty("event", eventName);
        message.add("payloads", gson.toJsonTree(payloads));
        criticalSender.accept(message);
    }

    private Method getCachedMethod(Class<?> eventClass, String methodName) {
        String key = eventClass.getName() + "." + methodName;
        return methodCache.computeIfAbsent(key, k -> {
            try {
                return Optional.of(eventClass.getMethod(methodName));
            } catch (Exception e) {
                return Optional.empty();
            }
        }).orElse(null);
    }

    private void tryAddPayload(JsonObject payload, Event event, String key, String... methodNames) {
        if (payload.has(key)) return;
        Class<?> eventClass = event.getClass();
        for (String methodName : methodNames) {
            Method method = getCachedMethod(eventClass, methodName);
            if (method == null) continue;
            try {
                Object value = method.invoke(event);
                if (value != null) {
                    payload.add(key, serializer.serialize(value));
                    return;
                }
            } catch (Exception e) {
                // Method exists but invocation failed — may indicate a transient entity state
                plugin.getLogger().fine("[" + name + "] tryAddPayload '" + key + "' via " + methodName + " failed: " + e.getMessage());
            }
        }
    }

    private void tryAddPrimitive(JsonObject payload, Event event, String key, String... methodNames) {
        if (payload.has(key)) return;
        Class<?> eventClass = event.getClass();
        for (String methodName : methodNames) {
            Method method = getCachedMethod(eventClass, methodName);
            if (method == null) continue;
            try {
                Object value = method.invoke(event);
                if (value instanceof Number number) {
                    payload.addProperty(key, number);
                } else if (value instanceof Boolean bool) {
                    payload.addProperty(key, bool);
                } else if (value instanceof String str) {
                    payload.addProperty(key, str);
                } else if (value != null) {
                    payload.add(key, serializer.serialize(value));
                }
                return;
            } catch (Exception e) {
                // Method exists but invocation failed — may indicate a transient entity state
                plugin.getLogger().fine("[" + name + "] tryAddPrimitive '" + key + "' via " + methodName + " failed: " + e.getMessage());
            }
        }
    }

    private JsonElement serializeInventoryWithTitle(org.bukkit.inventory.Inventory inventory, String title) {
        JsonElement element = serializer.serialize(inventory);

        if (element != null && element.isJsonObject()) {
            JsonObject obj = element.getAsJsonObject();
            JsonObject fields = obj.has("fields") && obj.get("fields").isJsonObject()
                    ? obj.getAsJsonObject("fields")
                    : new JsonObject();

            fields.addProperty("title", title != null ? title : "");
            obj.add("fields", fields);
        }
        return element;
    }

    private String getInventoryViewTitle(InventoryView view) {
        if (view == null) {
            return "";
        }

        try {
            Component component = view.title();
            if (component != null) {
                return PlainTextComponentSerializer.plainText().serialize(component);
            }

        } catch (Exception e) {
            // title() API may not exist on older Paper versions, fall through
        }

        try {
            Method getTitle = view.getClass().getMethod("getTitle");
            Object result = getTitle.invoke(view);
            if (result != null) {
                return result.toString();
            }

        } catch (Exception e) {
            // Legacy getTitle() method not available either
        }
        return "";
    }
}
