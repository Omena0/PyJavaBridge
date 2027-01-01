package com.pyjavabridge;

import com.pyjavabridge.client.ClientModFacade;
import com.pyjavabridge.client.UntrustedClientData;
import com.pyjavabridge.event.EventSubscription;
import com.pyjavabridge.event.PendingEvent;
import com.pyjavabridge.facade.*;
import com.pyjavabridge.util.EntityGoneException;
import com.pyjavabridge.util.EnumValue;
import com.pyjavabridge.util.EntitySpawner;
import com.pyjavabridge.util.ObjectRegistry;

import com.google.gson.Gson;
import com.google.gson.GsonBuilder;
import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.serializer.plain.PlainTextComponentSerializer;
import org.bukkit.Bukkit;
import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.NamespacedKey;
import org.bukkit.Registry;
import org.bukkit.Sound;
import io.papermc.paper.persistence.PersistentDataContainerView;
import io.papermc.paper.registry.RegistryAccess;
import io.papermc.paper.registry.RegistryKey;
import org.bukkit.World;
import org.bukkit.block.Block;
import org.bukkit.block.BlockState;
import org.bukkit.block.Sign;
import org.bukkit.block.sign.Side;
import org.bukkit.block.sign.SignSide;
import org.bukkit.block.Furnace;
import org.bukkit.entity.Display;
import org.bukkit.entity.Entity;
import org.bukkit.entity.EntityType;
import org.bukkit.entity.Player;
import org.bukkit.entity.TextDisplay;
import org.bukkit.event.Event;
import org.bukkit.event.EventPriority;
import org.bukkit.inventory.InventoryHolder;
import org.bukkit.inventory.ItemStack;
import org.bukkit.inventory.ShapedRecipe;
import org.bukkit.inventory.ShapelessRecipe;
import org.bukkit.inventory.FurnaceRecipe;
import org.bukkit.inventory.meta.ItemMeta;
import org.bukkit.inventory.meta.Damageable;
import org.bukkit.enchantments.Enchantment;
import org.bukkit.inventory.ItemFlag;
import org.bukkit.GameRule;
import org.bukkit.WorldBorder;
import org.bukkit.TreeType;
import org.bukkit.Particle;
import org.bukkit.Statistic;
import org.bukkit.persistence.PersistentDataContainer;
import org.bukkit.persistence.PersistentDataType;
import org.bukkit.permissions.PermissionAttachment;
import org.bukkit.util.Transformation;
import org.bukkit.Color;
import net.kyori.adventure.text.minimessage.MiniMessage;
import org.joml.Vector3f;
import org.joml.Quaternionf;

import java.io.DataInputStream;
import java.io.File;
import java.io.IOException;
import java.lang.reflect.Field;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

import org.msgpack.core.MessagePack;
import org.msgpack.core.MessagePacker;
import org.msgpack.core.MessageUnpacker;
import org.msgpack.core.MessageFormat;
import org.msgpack.core.buffer.ArrayBufferOutput;
import org.bukkit.event.Listener;
import org.bukkit.event.EventHandler;
import org.bukkit.event.player.PlayerQuitEvent;

/**
 * Represents a single Python script bridge connection.
 * Manages the IPC protocol (stdin/stdout), message routing,
 * event subscriptions, and object handle registry for one script.
 */
public class BridgeInstance {
    private final PyJavaBridgePlugin plugin;
    private final String name;
    private final Path scriptPath;
    private final Path scriptsDir;
    private final Path runtimeDir;
    // Keep null map values, matching the MessagePack encoder, so both formats deliver the same keys.
    private final Gson gson = new GsonBuilder().serializeNulls().create();
    private final ObjectRegistry registry = new ObjectRegistry();
    private final Map<String, EventSubscription> subscriptions = new ConcurrentHashMap<>();
    private final Set<String> scriptOnlySubscriptions = ConcurrentHashMap.newKeySet();
    // Per-subscription non-blocking flags (true -> fire-and-forget)
    private final Map<String, Boolean> subscriptionNonBlocking = new ConcurrentHashMap<>();
    private final Map<UUID, PermissionAttachment> permissionAttachments = new ConcurrentHashMap<>();

    private static final Object UNHANDLED = new Object();
    private static final JsonObject EMPTY_JSON_OBJ = new JsonObject();

    private final Map<Integer, PendingEvent> pendingEvents = new ConcurrentHashMap<>();
    private final Map<Integer, TabRequest> pendingTabCompletes = new ConcurrentHashMap<>();
    private final Map<String, CachedCompletions> tabCompleteCache = new ConcurrentHashMap<>();
    private final java.util.concurrent.atomic.AtomicInteger tabCompleteIdCounter = new java.util.concurrent.atomic.AtomicInteger(0);
    private final Object writeLock = new Object();

    private static final long TAB_CACHE_TTL_MS = 2_000L;
    private static final long TAB_PENDING_TTL_MS = 5_000L;
    private static final int MAX_TAB_CACHE_ENTRIES = 512;

    private record TabRequest(String key, long createdNanos) {
    }

    private record CachedCompletions(List<String> results, long expiresAtMs) {
    }

    private static final int WRITE_QUEUE_MAX_MESSAGES = 1024;
    private static final long WRITE_QUEUE_MAX_BYTES = 4L * 1024 * 1024;

    // Serialization format negotiation: default JSON, may switch to msgpack on handshake
    private volatile boolean useMsgpack = false;

    private final BridgeSerializer serializer;
    private final EventDispatcher eventDispatcher;
    private final EntitySpawner entitySpawner;
    private final ServerBootGate serverBootGate;

    private final ChatFacade chatFacade = new ChatFacade();
    private final RaycastFacade raycastFacade = new RaycastFacade();
    private final ReflectFacade reflectFacade = new ReflectFacade();
    private final RegionFacade regionFacade = new RegionFacade();
    private final ParticleFacade particleFacade = new ParticleFacade();
    private final PermissionsFacade permissionsFacade;
    private final MetricsFacade metricsFacade;
    private final RefFacade refFacade;
    private final CommandsFacade commandsFacade;
    private final DatapackFacade datapackFacade;
    private final ClientModFacade clientModFacade;

    private DataInputStream reader;
    private volatile BridgeWriter messageWriter;
    private Thread bridgeThread;
    private Process pythonProcess;
    private volatile boolean running = false;
    private volatile boolean scriptReady = false;
    private volatile CountDownLatch shutdownLatch;
    private final java.util.concurrent.atomic.AtomicBoolean shutdownSignalSent =
            new java.util.concurrent.atomic.AtomicBoolean(false);
    private volatile long shutdownDeadlineNanos;
    private org.bukkit.event.Listener playerQuitListener;

    BridgeInstance(PyJavaBridgePlugin plugin, String name, Path scriptPath, Path scriptsDir, Path runtimeDir,
            boolean serverStartupScript) {
        this.plugin = plugin;
        this.name = name;
        this.scriptPath = scriptPath;
        this.scriptsDir = scriptsDir;
        this.runtimeDir = runtimeDir;
        this.serializer = new BridgeSerializer(registry, gson, plugin);
        this.entitySpawner = new EntitySpawner(plugin.getLogger(), name);
        this.serverBootGate = new ServerBootGate(serverStartupScript);
        this.eventDispatcher = new EventDispatcher(plugin, serializer, name, pendingEvents,
                this::send, gson);
        this.permissionsFacade = new PermissionsFacade(plugin, permissionAttachments);
        this.metricsFacade = new MetricsFacade(plugin);
        this.refFacade = new RefFacade(this);
        this.commandsFacade = new CommandsFacade(plugin, this);
        this.datapackFacade = new DatapackFacade(plugin);
        this.clientModFacade = new ClientModFacade(plugin);

        playerQuitListener = new Listener() {
            @EventHandler
            public void onPlayerQuit(PlayerQuitEvent event) {
                PermissionAttachment attachment = permissionAttachments.remove(event.getPlayer().getUniqueId());
                if (attachment != null) {
                    try {
                        event.getPlayer().removeAttachment(attachment);
                    } catch (Exception e) {
                        // Attachment may already be invalid if plugin is disabling
                        plugin.getLogger().fine("[" + name + "] Could not remove permission attachment: " + e.getMessage());
                    }
                }
            }
        };
        Bukkit.getPluginManager().registerEvents(playerQuitListener, plugin);
    }

    public boolean isRunning() {
        BridgeWriter writer = messageWriter;
        return running && writer != null && !writer.isFailed();
    }

    public PyJavaBridgePlugin getPlugin() {
        return plugin;
    }

    public String getName() {
        return name;
    }

    public Gson getGson() {
        return gson;
    }

    Path getScriptPath() {
        return scriptPath;
    }

    public boolean hasSubscription(String eventName) {
        return subscriptions.containsKey(eventName) || scriptOnlySubscriptions.contains(eventName);
    }

    /**
     * Diagnostic helper: return a snapshot of registered subscription keys.
     */
    public java.util.Set<String> getSubscriptionNames() {
        java.util.Set<String> names = new java.util.HashSet<>(subscriptions.keySet());
        names.addAll(scriptOnlySubscriptions);
        return names;
    }

    /**
     * Returns an unmodifiable view of subscription keys for diagnostics.
     */
    public java.util.Set<String> getSubscriptionKeys() {
        return java.util.Collections.unmodifiableSet(getSubscriptionNames());
    }

    /** Starts the Python process and bridge communication thread. */
    void start() {
        running = true;

        startPythonProcess();
        if (pythonProcess == null) {
            logError("Failed to start python process", null);
            return;
        }

        bridgeThread = new Thread(this::bridgeLoop, "PyJavaBridge-" + name);
        bridgeThread.start();
    }

    private volatile boolean shutdownStarted = false;

    void shutdown() {
        shutdown(1500L);
    }

    /**
     * Begin shutdown. When called on the primary thread the blocking cleanup is
     * moved to a daemon thread; the returned method never waits on Python I/O
     * from the server thread.
     */
    void shutdown(long timeoutMs) {
        synchronized (writeLock) {
            if (shutdownStarted) return;
            shutdownStarted = true;
        }
        requestShutdown(timeoutMs);
        if (Bukkit.isPrimaryThread()) {
            Thread thread = new Thread(this::shutdownInternal, "PyJavaBridge-Shutdown-" + name);
            thread.setDaemon(true);
            thread.start();
        } else {
            shutdownInternal();
        }
    }

    /**
     * Blocking shutdown for a bridge worker (never call on the primary thread).
     */
    void shutdownBlocking(long timeoutMs) {
        synchronized (writeLock) {
            if (shutdownStarted) return;
            shutdownStarted = true;
        }
        requestShutdown(timeoutMs);
        shutdownInternal();
    }

    /** Send the shutdown notification once, without waiting for the ack. */
    void requestShutdown(long timeoutMs) {
        if (!running) {
            return;
        }
        if (!shutdownSignalSent.compareAndSet(false, true)) {
            return;
        }
        shutdownLatch = new CountDownLatch(1);
        shutdownDeadlineNanos = System.nanoTime() + Math.max(0L, timeoutMs) * 1_000_000L;
        JsonObject msg = new JsonObject();
        msg.addProperty("type", "shutdown");
        send(msg);
    }

