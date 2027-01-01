package com.pyjavabridge;

import com.google.gson.Gson;
import com.google.gson.JsonObject;
import com.pyjavabridge.client.ClientModChannelBridge;
import com.pyjavabridge.client.ClientModTcpServer;
import com.pyjavabridge.util.CallableTask;
import com.pyjavabridge.util.DebugManager;
import com.pyjavabridge.util.PlayerUuidResolver;

import org.bukkit.Bukkit;
import org.bukkit.event.EventHandler;
import org.bukkit.event.Listener;
import org.bukkit.event.player.PlayerQuitEvent;
import org.bukkit.command.Command;
import org.bukkit.command.CommandSender;
import org.bukkit.command.ConsoleCommandSender;
import org.bukkit.entity.Player;
import org.bukkit.plugin.java.JavaPlugin;
import org.bukkit.scheduler.BukkitTask;

import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentLinkedQueue;
import java.util.concurrent.atomic.AtomicInteger;

/**
 * Main plugin class for PyJavaBridge.
 * Manages the lifecycle of Python script bridge instances,
 * the main-thread task queue, and plugin-wide configuration.
 */
public class PyJavaBridgePlugin extends JavaPlugin {
    private final ConcurrentLinkedQueue<Runnable> mainThreadQueue = new ConcurrentLinkedQueue<>();
    private final Map<String, BridgeInstance> instances = new ConcurrentHashMap<>();
    private final java.util.Set<String> reloadingScripts = java.util.concurrent.ConcurrentHashMap.newKeySet();
    private final java.util.concurrent.atomic.AtomicBoolean fullReloadInProgress =
            new java.util.concurrent.atomic.AtomicBoolean(false);
    private final DebugManager debugManager = new DebugManager();
    private final PlayerUuidResolver uuidResolver = new PlayerUuidResolver();
    private final Gson gson = new Gson();
    private final java.util.concurrent.ExecutorService bridgeWorkers =
            java.util.concurrent.Executors.newFixedThreadPool(2, runnable -> {
                Thread thread = new Thread(runnable, "PyJavaBridge-Worker");
                thread.setDaemon(true);
                return thread;
            });
    private Thread fileWatcherThread;
    private volatile boolean watchEnabled = false;

    private BukkitTask mainThreadPump;

    private long currentTick = 0L;
    private long lastTickNano = 0L;
    private double lastTickTimeMs = 0.0;
    private volatile boolean serverStartupComplete = false;

    private final AtomicInteger eventCounter = new AtomicInteger(1);
    private ClientModChannelBridge clientModBridge;
    private ClientModTcpServer clientModTcpServer;

    // Config values (loaded from config.yml)
    private int maxMessageSize = 16_777_216;
    private long eventTimeoutMs = 1000L;
    private long syncEventTimeoutMs = 10L;
    private long explosionTimeoutMs = 100L;
    private long syncExplosionTimeoutMs = 10L;
    private String pythonExecutableOverride = "auto";
    private int clientModMaxFrameBytes = 16_777_216;
    private int clientModMaxFramesPerSecond = 200;
    private int clientModMaxBytesPerSecond = 4 * 1024 * 1024;
    private int clientModMaxPendingRequests = 256;
    private boolean clientModTcpEnabled = true;
    private String clientModTcpPort = "auto";
    private String clientModTcpBindAddress = "0.0.0.0";
    private int clientModMaxConnections = 128;
    private long clientModTcpIdleTimeoutMs = 120_000L;
    private String clientStatusIcon = "";
    private String clientStatusMotd = "";
    private List<?> clientStatusMotdLines = List.of();

    /**
     * Test probes are enabled only by an explicit server-side JVM flag.
     * A client-supplied command argument can never enable them.
     */
    private boolean testMode = false;

    @Override
    public void onEnable() {
        debugManager.setLogger(getLogger());
        debugManager.setPlugin(this);
        org.bukkit.command.PluginCommand bridgeCommand = getCommand("bridge");
        if (bridgeCommand == null) {
            getLogger().severe("Command 'bridge' not found in plugin.yml; disabling plugin.");
            getServer().getPluginManager().disablePlugin(this);
            return;
        }
        bridgeCommand.setExecutor(this);
        bridgeCommand.setTabCompleter(this);

        // Load and validate config
        saveDefaultConfig();
        loadPluginConfig();

        // Test mode is a server-side decision only.
        testMode = Boolean.getBoolean("pjb.testMode");
        configureTestCommand();

        Path dataDir = getDataFolder().toPath();
        Path scriptsDir = dataDir.resolve("scripts");
        Path runtimeDir = dataDir.resolve("runtime");

        try {
            Files.createDirectories(scriptsDir);
            Files.createDirectories(runtimeDir);
            Path clientScriptsDir = scriptsDir.resolve("client");
            Files.createDirectories(clientScriptsDir);
            copyDefaultClientScriptTooling(clientScriptsDir);

            copyRuntimeResource("python/runner.py", runtimeDir.resolve("runner.py"));
            copyBridgePackage(scriptsDir);

            getLogger().info("PyJavaBridge runtime initialized at " + runtimeDir);
        } catch (IOException e) {
            getLogger().severe("Failed to initialize runtime: " + e.getMessage());
            return;
        }

        mainThreadPump = Bukkit.getScheduler().runTaskTimer(this, () -> {
            long now = System.nanoTime();

            if (lastTickNano != 0L) {
                lastTickTimeMs = (now - lastTickNano) / 1_000_000.0;
            }

            lastTickNano = now;
            currentTick++;

            drainMainThreadQueue();
        }, 1L, 1L);

        try {
            clientModBridge = new ClientModChannelBridge(this);
            if (clientModTcpEnabled) {
                clientModTcpServer = new ClientModTcpServer(this);
                clientModTcpServer.start(clientModTcpBindAddress, clientModTcpPort);
                Bukkit.getMessenger().registerOutgoingPluginChannel(this, ClientModTcpServer.SESSION_CHANNEL);
                Bukkit.getMessenger().registerIncomingPluginChannel(this, ClientModTcpServer.SESSION_CHANNEL,
                        (channel, player, message) -> {
                            if (ClientModTcpServer.SESSION_CHANNEL.equals(channel)
                                    && message.length == 1 && message[0] == 0
                                    && clientModTcpServer != null) {
                                clientModTcpServer.sendSessionToken(player);
                            }
                        });
                getLogger().info("Client mod transport: tcp (port " + clientModTcpServer.boundPort() + ")");
            } else {
                getLogger().info("Client mod TCP transport disabled");
            }
            Bukkit.getPluginManager().registerEvents(new Listener() {
                @EventHandler
                public void onPlayerQuit(PlayerQuitEvent event) {
                    if (clientModBridge != null) {
                        clientModBridge.onPlayerQuit(event.getPlayer());
                    }
                    if (clientModTcpServer != null) {
                        clientModTcpServer.onPlayerQuit(event.getPlayer());
                    }
                }
            }, this);
        } catch (Exception e) {
            getLogger().severe("Client mod transport could not start: " + e.getMessage());
            if (clientModTcpEnabled) {
                getLogger().severe("Free port " + (Bukkit.getServer().getPort() + 1)
                        + " or set client-mod.tcp.port to an explicit free port. Client mod is disabled; the Python bridge continues.");
            }
            if (clientModTcpServer != null) {
                try { clientModTcpServer.shutdown(); } catch (Exception ignored) {}
                clientModTcpServer = null;
            }
            clientModBridge = null;
        }

        startScripts(scriptsDir, runtimeDir, true);
        Bukkit.getScheduler().runTaskLater(this, () -> {
            serverStartupComplete = true;
            for (BridgeInstance instance : instances.values()) {
                instance.serverStartupCompleted();
            }
        }, 2L);

        // Test-harness only: poll a request directory for data-driven probes.
        // Strictly gated behind a JVM system property so it can never be active
        // in a normal production server.
        if (testMode) {
            startTestRequestPoller();
        }
    }

    /**
     * Removes the test-only command entirely unless test mode is explicitly
     * enabled on the server JVM. plugin.yml booleans are not a security
     * mechanism, so the registration itself is dropped.
     */
    private void configureTestCommand() {
        org.bukkit.command.PluginCommand testCommand = getCommand("pjbtest");
        if (testCommand == null) {
            return;
        }
        if (testMode) {
            testCommand.setExecutor(this);
            getLogger().warning("[TESTMODE] Test probe command /pjbtest is ENABLED (pjb.testMode=true)");
            return;
        }
        try {
            testCommand.unregister(getServer().getCommandMap());
        } catch (Throwable t) {
            getLogger().fine("Could not unregister /pjbtest: " + t.getMessage());
        }
        testCommand.setExecutor((sender, command, label, args) -> {
            sender.sendMessage("\u00a7cThis command is only available in test mode.");
            return true;
        });
        testCommand.setTabCompleter((sender, command, alias, args) -> List.of());
    }

    /** True only when the server was started with {@code -Dpjb.testMode=true}. */
    public boolean isTestMode() {
        return testMode;
    }

    private volatile boolean testPollerRunning = false;

    private void startTestRequestPoller() {
        testPollerRunning = true;
        getLogger().info("[TESTMODE] Request poller enabled");
        Bukkit.getScheduler().runTaskTimer(this, () -> {
            if (!testPollerRunning) {
                return;
            }
            Path reqDir = getDataFolder().toPath().resolve("test-requests");
            if (!Files.isDirectory(reqDir)) {
                return;
            }
            try (var files = Files.list(reqDir)) {
                files.filter(p -> p.getFileName().toString().endsWith(".request"))
                        .filter(p -> Files.isRegularFile(p, java.nio.file.LinkOption.NOFOLLOW_LINKS))
                        .filter(p -> !Files.isSymbolicLink(p))
                        .forEach(this::handleTestRequestFile);
            } catch (IOException ignored) { }
        }, 20L, 5L);
    }

    private void handleTestRequestFile(Path requestPath) {
        java.nio.file.Path reqDir = getDataFolder().toPath().resolve("test-requests");
        Player player = Bukkit.getOnlinePlayers().stream().findFirst().orElse(null);
        String fileName = requestPath.getFileName().toString();
        String requestId = fileName.substring(0, fileName.length() - ".request".length());
        if (!com.pyjavabridge.util.ProbePaths.isValidRequestId(requestId)) {
            getLogger().warning("[TESTMODE] Rejecting probe request with unsafe id");
            try { Files.deleteIfExists(requestPath); } catch (IOException ignored) {}
            return;
        }
        // Atomically claim this request.
        Path claimed = requestPath.resolveSibling(fileName + ".processing");
        try {
            // Only direct children of the fixed request directory may be claimed.
            Path realDir = reqDir.toRealPath();
            if (!requestPath.toRealPath().getParent().equals(realDir)) {
                return;
            }
            Files.move(requestPath, claimed, java.nio.file.StandardCopyOption.REPLACE_EXISTING);
        } catch (IOException e) {
            return;
        }
        try {
            // Status: server-authoritative view of whether a client-mod session
            // is actually registered for an online player (HELLO_ACK received).
            if (requestId.startsWith("status")) {
                boolean online = false;
                boolean available = false;
                int players = 0;
                try {
                    var onlinePlayers = Bukkit.getOnlinePlayers();
                    players = onlinePlayers.size();
                    Player p = onlinePlayers.stream().findFirst().orElse(null);
                    online = p != null;
                    ClientModChannelBridge bridge = getClientModBridge();
                    available = p != null && bridge != null && bridge.isClientAvailable(p);
                } catch (Throwable ignored) {
                }
                writeMatrixResult(requestId, Map.of(
                        "online", online,
                        "available", available,
                        "players", players));
                return;
            }
            // Chat progress: post a coloured status line to online players
            // (used to show live test progress when running with a visible client).
            if (requestId.startsWith("chat")) {
                Path spec;
                try {
                    spec = com.pyjavabridge.util.ProbePaths.resolveFile(reqDir, requestId, ".json");
                } catch (IOException | IllegalArgumentException e) {
                    return;
                }
                if (Files.exists(spec)) {
                    try {
                        JsonObject o = gson.fromJson(Files.readString(spec), JsonObject.class);
                        String msg = o.has("message") ? o.get("message").getAsString() : "";
                        String col = o.has("color") ? o.get("color").getAsString() : "white";
                        org.bukkit.ChatColor color;
                        try { color = org.bukkit.ChatColor.valueOf(col.toUpperCase()); }
                        catch (Exception e) { color = org.bukkit.ChatColor.WHITE; }
                        String text = color + msg;
                        for (Player p : Bukkit.getOnlinePlayers()) {
                            try { p.sendMessage(text); } catch (Exception ignored) {}
                        }
                    } catch (Exception ignored) {
                    }
                }
                return;
            }
            if (player == null) {
                writeMatrixResult(requestId, Map.of("status", "fail", "code", "NO_PLAYER",
                        "message", "No online player"));
                return;
            }
            // Reuse the same probe dispatch, but read the spec once and run it
            // inline (no stdin round-trip).
            runMatrixProbeFromFile(requestId, player);
        } finally {
            try { Files.deleteIfExists(claimed); } catch (IOException ignored) {}
        }
    }

    @Override
    public void onDisable() {
        Bukkit.getMessenger().unregisterIncomingPluginChannel(this, ClientModTcpServer.SESSION_CHANNEL);
        Bukkit.getMessenger().unregisterOutgoingPluginChannel(this, ClientModTcpServer.SESSION_CHANNEL);
        testPollerRunning = false;
        fullReloadInProgress.set(true);
        stopFileWatcher();

        if (clientModTcpServer != null) {
            clientModTcpServer.shutdown();
            clientModTcpServer = null;
        }
        if (clientModBridge != null) {
            clientModBridge.shutdown();
            clientModBridge = null;
        }

        shutdownAllInstances(3000L);

        ScriptCommand.unregisterAllScriptCommands(getLogger());
        instances.clear();
        reloadingScripts.clear();

        // The pump is only cancelled after shutdown work no longer needs it.
        if (mainThreadPump != null) {
            mainThreadPump.cancel();
            mainThreadPump = null;
        }
        bridgeWorkers.shutdownNow();
    }

    /**
     * Signal every script, then run cleanup concurrently with one bounded total
     * deadline. The primary thread keeps draining queued main-thread work while
     * it waits, and never waits on a single script for an unbounded time.
     */
    private void shutdownAllInstances(long totalTimeoutMs) {
        List<BridgeInstance> all = new ArrayList<>(instances.values());
        if (all.isEmpty()) {
            return;
        }
        long deadline = System.nanoTime() + totalTimeoutMs * 1_000_000L;
        for (BridgeInstance instance : all) {
            instance.requestShutdown(totalTimeoutMs);
        }

        java.util.concurrent.CountDownLatch done =
                new java.util.concurrent.CountDownLatch(all.size());
        for (BridgeInstance instance : all) {
            runBridgeTask(() -> {
                try {
                    long remainingMs = Math.max(1L, (deadline - System.nanoTime()) / 1_000_000L);
                    instance.shutdownBlocking(remainingMs);
                } catch (Throwable t) {
                    getLogger().fine("Shutdown cleanup failed for " + instance.getName() + ": " + t.getMessage());
                } finally {
                    done.countDown();
                }
            });
        }

        while (done.getCount() > 0) {
            if (System.nanoTime() >= deadline) {
                break;
            }
            drainMainThreadQueue();
            try {
                done.await(10, java.util.concurrent.TimeUnit.MILLISECONDS);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                break;
            }
        }

        if (done.getCount() > 0) {
            getLogger().warning("Shutdown deadline reached with " + done.getCount()
                    + " script(s) not finished; forcing pipe cleanup");
            for (BridgeInstance instance : all) {
                instance.forceClose();
            }
        }
    }

    private void startScripts(Path scriptsDir, Path runtimeDir, boolean serverStartup) {
        try {
            getLogger().info("Scanning scripts in " + scriptsDir);

            try (java.util.stream.Stream<Path> scripts = Files.list(scriptsDir)) {
                scripts
                        .filter(path -> path.toString().endsWith(".py"))
                        .filter(path -> !path.getFileName().toString().equals("bridge.py"))
                        .filter(path -> !path.getFileName().toString().equals("runner.py"))
                        .filter(path -> !Files.isDirectory(path))
                        .forEach(path -> startScript(path, scriptsDir, runtimeDir, serverStartup));
            }

        } catch (IOException e) {
            getLogger().severe("Failed to list scripts: " + e.getMessage());
        }
    }