    private void awaitShutdownAck() {
        CountDownLatch latch = shutdownLatch;
        if (latch == null) {
            return;
        }
        long remaining = shutdownDeadlineNanos - System.nanoTime();
        if (remaining <= 0L) {
            return;
        }
        try {
            latch.await(remaining, TimeUnit.NANOSECONDS);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }

    /** Force-close communication when graceful cleanup exceeds the global deadline. */
    void forceClose() {
        running = false;
        BridgeWriter writer = messageWriter;
        messageWriter = null;
        if (writer != null) {
            writer.abort(new IOException("Bridge shutdown deadline exceeded"));
        }
        closeQuietly(reader);
        if (pythonProcess != null) {
            pythonProcess.destroyForcibly();
        }
        failPendingWork(new IOException("Bridge forced closed"));
    }

    private void removePermissionAttachments() {
        for (Map.Entry<UUID, PermissionAttachment> entry : permissionAttachments.entrySet()) {
            Player player = Bukkit.getPlayer(entry.getKey());
            if (player != null) {
                try {
                    player.removeAttachment(entry.getValue());
                } catch (Throwable t) {
                    plugin.getLogger().fine("[" + name + "] permission attachment cleanup failed: " + t.getMessage());
                }
            }
        }
    }

    private void shutdownInternal() {
        awaitShutdownAck();
        running = false;

        // Cleanup must be reliable even when Python never acknowledged.
        // HandlerList.unregisterAll is safe off the server thread; boss-bar and
        // command-map cleanup are best-effort and bounded.
        for (EventSubscription subscription : subscriptions.values()) {
            if (subscription != null) {
                try {
                    subscription.unregister();
                } catch (Throwable t) {
                    plugin.getLogger().fine("[" + name + "] subscription cleanup failed: " + t.getMessage());
                }
            }
        }
        subscriptions.clear();
        subscriptionNonBlocking.clear();
        scriptOnlySubscriptions.clear();

        if (!pendingEvents.isEmpty()) {
            failPendingWork(new IllegalStateException("Bridge shutting down"));
        }
        pendingTabCompletes.clear();
        tabCompleteCache.clear();
        pendingEvents.clear();

        // Remove every permission attachment this script created, not just ones
        // belonging to players who happened to disconnect. Do it on the server
        // thread (bounded) and fall back to a direct best-effort removal.
        try {
            plugin.runOnMainThread(this, () -> {
                removePermissionAttachments();
                return null;
            }).get(1000L, TimeUnit.MILLISECONDS);
        } catch (Throwable t) {
            removePermissionAttachments();
        }
        permissionAttachments.clear();

        if (playerQuitListener != null) {
            try {
                org.bukkit.event.HandlerList.unregisterAll(playerQuitListener);
            } catch (Throwable ignored) {
            }
            playerQuitListener = null;
        }

        plugin.unregisterScriptCommands(this);

        // Remove boss bars so they disappear from players' screens.
        for (Object obj : registry.getAll()) {
            if (obj instanceof org.bukkit.boss.BossBar bar) {
                try {
                    bar.removeAll();
                } catch (Throwable t) {
                    plugin.getLogger().fine("[" + name + "] Could not remove boss bar: " + t.getMessage());
                }
            }
        }

        closeQuietly(reader);
        BridgeWriter writer = messageWriter;
        messageWriter = null;
        if (writer != null) {
            writer.close(1000L);
        }

        if (pythonProcess != null) {
            pythonProcess.destroy();
            try {
                long remainingMs = Math.max(0L, (shutdownDeadlineNanos - System.nanoTime()) / 1_000_000L);
                long waitMs = Math.min(1000L, remainingMs);
                if (waitMs > 0 && !pythonProcess.waitFor(waitMs, java.util.concurrent.TimeUnit.MILLISECONDS)) {
                    pythonProcess.destroyForcibly();
                }
            } catch (InterruptedException ignored) {
                Thread.currentThread().interrupt();
                pythonProcess.destroyForcibly();
            }
        }
    }

    private void bridgeLoop() {
        try {
            reader = new DataInputStream(pythonProcess.getInputStream());
            BridgeWriter writer = new BridgeWriter(name, pythonProcess.getOutputStream(),
                    WRITE_QUEUE_MAX_MESSAGES, WRITE_QUEUE_MAX_BYTES, this::handleWriterFailure);
            messageWriter = writer;
            writer.start();
            plugin.getLogger().info("[" + name + "] Bridge connected via stdin/stdout");

            while (running) {
                int length;
                try {
                    length = reader.readInt();
                } catch (IOException eof) {
                    break;
                }
                if (length <= 0 || length > plugin.getMaxMessageSize()) {
                    plugin.getLogger().severe("[" + name + "] Invalid message length: " + length);
                    break;
                }
                byte[] payload = new byte[length];
                reader.readFully(payload);
                JsonObject message;
                try {
                    message = deserializePayload(payload);
                } catch (Exception e) {
                    plugin.getLogger().severe("[" + name + "] Failed to parse message: " + e.getMessage());
                    continue;
                }
                if (!message.has("type") || !message.get("type").isJsonPrimitive()) {
                    plugin.getLogger().warning("[" + name + "] Received message without valid 'type' field, skipping");
                    continue;
                }
                try {
                    handleMessage(message);
                } catch (Throwable t) {
                    // One malformed or unexpected message must not tear down an
                    // otherwise healthy bridge. Complete the originating request
                    // exceptionally when it has a numeric id.
                    String failedType = message.get("type").getAsString();
                    plugin.getLogger().warning("[" + name + "] Message handler failed for type '"
                            + failedType + "': " + t);
                    boolean isRequest = "call".equals(failedType)
                            || "call_batch".equals(failedType)
                            || "wait".equals(failedType);
                    if (isRequest && message.has("id") && message.get("id").isJsonPrimitive()
                            && message.getAsJsonPrimitive("id").isNumber()) {
                        sendError(message.get("id").getAsInt(), "Malformed bridge message", t, "INVALID_MESSAGE");
                    }
                }
            }

        } catch (IOException e) {
            if (running) {
                logError("Bridge IO error", e);
            }

        } finally {
            shutdown();
        }
    }

    private void handleMessage(JsonObject message) {
        String type = message.get("type").getAsString();
        long startNano = System.nanoTime();

        if (plugin.isDebugEnabled()) {
            plugin.broadcastDebug("[PJB] P2J " + name + ": " + type + " " + summarizeMessage(message));
        }

        switch (type) {
            case "subscribe" -> handleSubscribe(message);
            case "call" -> { handleCall(message, startNano); return; }
            case "call_batch" -> { handleCallBatch(message, startNano); return; }
            case "wait" -> handleWait(message);
            case "handshake" -> handleHandshake(message);
            case "ready" -> {
                scriptReady = true;
                trySendServerBoot();
            }
            case "event_done" -> handleEventDone(message);
            case "event_cancel" -> handleEventCancel(message);
            case "event_result" -> handleEventResult(message);
            case "register_command" -> handleRegisterCommand(message);
            case "tab_complete_response" -> handleTabCompleteResponse(message);
            case "script_message" -> handleScriptMessage(message);
            case "get_scripts" -> handleGetScripts(message);
            case "remove_entities" -> handleRemoveEntities(message);
            case "update_entities" -> handleUpdateEntities(message);
            case "move_entities" -> handleMoveEntities(message);
            case "release" -> handleRelease(message);
            case "fire_event" -> handleFireEvent(message);
            case "shutdown_ack" -> {
                if (shutdownLatch != null) {
                    shutdownLatch.countDown();
                }
            }
            default -> sendError(message, "Unknown message type: " + type, null);
        }
    }

    void serverStartupCompleted() {
        trySendServerBoot();
    }

    private void trySendServerBoot() {
        if (!scriptReady || !serverBootGate.claimDelivery(plugin.isServerStartupComplete())) {
            return;
        }
        Bukkit.getScheduler().runTaskLater(plugin, () -> {
            if (running) {
                sendEvent("server_boot", new JsonObject());
            }
        }, 2L);
    }

    private String summarizeMessage(JsonObject message) {
        String type = message.has("type") ? message.get("type").getAsString() : "";
        StringBuilder sb = new StringBuilder();
        switch (type) {
            case "call" -> {
                if (message.has("method")) sb.append(message.get("method").getAsString());
                if (message.has("handle")) sb.append(" handle=").append(message.get("handle").getAsInt());
                if (message.has("id")) sb.append(" id=").append(message.get("id").getAsInt());
            }
            case "call_batch" -> {
                int count = message.has("messages") ? message.getAsJsonArray("messages").size() : 0;
                boolean atomic = message.has("atomic") && message.get("atomic").getAsBoolean();
                sb.append(count).append(" calls").append(atomic ? " atomic" : "");
            }
            case "subscribe" -> {
                if (message.has("event")) sb.append(message.get("event").getAsString());
            }
            case "register_command" -> {
                if (message.has("name")) sb.append("/").append(message.get("name").getAsString());
            }
            case "return" -> {
                if (message.has("id")) sb.append("id=").append(message.get("id").getAsInt());
            }
            case "error" -> {
                if (message.has("id")) sb.append("id=").append(message.get("id").getAsInt());
                if (message.has("message")) sb.append(" ").append(message.get("message").getAsString());
            }
            case "event" -> {
                if (message.has("event")) sb.append(message.get("event").getAsString());
            }
            case "event_done", "event_cancel" -> {
                if (message.has("id")) sb.append("id=").append(message.get("id").getAsInt());
            }
            case "event_result" -> {
                if (message.has("id")) sb.append("id=").append(message.get("id").getAsInt());
                if (message.has("result_type")) sb.append(" ").append(message.get("result_type").getAsString());
            }
            case "release" -> {
                int count = message.has("handles") && message.get("handles").isJsonArray()
                        ? message.getAsJsonArray("handles").size() : 0;
                sb.append(count).append(" handles");
            }
            case "remove_entities" -> {
                int count = message.has("handles") && message.get("handles").isJsonArray()
                        ? message.getAsJsonArray("handles").size() : 0;
                sb.append(count).append(" entities");
            }
            case "move_entities", "update_entities" -> {
                int count = message.has("entries") && message.get("entries").isJsonArray()
                        ? message.getAsJsonArray("entries").size() : 0;
                sb.append(count).append(" entries");
            }
            case "wait" -> {
                if (message.has("ticks")) sb.append(message.get("ticks").getAsLong()).append(" ticks");
            }
            default -> {}
        }
        return sb.toString();
    }

    private void handleWait(JsonObject message) {
        int id = message.get("id").getAsInt();

        long ticks = message.has("ticks") ? message.get("ticks").getAsLong() : 1L;

        Bukkit.getScheduler().runTaskLater(plugin, () -> {
            JsonObject response = new JsonObject();

            response.addProperty("type", "return");
            response.addProperty("id", id);
            response.add("result", gson.toJsonTree(null));

            send(response);
        }, ticks);
    }

    private void handleHandshake(JsonObject message) {
        String format = message.has("format") ? message.get("format").getAsString() : "json";
        if ("msgpack".equals(format)) {
            useMsgpack = true;
            plugin.getLogger().info("[" + name + "] Switched to msgpack serialization");
        } else {
            plugin.getLogger().info("[" + name + "] Using JSON serialization");
        }
    }

    private void handleRegisterCommand(JsonObject message) {
        String commandName = message.get("name").getAsString();

        // Validate command name
        if (commandName == null || commandName.isEmpty()) {
            plugin.getLogger().warning("[" + name + "] Attempted to register command with empty name");
            return;
        }
        if (commandName.length() > 64) {
            plugin.getLogger().warning("[" + name + "] Command name too long (max 64): " + commandName);
            return;
        }
        if (!commandName.matches("[a-zA-Z0-9_-]+")) {
            plugin.getLogger().warning("[" + name + "] Invalid command name (alphanumeric, _ and - only): " + commandName);
            return;
        }

        String permission = message.has("permission") ? message.get("permission").getAsString() : null;
        String description = message.has("description") ? message.get("description").getAsString() : null;
        String usage = message.has("usage") ? message.get("usage").getAsString() : null;
        boolean hasDynamicTabComplete = message.has("has_tab_complete") && message.get("has_tab_complete").getAsBoolean();
        List<String> aliases = new ArrayList<>();
        if (message.has("aliases") && message.get("aliases").isJsonArray()) {
            for (JsonElement aliasElement : message.getAsJsonArray("aliases")) {
                String alias = aliasElement.getAsString().trim().toLowerCase(java.util.Locale.ROOT);
                if (!alias.isEmpty() && !alias.equalsIgnoreCase(commandName) && alias.matches("[a-z0-9_-]+")
                        && !aliases.contains(alias)) {
                    aliases.add(alias);
                } else if (!alias.isEmpty()) {
                    plugin.getLogger().warning("[" + name + "] Ignoring invalid or duplicate command alias: " + alias);
                }
            }
        }

        Map<Integer, List<String>> completions = null;
        if (message.has("completions")) {
            completions = new java.util.HashMap<>(16);
            JsonObject compObj = message.getAsJsonObject("completions");
            for (var entry : compObj.entrySet()) {
                int index = Integer.parseInt(entry.getKey());
                List<String> values = new ArrayList<>(entry.getValue().getAsJsonArray().size());
                for (var el : entry.getValue().getAsJsonArray()) {
                    values.add(el.getAsString());
                }
                completions.put(index, values);
            }
        }

        plugin.getLogger().info("[" + name + "] Registering command /" + commandName);

        // Must run on main thread to avoid ConcurrentModificationException
        // when the server iterates the command map (e.g. SimpleHelpMap.initializeCommands).
        final Map<Integer, List<String>> finalCompletions = completions;
        final String finalDescription = description;
        final String finalUsage = usage;
        final List<String> finalAliases = List.copyOf(aliases);
        plugin.runOnMainThread(this, () -> {
            plugin.registerScriptCommand(commandName, BridgeInstance.this, permission, finalCompletions, hasDynamicTabComplete, finalDescription, finalAliases, finalUsage);
            return null;
        });
    }

    private void handleTabCompleteResponse(JsonObject message) {
        int id = message.get("id").getAsInt();
        TabRequest request = pendingTabCompletes.remove(id);
        if (request == null) {
            // Late/duplicate response after expiry: ignore, never touch live state.
            return;
        }

        List<String> results = new ArrayList<>();
        if (message.has("results") && message.get("results").isJsonArray()) {
            var arr = message.getAsJsonArray("results");
            int limit = Math.min(arr.size(), 200);
            results = new ArrayList<>(limit);
            for (int i = 0; i < limit; i++) {
                JsonElement el = arr.get(i);
                if (!el.isJsonNull()) {
                    results.add(el.getAsString());
                }
            }
        }
        if (request.key() != null) {
            long expires = System.currentTimeMillis() + TAB_CACHE_TTL_MS;
            tabCompleteCache.put(request.key(), new CachedCompletions(List.copyOf(results), expires));
            if (tabCompleteCache.size() > MAX_TAB_CACHE_ENTRIES) {
                long now = System.currentTimeMillis();
                tabCompleteCache.entrySet().removeIf(e -> e.getValue().expiresAtMs() < now);
            }
        }
    }

    /**
     * Dynamic tab completion must return before the vanilla command dispatcher
     * continues, so the primary thread cannot wait for Python. We return a
     * cached result when available, dispatch one request at a time, and let a
     * later completion use the refreshed cache.
     */
    public List<String> requestTabComplete(String commandName, String[] args, org.bukkit.command.CommandSender sender) {
        if (!running) return List.of();

        String senderKey = sender instanceof Player player
                ? player.getUniqueId().toString()
                : sender != null ? sender.getClass().getName() : "?";
        String key = commandName + "|" + senderKey + "|" + String.join("\u0000", args);

        long now = System.currentTimeMillis();
        CachedCompletions cached = tabCompleteCache.get(key);
        if (cached != null && cached.expiresAtMs() >= now) {
            return cached.results();
        }
        if (cached != null) {
            tabCompleteCache.remove(key);
        }

        // Opportunistically expire abandoned in-flight requests.
        long staleBefore = System.nanoTime() - TAB_PENDING_TTL_MS * 1_000_000L;
        pendingTabCompletes.entrySet().removeIf(e -> e.getValue().createdNanos() < staleBefore);

        boolean alreadyInFlight = false;
        for (TabRequest request : pendingTabCompletes.values()) {
            if (key.equals(request.key())) {
                alreadyInFlight = true;
                break;
            }
        }
        if (!alreadyInFlight && pendingTabCompletes.size() < 64) {
            int requestId = tabCompleteIdCounter.incrementAndGet();
            pendingTabCompletes.put(requestId, new TabRequest(key, System.nanoTime()));

            JsonObject request = new JsonObject();
            request.addProperty("type", "tab_complete");
            request.addProperty("id", requestId);
            request.addProperty("command", commandName);
            request.add("args", gson.toJsonTree(args));
            request.add("sender", serialize(sender));
            if (sender instanceof Player player) {
                request.add("player", serialize(player));
            }
            send(request);
        }

        return cached == null ? List.of() : cached.results();
    }

    private void handleScriptMessage(JsonObject message) {
        String target = message.has("target") ? message.get("target").getAsString() : null;
        JsonElement data = message.has("data") ? message.get("data") : new JsonObject();
        if (target != null) {
            plugin.sendScriptMessage(name, target, data);
        }
    }

    private void handleGetScripts(JsonObject message) {
        int id = message.get("id").getAsInt();
        JsonObject response = new JsonObject();
        response.addProperty("type", "return");
        response.addProperty("id", id);
        com.google.gson.JsonArray arr = new com.google.gson.JsonArray();
        for (String scriptName : plugin.getScriptNames()) {
            arr.add(scriptName);
        }
        response.add("result", arr);
        send(response);
    }

    private void handleRemoveEntities(JsonObject message) {
        boolean hasId = message.has("id");
        int id = hasId ? message.get("id").getAsInt() : 0;
        JsonElement handlesEl = message.get("handles");
        if (handlesEl == null || !handlesEl.isJsonArray()) {
            if (hasId) sendError(id, "remove_entities requires handles array", null);
            return;
        }
        List<Integer> handles = new ArrayList<>(handlesEl.getAsJsonArray().size());
        for (JsonElement el : handlesEl.getAsJsonArray()) {
            handles.add(el.getAsInt());
        }
        plugin.runOnMainThread(this, () -> {
            for (int handle : handles) {
                Object obj = registry.get(handle);
                if (obj instanceof Entity entity) {
                    try {
                        entity.remove();
                    } catch (Exception e) {
                        plugin.getLogger().fine("[" + name + "] Could not remove entity: " + e.getMessage());
                    }
                }
                registry.release(handle);
            }
            if (hasId) {
                JsonObject response = new JsonObject();
                response.addProperty("type", "return");
                response.addProperty("id", id);
                response.add("result", gson.toJsonTree(handles.size()));
                send(response);
            }
            return null;
        });
    }

    private void handleUpdateEntities(JsonObject message) {
        // Fire-and-forget: no id required, but support it for backward compat
        JsonElement entriesEl = message.get("entries");
        if (entriesEl == null || !entriesEl.isJsonArray()) {
            if (message.has("id")) {
                sendError(message.get("id").getAsInt(), "update_entities requires entries array", null);
            }
            return;
        }
        JsonArray entries = entriesEl.getAsJsonArray();
        boolean hasId = message.has("id");
        int id = hasId ? message.get("id").getAsInt() : 0;
        plugin.runOnMainThread(this, () -> {
            int updated = 0;
            for (int idx = 0; idx < entries.size(); idx++) {
                JsonElement el = entries.get(idx);
                if (!el.isJsonArray()) continue;
                var pair = el.getAsJsonArray();
                if (pair.size() < 2) continue;
                int handle = pair.get(0).getAsInt();
                int argb = pair.get(1).getAsInt();
                Object obj = registry.get(handle);
                if (obj instanceof TextDisplay textDisplay) {
                    textDisplay.setBackgroundColor(Color.fromARGB(argb));
                    updated++;
                }
            }
            if (hasId) {
                JsonObject response = new JsonObject();
                response.addProperty("type", "return");
                response.addProperty("id", id);
                response.add("result", gson.toJsonTree(updated));
                send(response);
            }
            return null;
        });
    }

    private void handleMoveEntities(JsonObject message) {
        // Fire-and-forget bulk teleport + rotation + color + optional scale update
        // entries: [[handle, x, y, z, yaw, pitch, argb], ...]
        //      or: [[handle, x, y, z, yaw, pitch, argb, scaleX, scaleY, scaleZ, yOffset], ...]
        JsonElement entriesEl = message.get("entries");
        if (entriesEl == null || !entriesEl.isJsonArray()) {
            return;
        }
        JsonArray entries = entriesEl.getAsJsonArray();
        plugin.runOnMainThread(this, () -> {
            for (int idx = 0; idx < entries.size(); idx++) {
                JsonElement el = entries.get(idx);
                if (!el.isJsonArray()) continue;
                var arr = el.getAsJsonArray();
                if (arr.size() < 7) continue;
                int handle = arr.get(0).getAsInt();
                double x = arr.get(1).getAsDouble();
                double y = arr.get(2).getAsDouble();
                double z = arr.get(3).getAsDouble();
                float yaw = arr.get(4).getAsFloat();
                float pitch = arr.get(5).getAsFloat();
                int argb = arr.get(6).getAsInt();
                Object obj = registry.get(handle);
                if (obj instanceof TextDisplay textDisplay) {
                    Location loc = textDisplay.getLocation();
                    loc.setX(x);
                    loc.setY(y);
                    loc.setZ(z);
                    loc.setYaw(yaw);
                    loc.setPitch(pitch);
                    textDisplay.teleport(loc);
                    textDisplay.setRotation(yaw, pitch);
                    textDisplay.setBackgroundColor(Color.fromARGB(argb));
                    if (arr.size() >= 10) {
                        float sx = arr.get(7).getAsFloat();
                        float sy = arr.get(8).getAsFloat();
                        float sz = arr.get(9).getAsFloat();
                        float yOff = arr.size() >= 11 ? arr.get(10).getAsFloat() : 0f;
                        Quaternionf identity = new Quaternionf(0, 0, 0, 1);
                        textDisplay.setTransformation(new Transformation(
                            new Vector3f(0, yOff, 0), identity,
                            new Vector3f(sx, sy, sz), new Quaternionf(identity)));
                    }
                }
            }
            return null;
        });
    }

    private void handleRelease(JsonObject message) {
        JsonElement handlesEl = message.get("handles");
        if (handlesEl != null && handlesEl.isJsonArray()) {
            var idArray = handlesEl.getAsJsonArray();
            List<Integer> ids = new ArrayList<>(idArray.size());
            for (JsonElement el : idArray) {
                ids.add(el.getAsInt());
            }
            registry.releaseAll(ids);
        }
    }

    private void handleFireEvent(JsonObject message) {
        String eventName = message.has("event") ? message.get("event").getAsString() : null;
        if (eventName == null) return;
        JsonObject payload = message.has("data") ? message.getAsJsonObject("data") : new JsonObject();
        sendEvent(eventName, payload);
    }

    /** Signal shutdown without blocking; bounded cleanup is done by shutdown(). */
    void sendShutdownEvent() {
        requestShutdown(1500L);
    }

    public Object handleKick(Player player, List<Object> args) {
        String reason = args.isEmpty() ? "" : String.valueOf(args.get(0));
        // Try API variants in order: Component, String, legacy kickPlayer
        try {
            Method kick = player.getClass().getMethod("kick", Component.class);
            kick.invoke(player, Component.text(reason));
            return null;
        } catch (NoSuchMethodException e) {
            // API variant not available, try next
        } catch (Exception e) {
            plugin.getLogger().fine("[" + name + "] kick(Component) failed: " + e.getMessage());
        }
        try {
            Method kick = player.getClass().getMethod("kick", String.class);
            kick.invoke(player, reason);
            return null;
        } catch (NoSuchMethodException e) {
            // API variant not available, try next
        } catch (Exception e) {
            plugin.getLogger().fine("[" + name + "] kick(String) failed: " + e.getMessage());
        }
        try {
            Method kickPlayer = player.getClass().getMethod("kickPlayer", String.class);
            kickPlayer.invoke(player, reason);
        } catch (NoSuchMethodException e) {
            plugin.getLogger().warning("[" + name + "] No kick method found on player class");
        } catch (Exception e) {
            plugin.getLogger().fine("[" + name + "] kickPlayer(String) failed: " + e.getMessage());
        }
        return null;
    }

    private void handleEventDone(JsonObject message) {
        int id = message.get("id").getAsInt();
        PendingEvent pending = pendingEvents.get(id);

        if (pending != null) {
            completePendingEvent(pending);
        }
    }

    private void completePendingEvent(PendingEvent pending) {
        if (!pending.completed.compareAndSet(false, true)) {
            return;
        }
        pending.latch.countDown();
        if (pending.batchLatch != null) {
            pending.batchLatch.countDown();
        }
    }

    private void handleEventCancel(JsonObject message) {
        int id = message.get("id").getAsInt();
        PendingEvent pending = pendingEvents.get(id);

        if (pending != null) {
            pending.cancelRequested.set(true);
            completePendingEvent(pending);
        }
    }

    private void handleEventResult(JsonObject message) {
        int id = message.get("id").getAsInt();
        PendingEvent pending = pendingEvents.get(id);

        if (pending == null) {
            return;
        }

        if (!message.has("result") || message.get("result").isJsonNull()) {
            return;
        }

        String resultType = message.has("result_type") ? message.get("result_type").getAsString() : null;
        if ("damage".equalsIgnoreCase(resultType)) {
            JsonElement result = message.get("result");
            if (result.isJsonPrimitive() && result.getAsJsonPrimitive().isNumber()) {
                pending.damageOverride = result.getAsDouble();
            }
            return;
        }

        if ("respawn".equalsIgnoreCase(resultType)) {
            JsonElement result = message.get("result");
            Object deserialized = serializer.deserialize(result);
            if (deserialized instanceof org.bukkit.Location loc) {
                pending.respawnOverride = loc;
            }
            return;
        }

        if ("target".equalsIgnoreCase(resultType)) {
            JsonElement result = message.get("result");
            if (result.isJsonNull()) {
                pending.targetOverride = null;
                pending.targetOverrideSet = true;
            } else {
                Object deserialized = serializer.deserialize(result);
                if (deserialized instanceof org.bukkit.entity.Entity entity) {
                    pending.targetOverride = entity;
                    pending.targetOverrideSet = true;
                }
            }
            return;
        }

        if ("status".equalsIgnoreCase(resultType)) {
            if (message.get("result").isJsonObject()) {
                pending.statusOverride = message.getAsJsonObject("result");
            }
            return;
        }

        if (resultType == null || "chat".equalsIgnoreCase(resultType)) {
            pending.chatOverride = message.get("result").getAsString();
        }
    }

    private void handleSubscribe(JsonObject message) {
        String eventName = message.get("event").getAsString();
        boolean nonBlocking = message.has("non_blocking") && message.get("non_blocking").getAsBoolean();
        boolean ignoreCancelled = message.has("ignore_cancelled") && message.get("ignore_cancelled").getAsBoolean();
        String eventTypeName = message.has("event_type") && !message.get("event_type").isJsonNull()
                ? message.get("event_type").getAsString().trim() : null;
        if (eventTypeName != null && eventTypeName.isEmpty()) eventTypeName = null;
        // Store non-blocking preference for diagnostics and dispatch decisions
        boolean oncePerTick = message.has("once_per_tick") && message.get("once_per_tick").getAsBoolean();
        long throttleMs = message.has("throttle_ms") ? message.get("throttle_ms").getAsLong() : 0L;
        EventPriority priority = EventPriority.NORMAL;
        if (message.has("priority")) {
            try {
                priority = EventPriority.valueOf(message.get("priority").getAsString().toUpperCase(java.util.Locale.ROOT));
            } catch (IllegalArgumentException ignored) { }
        }

        if (eventTypeName == null && eventName.equalsIgnoreCase("server_boot")) {
            return;
        }

        try {
            Long syncTimeoutOverrideMs = null;
            if (message.has("sync_timeout_ms")) {
                if (message.get("sync_timeout_ms").isJsonNull()) {
                    syncTimeoutOverrideMs = -1L;
                } else {
                    long requestedTimeout = message.get("sync_timeout_ms").getAsLong();
                    if (requestedTimeout < 0 || requestedTimeout > Integer.MAX_VALUE) {
                        throw new IllegalArgumentException("sync_timeout_ms must be between 0 and "
                                + Integer.MAX_VALUE + ", or null for no timeout");
                    }
                    syncTimeoutOverrideMs = requestedTimeout;
                }
            }

            plugin.getLogger().info(
                    "[" + name + "] Subscribing to event " + eventName + " (oncePerTick=" + oncePerTick + ")");

                if (eventTypeName != null) {
                    Class<? extends Event> eventType = resolveExplicitEventType(eventTypeName);
                    EventSubscription subscription = new EventSubscription(plugin, this, eventName, oncePerTick,
                            priority, throttleMs, eventType, ignoreCancelled, syncTimeoutOverrideMs);
                    subscription.register();
                    subscriptions.put(eventName, subscription);
                    subscriptionNonBlocking.put(eventName, nonBlocking);
                } else if (eventName.equalsIgnoreCase("block_explode")) {
                EventSubscription blockSub = new EventSubscription(plugin, this, eventName, oncePerTick,
                        priority, throttleMs, org.bukkit.event.block.BlockExplodeEvent.class, ignoreCancelled,
                        syncTimeoutOverrideMs);

                blockSub.register();
                subscriptions.put(eventName + "#block", blockSub);
                subscriptionNonBlocking.put(eventName + "#block", nonBlocking);
                EventSubscription entitySub = new EventSubscription(plugin, this, eventName, oncePerTick,
                        priority, throttleMs, org.bukkit.event.entity.EntityExplodeEvent.class, ignoreCancelled,
                        syncTimeoutOverrideMs);

                entitySub.register();
                subscriptions.put(eventName + "#entity", entitySub);
                subscriptionNonBlocking.put(eventName + "#entity", nonBlocking);

            } else {
                try {
                    EventSubscription subscription = new EventSubscription(plugin, this, eventName, oncePerTick,
                            priority, throttleMs, null, ignoreCancelled, syncTimeoutOverrideMs);

                    subscription.register();
                    subscriptions.put(eventName, subscription);
                    subscriptionNonBlocking.put(eventName, nonBlocking);
                } catch (ClassNotFoundException cnf) {
                    // Not a real Bukkit event – register a script-only subscription marker so
                    // script handlers (which registered locally) will still receive our
                    // programmatic dispatches (via instance.hasSubscription).
                    plugin.getLogger().info("[" + name + "] Registered script-only subscription for " + eventName);
                    scriptOnlySubscriptions.add(eventName);
                    subscriptionNonBlocking.put(eventName, nonBlocking);
                }
            }

        } catch (Exception ex) {
            sendError(message, "Failed to subscribe to " + eventName, ex);
        } catch (LinkageError ex) {
            sendError(message, "Failed to load event type for " + eventName,
                    new IllegalStateException("Event class linkage failed", ex));
        }
    }

    private Class<? extends Event> resolveExplicitEventType(String className) throws ClassNotFoundException {
        java.util.LinkedHashSet<ClassLoader> loaders = new java.util.LinkedHashSet<>();
        ClassLoader contextLoader = Thread.currentThread().getContextClassLoader();
        if (contextLoader != null) loaders.add(contextLoader);
        loaders.add(plugin.getClass().getClassLoader());
        for (org.bukkit.plugin.Plugin candidate : Bukkit.getPluginManager().getPlugins()) {
            ClassLoader loader = candidate.getClass().getClassLoader();
            if (loader != null) loaders.add(loader);
        }
        ClassNotFoundException failure = null;
        for (ClassLoader loader : loaders) {
            try {
                return EventSubscription.resolveExplicitEventClass(className, loader);
            } catch (ClassNotFoundException ex) {
                failure = ex;
            } catch (LinkageError ex) {
                failure = new ClassNotFoundException("Could not load event type " + className, ex);
            }
        }
        if (failure != null) throw failure;
        throw new ClassNotFoundException(className);
    }

    private void handleCall(JsonObject message, long startNano) {
        int id = message.get("id").getAsInt();
        boolean noResponse = message.has("no_response") && message.get("no_response").getAsBoolean();

        if (isCallThreadSafe(message)) {
            try {
                Object result = invoke(message);
                if (!noResponse) {
                    if (result instanceof java.util.concurrent.CompletableFuture<?> nestedFuture) {
                        nestedFuture.whenComplete((value, error) -> {
                            if (noResponse) return;
                            if (error != null) {
                                sendError(id, errorMessage(error), unwrap(error));
                            } else {
                                sendResult(id, value, startNano, false);
                            }
                        });
                    } else {
                        sendResult(id, result, startNano, false);
                    }
                }
            } catch (Exception ex) {
                if (!noResponse) {
                    sendError(id, errorMessage(ex), ex);
                }
            }
            return;
        }

        CompletableFuture<Object> future = plugin.runOnMainThread(this, () -> invoke(message));

        future.whenComplete((result, error) -> {
            if (noResponse) return;
            if (error != null) {
                sendError(id, errorMessage(error), unwrap(error));
            } else if (result instanceof java.util.concurrent.CompletableFuture<?> nested) {
                nested.whenComplete((value, nestedError) -> {
                    if (noResponse) return;
                    if (nestedError != null) {
                        sendError(id, errorMessage(nestedError), unwrap(nestedError));
                    } else {
                        // The nested value may be a Bukkit object; serialize on main.
                        sendResult(id, value, startNano, true);
                    }
                });
            } else {
                sendResult(id, result, startNano, true);
            }
        });
    }

    private static String errorMessage(Throwable error) {
        Throwable cause = unwrap(error);
        String message = cause.getMessage();
        return message == null || message.isBlank() ? cause.getClass().getSimpleName() : message;
    }

    private static Throwable unwrap(Throwable error) {
        return error instanceof java.util.concurrent.CompletionException && error.getCause() != null
                ? error.getCause() : error;
    }

    /**
     * Serialize a call result on the server thread when the value came from a
     * non-thread-safe Bukkit call, then send it. Serialization failures always
     * produce an error response instead of leaving the Python future pending.
     */
    private void sendResult(int id, Object value, long startNano, boolean onMain) {
        if (onMain && !Bukkit.isPrimaryThread()) {
            plugin.runOnMainThread(this, () -> {
                serializeAndSendResult(id, value, startNano);
                return null;
            });
            return;
        }
        serializeAndSendResult(id, value, startNano);
    }

    private void serializeAndSendResult(int id, Object value, long startNano) {
        try {
            JsonObject response = createReturnMessage(id, value, false);
            sendWithTiming(response, startNano);
        } catch (Throwable serializationError) {
            logError("Failed to serialize call result", serializationError);
            sendError(id, "Failed to serialize result: " + errorMessage(serializationError),
                    serializationError, "SERIALIZATION_ERROR");
        }
    }

    private void handleCallBatch(JsonObject message, long startNano) {

        boolean atomic = message.has("atomic") && message.get("atomic").getAsBoolean();
        var msgArray = message.has("messages") ? message.getAsJsonArray("messages") : null;
        List<JsonObject> calls = new ArrayList<>(msgArray != null ? msgArray.size() : 4);

        if (msgArray != null) {
            for (JsonElement element : msgArray) {
                if (element.isJsonObject()) {
                    calls.add(element.getAsJsonObject());
                }
            }
        }

        boolean allThreadSafe = true;
        for (JsonObject call : calls) {
            if (!isCallThreadSafe(call)) {
                allThreadSafe = false;
                break;
            }
        }

        if (allThreadSafe) {
            executeBatchCalls(calls, atomic, startNano, false);
            return;
        }

        // Non-thread-safe Bukkit calls must run on the server thread, but the
        // batch itself (including resolving nested async results) must not block
        // the server thread. Run the batch on a bridge worker which dispatches
        // individual calls to the main thread and waits there, not on main.
        plugin.runBridgeTask(() -> executeBatchCalls(calls, atomic, startNano, true));
    }

    private Object invokeBatchCall(JsonObject callMessage, boolean offloadToMain) throws Exception {
        if (!offloadToMain) {
            return invoke(callMessage);
        }
        long timeoutMs = Math.max(100L, plugin.getEventTimeoutMs());
        try {
            return plugin.runOnMainThread(this, () -> invoke(callMessage))
                    .get(timeoutMs, TimeUnit.MILLISECONDS);
        } catch (java.util.concurrent.ExecutionException ex) {
            Throwable cause = ex.getCause();
            if (cause instanceof Exception inner) {
                throw inner;
            }
            throw new RuntimeException(cause == null ? ex : cause);
        } catch (java.util.concurrent.TimeoutException ex) {
            throw new IllegalStateException("Timed out waiting for server thread during batch call", ex);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new InterruptedException("Batch call interrupted");
        }
    }

    private void executeBatchCalls(List<JsonObject> calls, boolean atomic, long startNano, boolean offloadToMain) {
        if (atomic) {
            List<JsonObject> responses = new ArrayList<>(calls.size());
            List<Integer> ids = new ArrayList<>(calls.size());
            boolean failed = false;
            int failedId = -1;
            Exception failedEx = null;
            String failedMessage = null;

            for (JsonObject callMessage : calls) {
                int id = callMessage.get("id").getAsInt();
                ids.add(id);
                boolean noResponse = callMessage.has("no_response") && callMessage.get("no_response").getAsBoolean();

                if (failed) {
                    continue;
                }

                try {
                    Object result = resolveInvokeResult(invokeBatchCall(callMessage, offloadToMain));

                    if (!noResponse) {
                        responses.add(createReturnMessage(id, result, offloadToMain));
                    }

                } catch (Exception ex) {
                    failed = true;
                    failedId = id;
                    failedEx = ex;
                    String messageText = ex.getMessage();
                    if (messageText == null || messageText.isBlank()) {
                        messageText = ex.getClass().getSimpleName();
                    }
                    failedMessage = messageText;
                }
            }

            if (failed) {
                for (int id : ids) {
                    if (id == failedId) {
                        sendError(id, failedMessage, failedEx);
                    } else {
                        sendError(id, "Atomic batch aborted", null, "ATOMIC_ABORT");
                    }
                }
            } else {
                sendAll(responses, startNano);
            }
            return;
        }

        List<JsonObject> batchResponses = new ArrayList<>(calls.size());
        for (JsonObject callMessage : calls) {
            int id = callMessage.get("id").getAsInt();
            boolean noResponse = callMessage.has("no_response") && callMessage.get("no_response").getAsBoolean();

            try {
                Object result = resolveInvokeResult(invokeBatchCall(callMessage, offloadToMain));

                if (!noResponse) {
                    batchResponses.add(createReturnMessage(id, result, offloadToMain));
                }

            } catch (Exception ex) {
                // Flush any accumulated responses first, then send error
                if (!batchResponses.isEmpty()) {
                    sendAll(batchResponses, startNano);
                    batchResponses = new ArrayList<>();
                }
                sendError(id, ex.getMessage(), ex);
            }
        }
        if (!batchResponses.isEmpty()) {
            sendAll(batchResponses, startNano);
        }
    }

    private JsonObject createReturnMessage(int id, Object value, boolean offloadToMain) throws Exception {
        boolean untrusted = value instanceof UntrustedClientData;
        Object serializable = untrusted ? ((UntrustedClientData) value).value() : value;
        JsonElement result = serializeBatchResult(serializable, offloadToMain);
        return buildReturnMessage(id, result, untrusted);
    }

    static JsonObject buildReturnMessage(int id, JsonElement result, boolean untrusted) {
        JsonObject response = new JsonObject();
        response.addProperty("type", "return");
        response.addProperty("id", id);
        response.add("result", result);
        if (untrusted) {
            response.addProperty("result_untrusted", true);
        }
        return response;
    }

    private JsonElement serializeBatchResult(Object result, boolean offloadToMain) throws Exception {
        if (!offloadToMain || Bukkit.isPrimaryThread()) {
            return serialize(result);
        }
        long timeoutMs = Math.max(100L, plugin.getEventTimeoutMs());
        try {
            return (JsonElement) plugin.runOnMainThread(this, () -> serialize(result))
                    .get(timeoutMs, TimeUnit.MILLISECONDS);
        } catch (java.util.concurrent.ExecutionException ex) {
            Throwable cause = ex.getCause();
            if (cause instanceof Exception inner) {
                throw inner;
            }
            throw new RuntimeException(cause == null ? ex : cause);
        } catch (java.util.concurrent.TimeoutException ex) {
            throw new IllegalStateException("Timed out serializing batch result on server thread", ex);
        }
    }

    private Object resolveInvokeResult(Object result) throws Exception {
        if (!(result instanceof java.util.concurrent.CompletableFuture<?> nestedFuture)) {
            return result;
        }

        long timeoutMs = Math.max(100L, plugin.getEventTimeoutMs());
        try {
            return nestedFuture.get(timeoutMs, TimeUnit.MILLISECONDS);
        } catch (java.util.concurrent.ExecutionException ex) {
            Throwable cause = ex.getCause();
            if (cause instanceof Exception inner) {
                throw inner;
            }
            throw new RuntimeException(cause == null ? ex : cause);
        }
    }

    private static final Set<String> THREAD_SAFE_SERVER_METHODS = Set.of(
        "getName", "getVersion", "getBukkitVersion", "getMaxPlayers",
        "getPort", "getViewDistance", "getMotd", "hasWhitelist"
    );

    private static final Set<String> THREAD_SAFE_OFFLINEPLAYER_METHODS = Set.of(
        "getUniqueId", "getName"
    );

    private static final Set<String> THREAD_SAFE_ENTITY_METHODS = Set.of(
        "getUniqueId", "getType", "isDead", "isValid",
        "getEntityId", "getTicksLived", "getCustomName",
        "isCustomNameVisible", "getName"
    );

    private boolean isCallThreadSafe(JsonObject message) {
        String method = message.has("method") ? message.get("method").getAsString() : null;
        if (method == null) return false;

        // Target-based calls
        if (message.has("target")) {
            String target = message.get("target").getAsString();
            // MetricsFacade: reads atomic/volatile values only
            if ("metrics".equals(target)) return true;
            // ReflectFacade: Class.forName() is thread-safe
            if ("reflect".equals(target)) return true;
            // Server: only specific read-only info methods
            if ("server".equals(target)) {
                return THREAD_SAFE_SERVER_METHODS.contains(method);
            }
            // Client mod: allow availability and permission queries off-main-thread
            if ("client_mod".equals(target)) {
                return "isAvailable".equals(method) || "getPermissions".equals(method);
            }
            return false;
        }

        // Handle-based calls — resolve handle to check object type
        if (message.has("handle")) {
            Object target = registry.get(message.get("handle").getAsInt());
            if (target == null) return false;

            // OfflinePlayer (also covers Player): UUID and name only.
            if (target instanceof org.bukkit.OfflinePlayer) {
                return THREAD_SAFE_OFFLINEPLAYER_METHODS.contains(method);
            }

            // Entity (non-Player): UUID, type, and other read-only getters
            if (target instanceof Entity) {
                return THREAD_SAFE_ENTITY_METHODS.contains(method);
            }
        }

        return false;
    }

    private Object invoke(JsonObject message) throws Exception {
        String method = message.get("method").getAsString();

        JsonObject argsObj = message.has("args") ? message.getAsJsonObject("args") : EMPTY_JSON_OBJ;

        var argsList = message.has("args_list") ? message.getAsJsonArray("args_list") : null;
        List<Object> args = new ArrayList<>(argsList != null ? argsList.size() : 4);

        if (argsList != null) {
            for (JsonElement element : argsList) {
                args.add(serializer.deserialize(element));
            }
        }

        Object target = resolveInvokeTarget(message, argsObj);

        if (target == null && "close".equals(method)) {
            return null;
        }

        validateTarget(target, message);

        // Convert coordinate list to Location for teleport
        if ("teleport".equals(method) && target instanceof Entity entity && args.size() == 1) {
            args = preprocessTeleportArgs(entity, args);
        }

        if ("getUniqueId".equals(method) && target instanceof Entity entity) {
            return entity.getUniqueId();
        }

        // Type-specific dispatch — else-if chain avoids redundant instanceof checks
        Object result = UNHANDLED;

        if (target instanceof World world) {
            result = invokeWorldMethod(world, method, args, argsObj);
        } else if (target instanceof Player player) {
            // Player before Entity since Player extends Entity
            result = invokeOfflinePlayerMethod(player, method, args);
            if (result == UNHANDLED) {
                result = invokePlayerMethod(player, method, args);
            }
            if (result == UNHANDLED) {
                result = invokeMobMethod(player, method, args);
            }
        } else if (target instanceof org.bukkit.OfflinePlayer offlinePlayer) {
            result = invokeOfflinePlayerMethod(offlinePlayer, method, args);
        } else if (target instanceof com.destroystokyo.paper.profile.PlayerProfile profile) {
            result = invokePlayerProfileMethod(profile, method, args);
        } else if (target instanceof Entity entity) {
            if (target instanceof Display) {
                result = invokeDisplayMethod(target, method, args);
            }
            if (result == UNHANDLED) {
                result = invokeMobMethod(entity, method, args);
            }
        } else if (target instanceof Block block) {
            result = invokeBlockMethod(block, method);
            if (result == UNHANDLED) {
                result = invokeBlockMethodWithArgs(block, method, args);
            }
        } else if (target instanceof org.bukkit.inventory.Inventory inv) {
            result = invokeInventoryMethod(inv, method, args);
        } else if (target instanceof ItemStack itemStack) {
            result = invokeItemStackMethod(itemStack, method, args);
        } else if (target instanceof org.bukkit.Server server) {
            result = invokeServerMethod(server, method, args);
        } else if (target instanceof org.bukkit.Chunk chunk) {
            result = invokeChunkMethod(chunk, method, args);
        }

        if (result != UNHANDLED) {
            return result;
        }

        if ("get_attr".equals(method)) {
            return serializer.getField(target, message.get("field").getAsString());
        }
        if ("set_attr".equals(method)) {
            serializer.setField(target, message.get("field").getAsString(), serializer.deserialize(message.get("value")));
            return null;
        }

        return invokeReflective(target, method, args);
    }

    private Object resolveInvokeTarget(JsonObject message, JsonObject argsObj) throws Exception {
        if (message.has("handle")) {
            return registry.get(message.get("handle").getAsInt());
        } else if (message.has("target")) {
            return resolveTarget(message.get("target").getAsString(), argsObj);
        }
        throw new IllegalStateException("Missing target or handle");
    }

    private void validateTarget(Object target, JsonObject message) throws EntityGoneException {
        if (target == null) {
            String targetLabel = message.has("handle")
                    ? "handle " + message.get("handle").getAsInt()
                    : message.has("target") ? "target " + message.get("target").getAsString() : "unknown";
            throw new EntityGoneException("Target not found: " + targetLabel);
        }
        if (target instanceof Player player && !player.isOnline()) {
            throw new EntityGoneException("Player is no longer online");
        }
        if (target instanceof Entity entity) {
            if (entity.isDead()) {
                throw new EntityGoneException("Entity is no longer valid");
            }
            if (!entity.isValid() && !(entity instanceof Display)) {
                throw new EntityGoneException("Entity is no longer valid");
            }
        }
    }

    private List<Object> preprocessTeleportArgs(Entity entity, List<Object> args) {
        Object arg = args.get(0);
        if (arg instanceof List<?> list && list.size() >= 3) {
            Double x = list.get(0) instanceof Number n ? n.doubleValue() : null;
            Double y = list.get(1) instanceof Number n ? n.doubleValue() : null;
            Double z = list.get(2) instanceof Number n ? n.doubleValue() : null;
            if (x != null && y != null && z != null) {
                float yaw = list.size() > 3 && list.get(3) instanceof Number n ? n.floatValue()
                        : entity.getLocation().getYaw();
                float pitch = list.size() > 4 && list.get(4) instanceof Number n ? n.floatValue()
                        : entity.getLocation().getPitch();
                return List.of(new Location(entity.getWorld(), x, y, z, yaw, pitch));
            }
        }
        return args;
    }

    private Map<String, Object> serializeMerchantRecipe(org.bukkit.inventory.MerchantRecipe recipe) {
        Map<String, Object> map = new java.util.LinkedHashMap<>();
        map.put("result", recipe.getResult().serialize());
        List<Map<String, Object>> ingredients = new ArrayList<>(recipe.getIngredients().size());
        for (ItemStack ingredient : recipe.getIngredients()) {
            ingredients.add(ingredient.serialize());
        }
        map.put("ingredients", ingredients);
        map.put("maxUses", recipe.getMaxUses());
        map.put("uses", recipe.getUses());
        map.put("experienceReward", recipe.hasExperienceReward());
        map.put("villagerExperience", recipe.getVillagerExperience());
        map.put("priceMultiplier", recipe.getPriceMultiplier());
        map.put("demand", recipe.getDemand());
        map.put("specialPrice", recipe.getSpecialPrice());
        return map;
    }

    private org.bukkit.inventory.MerchantRecipe deserializeMerchantRecipe(Map<String, Object> map) {
        if (map == null) return null;
        // Deserialize result item
        Object resultObj = map.get("result");
        ItemStack result;
        if (resultObj instanceof Map<?, ?> resultMap) {
            result = ItemStack.deserialize(toStringKeyMap(resultMap));
        } else {
            return null;
        }
        int maxUses = map.containsKey("maxUses") ? ((Number) map.get("maxUses")).intValue() : 1;
        boolean experienceReward = map.containsKey("experienceReward") ? Boolean.TRUE.equals(map.get("experienceReward")) : true;
        int villagerExperience = map.containsKey("villagerExperience") ? ((Number) map.get("villagerExperience")).intValue() : 0;
        float priceMultiplier = map.containsKey("priceMultiplier") ? ((Number) map.get("priceMultiplier")).floatValue() : 0.0f;
        int demand = map.containsKey("demand") ? ((Number) map.get("demand")).intValue() : 0;
        int specialPrice = map.containsKey("specialPrice") ? ((Number) map.get("specialPrice")).intValue() : 0;
        int uses = map.containsKey("uses") ? ((Number) map.get("uses")).intValue() : 0;

        org.bukkit.inventory.MerchantRecipe recipe = new org.bukkit.inventory.MerchantRecipe(
            result, uses, maxUses, experienceReward, villagerExperience, priceMultiplier, demand, specialPrice
        );

        // Deserialize ingredients
        Object ingredientsObj = map.get("ingredients");
        if (ingredientsObj instanceof List<?> ingredientsList) {
            List<ItemStack> ingredients = new ArrayList<>(ingredientsList.size());
            for (Object ingObj : ingredientsList) {
                if (ingObj instanceof Map<?, ?> ingMap) {
                    ItemStack ing = ItemStack.deserialize(toStringKeyMap(ingMap));
                    ingredients.add(ing);
                }
            }
            recipe.setIngredients(ingredients);
        }

        return recipe;
    }

    private Map<String, Object> toStringKeyMap(Map<?, ?> map) {
        Map<String, Object> result = new java.util.LinkedHashMap<>();
        for (Map.Entry<?, ?> entry : map.entrySet()) {
            result.put(String.valueOf(entry.getKey()), entry.getValue());
        }
        return result;
    }

    private NamespacedKey toNamespacedKey(Object value) {
        if (value instanceof NamespacedKey key) {
            return key;
        }
        if (value == null) {
            throw new IllegalArgumentException("Persistent data key cannot be null");
        }

        String text = String.valueOf(value);
        if (text.indexOf(':') >= 0) {
            NamespacedKey key = NamespacedKey.fromString(text);
            if (key == null) {
                throw new IllegalArgumentException("Invalid namespaced key: " + text);
            }
            return key;
        }

        return new NamespacedKey(plugin, text);
    }

    @SuppressWarnings("rawtypes")
    private PersistentDataType persistentDataType(Object value) {
        String name = String.valueOf(value);
        return switch (name) {
            case "BYTE" -> PersistentDataType.BYTE;
            case "SHORT" -> PersistentDataType.SHORT;
            case "INTEGER" -> PersistentDataType.INTEGER;
            case "LONG" -> PersistentDataType.LONG;
            case "FLOAT" -> PersistentDataType.FLOAT;
            case "DOUBLE" -> PersistentDataType.DOUBLE;
            case "STRING" -> PersistentDataType.STRING;
            case "BYTE_ARRAY" -> PersistentDataType.BYTE_ARRAY;
            case "INTEGER_ARRAY" -> PersistentDataType.INTEGER_ARRAY;
            case "LONG_ARRAY" -> PersistentDataType.LONG_ARRAY;
            case "TAG_CONTAINER" -> PersistentDataType.TAG_CONTAINER;
            case "TAG_CONTAINER_ARRAY" -> PersistentDataType.TAG_CONTAINER_ARRAY;
            default -> throw new IllegalArgumentException("Unsupported persistent data type: " + name);
        };
    }

    private long integralPersistentDataValue(String type, Number value) {
        try {
            return new java.math.BigDecimal(value.toString()).longValueExact();
        } catch (NumberFormatException | ArithmeticException ex) {
            throw new IllegalArgumentException(type + " persistent data values must be whole numbers in range", ex);
        }
    }

    private Object coercePersistentDataValue(Object typeValue, Object value) {
        String type = String.valueOf(typeValue);
        if (value == null) {
            throw new IllegalArgumentException("Persistent data values cannot be null; remove the key instead");
        }

        if ("STRING".equals(type)) {
            if (value instanceof String text) return text;
            throw new IllegalArgumentException("STRING persistent data values must be strings");
        }
        if (type.endsWith("_ARRAY")) {
            if (!(value instanceof List<?> values)) {
                throw new IllegalArgumentException(type + " persistent data values must be lists of integers");
            }
            return switch (type) {
                case "BYTE_ARRAY" -> {
                    byte[] array = new byte[values.size()];
                    for (int i = 0; i < values.size(); i++) {
                        if (!(values.get(i) instanceof Number number)) {
                            throw new IllegalArgumentException("BYTE_ARRAY entries must be integers");
                        }
                        long n = integralPersistentDataValue(type, number);
                        if (n < Byte.MIN_VALUE || n > Byte.MAX_VALUE) {
                            throw new IllegalArgumentException("BYTE_ARRAY entry out of range at index " + i);
                        }
                        array[i] = (byte) n;
                    }
                    yield array;
                }
                case "INTEGER_ARRAY" -> {
                    int[] array = new int[values.size()];
                    for (int i = 0; i < values.size(); i++) {
                        if (!(values.get(i) instanceof Number number)) {
                            throw new IllegalArgumentException("INTEGER_ARRAY entries must be integers");
                        }
                        long n = integralPersistentDataValue(type, number);
                        if (n < Integer.MIN_VALUE || n > Integer.MAX_VALUE) {
                            throw new IllegalArgumentException("INTEGER_ARRAY entry out of range at index " + i);
                        }
                        array[i] = (int) n;
                    }
                    yield array;
                }
                case "LONG_ARRAY" -> {
                    long[] array = new long[values.size()];
                    for (int i = 0; i < values.size(); i++) {
                        if (!(values.get(i) instanceof Number number)) {
                            throw new IllegalArgumentException("LONG_ARRAY entries must be integers");
                        }
                        array[i] = integralPersistentDataValue(type, number);
                    }
                    yield array;
                }
                default -> throw new IllegalArgumentException("Unsupported persistent data type: " + type);
            };
        }
        if (!(value instanceof Number number)) {
            throw new IllegalArgumentException(type + " persistent data values must be numeric");
        }

        return switch (type) {
            case "BYTE" -> {
                long n = integralPersistentDataValue(type, number);
                if (n < Byte.MIN_VALUE || n > Byte.MAX_VALUE) throw new IllegalArgumentException("BYTE value out of range");
                yield (byte) n;
            }
            case "SHORT" -> {
                long n = integralPersistentDataValue(type, number);
                if (n < Short.MIN_VALUE || n > Short.MAX_VALUE) throw new IllegalArgumentException("SHORT value out of range");
                yield (short) n;
            }
            case "INTEGER" -> {
                long n = integralPersistentDataValue(type, number);
                if (n < Integer.MIN_VALUE || n > Integer.MAX_VALUE) throw new IllegalArgumentException("INTEGER value out of range");
                yield (int) n;
            }
            case "LONG" -> integralPersistentDataValue(type, number);
            case "FLOAT" -> {
                float n = number.floatValue();
                if (!Float.isFinite(n)) throw new IllegalArgumentException("FLOAT value must be finite and in range");
                yield n;
            }
            case "DOUBLE" -> {
                double n = number.doubleValue();
                if (!Double.isFinite(n)) throw new IllegalArgumentException("DOUBLE value must be finite");
                yield n;
            }
            default -> throw new IllegalArgumentException("Unsupported persistent data type: " + type);
        };
    }

    @SuppressWarnings({"rawtypes", "unchecked"})
    private Object getPersistentDataValue(PersistentDataContainerView pdc, List<Object> args) {
        if (args.size() < 2) throw new IllegalArgumentException("get PDC value requires key and type");
        NamespacedKey key = toNamespacedKey(args.get(0));
        String typeName = String.valueOf(args.get(1));
        PersistentDataType type = persistentDataType(typeName);
        if (!pdc.has(key, type)) return null;
        if ("TAG_CONTAINER".equals(typeName)) {
            PersistentDataContainer container = pdc.get(key, PersistentDataType.TAG_CONTAINER);
            return persistentContainerToMap(container);
        }
        if ("TAG_CONTAINER_ARRAY".equals(typeName)) {
            PersistentDataContainer[] containers = pdc.get(key, PersistentDataType.TAG_CONTAINER_ARRAY);
            List<Map<String, Object>> values = new ArrayList<>();
            if (containers != null) {
                for (PersistentDataContainer container : containers) {
                    values.add(persistentContainerToMap(container));
                }
            }
            return values;
        }
        return pdc.get(key, type);
    }

    public Object getOfflinePlayerPersistentDataValue(org.bukkit.OfflinePlayer player, List<Object> args) {
        return getPersistentDataValue(player.getPersistentDataContainer(), args);
    }

    public boolean hasOfflinePlayerPersistentDataValue(org.bukkit.OfflinePlayer player, List<Object> args) {
        return hasPersistentDataValue(player.getPersistentDataContainer(), args);
    }

    private Object normalizePersistentDataValue(Object value) {
        if (value instanceof JsonElement element) {
            if (element.isJsonNull()) return null;
            if (element.isJsonPrimitive()) {
                var primitive = element.getAsJsonPrimitive();
                if (primitive.isBoolean()) return primitive.getAsBoolean();
                if (primitive.isNumber()) return primitive.getAsNumber();
                return primitive.getAsString();
            }
            if (element.isJsonArray()) {
                List<Object> values = new ArrayList<>();
                for (JsonElement child : element.getAsJsonArray()) {
                    values.add(normalizePersistentDataValue(child));
                }
                return values;
            }
            Map<String, Object> values = new LinkedHashMap<>();
            for (Map.Entry<String, JsonElement> entry : element.getAsJsonObject().entrySet()) {
                values.put(entry.getKey(), normalizePersistentDataValue(entry.getValue()));
            }
            return values;
        }
        if (value instanceof List<?> list) {
            List<Object> values = new ArrayList<>(list.size());
            for (Object item : list) values.add(normalizePersistentDataValue(item));
            return values;
        }
        if (value instanceof Map<?, ?> map) {
            Map<Object, Object> values = new LinkedHashMap<>();
            for (Map.Entry<?, ?> entry : map.entrySet()) {
                values.put(entry.getKey(), normalizePersistentDataValue(entry.getValue()));
            }
            return values;
        }
        return value;
    }

    @SuppressWarnings({"rawtypes", "unchecked"})
    private Object setPersistentDataValue(PersistentDataContainer pdc, List<Object> args) {
        if (args.size() < 3) throw new IllegalArgumentException("set PDC value requires key, type, and value");
        NamespacedKey key = toNamespacedKey(args.get(0));
        String typeName = String.valueOf(args.get(1));
        PersistentDataType type = persistentDataType(typeName);
        Object rawValue = normalizePersistentDataValue(args.get(2));
        Object value;
        if ("TAG_CONTAINER".equals(typeName)) {
            if (!(rawValue instanceof Map<?, ?> map)) {
                throw new IllegalArgumentException("TAG_CONTAINER persistent data values must be maps");
            }
            value = buildPersistentContainer(pdc, map);
        } else if ("TAG_CONTAINER_ARRAY".equals(typeName)) {
            if (!(rawValue instanceof List<?> entries)) {
                throw new IllegalArgumentException("TAG_CONTAINER_ARRAY persistent data values must be lists of maps");
            }
            PersistentDataContainer[] containers = new PersistentDataContainer[entries.size()];
            for (int i = 0; i < entries.size(); i++) {
                if (!(entries.get(i) instanceof Map<?, ?> map)) {
                    throw new IllegalArgumentException("TAG_CONTAINER_ARRAY entries must be maps");
                }
                containers[i] = buildPersistentContainer(pdc, map);
            }
            value = containers;
        } else {
            value = coercePersistentDataValue(typeName, rawValue);
        }
        pdc.set(key, type, value);
        return null;
    }

    @SuppressWarnings({"rawtypes", "unchecked"})
    private boolean hasPersistentDataValue(PersistentDataContainerView pdc, List<Object> args) {
        if (args.size() < 2) throw new IllegalArgumentException("has PDC value requires key and type");
        NamespacedKey key = toNamespacedKey(args.get(0));
        PersistentDataType type = persistentDataType(args.get(1));
        return pdc.has(key, type);
    }

    @SuppressWarnings({"rawtypes", "unchecked"})
    private PersistentDataContainer buildPersistentContainer(PersistentDataContainer owner, Map<?, ?> values) {
        PersistentDataContainer container = owner.getAdapterContext().newPersistentDataContainer();
        for (Map.Entry<?, ?> entry : values.entrySet()) {
            NamespacedKey key = toNamespacedKey(entry.getKey());
            Object rawValue = entry.getValue();
            if (rawValue instanceof Map<?, ?> typed && typed.containsKey("type") && typed.containsKey("value")) {
                String typeName = String.valueOf(typed.get("type"));
                PersistentDataType type = persistentDataType(typeName);
                Object value = coercePersistentContainerValue(container, typeName, typed.get("value"));
                container.set(key, type, value);
                continue;
            }
            setInferredPersistentContainerValue(container, key, rawValue);
        }
        return container;
    }

    @SuppressWarnings({"rawtypes", "unchecked"})
    private void setInferredPersistentContainerValue(PersistentDataContainer container, NamespacedKey key, Object value) {
        if (value instanceof String text) {
            container.set(key, PersistentDataType.STRING, text);
        } else if (value instanceof Byte number) {
            container.set(key, PersistentDataType.BYTE, number);
        } else if (value instanceof Short number) {
            container.set(key, PersistentDataType.SHORT, number);
        } else if (value instanceof Integer number) {
            container.set(key, PersistentDataType.INTEGER, number);
        } else if (value instanceof Long number) {
            container.set(key, PersistentDataType.LONG, number);
        } else if (value instanceof Float number) {
            container.set(key, PersistentDataType.FLOAT, number);
        } else if (value instanceof Double number) {
            container.set(key, PersistentDataType.DOUBLE, number);
        } else if (value instanceof byte[] bytes) {
            container.set(key, PersistentDataType.BYTE_ARRAY, bytes);
        } else if (value instanceof int[] integers) {
            container.set(key, PersistentDataType.INTEGER_ARRAY, integers);
        } else if (value instanceof long[] longs) {
            container.set(key, PersistentDataType.LONG_ARRAY, longs);
        } else if (value instanceof Map<?, ?> map) {
            container.set(key, PersistentDataType.TAG_CONTAINER, buildPersistentContainer(container, map));
        } else if (value instanceof List<?> list) {
            if (list.isEmpty()) {
                throw new IllegalArgumentException("Cannot infer the PDC type of an empty list");
            }
            if (list.get(0) instanceof Map<?, ?>) {
                PersistentDataContainer[] containers = new PersistentDataContainer[list.size()];
                for (int i = 0; i < list.size(); i++) {
                    containers[i] = buildPersistentContainer(container, (Map<?, ?>) list.get(i));
                }
                container.set(key, PersistentDataType.TAG_CONTAINER_ARRAY, containers);
            } else if (list.get(0) instanceof Number) {
                boolean allIntegers = list.stream().allMatch(item -> item instanceof Byte || item instanceof Short
                        || item instanceof Integer || item instanceof Long);
                if (allIntegers) {
                    int[] values = list.stream().mapToInt(item -> ((Number) item).intValue()).toArray();
                    container.set(key, PersistentDataType.INTEGER_ARRAY, values);
                } else {
                    throw new IllegalArgumentException("Cannot infer a supported PDC array type from mixed values");
                }
            } else {
                throw new IllegalArgumentException("Unsupported nested PDC value: " + value.getClass().getName());
            }
        } else {
            throw new IllegalArgumentException("Unsupported nested PDC value: " + value.getClass().getName());
        }
    }

    @SuppressWarnings({"rawtypes", "unchecked"})
    private Object coercePersistentContainerValue(PersistentDataContainer container, String typeName, Object value) {
        if ("TAG_CONTAINER".equals(typeName)) {
            if (!(value instanceof Map<?, ?> map)) {
                throw new IllegalArgumentException("TAG_CONTAINER values must be maps");
            }
            return buildPersistentContainer(container, map);
        }
        if ("TAG_CONTAINER_ARRAY".equals(typeName)) {
            if (!(value instanceof List<?> list)) {
                throw new IllegalArgumentException("TAG_CONTAINER_ARRAY values must be lists of maps");
            }
            PersistentDataContainer[] containers = new PersistentDataContainer[list.size()];
            for (int i = 0; i < list.size(); i++) {
                if (!(list.get(i) instanceof Map<?, ?> map)) {
                    throw new IllegalArgumentException("TAG_CONTAINER_ARRAY entries must be maps");
                }
                containers[i] = buildPersistentContainer(container, map);
            }
            return containers;
        }
        return coercePersistentDataValue(typeName, value);
    }

    private Map<String, Object> persistentContainerToMap(PersistentDataContainer container) {
        Map<String, Object> values = new LinkedHashMap<>();
        if (container == null) return values;
        for (NamespacedKey key : container.getKeys()) {
            Object value = readPersistentContainerValue(container, key);
            values.put(key.toString(), value);
        }
        return values;
    }

    private Object readPersistentContainerValue(PersistentDataContainer container, NamespacedKey key) {
        if (container.has(key, PersistentDataType.STRING)) return container.get(key, PersistentDataType.STRING);
        if (container.has(key, PersistentDataType.BYTE)) return container.get(key, PersistentDataType.BYTE);
        if (container.has(key, PersistentDataType.SHORT)) return container.get(key, PersistentDataType.SHORT);
        if (container.has(key, PersistentDataType.INTEGER)) return container.get(key, PersistentDataType.INTEGER);
        if (container.has(key, PersistentDataType.LONG)) return container.get(key, PersistentDataType.LONG);
        if (container.has(key, PersistentDataType.FLOAT)) return container.get(key, PersistentDataType.FLOAT);
        if (container.has(key, PersistentDataType.DOUBLE)) return container.get(key, PersistentDataType.DOUBLE);
        if (container.has(key, PersistentDataType.BYTE_ARRAY)) {
            return primitiveList(container.get(key, PersistentDataType.BYTE_ARRAY));
        }
        if (container.has(key, PersistentDataType.INTEGER_ARRAY)) {
            return primitiveList(container.get(key, PersistentDataType.INTEGER_ARRAY));
        }
        if (container.has(key, PersistentDataType.LONG_ARRAY)) {
            return primitiveList(container.get(key, PersistentDataType.LONG_ARRAY));
        }
        if (container.has(key, PersistentDataType.TAG_CONTAINER)) {
            return persistentContainerToMap(container.get(key, PersistentDataType.TAG_CONTAINER));
        }
        if (container.has(key, PersistentDataType.TAG_CONTAINER_ARRAY)) {
            PersistentDataContainer[] containers = container.get(key, PersistentDataType.TAG_CONTAINER_ARRAY);
            List<Map<String, Object>> values = new ArrayList<>();
            if (containers != null) {
                for (PersistentDataContainer nested : containers) {
                    values.add(persistentContainerToMap(nested));
                }
            }
            return values;
        }
        throw new IllegalArgumentException("Unsupported PDC value under key: " + key);
    }

    private List<Integer> primitiveList(byte[] values) {
        List<Integer> result = new ArrayList<>(values.length);
        for (byte value : values) result.add((int) value);
        return result;
    }

    private List<Integer> primitiveList(int[] values) {
        List<Integer> result = new ArrayList<>(values.length);
        for (int value : values) result.add(value);
        return result;
    }

    private List<Long> primitiveList(long[] values) {
        List<Long> result = new ArrayList<>(values.length);
        for (long value : values) result.add(value);
        return result;
    }

    private Location toLocation(Object arg, Entity context) {
        if (arg instanceof Location loc) return loc;
        if (arg instanceof List<?> list && list.size() >= 3) {
            Double x = list.get(0) instanceof Number n ? n.doubleValue() : null;
            Double y = list.get(1) instanceof Number n ? n.doubleValue() : null;
            Double z = list.get(2) instanceof Number n ? n.doubleValue() : null;
            if (x != null && y != null && z != null) {
                World w = context != null ? context.getWorld() : null;
                return new Location(w, x, y, z);
            }
        }
        return null;
    }

    private Object invokeWorldMethod(World world, String method, List<Object> args, JsonObject argsObj) throws Exception {
        switch (method) {
            case "getWorldPDCValue" -> {
                return getPersistentDataValue(world.getPersistentDataContainer(), args);
            }
            case "setWorldPDCValue" -> {
                setPersistentDataValue(world.getPersistentDataContainer(), args);
                return null;
            }
            case "removeWorldPDCValue" -> {
                if (args.isEmpty()) throw new IllegalArgumentException("remove PDC value requires a key");
                world.getPersistentDataContainer().remove(toNamespacedKey(args.get(0)));
                return null;
            }
            case "hasWorldPDCValue" -> {
                return hasPersistentDataValue(world.getPersistentDataContainer(), args);
            }
            case "getMinHeight" -> {
                return world.getMinHeight();
            }
            case "getMaxHeight" -> {
                return world.getMaxHeight();
            }
            case "getSeaLevel" -> {
                return world.getSeaLevel();
            }
        }
        if ("isChunkGenerated".equals(method)) {
            if (args.size() < 2 || !(args.get(0) instanceof Number chunkX)
                    || !(args.get(1) instanceof Number chunkZ)) {
                throw new IllegalArgumentException("isChunkGenerated requires chunk x and z coordinates");
            }
            return world.isChunkGenerated(chunkX.intValue(), chunkZ.intValue());
        }
        if ("setBiome".equals(method)) {
            if (args.size() < 4 || !(args.get(0) instanceof Number x) || !(args.get(1) instanceof Number y)
                    || !(args.get(2) instanceof Number z)) {
                throw new IllegalArgumentException("setBiome requires x, y, z, and a Biome");
            }
            Object biomeArg = args.get(3);
            org.bukkit.block.Biome biome;
            if (biomeArg instanceof org.bukkit.block.Biome biomeValue) {
                biome = biomeValue;
            } else {
                String biomeName;
                if (biomeArg instanceof EnumValue value
                        && org.bukkit.block.Biome.class.getName().equals(value.type)) {
                    biomeName = value.name;
                } else if (biomeArg instanceof String value) {
                    biomeName = value;
                } else {
                    throw new IllegalArgumentException("setBiome requires a Biome value");
                }
                String normalizedBiomeName = biomeName.toLowerCase(java.util.Locale.ROOT);
                NamespacedKey biomeKey = normalizedBiomeName.contains(":")
                        ? NamespacedKey.fromString(normalizedBiomeName)
                        : NamespacedKey.minecraft(normalizedBiomeName);
                if (biomeKey == null) {
                    throw new IllegalArgumentException("Invalid biome key: " + biomeName);
                }
                biome = RegistryAccess.registryAccess().getRegistry(RegistryKey.BIOME).get(biomeKey);
                if (biome == null) {
                    throw new IllegalArgumentException("Unknown biome: " + biomeName);
                }
            }
            world.getBlockAt(x.intValue(), y.intValue(), z.intValue()).setBiome(biome);
            return null;
        }
        if (args.size() == 2 && ("spawnEntity".equals(method) || "spawn".equals(method))) {
            Object locationObj = args.get(0);
            Object typeObj = args.get(1);
            if ("spawn".equals(method) && !(typeObj instanceof EnumValue)
                    && !(typeObj instanceof String) && !(typeObj instanceof EntityType)) {
                return UNHANDLED;
            }
            Map<String, Object> options = serializer.deserializeArgsObject(argsObj);
            return entitySpawner.spawnEntityWithOptions(world, locationObj, typeObj, options);
        }
        if ("spawnImagePixels".equals(method) && args.size() >= 2) {
            return entitySpawner.spawnImagePixels(world, args.get(0), args.get(1));
        }
        if ("spawnFirework".equals(method) && args.size() >= 1) {
            Object locationObj = args.get(0);
            Map<String, Object> options = serializer.deserializeArgsObject(argsObj);
            return entitySpawner.spawnFirework(world, locationObj, options);
        }
        if ("getGameRule".equals(method) && !args.isEmpty()) {
            String ruleName = args.get(0) instanceof EnumValue ev ? ev.name : String.valueOf(args.get(0));
            GameRule<?> rule = GameRule.getByName(ruleName);
            if (rule != null) return world.getGameRuleValue(rule);
            return null;
        }
        if ("setGameRule".equals(method) && args.size() >= 2) {
            String ruleName = args.get(0) instanceof EnumValue ev ? ev.name : String.valueOf(args.get(0));
            GameRule<?> rule = GameRule.getByName(ruleName);
            if (rule != null) {
                Object val = args.get(1);
                if (val instanceof Boolean b) {
                    @SuppressWarnings("unchecked")
                    GameRule<Boolean> boolRule = (GameRule<Boolean>) rule;
                    world.setGameRule(boolRule, b);
                } else if (val instanceof Number n) {
                    @SuppressWarnings("unchecked")
                    GameRule<Integer> intRule = (GameRule<Integer>) rule;
                    world.setGameRule(intRule, n.intValue());
                }
            }
            return null;
        }
        if ("getGameRules".equals(method)) {
            Map<String, Object> rules = new java.util.HashMap<>();
            for (String name : world.getGameRules()) {
                @SuppressWarnings("unchecked")
                GameRule<Object> gr = (GameRule<Object>) GameRule.getByName(name);
                if (gr != null) rules.put(name, world.getGameRuleValue(gr));
            }
            return rules;
        }
        if ("getWorldBorder".equals(method)) {
            WorldBorder border = world.getWorldBorder();
            Map<String, Object> result = new java.util.HashMap<>();
            result.put("center_x", border.getCenter().getX());
            result.put("center_z", border.getCenter().getZ());
            result.put("size", border.getSize());
            result.put("damage_amount", border.getDamageAmount());
            result.put("damage_buffer", border.getDamageBuffer());
            result.put("warning_distance", border.getWarningDistance());
            result.put("warning_time", border.getWarningTime());
            return result;
        }
        if ("isInsideBorder".equals(method)) {
            if (args.isEmpty() || !(args.get(0) instanceof Location location)) {
                throw new IllegalArgumentException("isInsideBorder requires a Location");
            }
            return world.getWorldBorder().isInside(location);
        }
        if ("setWorldBorder".equals(method) && !args.isEmpty()) {
            WorldBorder border = world.getWorldBorder();
            Object settings = args.get(0);
            Map<?, ?> map;
            if (settings instanceof JsonObject jsonObject) {
                map = serializer.deserializeArgsObject(jsonObject);
            } else if (settings instanceof Map<?, ?> settingsMap) {
                map = settingsMap;
            } else {
                throw new IllegalArgumentException("setWorldBorder requires a settings mapping");
            }
            if (map.containsKey("center_x") && map.containsKey("center_z")) {
                double cx = ((Number) map.get("center_x")).doubleValue();
                double cz = ((Number) map.get("center_z")).doubleValue();
                border.setCenter(cx, cz);
            }
            if (map.containsKey("size")) {
                border.setSize(((Number) map.get("size")).doubleValue());
            }
            if (map.containsKey("damage_amount")) {
                border.setDamageAmount(((Number) map.get("damage_amount")).doubleValue());
            }
            if (map.containsKey("damage_buffer")) {
                border.setDamageBuffer(((Number) map.get("damage_buffer")).doubleValue());
            }
            if (map.containsKey("warning_distance")) {
                border.setWarningDistance(((Number) map.get("warning_distance")).intValue());
            }
            if (map.containsKey("warning_time")) {
                border.setWarningTime(((Number) map.get("warning_time")).intValue());
            }
            return null;
        }
        if ("getHighestBlockAt".equals(method) && args.size() >= 2) {
            int x = ((Number) args.get(0)).intValue();
            int z = ((Number) args.get(1)).intValue();
            return world.getHighestBlockAt(x, z);
        }
        if ("generateTree".equals(method) && args.size() >= 2) {
            Location loc = toLocation(args.get(0), null);
            if (loc == null && args.get(0) instanceof Location l) loc = l;
            if (loc != null) {
                loc.setWorld(world);
                String typeName = args.get(1) instanceof EnumValue ev ? ev.name : String.valueOf(args.get(1));
                TreeType type = TreeType.valueOf(typeName.toUpperCase());
                return world.generateTree(loc, type);
            }
            return false;
        }
        if ("getNearbyEntities".equals(method) && args.size() >= 4) {
            Location loc = toLocation(args.get(0), null);
            if (loc == null && args.get(0) instanceof Location l) loc = l;
            if (loc != null) {
                loc.setWorld(world);
                double dx = ((Number) args.get(1)).doubleValue();
                double dy = ((Number) args.get(2)).doubleValue();
                double dz = ((Number) args.get(3)).doubleValue();
                return new ArrayList<>(world.getNearbyEntities(loc, dx, dy, dz));
            }
            return List.of();
        }
        if ("getChunkAtAsync".equals(method) && args.size() >= 2) {
            int cx = ((Number) args.get(0)).intValue();
            int cz = ((Number) args.get(1)).intValue();
            return world.getChunkAtAsync(cx, cz);
        }
        if ("batchSpawn".equals(method) && !args.isEmpty() && args.get(0) instanceof List<?> batch) {
            List<Entity> spawned = new ArrayList<>(batch.size());
            for (Object entry : batch) {
                Map<?, ?> spec;
                if (entry instanceof JsonObject jsonObject) {
                    spec = serializer.deserializeArgsObject(jsonObject);
                } else if (entry instanceof Map<?, ?> specMap) {
                    spec = specMap;
                } else {
                    throw new IllegalArgumentException("batchSpawn entries must be mappings");
                }
                Object locObj = spec.get("location");
                Object typeObj = spec.get("type");
                Location loc = locObj instanceof Location location ? location : toLocation(locObj, null);
                if (loc == null || typeObj == null) {
                    throw new IllegalArgumentException("each batchSpawn entry requires a location and type");
                }
                loc.setWorld(world);
                String typeName = typeObj instanceof EnumValue ev ? ev.name : String.valueOf(typeObj);
                EntityType et = EntityType.valueOf(typeName.toUpperCase());
                spawned.add(world.spawnEntity(loc, et));
            }
            return spawned;
        }
        if ("worldRayTrace".equals(method) && args.size() >= 3) {
            Location start = toLocation(args.get(0), null);
            if (start == null && args.get(0) instanceof Location l) start = l;
            if (start != null) {
                start.setWorld(world);
                org.bukkit.util.Vector direction;
                if (args.get(1) instanceof org.bukkit.util.Vector v) {
                    direction = v;
                } else if (args.get(1) instanceof Map<?,?> m) {
                    direction = new org.bukkit.util.Vector(
                        ((Number)m.get("x")).doubleValue(),
                        ((Number)m.get("y")).doubleValue(),
                        ((Number)m.get("z")).doubleValue()
                    );
                } else {
                    return null;
                }
                double maxDist = ((Number) args.get(2)).doubleValue();
                org.bukkit.util.RayTraceResult hit = world.rayTraceBlocks(start, direction, maxDist);
                if (hit != null) {
                    Map<String, Object> result = new java.util.HashMap<>();
                    if (hit.getHitBlock() != null) result.put("block", hit.getHitBlock());
                    if (hit.getHitEntity() != null) result.put("entity", hit.getHitEntity());
                    if (hit.getHitPosition() != null) {
                        result.put("position", new Location(world, hit.getHitPosition().getX(), hit.getHitPosition().getY(), hit.getHitPosition().getZ()));
                    }
                    return result;
                }
            }
            return null;
        }
        if ("spawnParticle".equals(method) && args.size() >= 2) {
            Object particleArg = args.get(0);
            String particleName = particleArg instanceof EnumValue ev ? ev.name : String.valueOf(particleArg);
            Particle particle;
            try {
                particle = Particle.valueOf(particleName.toUpperCase());
            } catch (IllegalArgumentException ex) {
                throw new IllegalArgumentException("Unknown particle: " + particleName);
            }
            Location loc = toLocation(args.get(1), null);
            if (loc == null && args.get(1) instanceof Location l) loc = l;
            if (loc != null) {
                loc.setWorld(world);
                int count = args.size() > 2 && args.get(2) instanceof Number n ? n.intValue() : 1;
                double offX = args.size() > 3 && args.get(3) instanceof Number n ? n.doubleValue() : 0;
                double offY = args.size() > 4 && args.get(4) instanceof Number n ? n.doubleValue() : 0;
                double offZ = args.size() > 5 && args.get(5) instanceof Number n ? n.doubleValue() : 0;
                double extra = args.size() > 6 && args.get(6) instanceof Number n ? n.doubleValue() : 0;
                boolean force = args.size() > 7 && args.get(7) instanceof Boolean b && b;
                world.spawnParticle(particle, loc, count, offX, offY, offZ, extra, null, force);
            }
            return null;
        }
        if ("createExplosion".equals(method) && args.size() >= 2) {
            Location loc = toLocation(args.get(0), null);
            if (loc == null && args.get(0) instanceof Location l) loc = l;
            if (loc != null) {
                loc.setWorld(world);
                float power = args.size() > 1 && args.get(1) instanceof Number n ? n.floatValue() : 4.0f;
                boolean setFire = args.size() > 2 && args.get(2) instanceof Boolean b && b;
                boolean breakBlocks = args.size() <= 3 || !(args.get(3) instanceof Boolean b2) || b2;
                world.createExplosion(loc, power, setFire, breakBlocks);
            }
            return null;
        }
        return UNHANDLED;
    }

    private Object invokeBlockMethod(Block block, String method) {
        if ("getInventory".equals(method)) {
            BlockState state = block.getState();
            return state instanceof InventoryHolder holder ? holder.getInventory() : null;
        }
        if ("getStateType".equals(method)) {
            BlockState state = block.getState();
            return state.getClass().getSimpleName().replace("Craft", "");
        }
        if ("isContainer".equals(method)) {
            return block.getState() instanceof InventoryHolder;
        }
        // Sign methods
        if ("getSignLines".equals(method)) {
            BlockState state = block.getState();
            if (state instanceof Sign sign) {
                SignSide side = sign.getSide(Side.FRONT);
                List<String> lines = new ArrayList<>(4);
                for (int i = 0; i < 4; i++) {
                    lines.add(PlainTextComponentSerializer.plainText().serialize(side.line(i)));
                }
                return lines;
            }
            return null;
        }
        if ("getSignBackLines".equals(method)) {
            BlockState state = block.getState();
            if (state instanceof Sign sign) {
                SignSide side = sign.getSide(Side.BACK);
                List<String> lines = new ArrayList<>(4);
                for (int i = 0; i < 4; i++) {
                    lines.add(PlainTextComponentSerializer.plainText().serialize(side.line(i)));
                }
                return lines;
            }
            return null;
        }
        // Furnace methods
        if ("getFurnaceBurnTime".equals(method)) {
            BlockState state = block.getState();
            return state instanceof Furnace furnace ? furnace.getBurnTime() : null;
        }
        if ("getFurnaceCookTime".equals(method)) {
            BlockState state = block.getState();
            return state instanceof Furnace furnace ? furnace.getCookTime() : null;
        }
        if ("getFurnaceCookTimeTotal".equals(method)) {
            BlockState state = block.getState();
            return state instanceof Furnace furnace ? furnace.getCookTimeTotal() : null;
        }
        return UNHANDLED;
    }

    private Object invokeBlockMethodWithArgs(Block block, String method, List<Object> args) {
        // Sign methods with args
        if ("setSignLine".equals(method) && args.size() >= 2) {
            BlockState state = block.getState();
            if (state instanceof Sign sign) {
                int line = ((Number) args.get(0)).intValue();
                String text = String.valueOf(args.get(1));
                sign.getSide(Side.FRONT).line(line, Component.text(text));
                sign.update();
                return null;
            }
            return null;
        }
        if ("setSignLines".equals(method) && args.size() >= 1) {
            BlockState state = block.getState();
            if (state instanceof Sign sign) {
                @SuppressWarnings("unchecked")
                List<String> lines = (List<String>) args.get(0);
                SignSide side = sign.getSide(Side.FRONT);
                for (int i = 0; i < Math.min(lines.size(), 4); i++) {
                    side.line(i, Component.text(lines.get(i)));
                }
                sign.update();
                return null;
            }
            return null;
        }
        if ("setSignBackLine".equals(method) && args.size() >= 2) {
            BlockState state = block.getState();
            if (state instanceof Sign sign) {
                int line = ((Number) args.get(0)).intValue();
                String text = String.valueOf(args.get(1));
                sign.getSide(Side.BACK).line(line, Component.text(text));
                sign.update();
                return null;
            }
            return null;
        }
        if ("setSignBackLines".equals(method) && args.size() >= 1) {
            BlockState state = block.getState();
            if (state instanceof Sign sign) {
                @SuppressWarnings("unchecked")
                List<String> lines = (List<String>) args.get(0);
                SignSide side = sign.getSide(Side.BACK);
                for (int i = 0; i < Math.min(lines.size(), 4); i++) {
                    side.line(i, Component.text(lines.get(i)));
                }
                sign.update();
                return null;
            }
            return null;
        }
        if ("setSignGlowing".equals(method) && args.size() >= 1) {
            BlockState state = block.getState();
            if (state instanceof Sign sign) {
                boolean glowing = (boolean) args.get(0);
                sign.getSide(Side.FRONT).setGlowingText(glowing);
                sign.update();
                return null;
            }
            return null;
        }
        if ("isSignGlowing".equals(method)) {
            BlockState state = block.getState();
            if (state instanceof Sign sign) {
                return sign.getSide(Side.FRONT).isGlowingText();
            }
            return null;
        }
        // Furnace set methods
        if ("setFurnaceBurnTime".equals(method) && args.size() >= 1) {
            BlockState state = block.getState();
            if (state instanceof Furnace furnace) {
                furnace.setBurnTime(((Number) args.get(0)).shortValue());
                furnace.update();
                return null;
            }
            return null;
        }
        if ("setFurnaceCookTime".equals(method) && args.size() >= 1) {
            BlockState state = block.getState();
            if (state instanceof Furnace furnace) {
                furnace.setCookTime(((Number) args.get(0)).shortValue());
                furnace.update();
                return null;
            }
            return null;
        }
        if ("setBlockData".equals(method) && args.size() >= 1) {
            String dataStr = null;
            if (args.get(0) instanceof String str) {
                dataStr = str;
            } else if (args.get(0) instanceof EnumValue enumValue) {
                dataStr = enumValue.name;
            }
            if (dataStr != null) {
                try {
                    block.setBlockData(Bukkit.createBlockData(dataStr.toLowerCase()));
                    return null;
                } catch (IllegalArgumentException e) {
                    try {
                        block.setBlockData(Bukkit.createBlockData(Material.valueOf(dataStr.toUpperCase())));
                        return null;
                    } catch (IllegalArgumentException ignored) { }
                }
            }
        }
        if ("getDrops".equals(method)) {
            if (!args.isEmpty() && args.get(0) instanceof ItemStack tool) {
                return List.copyOf(block.getDrops(tool));
            }
            return List.copyOf(block.getDrops());
        }
        if ("getHardness".equals(method)) {
            return block.getType().getHardness();
        }
        if ("getBlastResistance".equals(method)) {
            return block.getType().getBlastResistance();
        }
        if ("getBlockPDCValue".equals(method)) {
            BlockState state = block.getState();
            if (state instanceof org.bukkit.block.TileState tile) {
                return getPersistentDataValue(tile.getPersistentDataContainer(), args);
            }
            return null;
        }
        if ("setBlockPDCValue".equals(method)) {
            BlockState state = block.getState();
            if (state instanceof org.bukkit.block.TileState tile) {
                setPersistentDataValue(tile.getPersistentDataContainer(), args);
                tile.update();
            }
            return null;
        }
        if ("hasBlockPDCValue".equals(method)) {
            BlockState state = block.getState();
            return state instanceof org.bukkit.block.TileState tile
                    && hasPersistentDataValue(tile.getPersistentDataContainer(), args);
        }
        if ("getBlockPDC".equals(method)) {
            BlockState state = block.getState();
            if (state instanceof org.bukkit.block.TileState tile) {
                PersistentDataContainer pdc = tile.getPersistentDataContainer();
                Map<String, Object> result = new java.util.HashMap<>();
                for (NamespacedKey key : pdc.getKeys()) {
                    if (pdc.has(key, PersistentDataType.STRING)) {
                        String val = pdc.get(key, PersistentDataType.STRING);
                        if (val != null) result.put(key.toString(), val);
                    }
                }
                return result;
            }
            return Map.of();
        }
        if ("setBlockPDC".equals(method) && args.size() >= 2) {
            BlockState state = block.getState();
            if (state instanceof org.bukkit.block.TileState tile) {
                NamespacedKey key = toNamespacedKey(args.get(0));
                tile.getPersistentDataContainer().set(key, PersistentDataType.STRING, String.valueOf(args.get(1)));
                tile.update();
            }
            return null;
        }
        if ("removeBlockPDC".equals(method) && !args.isEmpty()) {
            BlockState state = block.getState();
            if (state instanceof org.bukkit.block.TileState tile) {
                NamespacedKey key = toNamespacedKey(args.get(0));
                tile.getPersistentDataContainer().remove(key);
                tile.update();
            }
            return null;
        }
        return UNHANDLED;
    }

    private Object invokeInventoryMethod(org.bukkit.inventory.Inventory inventory, String method, List<Object> args) {
        if ("setItem".equals(method) || "getItem".equals(method)) {
            if (args.isEmpty() || !(args.get(0) instanceof Number number)) {
                throw new IllegalArgumentException("Inventory slot must be an integer");
            }
            int slot = number.intValue();
            if (slot < 0) {
                throw new IllegalArgumentException("Slot out of range: " + slot);
            }
            if (slot >= inventory.getSize()) {
                if ("getItem".equals(method)) {
                    return null;
                }
                throw new IllegalArgumentException("Slot out of range: " + slot);
            }
        }
        if ("close".equals(method)) {
            try {
                for (org.bukkit.entity.HumanEntity viewer : new ArrayList<>(inventory.getViewers())) {
                    if (viewer != null) {
                        viewer.closeInventory();
                    }
                }
            } catch (Exception e) {
                plugin.getLogger().fine("[" + name + "] Error closing inventory: " + e.getMessage());
            }
            return null;
        }
        if ("getTitle".equals(method)) {
            try {
                Method getTitle = inventory.getClass().getMethod("getTitle");
                Object titleObj = getTitle.invoke(inventory);
                return titleObj != null ? titleObj.toString() : "";
            } catch (Exception e) {
                // getTitle() may not exist on all inventory types
                return "";
            }
        }
        return UNHANDLED;
    }

    private Object invokeOfflinePlayerMethod(org.bukkit.OfflinePlayer player, String method, List<Object> args) {
        switch (method) {
            case "getStatistic" -> {
                if (args.isEmpty() || args.size() > 2) {
                    throw new IllegalArgumentException("getStatistic expects a statistic and optional material or entity type");
                }
                Statistic statistic = Statistic.valueOf(enumName(args.get(0)).toUpperCase(java.util.Locale.ROOT));
                if (args.size() == 1) {
                    return player.getStatistic(statistic);
                }
                String subtype = enumName(args.get(1));
                Material material = Material.matchMaterial(subtype);
                return material != null
                        ? player.getStatistic(statistic, material)
                        : player.getStatistic(statistic, EntityType.valueOf(subtype.toUpperCase(java.util.Locale.ROOT)));
            }
            case "setStatistic" -> {
                if (args.size() != 2 && args.size() != 3) {
                    throw new IllegalArgumentException("setStatistic expects a statistic, value, and optional material or entity type");
                }
                Statistic statistic = Statistic.valueOf(enumName(args.get(0)).toUpperCase(java.util.Locale.ROOT));
                if (args.size() == 2) {
                    player.setStatistic(statistic, ((Number) args.get(1)).intValue());
                } else {
                    int value = ((Number) args.get(2)).intValue();
                    String subtype = enumName(args.get(1));
                    Material material = Material.matchMaterial(subtype);
                    if (material != null) {
                        player.setStatistic(statistic, material, value);
                    } else {
                        player.setStatistic(statistic, EntityType.valueOf(subtype.toUpperCase(java.util.Locale.ROOT)), value);
                    }
                }
                return null;
            }
            case "incrementStatistic", "decrementStatistic" -> {
                if (args.isEmpty() || args.size() > 3) {
                    throw new IllegalArgumentException(method + " expects a statistic and optional subtype and amount");
                }
                Statistic statistic = Statistic.valueOf(enumName(args.get(0)).toUpperCase(java.util.Locale.ROOT));
                boolean increment = "incrementStatistic".equals(method);
                if (args.size() == 1) {
                    if (increment) player.incrementStatistic(statistic);
                    else player.decrementStatistic(statistic);
                } else if (args.get(1) instanceof Number amount) {
                    if (args.size() != 2) {
                        throw new IllegalArgumentException(method + " amount must not be followed by a subtype");
                    }
                    if (increment) player.incrementStatistic(statistic, amount.intValue());
                    else player.decrementStatistic(statistic, amount.intValue());
                } else if (args.size() == 2) {
                    String subtype = enumName(args.get(1));
                    Material material = Material.matchMaterial(subtype);
                    if (material != null) {
                        if (increment) player.incrementStatistic(statistic, material);
                        else player.decrementStatistic(statistic, material);
                    } else {
                        EntityType entityType = EntityType.valueOf(subtype.toUpperCase(java.util.Locale.ROOT));
                        if (increment) player.incrementStatistic(statistic, entityType);
                        else player.decrementStatistic(statistic, entityType);
                    }
                } else {
                    int amount = ((Number) args.get(2)).intValue();
                    String subtype = enumName(args.get(1));
                    Material material = Material.matchMaterial(subtype);
                    if (material != null) {
                        if (increment) player.incrementStatistic(statistic, material, amount);
                        else player.decrementStatistic(statistic, material, amount);
                    } else {
                        EntityType entityType = EntityType.valueOf(subtype.toUpperCase(java.util.Locale.ROOT));
                        if (increment) player.incrementStatistic(statistic, entityType, amount);
                        else player.decrementStatistic(statistic, entityType, amount);
                    }
                }
                return null;
            }
            case "getPDCValue" -> {
                return getPersistentDataValue(player.getPersistentDataContainer(), args);
            }
            case "hasPDCValue" -> {
                return hasPersistentDataValue(player.getPersistentDataContainer(), args);
            }
            default -> {
                return UNHANDLED;
            }
        }
    }

    private static String enumName(Object value) {
        return value instanceof EnumValue enumValue ? enumValue.name : String.valueOf(value);
    }

    private Object invokePlayerProfileMethod(
            com.destroystokyo.paper.profile.PlayerProfile profile, String method, List<Object> args) {
        switch (method) {
            case "getProperties" -> {
                return new ArrayList<>(profile.getProperties());
            }
            case "setName" -> {
                if (args.size() != 1 || !(args.get(0) instanceof String name)) {
                    throw new IllegalArgumentException("setName expects a name");
                }
                profile.setName(name);
                return null;
            }
            case "setId" -> {
                if (args.size() != 1 || !(args.get(0) instanceof UUID uuid)) {
                    throw new IllegalArgumentException("setId expects a UUID");
                }
                profile.setId(uuid);
                return null;
            }
            case "getSkinUrl" -> {
                java.net.URL skin = profile.getTextures().getSkin();
                return skin == null ? null : skin.toExternalForm();
            }
            case "getCapeUrl" -> {
                java.net.URL cape = profile.getTextures().getCape();
                return cape == null ? null : cape.toExternalForm();
            }
            case "getSkinModel" -> {
                var model = profile.getTextures().getSkinModel();
                return model == null ? null : model.name();
            }
            case "isTextureSigned" -> {
                return profile.getTextures().isSigned();
            }
            case "getTextureTimestamp" -> {
                return profile.getTextures().getTimestamp();
            }
            case "areTexturesEmpty" -> {
                return profile.getTextures().isEmpty();
            }
            case "setSkin" -> {
                if (args.size() != 2 || !(args.get(1) instanceof String model)) {
                    throw new IllegalArgumentException("setSkin expects a URL and skin model");
                }
                var skinModel = org.bukkit.profile.PlayerTextures.SkinModel.valueOf(
                        model.toUpperCase(java.util.Locale.ROOT));
                var textures = profile.getTextures();
                textures.setSkin(profileTextureUrl(args.get(0)), skinModel);
                profile.setTextures(textures);
                return null;
            }
            case "setCape" -> {
                if (args.size() != 1) {
                    throw new IllegalArgumentException("setCape expects a URL");
                }
                var textures = profile.getTextures();
                textures.setCape(profileTextureUrl(args.get(0)));
                profile.setTextures(textures);
                return null;
            }
            case "clearTextures" -> {
                var textures = profile.getTextures();
                textures.clear();
                profile.setTextures(textures);
                return null;
            }
            default -> {
                return UNHANDLED;
            }
        }
    }

    private static java.net.URL profileTextureUrl(Object value) {
        if (!(value instanceof String text)) {
            throw new IllegalArgumentException("Profile texture URL must be a string");
        }
        try {
            java.net.URI uri = new java.net.URI(text);
            String scheme = uri.getScheme();
            if (scheme == null || !("http".equalsIgnoreCase(scheme) || "https".equalsIgnoreCase(scheme))
                    || uri.getHost() == null || uri.getHost().isBlank()) {
                throw new IllegalArgumentException("Profile texture URL must use HTTP or HTTPS and include a host");
            }
            return uri.toURL();
        } catch (java.net.URISyntaxException | java.net.MalformedURLException ex) {
            throw new IllegalArgumentException("Invalid profile texture URL: " + text, ex);
        }
    }

    private Object invokePlayerMethod(Player player, String method, List<Object> args) throws Exception {
        switch (method) {
            case "getWalkSpeed" -> {
                return player.getWalkSpeed();
            }
            case "getFlySpeed" -> {
                return player.getFlySpeed();
            }
            case "isGliding" -> {
                return player.isGliding();
            }
            case "isSwimming" -> {
                return player.isSwimming();
            }
            case "getIdleDurationSeconds" -> {
                java.time.Duration idleDuration = player.getIdleDuration();
                return idleDuration.getSeconds() + idleDuration.getNano() / 1_000_000_000.0;
            }
            case "resetIdleDuration" -> {
                player.resetIdleDuration();
                return null;
            }
            case "isChatColorsEnabled" -> {
                return player.getClientOption(com.destroystokyo.paper.ClientOption.CHAT_COLORS_ENABLED);
            }
            case "isTextFilteringEnabled" -> {
                return player.getClientOption(com.destroystokyo.paper.ClientOption.TEXT_FILTERING_ENABLED);
            }
            case "getChatVisibility" -> {
                return player.getClientOption(com.destroystokyo.paper.ClientOption.CHAT_VISIBILITY);
            }
            case "getMainHand" -> {
                return player.getClientOption(com.destroystokyo.paper.ClientOption.MAIN_HAND);
            }
            case "getParticleVisibility" -> {
                return player.getClientOption(com.destroystokyo.paper.ClientOption.PARTICLE_VISIBILITY);
            }
            case "getSkinParts" -> {
                com.destroystokyo.paper.SkinParts skinParts =
                    player.getClientOption(com.destroystokyo.paper.ClientOption.SKIN_PARTS);
                if (skinParts == null) {
                    throw new IllegalStateException("Player skin-part settings are unavailable");
                }
                Map<String, Object> result = new LinkedHashMap<>();
                result.put("cape", skinParts.hasCapeEnabled());
                result.put("jacket", skinParts.hasJacketEnabled());
                result.put("left_sleeve", skinParts.hasLeftSleeveEnabled());
                result.put("right_sleeve", skinParts.hasRightSleeveEnabled());
                result.put("left_pants", skinParts.hasLeftPantsEnabled());
                result.put("right_pants", skinParts.hasRightPantsEnabled());
                result.put("hat", skinParts.hasHatsEnabled());
                return result;
            }
            case "getCurrentInput" -> {
                org.bukkit.Input input = player.getCurrentInput();
                if (input == null) {
                    throw new IllegalStateException("Current player input is unavailable");
                }
                Map<String, Object> currentInput = new LinkedHashMap<>();
                currentInput.put("forward", input.isForward());
                currentInput.put("backward", input.isBackward());
                currentInput.put("left", input.isLeft());
                currentInput.put("right", input.isRight());
                currentInput.put("jump", input.isJump());
                currentInput.put("sneak", input.isSneak());
                currentInput.put("sprint", input.isSprint());
                return currentInput;
            }
            case "playSound" -> {
                Sound sound = resolveSound(args.isEmpty() ? null : args.get(0));
                float volume = args.size() > 1 && args.get(1) instanceof Number n ? n.floatValue() : 1.0f;
                float pitch = args.size() > 2 && args.get(2) instanceof Number n ? n.floatValue() : 1.0f;
                if (sound != null) {
                    player.playSound(player.getLocation(), sound, volume, pitch);
                }
                return null;
            }
            case "grantAdvancement", "revokeAdvancement" -> {
                Object keyObj = args.isEmpty() ? null : args.get(0);
                org.bukkit.advancement.Advancement advancement = null;
                if (keyObj instanceof org.bukkit.advancement.Advancement adv) {
                    advancement = adv;
                } else if (keyObj instanceof NamespacedKey key) {
                    advancement = Bukkit.getAdvancement(key);
                } else if (keyObj instanceof String text) {
                    NamespacedKey key = NamespacedKey.fromString(text);
                    if (key != null) {
                        advancement = Bukkit.getAdvancement(key);
                    }
                }
                if (advancement == null) {
                    throw new IllegalArgumentException("Advancement not found");
                }
                org.bukkit.advancement.AdvancementProgress progress = player.getAdvancementProgress(advancement);
                if ("grantAdvancement".equals(method)) {
                    for (String criterion : progress.getRemainingCriteria()) {
                        progress.awardCriteria(criterion);
                    }
                } else {
                    for (String criterion : progress.getAwardedCriteria()) {
                        progress.revokeCriteria(criterion);
                    }
                }
                return progress;
            }
            case "kick" -> {
                return handleKick(player, args);
            }
            case "setTabListHeaderFooter" -> {
                String header = !args.isEmpty() ? String.valueOf(args.get(0)) : "";
                String footer = args.size() > 1 ? String.valueOf(args.get(1)) : "";
                setTabListHeaderFooter(player, header, footer);
                return null;
            }
            case "setTabListHeader" -> {
                setTabListHeader(player, !args.isEmpty() ? String.valueOf(args.get(0)) : "");
                return null;
            }
            case "setTabListFooter" -> {
                setTabListFooter(player, !args.isEmpty() ? String.valueOf(args.get(0)) : "");
                return null;
            }
            case "getTabListHeader" -> {
                return getTabListHeader(player);
            }
            case "getTabListFooter" -> {
                return getTabListFooter(player);
            }
            case "setResourcePack" -> {
                if (args.isEmpty()) return null;
                String url = String.valueOf(args.get(0));
                String hash = args.size() > 1 && args.get(1) != null ? String.valueOf(args.get(1)) : "";
                boolean required = args.size() > 2 && args.get(2) instanceof Boolean b && b;
                String prompt = args.size() > 3 && args.get(3) != null ? String.valueOf(args.get(3)) : null;
                if (prompt != null) {
                    player.setResourcePack(url, hash, required, Component.text(prompt));
                } else {
                    player.setResourcePack(url, hash, required, null);
                }
                return null;
            }
            case "getResourcePackStatus" -> {
                return player.getResourcePackStatus();
            }
            case "hasResourcePack" -> {
                return player.hasResourcePack();
            }
            case "addResourcePack" -> {
                if (args.size() < 2) {
                    throw new IllegalArgumentException("addResourcePack requires a UUID and URL");
                }
                UUID packId = UUID.fromString(String.valueOf(args.get(0)));
                String url = String.valueOf(args.get(1));
                String hash = args.size() > 2 && args.get(2) != null ? String.valueOf(args.get(2)) : "";
                byte[] sha1 = java.util.HexFormat.of().parseHex(hash);
                if (sha1.length != 20) {
                    throw new IllegalArgumentException("Resource pack SHA-1 hash must be 40 hexadecimal characters");
                }
                String prompt = args.size() > 3 && args.get(3) != null ? String.valueOf(args.get(3)) : null;
                boolean required = args.size() > 4 && args.get(4) instanceof Boolean b && b;
                player.addResourcePack(packId, url, sha1, prompt, required);
                return null;
            }
            case "removeResourcePack" -> {
                if (args.isEmpty()) {
                    throw new IllegalArgumentException("removeResourcePack requires a UUID");
                }
                player.removeResourcePack(UUID.fromString(String.valueOf(args.get(0))));
                return null;
            }
            case "removeResourcePacks" -> {
                player.removeResourcePacks();
                return null;
            }
            case "retrieveCookie" -> {
                if (args.isEmpty() || !(args.get(0) instanceof NamespacedKey key)) {
                    throw new IllegalArgumentException("retrieveCookie requires a NamespacedKey");
                }
                return player.retrieveCookie(key);
            }
            case "storeCookie" -> {
                if (args.size() < 2 || !(args.get(0) instanceof NamespacedKey key)) {
                    throw new IllegalArgumentException("storeCookie requires a NamespacedKey and byte data");
                }
                if (!(args.get(1) instanceof List<?> values)) {
                    throw new IllegalArgumentException("Cookie data must be a byte sequence");
                }
                byte[] cookie = new byte[values.size()];
                for (int i = 0; i < values.size(); i++) {
                    Object value = values.get(i);
                    if (!(value instanceof Number number)) {
                        throw new IllegalArgumentException("Cookie data must contain only integers");
                    }
                    int unsignedByte = number.intValue();
                    if (number.doubleValue() != unsignedByte || unsignedByte < 0 || unsignedByte > 255) {
                        throw new IllegalArgumentException("Cookie byte values must be between 0 and 255");
                    }
                    cookie[i] = (byte) unsignedByte;
                }
                player.storeCookie(key, cookie);
                return null;
            }
            case "hidePlayer" -> {
                if (!args.isEmpty() && args.get(0) instanceof Player other) {
                    player.hidePlayer(plugin, other);
                }
                return null;
            }
            case "showPlayer" -> {
                if (!args.isEmpty() && args.get(0) instanceof Player other) {
                    player.showPlayer(plugin, other);
                }
                return null;
            }
            case "canSee" -> {
                if (!args.isEmpty() && args.get(0) instanceof Player other) {
                    return player.canSee(other);
                }
                return false;
            }
            case "openBook" -> {
                if (!args.isEmpty() && args.get(0) instanceof ItemStack book) {
                    player.openBook(book);
                }
                return null;
            }
            case "sendBlockChange" -> {
                if (args.size() >= 2) {
                    Location loc = toLocation(args.get(0), player);
                    if (loc != null) {
                        Object matArg = args.get(1);
                        org.bukkit.block.data.BlockData blockData;
                        if (matArg instanceof org.bukkit.block.data.BlockData bd) {
                            blockData = bd;
                        } else {
                            String matName = matArg instanceof EnumValue ev ? ev.name : String.valueOf(matArg);
                            Material material = Material.matchMaterial(matName);
                            if (material == null) {
                                throw new IllegalArgumentException("Invalid material: " + matName);
                            }
                            blockData = Bukkit.createBlockData(material);
                        }
                        player.sendBlockChange(loc, blockData);
                    }
                }
                return null;
            }
            case "sendParticle" -> {
                if (args.size() >= 2) {
                    Object particleArg = args.get(0);
                    String particleName = particleArg instanceof EnumValue ev ? ev.name : String.valueOf(particleArg);
                    Particle particle;
                    try {
                        particle = Particle.valueOf(particleName.toUpperCase());
                    } catch (IllegalArgumentException ex) {
                        throw new IllegalArgumentException("Unknown particle: " + particleName);
                    }
                    Location loc = toLocation(args.get(1), player);
                    int count = args.size() > 2 && args.get(2) instanceof Number n ? n.intValue() : 1;
                    double offX = args.size() > 3 && args.get(3) instanceof Number n ? n.doubleValue() : 0;
                    double offY = args.size() > 4 && args.get(4) instanceof Number n ? n.doubleValue() : 0;
                    double offZ = args.size() > 5 && args.get(5) instanceof Number n ? n.doubleValue() : 0;
                    double extra = args.size() > 6 && args.get(6) instanceof Number n ? n.doubleValue() : 0;
                    if (loc != null) {
                        player.spawnParticle(particle, loc, count, offX, offY, offZ, extra);
                    }
                }
                return null;
            }
            case "getCooldown" -> {
                if (!args.isEmpty()) {
                    String matName = args.get(0) instanceof EnumValue ev ? ev.name : String.valueOf(args.get(0));
                    Material mat = Material.matchMaterial(matName);
                    if (mat != null) return player.getCooldown(mat);
                }
                return 0;
            }
            case "setCooldown" -> {
                if (args.size() >= 2) {
                    String matName = args.get(0) instanceof EnumValue ev ? ev.name : String.valueOf(args.get(0));
                    Material mat = Material.matchMaterial(matName);
                    int ticks = ((Number) args.get(1)).intValue();
                    if (mat != null) player.setCooldown(mat, ticks);
                }
                return null;
            }
            case "hasCooldown" -> {
                if (!args.isEmpty()) {
                    String matName = args.get(0) instanceof EnumValue ev ? ev.name : String.valueOf(args.get(0));
                    Material mat = Material.matchMaterial(matName);
                    if (mat != null) return player.hasCooldown(mat);
                }
                return false;
            }
            case "getMaxHealth" -> {
                org.bukkit.attribute.AttributeInstance attr = player.getAttribute(org.bukkit.attribute.Attribute.MAX_HEALTH);
                return attr != null ? attr.getValue() : 20.0;
            }
            case "setMaxHealth" -> {
                if (!args.isEmpty() && args.get(0) instanceof Number n) {
                    org.bukkit.attribute.AttributeInstance attr = player.getAttribute(org.bukkit.attribute.Attribute.MAX_HEALTH);
                    if (attr != null) attr.setBaseValue(n.doubleValue());
                }
                return null;
            }
            case "getBedSpawnLocation" -> {
                return player.getRespawnLocation();
            }
            case "setBedSpawnLocation" -> {
                if (!args.isEmpty()) {
                    Location loc = toLocation(args.get(0), player);
                    boolean force = args.size() > 1 && Boolean.TRUE.equals(args.get(1));
                    player.setRespawnLocation(loc, force);
                }
                return null;
            }
            case "getCompassTarget" -> {
                return player.getCompassTarget();
            }
            case "setCompassTarget" -> {
                if (!args.isEmpty()) {
                    Location loc = toLocation(args.get(0), player);
                    if (loc != null) player.setCompassTarget(loc);
                }
                return null;
            }
            case "getPDCValue" -> {
                return getPersistentDataValue(player.getPersistentDataContainer(), args);
            }
            case "setPDCValue" -> {
                setPersistentDataValue(player.getPersistentDataContainer(), args);
                return null;
            }
            case "hasPDCValue" -> {
                return hasPersistentDataValue(player.getPersistentDataContainer(), args);
            }
            case "getPDC", "getPersistentData" -> {
                PersistentDataContainer pdc = player.getPersistentDataContainer();
                Map<String, Object> result = new java.util.HashMap<>();
                for (NamespacedKey key : pdc.getKeys()) {
                    if (pdc.has(key, PersistentDataType.STRING)) {
                        String val = pdc.get(key, PersistentDataType.STRING);
                        if (val != null) result.put(key.toString(), val);
                    }
                }
                return result;
            }
            case "setPDC", "setPersistentData" -> {
                if (args.size() >= 2) {
                    NamespacedKey key = toNamespacedKey(args.get(0));
                    String val = String.valueOf(args.get(1));
                    player.getPersistentDataContainer().set(key, PersistentDataType.STRING, val);
                }
                return null;
            }
            case "removePDC", "removePersistentData" -> {
                if (!args.isEmpty()) {
                    NamespacedKey key = toNamespacedKey(args.get(0));
                    player.getPersistentDataContainer().remove(key);
                }
                return null;
            }
            case "hasPDC", "hasPersistentData" -> {
                if (!args.isEmpty()) {
                    NamespacedKey key = toNamespacedKey(args.get(0));
                    return player.getPersistentDataContainer().has(key, PersistentDataType.STRING);
                }
                return false;
            }
        }
        return UNHANDLED;
    }

    private Object invokeChunkMethod(org.bukkit.Chunk chunk, String method, List<Object> args) {
        switch (method) {
            case "getChunkPDCValue" -> {
                return getPersistentDataValue(chunk.getPersistentDataContainer(), args);
            }
            case "setChunkPDCValue" -> {
                setPersistentDataValue(chunk.getPersistentDataContainer(), args);
                return null;
            }
            case "hasChunkPDCValue" -> {
                return hasPersistentDataValue(chunk.getPersistentDataContainer(), args);
            }
            default -> {
                return UNHANDLED;
            }
        }
    }

    private Object invokeMobMethod(Entity entity, String method, List<Object> args) {
        switch (method) {
            case "getEntityPDCValue" -> {
                return getPersistentDataValue(entity.getPersistentDataContainer(), args);
            }
            case "setEntityPDCValue" -> {
                setPersistentDataValue(entity.getPersistentDataContainer(), args);
                return null;
            }
            case "hasEntityPDCValue" -> {
                return hasPersistentDataValue(entity.getPersistentDataContainer(), args);
            }
            case "isOnGround" -> { return entity.isOnGround(); }
            case "isSilent" -> { return entity.isSilent(); }
            case "setSilent" -> {
                if (args.isEmpty() || !(args.get(0) instanceof Boolean silent)) {
                    throw new IllegalArgumentException("setSilent requires a boolean value");
                }
                entity.setSilent(silent);
                return null;
            }
            case "isGlowing" -> { return entity.isGlowing(); }
            case "setGlowing" -> {
                if (args.isEmpty() || !(args.get(0) instanceof Boolean glowing)) {
                    throw new IllegalArgumentException("setGlowing requires a boolean value");
                }
                entity.setGlowing(glowing);
                return null;
            }
            case "isInvulnerable" -> { return entity.isInvulnerable(); }
            case "setInvulnerable" -> {
                if (args.isEmpty() || !(args.get(0) instanceof Boolean invulnerable)) {
                    throw new IllegalArgumentException("setInvulnerable requires a boolean value");
                }
                entity.setInvulnerable(invulnerable);
                return null;
            }
            case "getFallDistance" -> { return entity.getFallDistance(); }
            case "setFallDistance" -> {
                if (args.isEmpty() || !(args.get(0) instanceof Number distance)) {
                    throw new IllegalArgumentException("setFallDistance requires a numeric distance");
                }
                entity.setFallDistance(distance.floatValue());
                return null;
            }
        }
        if (!(entity instanceof org.bukkit.entity.Mob mob)) return UNHANDLED;
        switch (method) {
            case "getTarget" -> { return mob.getTarget(); }
            case "setTarget" -> {
                if (args.size() >= 1 && args.get(0) instanceof org.bukkit.entity.LivingEntity le) {
                    mob.setTarget(le);
                } else {
                    mob.setTarget(null);
                }
                return null;
            }
            case "isAware" -> { return mob.isAware(); }
            case "setAware" -> {
                mob.setAware(args.size() >= 1 && Boolean.TRUE.equals(args.get(0)));
                return null;
            }
            case "pathfindTo" -> {
                if (args.isEmpty()) return null;
                Location loc = toLocation(args.get(0), mob);
                if (loc == null) return false;
                double speed = args.size() >= 2 ? ((Number) args.get(1)).doubleValue() : 1.0;
                com.destroystokyo.paper.entity.Pathfinder pathfinder = mob.getPathfinder();
                if (pathfinder != null) {
                    return pathfinder.moveTo(loc, speed);
                }
                return false;
            }
            case "stopPathfinding" -> {
                com.destroystokyo.paper.entity.Pathfinder pathfinder = mob.getPathfinder();
                if (pathfinder != null) {
                    pathfinder.stopPathfinding();
                }
                return null;
            }
            case "hasLineOfSight" -> {
                if (args.size() >= 1 && args.get(0) instanceof Entity other) {
                    return mob.hasLineOfSight(other);
                }
                return false;
            }
            case "lookAt" -> {
                if (args.size() >= 1) {
                    Location loc = toLocation(args.get(0), mob);
                    if (loc != null) {
                        Location mobLoc = mob.getLocation();
                        double dx = loc.getX() - mobLoc.getX();
                        double dy = loc.getY() - mobLoc.getY();
                        double dz = loc.getZ() - mobLoc.getZ();
                        double dist = Math.sqrt(dx * dx + dz * dz);
                        float yaw = (float) Math.toDegrees(Math.atan2(-dx, dz));
                        float pitch = (float) Math.toDegrees(-Math.atan2(dy, dist));
                        mob.setRotation(yaw, pitch);
                    }
                }
                return null;
            }
            case "getGoalTypes" -> {
                com.destroystokyo.paper.entity.ai.MobGoals goals = Bukkit.getMobGoals();
                var allGoals = goals.getAllGoals(mob);
                List<String> names = new ArrayList<>(allGoals.size());
                for (var goal : allGoals) {
                    names.add(goal.getKey().getNamespacedKey().getKey());
                }
                return names;
            }
            case "removeGoal" -> {
                if (!args.isEmpty()) {
                    String goalKey = String.valueOf(args.get(0));
                    com.destroystokyo.paper.entity.ai.MobGoals goals = Bukkit.getMobGoals();
                    var allGoals = goals.getAllGoals(mob);
                    for (var goal : allGoals) {
                        if (goal.getKey().getNamespacedKey().getKey().equals(goalKey)) {
                            goals.removeGoal(mob, goal);
                            return true;
                        }
                    }
                }
                return false;
            }
            case "removeAllGoals" -> {
                com.destroystokyo.paper.entity.ai.MobGoals goals = Bukkit.getMobGoals();
                goals.removeAllGoals(mob);
                return null;
            }
            // ── Villager trades ──────────────────────────────────────
            case "getRecipes" -> {
                if (!(mob instanceof org.bukkit.entity.AbstractVillager villager)) return UNHANDLED;
                List<org.bukkit.inventory.MerchantRecipe> recipes = villager.getRecipes();
                List<Map<String, Object>> result = new ArrayList<>(recipes.size());
                for (org.bukkit.inventory.MerchantRecipe recipe : recipes) {
                    result.add(serializeMerchantRecipe(recipe));
                }
                return result;
            }
            case "getRecipeCount" -> {
                if (!(mob instanceof org.bukkit.entity.AbstractVillager villager)) return UNHANDLED;
                return villager.getRecipeCount();
            }
            case "setRecipes" -> {
                if (!(mob instanceof org.bukkit.entity.AbstractVillager villager)) return UNHANDLED;
                if (args.isEmpty()) return null;
                @SuppressWarnings("unchecked")
                List<Map<String, Object>> recipeMaps = (List<Map<String, Object>>) args.get(0);
                List<org.bukkit.inventory.MerchantRecipe> recipes = new ArrayList<>(recipeMaps.size());
                for (Map<String, Object> map : recipeMaps) {
                    org.bukkit.inventory.MerchantRecipe recipe = deserializeMerchantRecipe(map);
                    if (recipe != null) recipes.add(recipe);
                }
                villager.setRecipes(recipes);
                return null;
            }
            case "addRecipe" -> {
                if (!(mob instanceof org.bukkit.entity.AbstractVillager villager)) return UNHANDLED;
                if (args.isEmpty()) return null;
                @SuppressWarnings("unchecked")
                Map<String, Object> recipeMap = (Map<String, Object>) args.get(0);
                org.bukkit.inventory.MerchantRecipe recipe = deserializeMerchantRecipe(recipeMap);
                if (recipe != null) {
                    List<org.bukkit.inventory.MerchantRecipe> recipes = new ArrayList<>(villager.getRecipes());
                    recipes.add(recipe);
                    villager.setRecipes(recipes);
                }
                return null;
            }
            case "clearRecipes" -> {
                if (!(mob instanceof org.bukkit.entity.AbstractVillager villager)) return UNHANDLED;
                villager.setRecipes(List.of());
                return null;
            }
        }
        return UNHANDLED;
    }

    private Object invokeItemStackMethod(ItemStack itemStack, String method, List<Object> args) {
        ItemMeta meta = itemStack.getItemMeta();
        switch (method) {
            case "getItemPDCValue" -> {
                if (meta == null) return null;
                return getPersistentDataValue(meta.getPersistentDataContainer(), args);
            }
            case "setItemPDCValue" -> {
                if (meta != null) {
                    setPersistentDataValue(meta.getPersistentDataContainer(), args);
                    itemStack.setItemMeta(meta);
                }
                return null;
            }
            case "hasItemPDCValue" -> {
                return meta != null && hasPersistentDataValue(meta.getPersistentDataContainer(), args);
            }
            case "getName" -> {
                if (meta != null && meta.hasDisplayName()) {
                    return PlainTextComponentSerializer.plainText().serialize(meta.displayName());
                }
                return null;
            }
            case "setName" -> {
                if (meta != null && !args.isEmpty()) {
                    meta.displayName(Component.text(String.valueOf(args.get(0))));
                    itemStack.setItemMeta(meta);
                }
                return null;
            }
            case "getLore" -> {
                if (meta != null && meta.hasLore()) {
                    List<Component> lore = meta.lore();
                    if (lore == null) {
                        return List.of();
                    }
                    List<String> loreText = new ArrayList<>(lore.size());
                    for (Component component : lore) {
                        loreText.add(PlainTextComponentSerializer.plainText().serialize(component));
                    }
                    return loreText;
                }
                return List.of();
            }
            case "setLore" -> {
                if (meta != null && !args.isEmpty()) {
                    Object loreArg = args.get(0);
                    List<Component> loreComponents;
                    if (loreArg instanceof List<?> loreList) {
                        loreComponents = new ArrayList<>(loreList.size());
                        for (Object entry : loreList) {
                            if (entry != null) {
                                loreComponents.add(Component.text(entry.toString()));
                            }
                        }
                    } else {
                        loreComponents = List.of();
                    }
                    meta.lore(loreComponents);
                    itemStack.setItemMeta(meta);
                }
                return null;
            }
            case "getCustomModelData" -> {
                if (meta != null && meta.hasCustomModelData()) {
                    return meta.getCustomModelData();
                }
                return null;
            }
            case "setCustomModelData" -> {
                if (meta != null && !args.isEmpty() && args.get(0) instanceof Number number) {
                    meta.setCustomModelData(number.intValue());
                    itemStack.setItemMeta(meta);
                }
                return null;
            }
            case "getAttributes" -> {
                return meta != null ? serializer.attributeList(meta) : List.of();
            }
            case "setAttributes" -> {
                if (meta != null && !args.isEmpty()) {
                    serializer.applyAttributes(meta, gson.toJsonTree(args.get(0)));
                    itemStack.setItemMeta(meta);
                }
                return null;
            }
            case "getNbt" -> {
                return itemStack.serialize();
            }
            case "setNbt" -> {
                if (!args.isEmpty()) {
                    ItemStack deserialized = serializer.deserializeItemFromNbt(gson.toJsonTree(args.get(0)));
                    if (deserialized != null) {
                        try {
                            Method setType = ItemStack.class.getMethod("setType", Material.class);
                            setType.invoke(itemStack, deserialized.getType());
                        } catch (Exception e) {
                            // setType may be deprecated/removed in newer API versions
                            plugin.getLogger().fine("[" + name + "] ItemStack.setType fallback failed: " + e.getMessage());
                        }
                        itemStack.setAmount(deserialized.getAmount());
                        if (deserialized.hasItemMeta()) {
                            itemStack.setItemMeta(deserialized.getItemMeta());
                        }
                    }
                }
                return null;
            }
            case "getDurability" -> {
                if (meta instanceof Damageable dmg) {
                    return dmg.getDamage();
                }
                return 0;
            }
            case "setDurability" -> {
                if (meta instanceof Damageable dmg && !args.isEmpty() && args.get(0) instanceof Number n) {
                    dmg.setDamage(n.intValue());
                    itemStack.setItemMeta(dmg);
                }
                return null;
            }
            case "getMaxDurability" -> {
                return (int) itemStack.getType().getMaxDurability();
            }
            case "getEnchantments" -> {
                Map<String, Integer> result = new java.util.HashMap<>();
                for (Map.Entry<Enchantment, Integer> e : itemStack.getEnchantments().entrySet()) {
                    result.put(e.getKey().getKey().getKey(), e.getValue());
                }
                return result;
            }
            case "addEnchantment" -> {
                if (args.size() >= 2) {
                    String enchName = args.get(0) instanceof EnumValue ev ? ev.name : String.valueOf(args.get(0));
                    int level = ((Number) args.get(1)).intValue();
                    Registry<Enchantment> enchReg = RegistryAccess.registryAccess().getRegistry(RegistryKey.ENCHANTMENT);
                    Enchantment ench = enchReg.get(NamespacedKey.minecraft(enchName.toLowerCase()));
                    if (ench != null) {
                        meta.addEnchant(ench, level, true);
                        itemStack.setItemMeta(meta);
                    }
                }
                return null;
            }
            case "removeEnchantment" -> {
                if (!args.isEmpty()) {
                    String enchName = args.get(0) instanceof EnumValue ev ? ev.name : String.valueOf(args.get(0));
                    Registry<Enchantment> enchReg = RegistryAccess.registryAccess().getRegistry(RegistryKey.ENCHANTMENT);
                    Enchantment ench = enchReg.get(NamespacedKey.minecraft(enchName.toLowerCase()));
                    if (ench != null) itemStack.removeEnchantment(ench);
                }
                return null;
            }
            case "getItemFlags" -> {
                if (meta != null) {
                    var itemFlags = meta.getItemFlags();
                    List<String> flags = new ArrayList<>(itemFlags.size());
                    for (ItemFlag f : itemFlags) {
                        flags.add(f.name());
                    }
                    return flags;
                }
                return List.of();
            }
            case "addItemFlags" -> {
                if (meta != null && !args.isEmpty()) {
                    for (Object arg : args) {
                        String flagName = arg instanceof EnumValue ev ? ev.name : String.valueOf(arg);
                        meta.addItemFlags(ItemFlag.valueOf(flagName.toUpperCase()));
                    }
                    itemStack.setItemMeta(meta);
                }
                return null;
            }
            case "removeItemFlags" -> {
                if (meta != null && !args.isEmpty()) {
                    for (Object arg : args) {
                        String flagName = arg instanceof EnumValue ev ? ev.name : String.valueOf(arg);
                        meta.removeItemFlags(ItemFlag.valueOf(flagName.toUpperCase()));
                    }
                    itemStack.setItemMeta(meta);
                }
                return null;
            }
            case "isUnbreakable" -> {
                return meta != null && meta.isUnbreakable();
            }
            case "setUnbreakable" -> {
                if (meta != null && !args.isEmpty()) {
                    meta.setUnbreakable(Boolean.TRUE.equals(args.get(0)));
                    itemStack.setItemMeta(meta);
                }
                return null;
            }
        }
        return UNHANDLED;
    }

    private Object invokeServerMethod(org.bukkit.Server server, String method, List<Object> args) {
        if ("getBanEntry".equals(method)) {
            if (args.size() != 2) {
                throw new IllegalArgumentException("getBanEntry expects a target and ban type");
            }
            String target = banTarget(args.get(0));
            String type = banListType(args.get(1));
            org.bukkit.BanEntry<?> entry;
            if ("PROFILE".equals(type)) {
                entry = server.getBanList(io.papermc.paper.ban.BanListType.PROFILE)
                        .getBanEntry(profileBanTarget(server, target));
            } else {
                entry = server.getBanList(io.papermc.paper.ban.BanListType.IP)
                        .getBanEntry(parseIpBanTarget(target));
            }
            return entry == null ? null : serializeBanEntry(entry);
        }
        if ("getBanEntries".equals(method)) {
            if (args.size() != 1) {
                throw new IllegalArgumentException("getBanEntries expects a ban type");
            }
            List<Map<String, Object>> entries = new ArrayList<>();
            if ("PROFILE".equals(banListType(args.get(0)))) {
                for (Object value : server.getBanList(io.papermc.paper.ban.BanListType.PROFILE).getEntries()) {
                    if (value instanceof org.bukkit.BanEntry<?> entry) {
                        entries.add(serializeBanEntry(entry));
                    }
                }
            } else {
                for (Object value : server.getBanList(io.papermc.paper.ban.BanListType.IP).getEntries()) {
                    if (value instanceof org.bukkit.BanEntry<?> entry) {
                        entries.add(serializeBanEntry(entry));
                    }
                }
            }
            return entries;
        }
        if ("addBan".equals(method)) {
            if (args.size() != 5) {
                throw new IllegalArgumentException("addBan expects a target, reason, expiry, source, and ban type");
            }
            String target = banTarget(args.get(0));
            if (!(args.get(1) instanceof String reason) || !(args.get(3) instanceof String source)) {
                throw new IllegalArgumentException("Ban reason and source must be strings");
            }
            java.util.Date expiration = null;
            if (args.get(2) != null) {
                if (!(args.get(2) instanceof Number timestamp)) {
                    throw new IllegalArgumentException("Ban expiry must be a Unix timestamp in milliseconds or None");
                }
                expiration = new java.util.Date(timestamp.longValue());
            }
            org.bukkit.BanEntry<?> entry;
            if ("PROFILE".equals(banListType(args.get(4)))) {
                entry = server.getBanList(io.papermc.paper.ban.BanListType.PROFILE)
                        .addBan(profileBanTarget(server, target), reason, expiration, source);
            } else {
                entry = server.getBanList(io.papermc.paper.ban.BanListType.IP)
                        .addBan(parseIpBanTarget(target), reason, expiration, source);
            }
            return serializeBanEntry(entry);
        }
        if ("isBanned".equals(method)) {
            if (args.size() != 2) {
                throw new IllegalArgumentException("isBanned expects a target and ban type");
            }
            String target = banTarget(args.get(0));
            if ("PROFILE".equals(banListType(args.get(1)))) {
                return server.getBanList(io.papermc.paper.ban.BanListType.PROFILE)
                        .isBanned(profileBanTarget(server, target));
            }
            return server.getBanList(io.papermc.paper.ban.BanListType.IP).isBanned(parseIpBanTarget(target));
        }
        if ("pardon".equals(method)) {
            if (args.size() != 2) {
                throw new IllegalArgumentException("pardon expects a target and ban type");
            }
            String target = banTarget(args.get(0));
            if ("PROFILE".equals(banListType(args.get(1)))) {
                server.getBanList(io.papermc.paper.ban.BanListType.PROFILE)
                        .pardon(profileBanTarget(server, target));
            } else {
                server.getBanList(io.papermc.paper.ban.BanListType.IP).pardon(parseIpBanTarget(target));
            }
            return null;
        }
        if ("hasWhitelist".equals(method)) {
            return server.hasWhitelist();
        }
        if ("getWhitelistedPlayers".equals(method)) {
            return new ArrayList<>(server.getWhitelistedPlayers());
        }
        if ("setWhitelist".equals(method)) {
            if (args.size() != 1 || !(args.get(0) instanceof Boolean enabled)) {
                throw new IllegalArgumentException("setWhitelist expects a boolean");
            }
            server.setWhitelist(enabled);
            return null;
        }
        if ("execute".equals(method) && !args.isEmpty()) {
            String commandLine = String.valueOf(args.get(0));
            if (commandLine.startsWith("/")) {
                commandLine = commandLine.substring(1);
            }
            return server.dispatchCommand(Bukkit.getConsoleSender(), commandLine);
        }
        if ("broadcastMessage".equals(method) && !args.isEmpty()) {
            return server.broadcastMessage(String.valueOf(args.get(0)));
        }
        // Recipe methods
        if ("addShapedRecipe".equals(method) && args.size() >= 4) {
            return addShapedRecipe(args);
        }
        if ("addShapelessRecipe".equals(method) && args.size() >= 3) {
            return addShapelessRecipe(args);
        }
        if ("addFurnaceRecipe".equals(method) && args.size() >= 3) {
            return addFurnaceRecipe(args);
        }
        if ("removeRecipe".equals(method) && args.size() >= 1) {
            String key = String.valueOf(args.get(0));
            return Bukkit.removeRecipe(new NamespacedKey(plugin, key));
        }
        if ("getAllEnchantments".equals(method)) {
            List<String> names = new ArrayList<>(40);
            Registry<org.bukkit.enchantments.Enchantment> enchReg = RegistryAccess.registryAccess().getRegistry(RegistryKey.ENCHANTMENT);
            for (org.bukkit.enchantments.Enchantment ench : enchReg) {
                names.add(ench.getKey().getKey().toUpperCase());
            }
            return names;
        }
        if ("getEnchantmentsForItem".equals(method) && args.size() >= 1) {
            String materialName = String.valueOf(args.get(0)).toUpperCase();
            Material mat = Material.valueOf(materialName);
            ItemStack testItem = new ItemStack(mat);
            List<String> names = new ArrayList<>(16);
            Registry<org.bukkit.enchantments.Enchantment> enchReg2 = RegistryAccess.registryAccess().getRegistry(RegistryKey.ENCHANTMENT);
            for (org.bukkit.enchantments.Enchantment ench : enchReg2) {
                if (ench.canEnchantItem(testItem)) {
                    names.add(ench.getKey().getKey().toUpperCase());
                }
            }
            return names;
        }
        // StructureManager
        if ("saveStructure".equals(method) && args.size() >= 5) {
            String structName = String.valueOf(args.get(0));
            NamespacedKey key = new NamespacedKey(plugin, structName);
            org.bukkit.structure.StructureManager mgr = Bukkit.getStructureManager();
            org.bukkit.structure.Structure structure = mgr.createStructure();
            World w = Bukkit.getWorld(String.valueOf(args.get(1)));
            if (w == null) return null;
            int x1 = ((Number) args.get(2)).intValue();
            int y1 = ((Number) args.get(3)).intValue();
            int z1 = ((Number) args.get(4)).intValue();
            int x2 = args.size() > 7 ? ((Number) args.get(5)).intValue() : x1;
            int y2 = args.size() > 7 ? ((Number) args.get(6)).intValue() : y1;
            int z2 = args.size() > 7 ? ((Number) args.get(7)).intValue() : z1;
            org.bukkit.util.BlockVector size = new org.bukkit.util.BlockVector(
                Math.abs(x2 - x1) + 1, Math.abs(y2 - y1) + 1, Math.abs(z2 - z1) + 1);
            structure.fill(new Location(w, Math.min(x1, x2), Math.min(y1, y2), Math.min(z1, z2)), size, true);
            try {
                mgr.saveStructure(key, structure);
            } catch (Exception e) {
                return "Error: " + e.getMessage();
            }
            return structName;
        }
        if ("loadStructure".equals(method) && args.size() >= 5) {
            String structName = String.valueOf(args.get(0));
            NamespacedKey key = new NamespacedKey(plugin, structName);
            org.bukkit.structure.StructureManager mgr = Bukkit.getStructureManager();
            org.bukkit.structure.Structure structure;
            try {
                structure = mgr.loadStructure(key);
            } catch (Exception e) {
                return "Error: " + e.getMessage();
            }
            if (structure == null) return "Error: Structure not found";
            World w = Bukkit.getWorld(String.valueOf(args.get(1)));
            if (w == null) return "Error: World not found";
            Location loc = new Location(w,
                ((Number) args.get(2)).doubleValue(),
                ((Number) args.get(3)).doubleValue(),
                ((Number) args.get(4)).doubleValue());
            boolean includeEntities = args.size() > 5 && Boolean.TRUE.equals(args.get(5));
            structure.place(loc, includeEntities, org.bukkit.block.structure.StructureRotation.NONE,
                org.bukkit.block.structure.Mirror.NONE, 0, 1.0f, new java.util.Random());
            return structName;
        }
        if ("deleteStructure".equals(method) && !args.isEmpty()) {
            String structName = String.valueOf(args.get(0));
            NamespacedKey key = new NamespacedKey(plugin, structName);
            try {
                Bukkit.getStructureManager().deleteStructure(key);
            } catch (Exception e) {
                return "Error: " + e.getMessage();
            }
            return true;
        }
        if ("listStructures".equals(method)) {
            Map<NamespacedKey, org.bukkit.structure.Structure> all = Bukkit.getStructureManager().getStructures();
            List<String> names = new ArrayList<>(all.size());
            for (NamespacedKey k : all.keySet()) {
                names.add(k.getKey());
            }
            return names;
        }
        // WorldCreator
        if ("createWorld".equals(method) && !args.isEmpty()) {
            Object options = args.get(0);
            Map<?, ?> opts;
            if (options instanceof JsonObject jsonObject) {
                opts = serializer.deserializeArgsObject(jsonObject);
            } else if (options instanceof Map<?, ?> optionsMap) {
                opts = optionsMap;
            } else if (options instanceof String name) {
                opts = Map.of("name", name);
            } else {
                throw new IllegalArgumentException("createWorld requires a name or settings mapping");
            }
            if (!(opts.get("name") instanceof String worldName) || worldName.isBlank()) {
                throw new IllegalArgumentException("createWorld requires a non-empty world name");
            }
            org.bukkit.WorldCreator creator = new org.bukkit.WorldCreator(worldName);
            if (opts.containsKey("environment")) {
                creator.environment(World.Environment.valueOf(String.valueOf(opts.get("environment")).toUpperCase()));
            }
            if (opts.containsKey("type")) {
                creator.type(org.bukkit.WorldType.valueOf(String.valueOf(opts.get("type")).toUpperCase()));
            }
            if (opts.containsKey("seed")) {
                creator.seed(((Number) opts.get("seed")).longValue());
            }
            if (opts.containsKey("generate_structures")) {
                creator.generateStructures(Boolean.TRUE.equals(opts.get("generate_structures")));
            }
            World w = creator.createWorld();
            return w;
        }
        if ("deleteWorld".equals(method) && !args.isEmpty()) {
            String worldName = String.valueOf(args.get(0));
            World w = Bukkit.getWorld(worldName);
            if (w != null) {
                return Bukkit.unloadWorld(w, false);
            }
            return false;
        }
        if ("getWorlds".equals(method)) {
            return new ArrayList<>(Bukkit.getWorlds());
        }
        return UNHANDLED;
    }

    private static String banListType(Object value) {
        if (!(value instanceof String text)) {
            throw new IllegalArgumentException("Ban type must be PROFILE or IP");
        }
        return switch (text.toUpperCase(java.util.Locale.ROOT)) {
            case "PROFILE", "IP" -> text.toUpperCase(java.util.Locale.ROOT);
            default -> throw new IllegalArgumentException("Ban type must be PROFILE or IP");
        };
    }

    private static String banTarget(Object value) {
        if (!(value instanceof String target) || target.isBlank()) {
            throw new IllegalArgumentException("Ban target must be a non-empty string");
        }
        return target;
    }

    private static com.destroystokyo.paper.profile.PlayerProfile profileBanTarget(
            org.bukkit.Server server, String target) {
        try {
            return server.createProfile(java.util.UUID.fromString(target));
        } catch (IllegalArgumentException ex) {
            throw new IllegalArgumentException("Profile ban target must be a UUID", ex);
        }
    }

    private static java.net.InetAddress parseIpBanTarget(String target) {
        try {
            if (target.contains(":") && target.matches("[0-9a-fA-F:.]+")) {
                return java.net.InetAddress.getByName(target);
            }
            String[] octets = target.split("\\.", -1);
            if (octets.length != 4) {
                throw new IllegalArgumentException("IP ban target must be an IPv4 or IPv6 address");
            }
            byte[] address = new byte[4];
            for (int i = 0; i < octets.length; i++) {
                if (!octets[i].matches("[0-9]{1,3}")) {
                    throw new IllegalArgumentException("IP ban target must be an IPv4 or IPv6 address");
                }
                int octet = Integer.parseInt(octets[i]);
                if (octet > 255) {
                    throw new IllegalArgumentException("IP ban target must be an IPv4 or IPv6 address");
                }
                address[i] = (byte) octet;
            }
            return java.net.InetAddress.getByAddress(address);
        } catch (java.net.UnknownHostException ex) {
            throw new IllegalArgumentException("Invalid IP ban target: " + target, ex);
        }
    }

    @SuppressWarnings("deprecation")
    private static Map<String, Object> serializeBanEntry(org.bukkit.BanEntry<?> entry) {
        Map<String, Object> data = new java.util.LinkedHashMap<>();
        String target = entry.getTarget();
        Object banTarget = entry.getBanTarget();
        if (banTarget instanceof com.destroystokyo.paper.profile.PlayerProfile profile) {
            java.util.UUID uuid = profile.getId();
            if (uuid != null) {
                target = uuid.toString();
            } else if (profile.getName() != null) {
                target = profile.getName();
            }
        } else if (banTarget instanceof java.net.InetAddress address) {
            // RFC 5952 form, matching how Python writes IPv6 addresses.
            target = com.google.common.net.InetAddresses.toAddrString(address);
        }
        data.put("target", target);
        data.put("created_at", entry.getCreated() == null ? null : entry.getCreated().getTime());
        data.put("expires_at", entry.getExpiration() == null ? null : entry.getExpiration().getTime());
        data.put("source", entry.getSource());
        data.put("reason", entry.getReason());
        return data;
    }

    @SuppressWarnings("unchecked")
    private Object addShapedRecipe(List<Object> args) {
        String key = String.valueOf(args.get(0));
        String resultMaterial = String.valueOf(args.get(1));
        int resultAmount = args.size() > 4 ? ((Number) args.get(4)).intValue() : 1;
        List<String> shape = (List<String>) args.get(2);
        Map<String, Object> ingredients = (Map<String, Object>) args.get(3);

        ItemStack result = new ItemStack(Material.valueOf(resultMaterial.toUpperCase()), resultAmount);
        NamespacedKey recipeKey = new NamespacedKey(plugin, key);
        ShapedRecipe recipe = new ShapedRecipe(recipeKey, result);
        recipe.shape(shape.toArray(new String[0]));

        for (Map.Entry<String, Object> entry : ingredients.entrySet()) {
            char c = entry.getKey().charAt(0);
            Material mat = Material.valueOf(String.valueOf(entry.getValue()).toUpperCase());
            recipe.setIngredient(c, mat);
        }

        Bukkit.addRecipe(recipe);
        return key;
    }

    @SuppressWarnings("unchecked")
    private Object addShapelessRecipe(List<Object> args) {
        String key = String.valueOf(args.get(0));
        String resultMaterial = String.valueOf(args.get(1));
        int resultAmount = args.size() > 3 ? ((Number) args.get(3)).intValue() : 1;
        List<String> ingredients = (List<String>) args.get(2);

        ItemStack result = new ItemStack(Material.valueOf(resultMaterial.toUpperCase()), resultAmount);
        NamespacedKey recipeKey = new NamespacedKey(plugin, key);
        ShapelessRecipe recipe = new ShapelessRecipe(recipeKey, result);

        for (String mat : ingredients) {
            recipe.addIngredient(Material.valueOf(mat.toUpperCase()));
        }

        Bukkit.addRecipe(recipe);
        return key;
    }

    private Object addFurnaceRecipe(List<Object> args) {
        String key = String.valueOf(args.get(0));
        String inputMaterial = String.valueOf(args.get(1));
        String resultMaterial = String.valueOf(args.get(2));
        int resultAmount = args.size() > 5 ? ((Number) args.get(5)).intValue() : 1;
        float experience = args.size() > 3 ? ((Number) args.get(3)).floatValue() : 0f;
        int cookTime = args.size() > 4 ? ((Number) args.get(4)).intValue() : 200;

        ItemStack result = new ItemStack(Material.valueOf(resultMaterial.toUpperCase()), resultAmount);
        NamespacedKey recipeKey = new NamespacedKey(plugin, key);
        FurnaceRecipe recipe = new FurnaceRecipe(recipeKey, result, Material.valueOf(inputMaterial.toUpperCase()), experience, cookTime);

        Bukkit.addRecipe(recipe);
        return key;
    }

    private Object invokeDisplayMethod(Object target, String method, List<Object> args) {
        if (target instanceof TextDisplay textDisplay && "text".equals(method) && args.size() == 1) {
            if (args.get(0) instanceof String str) {
                textDisplay.text(str.contains("<")
                        ? MiniMessage.miniMessage().deserialize(str)
                        : Component.text(str));
                return null;
            }
        }
        if (target instanceof Display display && "setTransform".equals(method) && args.size() == 6) {
            float tx = args.get(0) instanceof Number n ? n.floatValue() : 0f;
            float ty = args.get(1) instanceof Number n ? n.floatValue() : 0f;
            float tz = args.get(2) instanceof Number n ? n.floatValue() : 0f;
            float sx = args.get(3) instanceof Number n ? n.floatValue() : 1f;
            float sy = args.get(4) instanceof Number n ? n.floatValue() : 1f;
            float sz = args.get(5) instanceof Number n ? n.floatValue() : 1f;
            Quaternionf identity = new Quaternionf(0, 0, 0, 1);
            display.setTransformation(new Transformation(
                    new Vector3f(tx, ty, tz), identity, new Vector3f(sx, sy, sz), new Quaternionf(identity)));
            return null;
        }
        if (target instanceof TextDisplay textDisplay && "setBackgroundColor".equals(method) && args.size() == 1) {
            if (args.get(0) instanceof Number number) {
                int argb = number.intValue();
                textDisplay.setBackgroundColor(Color.fromARGB(
                        (argb >> 24) & 0xFF, (argb >> 16) & 0xFF, (argb >> 8) & 0xFF, argb & 0xFF));
                return null;
            }
        }
        return UNHANDLED;
    }

    // Cache getMethods() per class to avoid repeated reflection
    private static final ConcurrentHashMap<Class<?>, Method[]> reflectiveMethodsCache = new ConcurrentHashMap<>();

    private Object invokeReflective(Object target, String method, List<Object> args) throws Exception {
        // Try exact name first, then snake_case → camelCase variants (get prefix, is prefix, plain)
        String[] candidates = methodNameCandidates(method);
        Method[] methods = reflectiveMethodsCache.computeIfAbsent(target.getClass(), Class::getMethods);
        for (String name : candidates) {
            for (Method candidate : methods) {
                if (!candidate.getName().equals(name)) {
                    continue;
                }
                int paramCount = candidate.getParameterCount();
                boolean isVarArgs = candidate.isVarArgs();
                // Match exact count, or varargs where args cover all fixed params
                if (!isVarArgs && paramCount != args.size()) {
                    continue;
                }
                if (isVarArgs && args.size() < paramCount - 1) {
                    continue;
                }
                // For varargs with fewer args than params, pad with empty varargs array
                List<Object> effectiveArgs = args;
                if (isVarArgs && args.size() < paramCount) {
                    effectiveArgs = new java.util.ArrayList<>(args);
                    Class<?> componentType = candidate.getParameterTypes()[paramCount - 1].getComponentType();
                    effectiveArgs.add(java.lang.reflect.Array.newInstance(componentType, 0));
                }
                Object[] converted = serializer.convertArgs(candidate.getParameterTypes(), effectiveArgs);
                if (converted != null) {
                    try {
                        // CraftBukkit impls (CraftTeam, CraftObjective, ...) are often
                        // package-private, so invoking their public methods requires
                        // setAccessible(true) from another package.
                        try { candidate.setAccessible(true); } catch (Throwable ignored) {}
                        return candidate.invoke(target, converted);
                    } catch (InvocationTargetException ex) {
                        Throwable cause = ex.getCause();
                        if (cause instanceof Exception exception) {
                            throw exception;
                        }
                        throw ex;
                    }
                }
            }
        }
        // Build diagnostic log for why reflective dispatch failed
        try {
            StringBuilder sb = new StringBuilder();
            sb.append("Method not found: ").append(method).append(" on ").append(target.getClass().getName()).append(".\n");
            sb.append("Available methods with same name:\n");
            int found = 0;
            for (Method m : methods) {
                if (!m.getName().equals(method)) continue;
                found++;
                sb.append(" - ").append(m.toString()).append("\n");
            }
            if (found == 0) {
                sb.append(" (no methods with exact name found)\n");
            }
            sb.append("Provided args (count=").append(args.size()).append("): ");
            for (Object a : args) {
                sb.append(a == null ? "null" : a.getClass().getName()).append(", ");
            }
            plugin.getLogger().warning(sb.toString());
        } catch (Throwable t) {
            plugin.getLogger().warning("Method not found: " + method + " on " + target.getClass().getName());
        }

        throw new NoSuchMethodException("Method not found: " + method + " on " + target.getClass().getName());
    }

    /**
     * Build candidate Java method names from a Python-style name.
     * e.g. "new_slot" → ["new_slot", "getNewSlot", "isNewSlot", "newSlot"]
     */
    private static String[] methodNameCandidates(String pythonName) {
        if (!pythonName.contains("_")) {
            return new String[] { pythonName };
        }
        String camel = snakeToCamel(pythonName);
        String pascal = Character.toUpperCase(camel.charAt(0)) + camel.substring(1);
        return new String[] { pythonName, "get" + pascal, "is" + pascal, camel };
    }

    private static String snakeToCamel(String snake) {
        StringBuilder sb = new StringBuilder();
        boolean upper = false;
        for (int i = 0; i < snake.length(); i++) {
            char c = snake.charAt(i);
            if (c == '_') {
                upper = true;
            } else {
                sb.append(upper ? Character.toUpperCase(c) : c);
                upper = false;
            }
        }
        return sb.toString();
    }

    private Object resolveTarget(String targetName, JsonObject argsObj) throws Exception {
        return switch (targetName) {
            case "server" -> Bukkit.getServer();
            case "chat" -> chatFacade;
            case "raycast" -> raycastFacade;
            case "permissions" -> permissionsFacade;
            case "metrics" -> metricsFacade;
            case "ref" -> refFacade;
            case "reflect" -> reflectFacade;
            case "commands" -> commandsFacade;
            case "datapack" -> datapackFacade;
            case "region" -> regionFacade;
            case "particle", "particles" -> particleFacade;
            case "client_mod" -> clientModFacade;
            default -> throw new IllegalArgumentException("Unknown target: " + targetName);
        };
    }

    private Sound resolveSound(Object arg) {
        if (arg instanceof Sound sound) {
            return sound;
        }
        String name = null;

        if (arg instanceof EnumValue enumValue) {
            name = enumValue.name;

        } else if (arg instanceof String text) {
            name = text;
        }

        if (name != null) {
            String keyText = name.toLowerCase();
            NamespacedKey key = keyText.contains(":")
                    ? NamespacedKey.fromString(keyText)
                    : NamespacedKey.minecraft(keyText);

            if (key != null) {
                try {
                    for (Field field : Registry.class.getFields()) {
                        if (!Registry.class.isAssignableFrom(field.getType())) {
                            continue;
                        }

                        String fieldName = field.getName().toLowerCase();

                        if (!fieldName.contains("sound")) {
                            continue;
                        }

                        Object registryObj = field.get(null);

                        if (registryObj instanceof Registry<?> registry) {
                            Object value = registry.get(key);
                            if (value instanceof Sound sound) {
                                return sound;
                            }
                        }
                    }
                } catch (Exception e) {
                    // Sound registry lookup may fail depending on server version
                    plugin.getLogger().fine("Sound registry lookup failed for '" + name + "': " + e.getMessage());
                }
            }

            String enumName = name.toUpperCase().replace(':', '_').replace('.', '_');
            enumName = enumName.replaceAll("[^A-Z0-9_]+", "_");

            try {
                Method valueOf = Sound.class.getMethod("valueOf", String.class);
                Object soundObj = valueOf.invoke(null, enumName);
                if (soundObj instanceof Sound sound) {
                    return sound;
                }
            } catch (Exception e) {
                // Sound.valueOf not available or name doesn't match
                plugin.getLogger().fine("Sound.valueOf failed for '" + enumName + "': " + e.getMessage());
            }
        }
        return null;
    }

    private String getTabListHeader(Player player) {
        return getTabListValue(player, true);
    }

    private String getTabListFooter(Player player) {
        return getTabListValue(player, false);
    }

    private String getTabListValue(Player player, boolean header) {
        Object value = null;
        String[] methodNames = header
                ? new String[] { "getPlayerListHeader", "playerListHeader" }
                : new String[] { "getPlayerListFooter", "playerListFooter" };

        for (String name : methodNames) {
            try {
                Method method = player.getClass().getMethod(name);
                value = method.invoke(player);
                break;
            } catch (Exception e) {
                // API variant not available; try next method name
            }
        }

        if (value instanceof Component component) {
            return PlainTextComponentSerializer.plainText().serialize(component);
        }
        return value != null ? value.toString() : "";
    }

    private void setTabListHeader(Player player, String header) {
        if (tryTabListSetter(player, header, null, true)) {
            return;
        }
        Component headerComponent = Component.text(header == null ? "" : header);
        tryTabListSetter(player, headerComponent, null, true);
    }

    private void setTabListFooter(Player player, String footer) {
        if (tryTabListSetter(player, footer, null, false)) {
            return;
        }
        Component footerComponent = Component.text(footer == null ? "" : footer);
        tryTabListSetter(player, footerComponent, null, false);
    }

    private void setTabListHeaderFooter(Player player, String header, String footer) {
        String headerText = header == null ? "" : header;
        String footerText = footer == null ? "" : footer;

        if (tryTabListSetter(player, headerText, footerText, null)) {
            return;
        }

        Component headerComponent = Component.text(headerText);
        Component footerComponent = Component.text(footerText);

        if (tryTabListSetter(player, headerComponent, footerComponent, null)) {
            return;
        }

        setTabListHeader(player, headerText);
        setTabListFooter(player, footerText);
    }

    private boolean tryTabListSetter(Player player, Object header, Object footer, Boolean headerOnly) {
        List<String> methods = new ArrayList<>(3);

        if (headerOnly == null) {
            methods.add("setPlayerListHeaderFooter");
            methods.add("sendPlayerListHeaderFooter");
            methods.add("sendPlayerListHeaderAndFooter");
        } else if (headerOnly) {
            methods.add("setPlayerListHeader");
            methods.add("sendPlayerListHeader");
        } else {
            methods.add("setPlayerListFooter");
            methods.add("sendPlayerListFooter");
        }

        Class<?> headerType = header instanceof Component ? Component.class : String.class;
        Class<?> footerType = footer instanceof Component ? Component.class : String.class;

        for (String name : methods) {
            try {
                if (headerOnly == null) {
                    Method method = player.getClass().getMethod(name, headerType, footerType);
                    method.invoke(player, header, footer);
                    return true;
                }

                Method method = player.getClass().getMethod(name, headerType);
                method.invoke(player, header);
                return true;

            } catch (Exception e) {
                // Try next API method variant
            }
        }
        return false;
    }

    /** Serializes a value using the bridge serializer. */
    public JsonElement serialize(Object value) {
        return serializer.serialize(value);
    }

    public Object resolveRef(String refType, String refId) {
        return serializer.resolveRef(refType, refId);
    }

    public Object[] convertArgs(Class<?>[] parameterTypes, List<Object> args) {
        return serializer.convertArgs(parameterTypes, args);
    }

    public Object convertArg(Class<?> parameterType, Object arg) {
        return serializer.convertArg(parameterType, arg);
    }

    public Map<String, Object> deserializeArgsObject(JsonObject argsObj) {
        return serializer.deserializeArgsObject(argsObj);
    }

    public Object getField(Object target, String field) throws Exception {
        return serializer.getField(target, field);
    }

    public void setField(Object target, String field, Object value) throws Exception {
        serializer.setField(target, field, value);
    }

    public void sendEvent(String eventName, JsonObject payload) {
        if (eventDispatcher == null) {
            return;
        }
        eventDispatcher.sendEvent(eventName, payload);
    }

    /** Request a status response from script handlers and wait, off the main thread. */
    public JsonObject requestStatusEvent(JsonObject payload, long timeoutMs) {
        int eventId = plugin.nextEventId();
        payload.addProperty("id", eventId);
        com.pyjavabridge.event.PendingEvent pending = new com.pyjavabridge.event.PendingEvent();
        pending.id = eventId;
        pendingEvents.put(eventId, pending);
        eventDispatcher.sendEvent("client_mod_status_request", payload);
        try {
            pending.latch.await(Math.max(1L, timeoutMs), java.util.concurrent.TimeUnit.MILLISECONDS);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
        } finally {
            pendingEvents.remove(eventId);
        }
        return pending.statusOverride;
    }

    public void sendEventNonBlocking(String eventName, JsonObject payload) {
        if (eventDispatcher == null) {
            return;
        }
        eventDispatcher.sendEvent(eventName, payload);
    }

    public void sendEvent(Event event, String eventName) {
        sendEvent(event, eventName, null);
    }

    public void sendEvent(Event event, String eventName, Long syncTimeoutOverrideMs) {
        // Determine if any local subscriptions for this event declared
        // non-blocking semantics. If the scripts explicitly subscribed
        // with non_blocking=true for all matching keys, treat this as
        // fire-and-forget (do not wait for completion).
        Boolean nonBlockingOverride = null;
        java.util.List<String> matching = new java.util.ArrayList<>();
        for (String key : subscriptions.keySet()) {
            if (key.equalsIgnoreCase(eventName) || key.startsWith(eventName + "#")) {
                matching.add(key);
            }
        }
        for (String key : scriptOnlySubscriptions) {
            if (key.equalsIgnoreCase(eventName) || key.startsWith(eventName + "#")) {
                matching.add(key);
            }
        }
        if (!matching.isEmpty()) {
            boolean allNonBlocking = true;
            for (String k : matching) {
                if (!subscriptionNonBlocking.getOrDefault(k, false)) {
                    allNonBlocking = false;
                    break;
                }
            }
            nonBlockingOverride = allNonBlocking;
        }

        eventDispatcher.sendEvent(event, eventName, nonBlockingOverride, syncTimeoutOverrideMs);
    }

    public Entity spawnEntityWithOptions(World world, Object locationObj, Object typeObj,
            Map<String, Object> options) throws Exception {
        return entitySpawner.spawnEntityWithOptions(world, locationObj, typeObj, options);
    }

    public List<Entity> spawnImagePixels(World world, Object locationObj, Object pixelsObj) throws Exception {
        return entitySpawner.spawnImagePixels(world, locationObj, pixelsObj);
    }

    // ─── msgpack ↔ JsonObject conversion helpers ───

    private JsonObject msgpackToJsonObject(byte[] data) throws IOException {
        try (MessageUnpacker unpacker = MessagePack.newDefaultUnpacker(data)) {
            return (JsonObject) unpackValue(unpacker);
        }
    }

    private JsonElement unpackValue(MessageUnpacker unpacker) throws IOException {
        MessageFormat fmt = unpacker.getNextFormat();
        switch (fmt.getValueType()) {
            case NIL -> { unpacker.unpackNil(); return com.google.gson.JsonNull.INSTANCE; }
            case BOOLEAN -> { return new com.google.gson.JsonPrimitive(unpacker.unpackBoolean()); }
            case INTEGER -> {
                // Try long first, works for all integer sizes
                long v = unpacker.unpackLong();
                if (v == (int) v) return new com.google.gson.JsonPrimitive((int) v);
                return new com.google.gson.JsonPrimitive(v);
            }
            case FLOAT -> { return new com.google.gson.JsonPrimitive(unpacker.unpackDouble()); }
            case STRING -> { return new com.google.gson.JsonPrimitive(unpacker.unpackString()); }
            case BINARY -> {
                int len = unpacker.unpackBinaryHeader();
                byte[] bin = new byte[len];
                unpacker.readPayload(bin);
                // Treat binary as a UTF-8 string for compatibility
                return new com.google.gson.JsonPrimitive(new String(bin, StandardCharsets.UTF_8));
            }
            case ARRAY -> {
                int size = unpacker.unpackArrayHeader();
                com.google.gson.JsonArray arr = new com.google.gson.JsonArray(size);
                for (int i = 0; i < size; i++) arr.add(unpackValue(unpacker));
                return arr;
            }
            case MAP -> {
                int size = unpacker.unpackMapHeader();
                JsonObject obj = new JsonObject();
                for (int i = 0; i < size; i++) {
                    String key = unpacker.unpackString();
                    obj.add(key, unpackValue(unpacker));
                }
                return obj;
            }
            default -> {
                unpacker.skipValue();
                return com.google.gson.JsonNull.INSTANCE;
            }
        }
    }

    private byte[] jsonObjectToMsgpack(JsonObject obj) throws IOException {
        ArrayBufferOutput out = new ArrayBufferOutput();
        try (MessagePacker packer = MessagePack.newDefaultPacker(out)) {
            packJsonElement(packer, obj);
        }
        return out.toByteArray();
    }

    private void packJsonElement(MessagePacker packer, JsonElement el) throws IOException {
        if (el == null || el.isJsonNull()) {
            packer.packNil();
        } else if (el.isJsonPrimitive()) {
            com.google.gson.JsonPrimitive prim = el.getAsJsonPrimitive();
            if (prim.isBoolean()) {
                packer.packBoolean(prim.getAsBoolean());
            } else if (prim.isNumber()) {
                Number num = prim.getAsNumber();
                // Check if it's an integer type
                double d = num.doubleValue();
                if (d == Math.floor(d) && !Double.isInfinite(d) && d >= Long.MIN_VALUE && d <= Long.MAX_VALUE) {
                    long l = num.longValue();
                    if (l >= Integer.MIN_VALUE && l <= Integer.MAX_VALUE) {
                        packer.packInt((int) l);
                    } else {
                        packer.packLong(l);
                    }
                } else {
                    packer.packDouble(d);
                }
            } else {
                packer.packString(prim.getAsString());
            }
        } else if (el.isJsonArray()) {
            com.google.gson.JsonArray arr = el.getAsJsonArray();
            packer.packArrayHeader(arr.size());
            for (JsonElement child : arr) {
                packJsonElement(packer, child);
            }
        } else if (el.isJsonObject()) {
            JsonObject obj = el.getAsJsonObject();
            packer.packMapHeader(obj.size());
            for (Map.Entry<String, JsonElement> entry : obj.entrySet()) {
                packer.packString(entry.getKey());
                packJsonElement(packer, entry.getValue());
            }
        }
    }

    private byte[] serializePayload(JsonObject obj) {
        if (useMsgpack) {
            try {
                return jsonObjectToMsgpack(obj);
            } catch (IOException e) {
                logError("Msgpack serialization failed, falling back to JSON", e);
            }
        }
        return gson.toJson(obj).getBytes(StandardCharsets.UTF_8);
    }

    private JsonObject deserializePayload(byte[] payload) {
        if (useMsgpack) {
            try {
                return msgpackToJsonObject(payload);
            } catch (IOException e) {
                plugin.getLogger().severe("[" + name + "] Msgpack deserialization failed, trying JSON: " + e.getMessage());
            }
        }
        return JsonParser.parseString(new String(payload, StandardCharsets.UTF_8)).getAsJsonObject();
    }

    /** Sends a JSON message to the Python process over the bridge. */
    public void send(JsonObject response) {
        sendCritical(response);
    }

    private void sendCritical(JsonObject response) {
        BridgeWriter writer = messageWriter;
        if (writer == null || !running) {
            return;
        }
        try {
            byte[] payload = serializePayload(response);
            long waitMs = BridgeWriter.defaultWaitMs(Bukkit.isPrimaryThread());
            writer.submit(payload, waitMs);
            debugSent(response, null);
        } catch (IOException e) {
            logError("Failed to send message", e);
            handleWriterFailure(e);
        }
    }

    private void debugSent(JsonObject response, Long startNano) {
        if (!plugin.isDebugEnabled()) {
            return;
        }
        String type = response.has("type") ? response.get("type").getAsString() : "?";
        if (startNano == null) {
            plugin.broadcastDebug("[PJB] J2P " + name + ": " + type + " " + summarizeMessage(response));
        } else {
            double ms = (System.nanoTime() - startNano) / 1_000_000.0;
            plugin.broadcastDebug(String.format("[PJB] J2P (%.2fms) %s: %s %s",
                    ms, name, type, summarizeMessage(response)));
        }
    }

    /**
     * Write multiple responses under a single queue reservation. More efficient
     * than calling send() in a loop for batch responses.
     */
    private void sendAll(List<JsonObject> responses, long startNano) {
        BridgeWriter writer = messageWriter;
        if (writer == null || !running || responses.isEmpty()) {
            return;
        }
        List<byte[]> payloads = new ArrayList<>(responses.size());
        for (JsonObject response : responses) {
            payloads.add(serializePayload(response));
        }
        try {
            writer.submitAll(payloads, BridgeWriter.defaultWaitMs(Bukkit.isPrimaryThread()));
            if (plugin.isDebugEnabled()) {
                double ms = (System.nanoTime() - startNano) / 1_000_000.0;
                plugin.broadcastDebug(String.format("[PJB] J2P (%.2fms) %s: batch %d responses",
                        ms, name, responses.size()));
            }
        } catch (IOException e) {
            logError("Failed to send batch responses", e);
            handleWriterFailure(e);
        }
    }

    private void sendWithTiming(JsonObject response, long startNano) {
        BridgeWriter writer = messageWriter;
        if (writer == null || !running) {
            return;
        }
        try {
            byte[] payload = serializePayload(response);
            writer.submit(payload, BridgeWriter.defaultWaitMs(Bukkit.isPrimaryThread()));
            debugSent(response, startNano);
        } catch (IOException e) {
            logError("Failed to send message", e);
            handleWriterFailure(e);
        }
    }

    /**
     * Called when the writer cannot accept more data or the pipe fails. Pending
     * event decisions are released and the instance is shut down; Python-side
     * pending futures observe EOF and terminate exceptionally.
     */
    private void handleWriterFailure(Throwable cause) {
        if (shutdownStarted) {
            return;
        }
        logError("Bridge communication failed; shutting down", cause);
        failPendingWork(cause);
        Thread shutdownThread = new Thread(this::shutdown, "PyJavaBridge-WriterFailureShutdown-" + name);
        shutdownThread.setDaemon(true);
        shutdownThread.start();
    }

    private void failPendingWork(Throwable cause) {
        for (PendingEvent pending : pendingEvents.values()) {
            completePendingEvent(pending);
        }
        pendingEvents.clear();
        pendingTabCompletes.clear();
        tabCompleteCache.clear();
    }

    private void sendError(JsonObject message, String error, Exception ex) {
        int id = message.has("id") ? message.get("id").getAsInt() : -1;
        sendError(id, error, ex);
    }

    private void sendError(int id, String error, Throwable ex) {
        sendError(id, error, ex, null);
    }

    private void sendError(int id, String error, Throwable ex, String code) {
        JsonObject response = new JsonObject();
        response.addProperty("type", "error");
        response.addProperty("id", id);
        response.addProperty("message", error);
        if (code != null) {
            response.addProperty("code", code);
        }
        if (ex != null) {
            response.addProperty("details", ex.toString());
            // Auto-detect error code from exception type if not explicitly set
            if (code == null) {
                response.addProperty("code", classifyException(ex));
            }
            // Include Java stack trace
            java.io.StringWriter sw = new java.io.StringWriter();
            ex.printStackTrace(new java.io.PrintWriter(sw));
            response.addProperty("stacktrace", sw.toString());
        }
        send(response);
    }

    private String classifyException(Throwable ex) {
        if (ex instanceof EntityGoneException) return "ENTITY_GONE";
        if (ex instanceof IllegalArgumentException) {
            String msg = ex.getMessage();
            if (msg != null) {
                String lower = msg.toLowerCase();
                if (lower.contains("material")) return "INVALID_MATERIAL";
                if (lower.contains("enum")) return "INVALID_ENUM";
                if (lower.contains("slot")) return "SLOT_OUT_OF_RANGE";
            }
            return "INVALID_ARGUMENT";
        }
        if (ex instanceof NoSuchMethodException || ex instanceof NoSuchMethodError)
            return "METHOD_NOT_FOUND";
        if (ex instanceof ClassNotFoundException || ex instanceof ClassCastException || ex instanceof NoClassDefFoundError)
            return "CLASS_NOT_FOUND";
        if (ex instanceof SecurityException || ex instanceof IllegalAccessException)
            return "ACCESS_DENIED";
        if (ex instanceof NullPointerException) return "NULL_REFERENCE";
        if (ex instanceof java.util.concurrent.TimeoutException) return "TIMEOUT";
        if (ex instanceof java.lang.reflect.InvocationTargetException ite) {
            if (ite.getCause() != null) return classifyException(ite.getCause());
        }
        return null;
    }

    void logError(String message, Throwable ex) {
        String detail = ex != null ? ex.getMessage() : "unknown";
        plugin.getLogger().severe("[" + name + "] " + message + ": " + detail);
        plugin.broadcastErrorToDebugPlayers("[" + name + "] " + message + ": " + detail);
    }

    private void startPythonProcess() {
        List<String> command = new ArrayList<>(4);

        String python = resolvePythonExecutable();

        command.add(python);
        command.add("-u");
        command.add(runtimeDir.resolve("runner.py").toAbsolutePath().toString());
        command.add(scriptPath.toAbsolutePath().toString());

        ProcessBuilder builder = new ProcessBuilder(command);

        builder.directory(scriptsDir.toFile());
        builder.redirectError(ProcessBuilder.Redirect.INHERIT);

        Map<String, String> env = builder.environment();

        env.put("PYJAVABRIDGE_RUNTIME", runtimeDir.toString());
        env.put("PYJAVABRIDGE_SCRIPT", scriptPath.toAbsolutePath().toString());
        env.put("PJB_DATA_DIR", plugin.getDataFolder().toPath().toAbsolutePath().toString());

        boolean isWindows = System.getProperty("os.name", "").toLowerCase().contains("win");

        Path venvDir = scriptsDir.resolve(".venv");
        Path venvBinDir = isWindows ? venvDir.resolve("Scripts") : venvDir.resolve("bin");
        Path venvPython = isWindows ? venvBinDir.resolve("python.exe") : venvBinDir.resolve("python");

        if (Files.exists(venvPython)) {
            env.put("VIRTUAL_ENV", venvDir.toAbsolutePath().toString());
            String existingPath = env.getOrDefault("PATH", "");
            String venvBin = venvBinDir.toAbsolutePath().toString();
            if (!existingPath.startsWith(venvBin)) {
                env.put("PATH", venvBin + File.pathSeparator + existingPath);
            }
        }

        try {
            plugin.getLogger().info("[" + name + "] Launching python: " + String.join(" ", command));
            pythonProcess = builder.start();
        } catch (IOException e) {
            logError("Failed to start python", e);
        }
    }

    private String resolvePythonExecutable() {
        String override = plugin.getPythonExecutableOverride();
        if (override != null && !"auto".equalsIgnoreCase(override)) {
            Path overridePath = Path.of(override);
            if (Files.exists(overridePath)) {
                return overridePath.toAbsolutePath().toString();
            }
            plugin.getLogger().warning("[" + name + "] Configured python-executable not found: " + override + ", falling back to auto-detect");
        }

        boolean isWindows = System.getProperty("os.name", "").toLowerCase().contains("win");

        Path venvDir = scriptsDir.resolve(".venv");
        Path venvPython = isWindows
                ? venvDir.resolve("Scripts").resolve("python.exe")
                : venvDir.resolve("bin").resolve("python");

        if (Files.exists(venvPython)) {
            Path absolute = venvPython.toAbsolutePath();
            if (Files.exists(absolute) && (isWindows || Files.isExecutable(absolute))) {
                return absolute.toString();
            }
        }
        return isWindows ? "python" : "python3";
    }

    private void closeQuietly(AutoCloseable closable) {
        if (closable == null) {
            return;
        }
        try {
            closable.close();
        } catch (Exception e) {
            plugin.getLogger().fine("[" + name + "] Error during close: " + e.getMessage());
        }
    }
}