    private void startScript(Path scriptPath, Path scriptsDir, Path runtimeDir, boolean serverStartup) {
        String scriptName = scriptPath.getFileName().toString();

        getLogger().info("Starting script: " + scriptName);

        BridgeInstance instance = new BridgeInstance(this, scriptName, scriptPath, scriptsDir, runtimeDir,
                serverStartup);

        BridgeInstance previous = instances.putIfAbsent(scriptName, instance);
        if (previous != null && previous.isRunning()) {
            getLogger().fine("Script already running, not starting duplicate: " + scriptName);
            return;
        }
        instances.put(scriptName, instance);
        instance.start();
    }

    /** Resolve a script name safely inside the scripts directory. */
    private Path resolveScriptPath(String scriptName) {
        if (scriptName == null || scriptName.isBlank()
                || scriptName.contains("/") || scriptName.contains("\\")
                || scriptName.equals(".") || scriptName.equals("..")) {
            return null;
        }
        Path scriptsDir = getDataFolder().toPath().resolve("scripts").toAbsolutePath().normalize();
        Path candidate = scriptsDir.resolve(scriptName).normalize();
        if (!scriptsDir.equals(candidate.getParent())) {
            return null;
        }
        return candidate;
    }

    private boolean restartScript(String scriptName) {
        Path scriptPath = resolveScriptPath(scriptName);
        if (scriptPath == null) {
            getLogger().warning("Refusing to reload invalid script name: " + scriptName);
            return false;
        }
        if (fullReloadInProgress.get()) {
            getLogger().info("Reload-all already in progress; skipping reload of " + scriptName);
            return false;
        }
        if (!reloadingScripts.add(scriptName)) {
            getLogger().info("Reload already in progress for " + scriptName);
            return false;
        }

        Path scriptsDir = scriptPath.getParent();
        Path runtimeDir = getDataFolder().toPath().resolve("runtime");
        BridgeInstance existing = instances.remove(scriptName);

        boolean scheduled = runBridgeTask(() -> {
            try {
                if (existing != null) {
                    existing.shutdownBlocking(1500L);
                }
                if (Files.isRegularFile(scriptPath)) {
                    Bukkit.getScheduler().runTask(PyJavaBridgePlugin.this, () -> {
                        try {
                            if (!instances.containsKey(scriptName)) {
                                startScript(scriptPath, scriptsDir, runtimeDir, false);
                            }
                        } finally {
                            reloadingScripts.remove(scriptName);
                        }
                    });
                } else {
                    getLogger().info("Script deleted, removed from live instances: " + scriptName);
                    reloadingScripts.remove(scriptName);
                }
            } catch (Throwable t) {
                getLogger().warning("Reload failed for " + scriptName + ": " + t.getMessage());
                reloadingScripts.remove(scriptName);
            }
        });
        if (!scheduled) {
            reloadingScripts.remove(scriptName);
        }
        return scheduled;
    }

    private boolean restartAllScripts() {
        if (!fullReloadInProgress.compareAndSet(false, true)) {
            getLogger().info("Reload-all already in progress");
            return false;
        }
        List<String> names = new ArrayList<>(instances.keySet());
        Map<String, BridgeInstance> removed = new HashMap<>();
        for (String name : names) {
            BridgeInstance instance = instances.remove(name);
            if (instance != null) {
                removed.put(name, instance);
            }
        }
        if (!removed.isEmpty()) {
            reloadingScripts.addAll(removed.keySet());
        }

        boolean scheduled = runBridgeTask(() -> {
            try {
                for (BridgeInstance instance : removed.values()) {
                    try {
                        instance.shutdownBlocking(1500L);
                    } catch (Throwable t) {
                        getLogger().fine("Reload cleanup failed for " + instance.getName() + ": " + t.getMessage());
                    }
                }
                Bukkit.getScheduler().runTask(PyJavaBridgePlugin.this, () -> {
                    try {
                        ScriptCommand.unregisterAllScriptCommands(getLogger());
                        startScripts(getDataFolder().toPath().resolve("scripts"),
                                getDataFolder().toPath().resolve("runtime"), false);
                    } finally {
                        reloadingScripts.clear();
                        fullReloadInProgress.set(false);
                    }
                });
            } catch (Throwable t) {
                getLogger().warning("Reload-all failed: " + t.getMessage());
                reloadingScripts.clear();
                fullReloadInProgress.set(false);
            }
        });
        if (!scheduled) {
            reloadingScripts.clear();
            fullReloadInProgress.set(false);
        }
        return scheduled;
    }

    public void registerScriptCommand(String name, BridgeInstance instance) {
        registerScriptCommand(name, instance, null, null, false, null);
    }

    public void registerScriptCommand(String name, BridgeInstance instance, String permission) {
        registerScriptCommand(name, instance, permission, null, false, null);
    }

    public void registerScriptCommand(String name, BridgeInstance instance, String permission, Map<Integer, List<String>> completions) {
        registerScriptCommand(name, instance, permission, completions, false, null);
    }

    public void registerScriptCommand(String name, BridgeInstance instance, String permission, Map<Integer, List<String>> completions, boolean hasDynamicTabComplete) {
        registerScriptCommand(name, instance, permission, completions, hasDynamicTabComplete, null);
    }

    public void registerScriptCommand(String name, BridgeInstance instance, String permission, Map<Integer, List<String>> completions, boolean hasDynamicTabComplete, String description) {
        registerScriptCommand(name, instance, permission, completions, hasDynamicTabComplete, description, List.of());
    }

    public void registerScriptCommand(String name, BridgeInstance instance, String permission, Map<Integer, List<String>> completions, boolean hasDynamicTabComplete, String description, List<String> aliases) {
        registerScriptCommand(name, instance, permission, completions, hasDynamicTabComplete, description, aliases, null);
    }

    public void registerScriptCommand(String name, BridgeInstance instance, String permission, Map<Integer, List<String>> completions, boolean hasDynamicTabComplete, String description, List<String> aliases, String usage) {
        ScriptCommand.registerScriptCommand(name, instance, permission, completions, hasDynamicTabComplete, description, aliases, usage, getLogger());
    }

    /** Remove only the commands owned by one bridge instance (reload/delete). */
    void unregisterScriptCommands(BridgeInstance instance) {
        ScriptCommand.unregisterScriptCommands(instance, getLogger());
    }

    public UUID resolvePlayerUuidByName(String name) {
        return uuidResolver.resolvePlayerUuidByName(name);
    }

    /** Returns a snapshot of active BridgeInstance objects. */
    public java.util.Collection<BridgeInstance> getBridgeInstances() {
        return instances.values();
    }

    public void sendScriptMessage(String fromScript, String toScript, com.google.gson.JsonElement data) {
        if ("*".equals(toScript)) {
            // Broadcast to all other scripts
            for (var entry : instances.entrySet()) {
                if (!entry.getKey().equals(fromScript) && entry.getValue().isRunning()) {
                    deliverScriptMessage(entry.getValue(), fromScript, data);
                }
            }
        } else {
            BridgeInstance target = instances.get(toScript);
            if (target != null && target.isRunning()) {
                deliverScriptMessage(target, fromScript, data);
            }
        }
    }

    private void deliverScriptMessage(BridgeInstance target, String fromScript, com.google.gson.JsonElement data) {
        com.google.gson.JsonObject payload = new com.google.gson.JsonObject();
        payload.addProperty("from", fromScript);
        payload.add("data", data);
        target.sendEvent("script_message", payload);
    }

    public java.util.Collection<String> getScriptNames() {
        return instances.keySet();
    }

    private void loadPluginConfig() {
        maxMessageSize = getConfig().getInt("max-message-size", 16_777_216);
        eventTimeoutMs = getConfig().getLong("event-timeout-ms", 30_000L);
        syncEventTimeoutMs = getConfig().getLong("sync-event-timeout-ms", 10L);
        explosionTimeoutMs = getConfig().getLong("explosion-timeout-ms", 100L);
        syncExplosionTimeoutMs = getConfig().getLong("sync-explosion-timeout-ms", 10L);
        pythonExecutableOverride = getConfig().getString("python-executable", "auto");
        clientModMaxFrameBytes = getConfig().getInt("client-mod.max-frame-bytes", 16_777_216);
        clientModMaxFramesPerSecond = getConfig().getInt("client-mod.max-frames-per-second", 200);
        clientModMaxBytesPerSecond = getConfig().getInt("client-mod.max-bytes-per-second", 4 * 1024 * 1024);
        clientModMaxPendingRequests = getConfig().getInt("client-mod.max-pending-requests", 256);
        clientModTcpEnabled = getConfig().getBoolean("client-mod.tcp.enabled", true);
        clientModTcpPort = getConfig().getString("client-mod.tcp.port", "auto");
        clientModTcpBindAddress = getConfig().getString("client-mod.tcp.bind-address", "0.0.0.0");
        clientModMaxConnections = getConfig().getInt("client-mod.tcp.max-connections", 128);
        clientModTcpIdleTimeoutMs = getConfig().getLong("client-mod.tcp.idle-timeout-ms", 120_000L);
        clientStatusIcon = getConfig().getString("client-mod.server-list.icon", "");
        clientStatusMotd = getConfig().getString("client-mod.server-list.motd", "");
        clientStatusMotdLines = getConfig().getList("client-mod.server-list.motd-lines", List.of());

        // Validate config values
        if (maxMessageSize < 1024) {
            getLogger().warning("Config: max-message-size too small (" + maxMessageSize + "), using minimum of 1024");
            maxMessageSize = 1024;
        }
        if (maxMessageSize > 64_000_000) {
            getLogger().warning("Config: max-message-size too large (" + maxMessageSize + "), using maximum of 64000000");
            maxMessageSize = 64_000_000;
        }
        if (eventTimeoutMs < 50) {
            getLogger().warning("Config: event-timeout-ms too small (" + eventTimeoutMs + "), using minimum of 50");
            eventTimeoutMs = 50;
        }
        if (eventTimeoutMs > 30_000) {
            getLogger().warning("Config: event-timeout-ms too large (" + eventTimeoutMs + "), using maximum of 30000");
            eventTimeoutMs = 30_000;
        }
        syncEventTimeoutMs = clamp(syncEventTimeoutMs, 1L, 50L, "sync-event-timeout-ms");
        if (explosionTimeoutMs < 10) {
            getLogger().warning("Config: explosion-timeout-ms too small (" + explosionTimeoutMs + "), using minimum of 10");
            explosionTimeoutMs = 10;
        }
        if (explosionTimeoutMs > 5000) {
            getLogger().warning("Config: explosion-timeout-ms too large (" + explosionTimeoutMs + "), using maximum of 5000");
            explosionTimeoutMs = 5000;
        }
        syncExplosionTimeoutMs = clamp(syncExplosionTimeoutMs, 1L, 50L, "sync-explosion-timeout-ms");
        clientModMaxFrameBytes = (int) clamp(clientModMaxFrameBytes, 1024, 64_000_000, "client-mod.max-frame-bytes");
        clientModMaxFramesPerSecond = (int) clamp(clientModMaxFramesPerSecond, 1L, 100_000L, "client-mod.max-frames-per-second");
        clientModMaxBytesPerSecond = (int) clamp(clientModMaxBytesPerSecond, 1024L, Integer.MAX_VALUE, "client-mod.max-bytes-per-second");
        clientModMaxPendingRequests = (int) clamp(clientModMaxPendingRequests, 1L, 100_000L, "client-mod.max-pending-requests");
    }

    private long clamp(long value, long min, long max, String name) {
        long clamped = Math.max(min, Math.min(max, value));
        if (clamped != value) {
            getLogger().warning("Config: " + name + " out of range (" + value + "), using " + clamped);
        }
        return clamped;
    }

    /** Returns the configured maximum bridge message size in bytes. */
    public int getMaxMessageSize() {
        return maxMessageSize;
    }

    boolean isServerStartupComplete() {
        return serverStartupComplete;
    }

    /** Returns the configured event handler timeout in milliseconds. */
    public long getEventTimeoutMs() {
        return eventTimeoutMs;
    }

    /** Synchronous main-thread deadline for cancellable event decisions. */
    public long getSyncEventTimeoutMs() {
        return syncEventTimeoutMs;
    }

    /** Returns the configured explosion batch timeout in milliseconds. */
    public long getExplosionTimeoutMs() {
        return explosionTimeoutMs;
    }

    /** Synchronous main-thread deadline for explosion block decisions. */
    public long getSyncExplosionTimeoutMs() {
        return syncExplosionTimeoutMs;
    }

    public int getClientModMaxFrameBytes() {
        return clientModMaxFrameBytes;
    }

    public int getClientModMaxFramesPerSecond() {
        return clientModMaxFramesPerSecond;
    }

    public int getClientModMaxBytesPerSecond() {
        return clientModMaxBytesPerSecond;
    }

    public int getClientModMaxPendingRequests() {
        return clientModMaxPendingRequests;
    }

    public int getClientModMaxConnections() {
        return clientModMaxConnections;
    }

    public long getClientModTcpIdleTimeoutMs() {
        return clientModTcpIdleTimeoutMs;
    }

    public ClientModTcpServer getClientModTcpServer() {
        return clientModTcpServer;
    }

    /**
     * Public custom server-list payload. Never includes player IPs, permissions,
     * script names, or other session-private state.
     */
    public Map<String, Object> clientStatusSnapshot() {
        Map<String, Object> status = new LinkedHashMap<>();
        status.put("status", "ok");
        status.put("server_name", Bukkit.getMotd());
        status.put("server_version", Bukkit.getVersion());
        status.put("protocol", com.pyjavabridge.client.ClientModProtocol.TCP_PROTOCOL_VERSION);
        status.put("online_players", Bukkit.getOnlinePlayers().size());
        status.put("max_players", Bukkit.getMaxPlayers());
        status.put("status_ttl_seconds", getConfig().getLong("client-mod.server-list.status-ttl-seconds", 300L));
        status.put("favicon", clientStatusIcon);
        List<Object> lines = new ArrayList<>(clientStatusMotdLines);
        if (lines.isEmpty() && !clientStatusMotd.isBlank()) lines.add(clientStatusMotd);
        if (lines.isEmpty()) lines.add(Bukkit.getMotd());
        Map<String, Object> motd = new LinkedHashMap<>();
        motd.put("lines", lines);
        String background = getConfig().getString("client-mod.server-list.background", "");
        if (background != null && !background.isBlank()) motd.put("background", background);
        status.put("motd", motd);
        if (clientModBridge != null) {
            status.put("scripts", clientModBridge.statusScripts());
            status.put("permissions", clientModBridge.statusPermissions());
            status.put("resources", clientModBridge.statusResources());
        } else {
            status.put("scripts", Map.of());
            status.put("permissions", List.of());
        }
        return status;
    }

    /** Ask Python status handlers for a custom status response. */
    public Map<String, Object> requestClientModStatus(String remote, Map<String, Object> client) {
        JsonObject payload = new JsonObject();
        payload.addProperty("remote", remote == null ? "" : remote);
        payload.add("client", gson.toJsonTree(client == null ? Map.of() : client));
        Map<String, Object> merged = new LinkedHashMap<>();
        long timeout = getConfig().getLong("client-mod.server-list.status-event-wait-ms", 50L);
        for (BridgeInstance instance : instances.values()) {
            if (!instance.isRunning()) continue;
            JsonObject response = instance.requestStatusEvent(payload.deepCopy(), Math.max(20L, timeout));
            if (response != null) {
                @SuppressWarnings("unchecked")
                Map<String, Object> map = gson.fromJson(response, Map.class);
                if (map != null) merged.putAll(map);
            }
        }
        return merged;
    }

    /** Returns the configured python executable path, or "auto" for auto-detection. */
    public String getPythonExecutableOverride() {
        return pythonExecutableOverride;
    }

    private void copyRuntimeResource(String resourcePath, Path destination) throws IOException {
        try (InputStream input = getResource(resourcePath)) {
            if (input == null) {
                throw new IOException("Missing resource: " + resourcePath);
            }

            Files.copy(input, destination, java.nio.file.StandardCopyOption.REPLACE_EXISTING);
        }
    }

    private void copyDefaultClientScriptTooling(Path clientScriptsDir) throws IOException {
        copyIfMissing("client_scripts/jsconfig.json", clientScriptsDir.resolve("jsconfig.json"));
        copyIfMissing("client_scripts/pjb.d.ts", clientScriptsDir.resolve("pjb.d.ts"));
    }

    private void copyIfMissing(String resourcePath, Path destination) throws IOException {
        if (Files.exists(destination)) return;
        copyRuntimeResource(resourcePath, destination);
    }

    private void copyBridgePackage(Path scriptsDir) throws IOException {
        java.util.Set<String> shipped = new java.util.HashSet<>();
        // Read the manifest listing all bridge package files
        try (InputStream manifest = getResource("python/bridge/MANIFEST")) {
            if (manifest == null) {
                throw new IOException("Missing bridge/MANIFEST");
            }
            java.io.BufferedReader reader = new java.io.BufferedReader(new java.io.InputStreamReader(manifest));
            String line;
            while ((line = reader.readLine()) != null) {
                line = line.trim();
                if (line.isEmpty() || line.startsWith("#")) continue;
                shipped.add(line.replace('\\', '/'));
                Path dest = scriptsDir.resolve("bridge").resolve(line);
                Files.createDirectories(dest.getParent());
                copyRuntimeResource("python/bridge/" + line, dest);
            }
        }
        removeStaleBridgeFiles(scriptsDir.resolve("bridge"), shipped);
    }

    /**
     * Removes Python sources from a previous bundle that this version no longer ships, so a
     * renamed or deleted module cannot linger and shadow the current package on import.
     */
    private void removeStaleBridgeFiles(Path bridgeDir, java.util.Set<String> shipped) throws IOException {
        if (!Files.isDirectory(bridgeDir)) return;
        try (var walk = Files.walk(bridgeDir)) {
            for (Path path : (Iterable<Path>) walk::iterator) {
                if (!Files.isRegularFile(path)) continue;
                String name = path.getFileName().toString();
                if (!name.endsWith(".py") && !name.endsWith(".pyi")) continue;
                String relative = bridgeDir.relativize(path).toString().replace('\\', '/');
                if (!shipped.contains(relative)) {
                    Files.deleteIfExists(path);
                }
            }
        }
    }

    CompletableFuture<Object> runOnMainThread(BridgeInstance instance, CallableTask task) {
        CompletableFuture<Object> future = new CompletableFuture<>();

        Runnable wrapped = () -> {
            try {
                Object result = task.call();
                future.complete(result);

            } catch (Exception ex) {
                future.completeExceptionally(ex);
                if (ex instanceof com.pyjavabridge.util.EntityGoneException) {
                    getLogger().fine("Main-thread call failed (entity gone): " + ex.getMessage());
                } else {
                    instance.logError("Main-thread call failed", ex);
                }
            }
        };

        // Always use mainThreadQueue so drainMainThreadQueue() can process
        // tasks during event dispatch wait loops (avoids deadlock).
        mainThreadQueue.add(wrapped);

        return future;
    }

    /** Run non-main-thread bridge work on a small bounded daemon pool. */
    boolean runBridgeTask(Runnable task) {
        try {
            bridgeWorkers.execute(task);
            return true;
        } catch (java.util.concurrent.RejectedExecutionException e) {
            getLogger().fine("Bridge worker rejected task (plugin shutting down): " + e.getMessage());
            return false;
        }
    }

    private static final long SPIN_WAIT_NS = 5_000_000; // 5ms spin to catch chained calls
    private static final long MAX_SPIN_NS = 20_000_000; // 20ms hard cap per drain cycle

    void drainMainThreadQueue() {
        long spinDeadline = 0;
        long hardDeadline = 0;

        while (true) {
            Runnable task = mainThreadQueue.poll();
            if (task != null) {
                try {
                    task.run();
                } catch (Exception ex) {
                    getLogger().severe("Main-thread task error: " + ex.getMessage());
                }
                long now = System.nanoTime();
                if (hardDeadline == 0) {
                    hardDeadline = now + MAX_SPIN_NS;
                }
                spinDeadline = now + SPIN_WAIT_NS;
                if (spinDeadline > hardDeadline) {
                    spinDeadline = hardDeadline;
                }
                continue;
            }
            if (spinDeadline == 0 || System.nanoTime() >= spinDeadline) {
                break;
            }
            Thread.onSpinWait();
        }
    }

    public long getCurrentTick() {
        return currentTick;
    }

    public double getLastTickTimeMs() {
        return lastTickTimeMs;
    }

    public int getQueueLen() {
        return mainThreadQueue.size();
    }

    private void startFileWatcher(Path scriptsDir) {
        if (fileWatcherThread != null && fileWatcherThread.isAlive()) {
            return;
        }
        watchEnabled = true;
        fileWatcherThread = new Thread(() -> {
            java.nio.file.WatchService watcher = null;
            try {
                watcher = java.nio.file.FileSystems.getDefault().newWatchService();
                scriptsDir.register(watcher,
                        java.nio.file.StandardWatchEventKinds.ENTRY_MODIFY,
                        java.nio.file.StandardWatchEventKinds.ENTRY_CREATE,
                        java.nio.file.StandardWatchEventKinds.ENTRY_DELETE);
                Map<String, Long> pending = new HashMap<>();
                while (watchEnabled) {
                    java.nio.file.WatchKey key = watcher.poll(200, java.util.concurrent.TimeUnit.MILLISECONDS);
                    if (key != null) {
                        for (java.nio.file.WatchEvent<?> event : key.pollEvents()) {
                            Path changed = (Path) event.context();
                            if (changed == null) continue;
                            String filename = changed.getFileName().toString();
                            if (!filename.endsWith(".py")) continue;
                            if (filename.equals("bridge.py") || filename.equals("bridge.pyi") || filename.equals("runner.py")) continue;
                            pending.put(filename, System.currentTimeMillis());
                        }
                        key.reset();
                    }
                    long now = System.currentTimeMillis();
                    var it = pending.entrySet().iterator();
                    while (it.hasNext()) {
                        var entry = it.next();
                        if (now - entry.getValue() >= 1000) {
                            it.remove();
                            String scriptName = entry.getKey();
                            getLogger().info("[Watch] Auto-reloading: " + scriptName);
                            Bukkit.getScheduler().runTask(PyJavaBridgePlugin.this, () -> restartScript(scriptName));
                        }
                    }
                }
            } catch (Exception e) {
                if (watchEnabled) {
                    getLogger().warning("File watcher error: " + e.getMessage());
                }
            } finally {
                if (watcher != null) {
                    try {
                        watcher.close();
                    } catch (Exception e) {
                        getLogger().fine("Failed to close file watcher: " + e.getMessage());
                    }
                }
            }
        }, "PyJavaBridge-FileWatcher");
        fileWatcherThread.setDaemon(true);
        fileWatcherThread.start();
    }

    private void stopFileWatcher() {
        watchEnabled = false;
        if (fileWatcherThread != null) {
            fileWatcherThread.interrupt();
            fileWatcherThread = null;
        }
    }

    void addDebugPlayer(UUID playerId) {
        debugManager.addDebugPlayer(playerId);
    }

    void removeDebugPlayer(UUID playerId) {
        debugManager.removeDebugPlayer(playerId);
    }

    void broadcastErrorToDebugPlayers(String message) {
        debugManager.broadcastErrorToDebugPlayers(message);
    }

    void broadcastDebug(String message) {
        debugManager.broadcastDebug(message);
    }

    public Set<UUID> getDebugPlayerUuids() {
        return debugManager.getDebugPlayerUuids();
    }

    public boolean isDebugEnabled() {
        return debugManager.isDebugEnabled();
    }

    public int nextEventId() {
        return eventCounter.getAndIncrement();
    }

    public ClientModChannelBridge getClientModBridge() {
        return clientModBridge;
    }

    public void emitClientModDataEvent(Player player, Map<String, Object> data) {
        JsonObject payload = new JsonObject();
        payload.addProperty("player_uuid", player.getUniqueId().toString());
        payload.addProperty("player_name", player.getName());
        payload.add("data", gson.toJsonTree(data == null ? Map.of() : data));
        for (BridgeInstance instance : instances.values()) {
            if (instance.isRunning()) {
                instance.sendEvent("client_mod_data", payload);
            }
        }
    }

    public void emitClientModPermissionEvent(Player player, Map<String, Object> data) {
        JsonObject payload = new JsonObject();
        payload.addProperty("player_uuid", player.getUniqueId().toString());
        payload.addProperty("player_name", player.getName());
        payload.add("data", gson.toJsonTree(data == null ? Map.of() : data));
        for (BridgeInstance instance : instances.values()) {
            if (instance.isRunning()) {
                instance.sendEvent("client_mod_permission", payload);
            }
        }
    }

    @Override
    public boolean onCommand(CommandSender sender, Command command, String label, String[] args) {
        // Handle permission decisions sent via chat/clicks: /pjbperm <reqId> <accept|deny> [remember]
        if (command.getName().equalsIgnoreCase("pjbperm")) {
            if (!(sender instanceof Player player)) {
                sender.sendMessage("\u00a7cThis command can only be used by a player.");
                return true;
            }
            if (args.length < 2) {
                player.sendMessage("\u00a7eUsage: /pjbperm <requestId> <accept|deny> [remember]");
                return true;
            }
            int reqId;
            try {
                reqId = Integer.parseInt(args[0]);
            } catch (NumberFormatException ex) {
                player.sendMessage("\u00a7cInvalid request id: " + args[0]);
                return true;
            }
            String act = args[1].toLowerCase();
            boolean allow = act.equals("accept") || act.equals("allow") || act.equals("yes");
            boolean remember = args.length >= 3 && (args[2].equalsIgnoreCase("remember") || args[2].equalsIgnoreCase("true"));

            if (getClientModBridge() == null) {
                player.sendMessage("\u00a7cClient-mod bridge not available.");
                return true;
            }

            boolean accepted = getClientModBridge().handlePermissionDecisionFromChat(player, reqId, allow, remember);
            if (!accepted) {
                player.sendMessage("\u00a7cNo pending permission request with that id.");
                return true;
            }
            player.sendMessage(allow ? "\u00a7aPermission decision sent: accepted" : "\u00a7ePermission decision sent: denied");
            return true;
        }
        // Handle integration test probe cases: /pjbtest <caseName> <requestId>
        if (command.getName().equalsIgnoreCase("pjbtest")) {
            if (!testMode) {
                sender.sendMessage("\u00a7cThis command is only available in test mode.");
                return true;
            }
            // Probes are driven by the test harness / console only. Allowing
            // arbitrary players to invoke them would expose a test-only
            // interface during normal operation.
            if (sender instanceof Player) {
                sender.sendMessage("\u00a7cThis command can only be used by the console/test harness.");
                return true;
            }
            Player player = Bukkit.getOnlinePlayers().stream().findFirst().orElse(null);
            if (player == null) {
                sender.sendMessage("\u00a7cNo online players available for test.");
                return true;
            }
            if (args.length < 2) {
                sender.sendMessage("\u00a7eUsage: /pjbtest <caseName> <requestId>");
                return true;
            }
            String caseName = args[0];
            String requestId = args[1];
            if (!com.pyjavabridge.util.ProbePaths.isValidCaseName(caseName)
                    || !com.pyjavabridge.util.ProbePaths.isValidRequestId(requestId)) {
                sender.sendMessage("\u00a7cInvalid case name or request id.");
                return true;
            }

            if (getClientModBridge() == null) {
                sender.sendMessage("\u00a7cClient-mod bridge not available.");
                return true;
            }

            // Data-driven matrix probe: /pjbtest matrix <requestId>
            if (caseName.equals("matrix")) {
                try {
                    runMatrixProbe(requestId, player);
                    sender.sendMessage("\u00a7aMatrix probe dispatched: " + requestId);
                } catch (Exception e) {
                    sender.sendMessage("\u00a7cMatrix probe failed: " + e.getMessage());
                }
                return true;
            }

            try {
                runProbeCase(caseName, player, requestId);
                sender.sendMessage("\u00a7aTest case dispatched: " + caseName + " (" + requestId + ")");
            } catch (Exception e) {
                sender.sendMessage("\u00a7cTest case failed: " + e.getMessage());
            }
            return true;
        }
        if (args.length == 0) {
            sender.sendMessage("\u00a7eUsage: /bridge reload [<script>] | debug | plugins | watch | schem <x> <y> <z> <w> <h> <d>");
            return true;
        }

        if (args[0].equalsIgnoreCase("reload")) {
            if (args.length >= 2) {
                if (restartScript(args[1])) {
                    sender.sendMessage("\u00a7aReload scheduled: " + args[1]);
                } else {
                    sender.sendMessage("\u00a7eReload not started for " + args[1] + " (invalid name, already reloading, or server stopping).");
                }

            } else {
                if (restartAllScripts()) {
                    sender.sendMessage("\u00a7aReload-all scheduled.");
                } else {
                    sender.sendMessage("\u00a7eReload-all already in progress.");
                }
            }
            return true;
        }

        if (args[0].equalsIgnoreCase("debug")) {
            if (sender instanceof Player player) {
                if (debugManager.isDebugPlayer(player.getUniqueId())) {
                    removeDebugPlayer(player.getUniqueId());
                    player.sendMessage("\u00a7ePyJavaBridge debug disabled.");

                } else {
                    addDebugPlayer(player.getUniqueId());
                    player.sendMessage("\u00a7aPyJavaBridge debug enabled.");
                }

            } else if (sender instanceof ConsoleCommandSender) {
                boolean nowEnabled = !debugManager.isConsoleDebug();
                debugManager.setConsoleDebug(nowEnabled);
                sender.sendMessage(nowEnabled
                        ? "\u00a7aPyJavaBridge console debug enabled."
                        : "\u00a7ePyJavaBridge console debug disabled.");
            }

            return true;
        }

        if (args[0].equalsIgnoreCase("plugins")) {
            if (instances.isEmpty()) {
                sender.sendMessage("\u00a7eNo scripts loaded.");
                return true;
            }
            sender.sendMessage("\u00a7eLoaded scripts:");
            List<String> names = new ArrayList<>(instances.keySet());
            names.sort(String.CASE_INSENSITIVE_ORDER);
            for (String name : names) {
                BridgeInstance instance = instances.get(name);
                String description = instance != null ? getScriptDescription(instance.getScriptPath()) : "";
                if (description == null || description.isBlank()) {
                    description = "(no description)";
                }
                sender.sendMessage("\u00a77- " + name + ": \u00a7f" + description);
            }
            return true;
        }

        if (args[0].equalsIgnoreCase("watch")) {
            if (watchEnabled) {
                stopFileWatcher();
                sender.sendMessage("\u00a7eFile watching disabled.");
            } else {
                startFileWatcher(getDataFolder().toPath().resolve("scripts"));
                sender.sendMessage("\u00a7aFile watching enabled (1000ms debounce).");
            }
            return true;
        }

        if (args[0].equalsIgnoreCase("schem")) {
            if (!(sender instanceof Player player)) {
                sender.sendMessage("\u00a7cThis command can only be used by a player.");
                return true;
            }
            return SchematicCapture.handleCommand(player, args, getDataFolder().toPath());
        }

        sender.sendMessage("\u00a7cUnknown subcommand.");
        return true;
    }

    /**
     * Runs an integration test probe case using the Java client-mod bridge.
     * This directly invokes the same methods that the Python-facing API uses,
     * ensuring the real client-mod channel bridge and protocol are exercised.
     * <p>
     * The method is non-blocking: it returns immediately and the result is
     * written to a JSON file asynchronously when the client responds. This
     * avoids deadlocking the server's main thread while waiting for client
     * responses over the plugin channel.
     */
    private void runProbeCase(String caseName, Player player, String requestId) {
        ClientModChannelBridge bridge = getClientModBridge();
        if (bridge == null) {
            writeProbeResult(caseName, requestId, Map.of("error", "Client-mod bridge not available"));
            return;
        }

        CompletableFuture<Map<String, Object>> future;

        switch (caseName) {
            case "client_mod_available":
                future = CompletableFuture.completedFuture(
                        Map.of("available", bridge.isClientAvailable(player)));
                break;

            case "client_mod_handshake":
                future = bridge.sendCommand(player, "metrics.get", Map.of(), null, 5000)
                        .thenApply(metrics -> Map.of(
                                "available", bridge.isClientAvailable(player),
                                "permissions", bridge.getPermissions(player),
                                "metrics", metrics));
                break;

            case "client_mod_capabilities":
                future = bridge.sendCommand(player, "metrics.get", Map.of(), null, 5000)
                        .thenApply(metrics -> Map.of("metrics", metrics));
                break;

            case "client_mod_command_raycast":
                future = bridge.sendCommand(player, "raycast",
                        Map.of("max_distance", 10.0), null, 5000)
                        .thenApply(result -> Map.of("raycast", result));
                break;

            case "client_mod_command_entities_list":
                future = bridge.sendCommand(player, "entities.list", Map.of(), null, 5000)
                        .thenApply(result -> Map.of("entities_list", result));
                break;

            case "client_mod_command_entities_query":
                future = bridge.sendCommand(player, "entities.query",
                        Map.of("type", "player"), null, 5000)
                        .thenApply(result -> Map.of("entities_query", result));
                break;

            case "client_mod_command_particles":
                future = bridge.sendCommand(player, "particles.spawn",
                        Map.of("particle", "minecraft:smoke", "count", 1), null, 5000)
                        .thenApply(result -> Map.of("particles", result));
                break;

            case "client_mod_command_metrics":
                future = bridge.sendCommand(player, "metrics.get", Map.of(), null, 5000)
                        .thenApply(result -> Map.of("metrics", result));
                break;

            case "client_mod_command_unknown_capability":
                future = bridge.sendCommand(player, "nonexistent.capability", Map.of(), null, 3000)
                        .thenApply(result -> Map.of("unknown_capability", result));
                break;

            case "client_mod_permissions_get":
                future = CompletableFuture.completedFuture(Map.of("permissions", bridge.getPermissions(player)));
                break;

            case "client_mod_permissions_set":
                future = bridge.setPermissions(player,
                        List.of("client_mod.test_capability"), "integration test", false, 10000)
                        .thenCompose(grantResult -> {
                            List<String> after = bridge.getPermissions(player);
                            return CompletableFuture.completedFuture(Map.of(
                                    "before", bridge.getPermissions(player),
                                    "grant_result", grantResult,
                                    "after", after,
                                    "granted", after.contains("client_mod.test_capability")));
                        });
                break;

            case "client_mod_permissions_revoke":
                future = bridge.setPermissions(player, List.of(), "revoke test", false, 10000)
                        .thenApply(v -> {
                            List<String> after = bridge.getPermissions(player);
                            return Map.of("after", after, "empty", after.isEmpty());
                        });
                break;

            case "client_mod_script_register_js":
                String jsSource = "(function() { 'use strict'; pjb.log('JS test script running'); " +
                        "return { status: 'ok', result: 42, message: 'Hello from JS sandbox' }; })();";
                future = bridge.registerScript(player, "integration_test_js",
                        jsSource, true, Map.of("test", true), 5000)
                        .thenApply(result -> Map.of("register_js", result));
                break;

            case "client_mod_script_register_js_invalid":
                future = bridge.registerScript(player, "integration_test_js_invalid",
                        "this is not valid javascript {{{", true, Map.of("test", true), 5000)
                        .thenApply(result -> Map.of("invalid_js", result));
                break;

            case "client_mod_script_register_wasm":
                String wasmB64 = "AGFzbQEAAAABBwFgAmYC";
                future = bridge.registerScript(player, "integration_test_wasm",
                        wasmB64, true, Map.of("type", "wasm", "test", true), 5000)
                        .thenApply(result -> Map.of("register_wasm", result));
                break;

            case "client_mod_script_register_wasm_invalid":
                future = bridge.registerScript(player, "integration_test_wasm_invalid",
                        "not valid base64 wasm!!!", true, Map.of("type", "wasm", "test", true), 5000)
                        .thenApply(result -> Map.of("invalid_wasm", result));
                break;

            case "client_mod_custom_data_send":
                Map<String, Object> payload = new LinkedHashMap<>();
                payload.put("test_id", "integration_custom_data");
                payload.put("value", "hello");
                payload.put("number", 123);
                payload.put("nested", Map.of("key", "value"));
                payload.put("array", List.of(1, 2, 3));
                future = bridge.sendData(player, "test_channel", payload, 5000)
                        .thenApply(result -> Map.of("custom_data", result));
                break;

            case "client_mod_custom_data_request_key":
                bridge.registerRequestData("test_request_key", Map.of("server_value", "from_registry"));
                future = bridge.sendData(player, "request_key",
                        Map.of("request_key", "test_request_key"), 5000)
                        .thenApply(result -> {
                            bridge.unregisterRequestData("test_request_key");
                            return Map.of("request_key_data", result);
                        });
                break;

            case "client_mod_client_pref_set_get":
                future = bridge.sendCommand(player, "client_pref.set",
                        Map.of("key", "test_key", "value", "test_value"), null, 5000)
                        .thenCompose(setResult -> bridge.sendCommand(player, "client_pref.get",
                                Map.of("key", "test_key"), null, 5000)
                                .thenApply(getResult -> Map.of("set", setResult, "get", getResult)));
                break;

            case "client_mod_ui_prompt_confirm":
                future = bridge.sendCommand(player, "ui_prompt.confirm",
                        Map.of("title", "Test Prompt", "message", "Do you accept?",
                                "remember_option", false), null, 5000)
                        .thenApply(result -> Map.of("prompt", result));
                break;

            case "client_mod_script_control":
                String jsLifecycle = "(function() { 'use strict'; pjb.log('Lifecycle test script'); " +
                        "return { status: 'ok', lifecycle: true }; })();";
                future = bridge.registerScript(player, "integration_test_lifecycle",
                        jsLifecycle, false, Map.of("test", true), 5000)
                        .thenCompose(reg -> bridge.sendCommand(player, "script.control.start",
                                Map.of("name", "integration_test_lifecycle"), null, 5000)
                                .thenCompose(start -> bridge.sendCommand(player, "script.control.stop",
                                        Map.of("name", "integration_test_lifecycle"), null, 5000)
                                        .thenApply(stop -> Map.of("register", reg, "start", start, "stop", stop))));
                break;

            case "client_mod_audio_stream":
                future = bridge.sendCommand(player, "audio.stream.start",
                        Map.of("sample_rate", 48000, "channels", 2), null, 5000)
                        .thenApply(result -> Map.of("audio_stream", result));
                break;

            case "client_mod_voice_subscribe":
                future = bridge.sendCommand(player, "voice.subscribe",
                        Map.of("stream_id", "test_voice_stream", "mix", false), null, 5000)
                        .thenApply(result -> Map.of("voice", result));
                break;

            case "client_mod_protocol_invalid_packet":
                future = bridge.sendCommand(player, "", Map.of(), null, 1000)
                        .thenApply(result -> {
                            Map<String, Object> wrapped = new HashMap<>();
                            wrapped.put("empty_capability", result);
                            return wrapped;
                        })
                        .exceptionally(ex -> {
                            Map<String, Object> error = new HashMap<>();
                            Map<String, Object> inner = new HashMap<>();
                            inner.put("empty_capability_error", ex.getMessage());
                            error.put("empty_capability", inner);
                            return error;
                        });
                break;

            case "client_mod_timeout":
                future = bridge.sendCommand(player, "metrics.get", Map.of(), null, 1)
                        .thenApply(result -> Map.of("timeout_result", result));
                break;

            default:
                future = CompletableFuture.completedFuture(Map.of("error", "Unknown probe case: " + caseName));
        }

        future.thenAccept(result -> writeProbeResult(caseName, requestId, result))
              .exceptionally(ex -> {
                  writeProbeResult(caseName, requestId, Map.of("error", ex.getMessage()));
                  return null;
              });
    }

    private void writeProbeResult(String caseName, String requestId, Map<String, Object> result) {
        if (!testMode) {
            return;
        }
        try {
            com.pyjavabridge.util.ProbePaths.requireValidCaseName(caseName);
            com.pyjavabridge.util.ProbePaths.requireValidRequestId(requestId);
            Path resultsDir = getDataFolder().toPath().resolve("test-results");
            Path resultFile = com.pyjavabridge.util.ProbePaths.resolveFile(
                    resultsDir, caseName + "-" + requestId, ".json");
            String json = gson.toJson(result);
            com.pyjavabridge.util.ProbePaths.writeAtomically(resultFile, json.getBytes(StandardCharsets.UTF_8));
        } catch (IOException | IllegalArgumentException e) {
            getLogger().warning("[TESTMODE] Refusing to write probe result: " + e.getMessage());
        }
    }

    /**
     * Data-driven integration probe. Reads a request spec from
     * {@code test-requests/<requestId>.json} describing an optional permission
     * grant plus an optional capability invocation, then writes the outcome to
     * {@code test-results/matrix-<requestId>.json}.
     * <p>
     * Request JSON shape:
     * <pre>
     * {
     *   "grant": ["cap.a", "cap.b"],   // exact set of capabilities to grant first
     *   "capability": "draw.2d.rect",  // capability to invoke (optional)
     *   "args": { ... },               // invocation args (optional)
     *   "timeout_ms": 5000,            // invocation timeout
     *   "settle_ms": 300               // delay after grant before invoke
     * }
     * </pre>
     * Ordering note: the grant packet is written to the plugin channel before
     * the invoke is scheduled, and the client applies the grant synchronously
     * when it receives the PERMISSION_REQUEST frame, so the client has the
     * permission by the time the (settle-delayed) invoke arrives.
     */
    @SuppressWarnings("unchecked")
    private void runMatrixProbeFromFile(String requestId, Player player) {
        if (!testMode) {
            return;
        }
        Path requestFile;
        try {
            requestFile = com.pyjavabridge.util.ProbePaths.resolveFile(
                    getDataFolder().toPath().resolve("test-requests"), requestId, ".json");
        } catch (IOException | IllegalArgumentException e) {
            writeMatrixResult(requestId, Map.of("status", "fail", "code", "BAD_REQUEST",
                    "message", "Invalid request id"));
            return;
        }
        if (!Files.exists(requestFile)) {
            writeMatrixResult(requestId, Map.of("status", "fail", "code", "REQUEST_NOT_FOUND",
                    "message", "No request spec: " + requestId));
            return;
        }
        try {
            JsonObject spec = gson.fromJson(Files.readString(requestFile), JsonObject.class);
            executeMatrixSpec(requestId, player, spec);
        } catch (Exception e) {
            writeMatrixResult(requestId, Map.of("status", "fail", "code", "BAD_REQUEST",
                    "message", String.valueOf(e.getMessage())));
        }
    }

    private void runMatrixProbe(String requestId, Player player) {
        runMatrixProbeFromFile(requestId, player);
    }

    private void executeMatrixSpec(String requestId, Player player, JsonObject spec) {
        ClientModChannelBridge bridge = getClientModBridge();
        if (bridge == null) {
            writeMatrixResult(requestId, Map.of("status", "fail", "code", "NO_BRIDGE",
                    "message", "Client-mod bridge not available"));
            return;
        }

        long timeout = spec.has("timeout_ms") ? spec.get("timeout_ms").getAsLong() : 5000L;
        long settleMs = spec.has("settle_ms") ? spec.get("settle_ms").getAsLong() : 300L;

        // Fire the permission grant first; the client grants synchronously on
        // receipt, and the packet is written to the channel before the invoke
        // below is scheduled, preserving ordering.
        if (spec.has("grant") && spec.get("grant").isJsonArray()) {
            List<String> grants = new ArrayList<>();
            for (var el : spec.getAsJsonArray("grant")) {
                grants.add(el.getAsString());
            }
            bridge.setPermissions(player, grants, "integration test", false, timeout + 2000);
        }

        String capability = spec.has("capability") && !spec.get("capability").isJsonNull()
                ? spec.get("capability").getAsString() : null;
        Map<String, Object> args = new LinkedHashMap<>();
        if (spec.has("args") && spec.get("args").isJsonObject()) {
            try {
                args = gson.fromJson(spec.get("args"), Map.class);
            } catch (Exception ignored) { }
        }
        final Map<String, Object> finalArgs = args == null ? Map.of() : args;

        long settleTicks = Math.max(1L, (long) Math.ceil(settleMs / 50.0));
        Bukkit.getScheduler().runTaskLater(this, () -> {
            if (capability == null) {
                writeMatrixResult(requestId, Map.of("status", "ok", "note", "grant-only"));
                return;
            }
            bridge.sendCommand(player, capability, finalArgs, null, timeout)
                    .thenAccept(result -> writeMatrixResult(requestId, result))
                    .exceptionally(ex -> {
                        writeMatrixResult(requestId, Map.of("status", "fail", "code", "EXCEPTION",
                                "message", String.valueOf(ex.getMessage())));
                        return null;
                    });
        }, settleTicks);
    }

    private void writeMatrixResult(String requestId, Map<String, Object> result) {
        if (!testMode) {
            return;
        }
        try {
            Path resultsDir = getDataFolder().toPath().resolve("test-results");
            Path resultFile = com.pyjavabridge.util.ProbePaths.resolveFile(resultsDir, "matrix-" + requestId, ".json");
            String json = gson.toJson(result);
            com.pyjavabridge.util.ProbePaths.writeAtomically(resultFile, json.getBytes(StandardCharsets.UTF_8));
        } catch (IOException | IllegalArgumentException e) {
            getLogger().warning("[TESTMODE] Refusing to write matrix result: " + e.getMessage());
        }
    }

    @Override
    public List<String> onTabComplete(CommandSender sender, Command command, String alias, String[] args) {
        if (args.length == 1) {
            return List.of("reload", "debug", "plugins", "watch", "schem");
        }

        if (args.length == 2 && args[0].equalsIgnoreCase("reload")) {
            return new ArrayList<>(instances.keySet());
        }

        if (args[0].equalsIgnoreCase("schem") && sender instanceof Player player) {
            return SchematicCapture.tabComplete(player, args);
        }

        return List.of();
    }

    private String getScriptDescription(Path scriptPath) {
        if (scriptPath == null) {
            return "";
        }
        try {
            List<String> lines = Files.readAllLines(scriptPath, StandardCharsets.UTF_8);
            int i = 0;
            // Skip blank lines and comment lines
            while (i < lines.size()) {
                String trimmed = lines.get(i).trim();
                if (trimmed.isEmpty() || trimmed.startsWith("#")) {
                    i++;
                } else {
                    break;
                }
            }
            if (i >= lines.size()) {
                return "";
            }
            String line = lines.get(i).trim();
            String delimiter = null;
            if (line.startsWith("\"\"\"")) {
                delimiter = "\"\"\"";
            } else if (line.startsWith("'''")) {
                delimiter = "'''";
            }
            if (delimiter == null) {
                return "";
            }
            String after = line.substring(delimiter.length());
            // Single-line docstring: """text"""
            if (after.endsWith(delimiter) && after.length() >= delimiter.length()) {
                return after.substring(0, after.length() - delimiter.length()).strip();
            }
            // Multi-line docstring
            StringBuilder sb = new StringBuilder(after);
            for (int j = i + 1; j < lines.size(); j++) {
                String l = lines.get(j);
                int end = l.indexOf(delimiter);
                if (end >= 0) {
                    sb.append(' ').append(l, 0, end);
                    return sb.toString().strip().replaceAll("\\s+", " ");
                }
                sb.append(' ').append(l.trim());
            }
        } catch (IOException e) {
            getLogger().fine("Could not read script description: " + e.getMessage());
        }
        return "";
    }
}
