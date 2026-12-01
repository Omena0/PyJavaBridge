package com.pyjavabridge.client;

import com.pyjavabridge.PyJavaBridgePlugin;

import org.bukkit.Bukkit;
import org.bukkit.GameMode;
import org.bukkit.entity.Player;
import org.bukkit.plugin.messaging.PluginMessageListener;

import java.io.IOException;
import java.io.OutputStream;
import java.net.Socket;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;

public class ClientModChannelBridge implements PluginMessageListener {
    private final PyJavaBridgePlugin plugin;
    private final ClientModSessionManager sessions = new ClientModSessionManager();
    private final Map<String, Object> requestDataRegistry = new ConcurrentHashMap<>();
    private final Map<UUID, TcpBinding> tcpBindings = new ConcurrentHashMap<>();
    private final Map<UUID, Socket> tcpSockets = new ConcurrentHashMap<>();
    private final Set<String> statusPermissions = ConcurrentHashMap.newKeySet();
    private final Map<String, Map<String, Object>> registeredScripts = new ConcurrentHashMap<>();
    private final Map<String, Map<String, Object>> registeredResources = new ConcurrentHashMap<>();
    private final Map<UUID, PermissionBatch> permissionBatches = new ConcurrentHashMap<>();

    /** A bound play-session TCP connection for one player. */
    public record TcpBinding(Socket socket, OutputStream out) { }

    public ClientModChannelBridge(PyJavaBridgePlugin plugin) {
        this.plugin = plugin;
    }

    public void registerChannels() {
        var messenger = plugin.getServer().getMessenger();
        messenger.registerIncomingPluginChannel(plugin, ClientModProtocol.CHANNEL, this);
        messenger.registerOutgoingPluginChannel(plugin, ClientModProtocol.CHANNEL);
        // No fallback login negotiation — all negotiation occurs over the
        // client_mod plugin channel once the client handshake is complete.
    }

    public void shutdown() {
        var messenger = plugin.getServer().getMessenger();
        try {
            messenger.unregisterIncomingPluginChannel(plugin, ClientModProtocol.CHANNEL);
            messenger.unregisterOutgoingPluginChannel(plugin, ClientModProtocol.CHANNEL);
        } catch (IllegalArgumentException ignored) {
            // TCP transport never registered plugin channels.
        }

        for (Player player : Bukkit.getOnlinePlayers()) {
            sessions.remove(player.getUniqueId());
        }
        for (TcpBinding binding : tcpBindings.values()) {
            try {
                binding.socket().close();
            } catch (IOException ignored) {
            }
        }
        tcpBindings.clear();
        tcpSockets.clear();
        permissionBatches.clear();
    }

    /** Start the server->client read loop for a bound TCP play session. */
    public void startTcpReader(Player player, Socket socket) {
        UUID uuid = player.getUniqueId();
        Thread thread = new Thread(() -> {
            try {
                socket.setSoTimeout(120_000);
                java.io.InputStream in = socket.getInputStream();
                while (!socket.isClosed()) {
                    byte[] frame = ClientModTcpCodec.readFrame(in);
                    if (frame == null) break;
                    Player online = Bukkit.getPlayer(uuid);
                    if (online == null) break;
                    onTcpFrame(online, frame);
                }
            } catch (java.net.SocketTimeoutException timeout) {
                plugin.getLogger().info("Client mod TCP session idle timeout for " + player.getName());
            } catch (IOException ex) {
                if (!socket.isClosed()) plugin.getLogger().info("Client mod TCP session closed for " + player.getName() + ": " + ex.getMessage());
            } finally {
                tcpSockets.remove(uuid);
                tcpBindings.remove(uuid);
                socketClose(socket);
                ClientModSessionManager.SessionState session = sessions.get(uuid);
                if (session != null) session.setConnected(false);
            }
        }, "PyJavaBridge-ClientModRead-" + player.getName());
        thread.setDaemon(true);
        thread.start();
    }

    public boolean hasTcpSession(Player player) {
        return player != null && tcpSockets.containsKey(player.getUniqueId());
    }

    /** Attach an authenticated TCP play session to an online player. */
    public void bindTcpSession(Player player, Object owner, Socket socket) {
        Player online = Bukkit.getPlayer(player.getUniqueId());
        if (online == null) {
            throw new IllegalStateException("Player is not online");
        }
        try {
            OutputStream out = socket.getOutputStream();
            TcpBinding previous = tcpBindings.put(online.getUniqueId(), new TcpBinding(socket, out));
            tcpSockets.put(online.getUniqueId(), socket);
            if (previous != null && previous.socket() != socket) {
                try { previous.socket().close(); } catch (IOException ignored) { }
            }
            ClientModSessionManager.SessionState session = sessions.getOrCreate(online.getUniqueId());
            session.grantedCapabilities().clear();
            session.setConnected(true);
            session.setProtocolVersion(ClientModProtocol.TCP_PROTOCOL_VERSION);
            plugin.getLogger().info("Client mod TCP session bound for " + online.getName());
        } catch (IOException ex) {
            throw new IllegalStateException("Could not open TCP session output: " + ex.getMessage(), ex);
        }
    }

    /** Decode and dispatch a frame that arrived over an already-bound TCP session. */
    public void onTcpFrame(Player player, byte[] frameBytes) {
        ClientModSessionManager.SessionState session = sessions.getOrCreate(player.getUniqueId());
        try {
            ClientModTcpCodec.Decoded decoded = ClientModTcpCodec.decode(frameBytes);
            handleIncomingFrame(player, decoded.packetType(), decoded.requestId(), decoded.body());
        } catch (Exception ex) {
            int malformed = session.recordMalformedFrame();
            plugin.getLogger().warning("Client mod TCP frame rejected from " + player.getName()
                    + " reason=" + sanitize(ex.getMessage()) + " malformed_count=" + malformed);
        }
    }

    public void registerGlobalScript(String name, String source, boolean autoStart,
            Map<String, Object> metadata, List<String> capabilities) {
        if (name == null || name.isBlank()) throw new IllegalArgumentException("Script name is required");
        Map<String, Object> entry = new LinkedHashMap<>();
        entry.put("name", name);
        entry.put("source", source == null ? "" : source);
        entry.put("auto_start", autoStart);
        entry.put("metadata", metadata == null ? Map.of() : metadata);
        entry.put("capabilities", capabilities == null ? List.of() : capabilities);
        entry.put("hash", sha256(source == null ? "" : source));
        registeredScripts.put(name, entry);
        if (capabilities != null) {
            for (String capability : capabilities) {
                if (capability != null && !capability.isBlank()) statusPermissions.add(capability);
            }
        }
        plugin.getLogger().info("Client mod global script registered: " + name);
    }

    public Map<String, Object> globalScript(String name) {
        return name == null ? null : registeredScripts.get(name);
    }

    public List<String> registeredScriptCapabilities() {
        Set<String> caps = ConcurrentHashMap.newKeySet();
        caps.addAll(statusPermissions);
        if (!registeredScripts.isEmpty()) caps.add("script.run");
        for (Map<String, Object> script : registeredScripts.values()) {
            Object value = script.get("capabilities");
            if (value instanceof List<?> list) for (Object cap : list) caps.add(String.valueOf(cap));
        }
        return new ArrayList<>(caps);
    }

    public void registerResource(String name, String dataBase64, String contentType) {
        if (name == null || name.isBlank()) throw new IllegalArgumentException("Resource name is required");
        Map<String, Object> entry = new LinkedHashMap<>();
        entry.put("name", name);
        entry.put("data", dataBase64 == null ? "" : dataBase64);
        entry.put("content_type", contentType == null ? "application/octet-stream" : contentType);
        entry.put("hash", sha256(dataBase64 == null ? "" : dataBase64));
        registeredResources.put(name, entry);
        statusPermissions.add("resources.fetch");
        plugin.getLogger().info("Client mod resource registered: " + name);
    }

    public void unregisterResource(String name) {
        if (name != null) registeredResources.remove(name);
    }

    public Map<String, Map<String, Object>> statusResources() {
        Map<String, Map<String, Object>> out = new LinkedHashMap<>();
        for (Map.Entry<String, Map<String, Object>> e : registeredResources.entrySet()) {
            Map<String, Object> summary = new LinkedHashMap<>(e.getValue());
            summary.remove("data");
            out.put(e.getKey(), summary);
        }
        return out;
    }

    public void syncScripts(Player player) {
        if (!isClientAvailable(player)) return;
        List<Map<String, Object>> manifest = new ArrayList<>();
        for (Map<String, Object> script : registeredScripts.values()) {
            Map<String, Object> summary = new LinkedHashMap<>(script);
            summary.remove("source");
            manifest.add(summary);
        }
        List<Map<String, Object>> resourceManifest = new ArrayList<>();
        for (Map<String, Object> resource : registeredResources.values()) {
            Map<String, Object> summary = new LinkedHashMap<>(resource);
            summary.remove("data");
            resourceManifest.add(summary);
        }
        if (!resourceManifest.isEmpty()) {
            try {
                sendPacket(player, ClientModProtocol.RESOURCE_MANIFEST, 0, Map.of("resources", resourceManifest));
            } catch (IOException ex) {
                plugin.getLogger().warning("Failed to send resource manifest: " + ex.getMessage());
            }
        }
        if (!manifest.isEmpty()) {
            try {
                sendPacket(player, ClientModProtocol.SCRIPT_MANIFEST, 0, Map.of("scripts", manifest));
            } catch (IOException ex) {
                plugin.getLogger().warning("Failed to send script manifest: " + ex.getMessage());
            }
            List<String> caps = registeredScriptCapabilities();
            if (!caps.isEmpty()) {
                setPermissions(player, caps, "Client scripts", true, 60_000L);
            }
        }
    }

    private static String sha256(String value) {
        try {
            byte[] digest = java.security.MessageDigest.getInstance("SHA-256")
                    .digest(value.getBytes(java.nio.charset.StandardCharsets.UTF_8));
            return java.util.HexFormat.of().formatHex(digest);
        } catch (Exception ex) {
            throw new IllegalStateException(ex);
        }
    }

    public void registerStatusScript(String name, String source, Map<String, Object> metadata,
            List<String> capabilities) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("Status script name is required");
        }
        registerGlobalScript(name, source, true, metadata, capabilities);
        plugin.getLogger().info("Client mod status script registered: " + name);
    }

    public void unregisterStatusScript(String name) {
        if (name != null) registeredScripts.remove(name);
    }

    public void registerStatusPermissions(List<String> capabilities) {
        if (capabilities == null) return;
        for (String capability : capabilities) {
            if (capability != null && !capability.isBlank()) statusPermissions.add(capability);
        }
    }

    public void unregisterStatusPermissions(List<String> capabilities) {
        if (capabilities == null) return;
        for (String capability : capabilities) statusPermissions.remove(capability);
    }

    public Map<String, Map<String, Object>> statusScripts() {
        return new LinkedHashMap<>(registeredScripts);
    }

    public List<String> statusPermissions() {
        return new ArrayList<>(statusPermissions);
    }

    public boolean isClientAvailable(Player player) {
        if (player == null) {
            return false;
        }

        ClientModSessionManager.SessionState session = sessions.get(player.getUniqueId());
        return (session != null && session.connected()) || tcpSockets.containsKey(player.getUniqueId());
    }

    public CompletableFuture<Map<String, Object>> sendCommand(Player player, String capability, Map<String, Object> args,
            String handle, long timeoutMs) {
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("capability", capability);
        body.put("args", args == null ? Map.of() : args);
        if (handle != null && !handle.isBlank()) {
            body.put("handle", handle);
        }
        return sendRequest(player, ClientModProtocol.COMMAND_REQUEST, body, timeoutMs);
    }

    public CompletableFuture<Map<String, Object>> sendData(Player player, String channel, Map<String, Object> payload,
            long timeoutMs) {
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("channel", channel);
        body.put("payload", payload == null ? Map.of() : payload);
        return sendRequest(player, ClientModProtocol.CUSTOM_DATA, body, timeoutMs);
    }

    public CompletableFuture<Map<String, Object>> registerScript(Player player, String name, String source,
            boolean autoStart, Map<String, Object> metadata, long timeoutMs) {
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("name", name);
        body.put("source", source);
        body.put("auto_start", autoStart);
        body.put("metadata", metadata == null ? Map.of() : metadata);
        return sendRequest(player, ClientModProtocol.SCRIPT_REGISTER, body, timeoutMs);
    }

    private static final class PermissionBatch {
        final int requestId;
        final CompletableFuture<Map<String, Object>> future;
        final Set<String> capabilities = new LinkedHashSet<>();
        String reason = "";
        boolean remember;

        PermissionBatch(int requestId, CompletableFuture<Map<String, Object>> future) {
            this.requestId = requestId;
            this.future = future;
        }
    }

    public CompletableFuture<Map<String, Object>> setPermissions(Player player, List<String> capabilities, String reason,
            boolean rememberPrompt, long timeoutMs) {
        if (player == null) {
            return CompletableFuture.completedFuture(Map.of("status", "fail", "code", "INVALID_PLAYER"));
        }
        UUID uuid = player.getUniqueId();
        PermissionBatch batch = permissionBatches.get(uuid);
        if (batch != null && !batch.future.isDone()) {
            if (capabilities != null) batch.capabilities.addAll(capabilities);
            if (reason != null && !reason.isBlank()) batch.reason = reason;
            batch.remember |= rememberPrompt;
            Map<String, Object> merged = new LinkedHashMap<>();
            merged.put("capabilities", new ArrayList<>(batch.capabilities));
            merged.put("reason", batch.reason);
            merged.put("remember_prompt", batch.remember);
            try {
                sendPacket(player, ClientModProtocol.PERMISSION_REQUEST, batch.requestId, merged);
            } catch (IOException ex) {
                batch.future.complete(Map.of("status", "fail", "code", "CLIENT_SEND_FAILED", "message", String.valueOf(ex.getMessage())));
            }
            return batch.future;
        }

        ClientModSessionManager.SessionState session = sessions.getOrCreate(uuid);
        if (!session.connected() || (!tcpBindings.isEmpty() && !tcpBindings.containsKey(uuid))) {
            return CompletableFuture.completedFuture(Map.of(
                    "status", "fail", "code", "CLIENT_MOD_UNAVAILABLE", "message", "Client mod is not connected"));
        }
        Map<String, Object> body = new LinkedHashMap<>();
        List<String> caps = capabilities == null ? List.of() : capabilities;
        body.put("capabilities", caps);
        body.put("reason", reason == null ? "" : reason);
        body.put("remember_prompt", rememberPrompt);

        int requestId = session.nextRequestId();
        CompletableFuture<Map<String, Object>> future = new CompletableFuture<>();
        session.pending().put(requestId, future);
        session.storeRequestBody(requestId, body);
        try {
            sendPacket(player, ClientModProtocol.PERMISSION_REQUEST, requestId, body);
        } catch (IOException ex) {
            session.pending().remove(requestId);
            session.takeRequestBody(requestId);
            future.complete(Map.of("status", "fail", "code", "CLIENT_SEND_FAILED", "message", String.valueOf(ex.getMessage())));
            return future;
        }
        PermissionBatch created = new PermissionBatch(requestId, future);
        if (capabilities != null) created.capabilities.addAll(capabilities);
        created.reason = reason == null ? "" : reason;
        created.remember = rememberPrompt;
        permissionBatches.put(uuid, created);
        return future;
    }

    public List<String> getPermissions(Player player) {
        if (player == null) {
            return List.of();
        }

        ClientModSessionManager.SessionState session = sessions.get(player.getUniqueId());
        if (session == null) {
            plugin.getLogger().info("Client mod permissions for " + player.getName() + ": no session");
            return List.of();
        }

        List<String> granted = new ArrayList<>(session.grantedCapabilities());
        plugin.getLogger().info("Client mod permissions for " + player.getName()
                + ": connected=" + session.connected() + " granted=" + granted);
        return granted;
    }

    public List<Integer> getPendingRequestIds(Player player) {
        if (player == null) {
            return List.of();
        }

        ClientModSessionManager.SessionState session = sessions.get(player.getUniqueId());
        if (session == null) {
            return List.of();
        }

        return session.getPendingRequestIds();
    }

    public void registerRequestData(String key, Object value) {
        if (key == null || key.isBlank()) {
            return;
        }

        requestDataRegistry.put(key, value);
    }

    public void unregisterRequestData(String key) {
        if (key == null || key.isBlank()) {
            return;
        }

        requestDataRegistry.remove(key);
    }

    public void onPlayerQuit(org.bukkit.entity.Player player) {
        if (player == null) return;
        java.util.UUID uuid = player.getUniqueId();
        TcpBinding binding = tcpBindings.remove(uuid);
        Socket boundSocket = tcpSockets.remove(uuid);
        if (binding != null) socketClose(binding.socket());
        if (boundSocket != null) socketClose(boundSocket);
        sessions.remove(uuid);
        plugin.getLogger().info("Client mod session cleared for " + player.getName());
    }

    @Override
    public void onPluginMessageReceived(String channel, Player player, byte[] message) {
        if (!ClientModProtocol.CHANNEL.equals(channel) || player == null) {
            return;
        }

        ClientModSessionManager.SessionState session = sessions.getOrCreate(player.getUniqueId());
        int length = message == null ? 0 : message.length;
        if (length > plugin.getClientModMaxFrameBytes()) {
            logThrottled(session, "oversized frame from " + player.getName() + " (" + length + " bytes)");
            return;
        }
        if (!session.rateLimiter().allow(length, plugin.getClientModMaxFramesPerSecond(),
                plugin.getClientModMaxBytesPerSecond(), System.nanoTime())) {
            logThrottled(session, "rate limit exceeded for " + player.getName());
            return;
        }

        try {
            ClientModFrameCodec.Frame frame;
            try {
                frame = ClientModFrameCodec.decodeFrame(message);
            } catch (Exception rawDecodeEx) {
                byte[] stripped = stripVarIntPrefix(message);
                if (stripped == null) {
                    throw rawDecodeEx;
                }
                frame = ClientModFrameCodec.decodeFrame(stripped);
            }
            handleIncomingFrame(player, frame.packetType(), frame.requestId(), frame.body());
        } catch (Exception ex) {
            int malformed = session.recordMalformedFrame();
            // Do not log attacker-controlled payload bytes at normal levels.
            plugin.getLogger().warning("Client mod frame rejected from " + player.getName()
                    + " len=" + length + " reason=" + sanitize(ex.getMessage())
                    + " malformed_count=" + malformed);
            if (plugin.isDebugEnabled()) {
                plugin.getLogger().fine("Client mod payload preview: " + hexPreview(message, 32));
            }
        }
    }

    private void logThrottled(ClientModSessionManager.SessionState session, String message) {
        int count = session.recordMalformedFrame();
        if (count <= 3 || (count & 0xFF) == 0) {
            plugin.getLogger().warning("Client mod: " + message + " (count=" + count + ")");
        }
    }

    private static void socketClose(Socket socket) {
        try { socket.close(); } catch (IOException ignored) { }
    }

    private static String sanitize(String value) {
        if (value == null) {
            return "unknown";
        }
        String cleaned = value.replaceAll("[\\r\\n\\t]", " ");
        return cleaned.length() > 160 ? cleaned.substring(0, 160) + "..." : cleaned;
    }

    private static byte[] stripVarIntPrefix(byte[] payload) {
        if (payload == null || payload.length < 2) {
            return null;
        }

        int value = 0;
        int len = 0;
        int shift = 0;
        int maxBytes = Math.min(5, payload.length);
        for (int i = 0; i < maxBytes; i++) {
            int b = payload[i] & 0xFF;
            value |= (b & 0x7F) << shift;
            len++;
            if ((b & 0x80) == 0) {
                break;
            }
            shift += 7;
        }

        if (len <= 0 || len >= payload.length) {
            return null;
        }

        int remaining = payload.length - len;
        if (value != remaining || value < 0 || value > ClientModProtocol.MAX_BODY_BYTES) {
            return null;
        }

        byte[] stripped = new byte[remaining];
        System.arraycopy(payload, len, stripped, 0, remaining);
        return stripped;
    }

    private void handleIncomingFrame(Player player, int packetType, int requestId, Map<String, Object> body) {
        UUID uuid = player.getUniqueId();
        ClientModSessionManager.SessionState session = sessions.getOrCreate(uuid);

        switch (packetType) {
            case ClientModProtocol.HELLO_ACK -> {
                // A new client handshake starts a new consent scope. Without
                // this, a restarted/reloaded client can start with no grants
                // while the server still reports the previous session's list.
                session.grantedCapabilities().clear();
                session.setConnected(true);
                session.setProtocolVersion(ClientModProtocol.PROTOCOL_VERSION);
                plugin.getLogger().info("Client mod handshake reset permissions for " + player.getName());
            }
            case ClientModProtocol.PERMISSION_DECISION -> {
                // Consent decisions are advisory client state, but they must at
                // least correspond to a request this server actually issued.
                if (!session.pending().containsKey(requestId)) {
                    plugin.getLogger().fine("Ignoring stale/unknown PERMISSION_DECISION req="
                            + requestId + " from " + player.getName());
                    return;
                }
                Map<String, Object> decision = withRequestedCapabilities(session, requestId, body);
                updateGrantedCapabilities(session, decision);
                completePending(session, requestId, decision);
                permissionBatches.remove(uuid);
                plugin.emitClientModPermissionEvent(player, decision);
            }
            case ClientModProtocol.COMMAND_RESPONSE, ClientModProtocol.SCRIPT_RESULT ->
                    completePending(session, requestId, body);
                case ClientModProtocol.CUSTOM_DATA -> {
                    if (requestId > 0) {
                        // Treat as a response to a previous request only.
                        completePending(session, requestId, body);
                    } else {
                        // Unsolicited push from client: deliver to scripts.
                        handleCustomData(player, body);
                    }
                }
            case ClientModProtocol.ERROR -> completePending(session, requestId, body);
            case ClientModProtocol.RESOURCE_REQUEST -> {
                Object names = body.get("names");
                if (names instanceof List<?> list) {
                    for (Object value : list) {
                        Map<String, Object> resource = registeredResources.get(String.valueOf(value));
                        if (resource != null) {
                            try {
                                sendPacket(player, ClientModProtocol.RESOURCE_DATA, 0, resource);
                            } catch (IOException ex) {
                                plugin.getLogger().warning("Failed to send resource: " + ex.getMessage());
                            }
                        }
                    }
                }
            }
            case ClientModProtocol.SCRIPT_SOURCE_REQUEST -> {
                Object names = body.get("names");
                if (names instanceof List<?> list) {
                    for (Object value : list) {
                        Map<String, Object> script = registeredScripts.get(String.valueOf(value));
                        if (script != null) {
                            Map<String, Object> payload = new LinkedHashMap<>(script);
                            payload.remove("hash");
                            try {
                                sendPacket(player, ClientModProtocol.SCRIPT_REGISTER, 0, payload);
                            } catch (IOException ex) {
                                plugin.getLogger().warning("Failed to send script source: " + ex.getMessage());
                            }
                        }
                    }
                }
            }
            default -> {
                // ignore unknown packet types for forward compatibility
            }
        }
    }

    private void handleCustomData(Player player, Map<String, Object> body) {
        Object requestKeyObj = body.get("request_key");
        if (requestKeyObj instanceof String requestKey && !requestKey.isBlank()) {
            Map<String, Object> response = new LinkedHashMap<>();
            response.put("request_key", requestKey);

            if (requestDataRegistry.containsKey(requestKey)) {
                response.put("status", "ok");
                response.put("value", requestDataRegistry.get(requestKey));
            } else {
                response.put("status", "fail");
                response.put("message", "No request data registered for key: " + requestKey);
                response.put("code", "DATA_KEY_NOT_FOUND");
            }

            try {
                sendPacket(player, ClientModProtocol.CUSTOM_DATA, 0, response);
            } catch (IOException ex) {
                plugin.getLogger().warning("Failed to send request() data response: " + ex.getMessage());
            }
            return;
        }

        plugin.emitClientModDataEvent(player, body);
    }

    private CompletableFuture<Map<String, Object>> sendRequest(Player player, int packetType, Map<String, Object> body,
            long timeoutMs) {
        if (player == null) {
            return CompletableFuture.completedFuture(Map.of(
                    "status", "fail",
                    "code", "INVALID_PLAYER",
                    "message", "Player is required"
            ));
        }

        ClientModSessionManager.SessionState session = sessions.getOrCreate(player.getUniqueId());
        if (!session.connected()) {
            return CompletableFuture.completedFuture(Map.of(
                    "status", "fail",
                    "code", "CLIENT_MOD_UNAVAILABLE",
                    "message", "Client mod is not connected"
            ));
        }
        if (!tcpBindings.isEmpty() && !tcpBindings.containsKey(player.getUniqueId())) {
            return CompletableFuture.completedFuture(Map.of(
                    "status", "fail",
                    "code", "CLIENT_MOD_UNAVAILABLE",
                    "message", "Client mod TCP session is not bound"
            ));
        }
        if (session.pending().size() >= plugin.getClientModMaxPendingRequests()) {
            return CompletableFuture.completedFuture(Map.of(
                    "status", "fail",
                    "code", "CLIENT_BUSY",
                    "message", "Too many pending client requests"
            ));
        }

        int requestId = session.nextRequestId();
        CompletableFuture<Map<String, Object>> future = new CompletableFuture<>();
        session.pending().put(requestId, future);
        // Store the request body so server-side chat/command handlers can
        // synthesize a response later if needed.
        session.storeRequestBody(requestId, body);

        try {
            sendPacket(player, packetType, requestId, body);
        } catch (IOException ex) {
            session.pending().remove(requestId);
            session.takeRequestBody(requestId);
            future.complete(Map.of(
                    "status", "fail",
                    "code", "CLIENT_ENCODE_ERROR",
                    "message", ex.getMessage() == null ? "Failed to encode frame" : ex.getMessage()
            ));
            return future;
        }

        long safeTimeoutMs = Math.max(50L, timeoutMs);
        long timeoutTicks = Math.max(1L, (long) Math.ceil(safeTimeoutMs / 50.0));

        Bukkit.getScheduler().runTaskLater(plugin, () -> {
            CompletableFuture<Map<String, Object>> pending = session.pending().remove(requestId);
            if (pending != null && !pending.isDone()) {
                session.takeRequestBody(requestId);
                pending.complete(Map.of(
                        "status", "fail",
                        "code", "CLIENT_TIMEOUT",
                        "message", "No response from client within timeout"
                ));
            }
        }, timeoutTicks);

        return future;
    }

    private void sendPacket(Player player, int packetType, int requestId, Map<String, Object> body) throws IOException {
        byte[] payload = ClientModFrameCodec.encodeFrame(packetType, 0, requestId, body);
        TcpBinding binding = tcpBindings.get(player.getUniqueId());
        if (binding != null) {
            ClientModTcpCodec.writeFrame(binding.out(), ClientModTcpCodec.encode(packetType, 0, requestId, body));
            if (plugin.isDebugEnabled()) {
                plugin.getLogger().fine("Sent client_mod TCP packet to " + player.getName()
                        + " type=" + packetType + " req=" + requestId);
            }
            return;
        }
        // Detailed payload diagnostics are debug-only; normal logs carry shape only.
        if (plugin.isDebugEnabled()) {
            try {
                plugin.getLogger().fine(
                        "Sending client_mod packet to " + player.getName()
                                + " type=" + packetType
                                + " req=" + requestId
                                + " len=" + payload.length
                                + " payload_hex=" + hexPreview(payload, 16)
                );
            } catch (Throwable t) {
                plugin.getLogger().fine(
                        "Sending client_mod packet to " + player.getName()
                                + " type=" + packetType
                                + " req=" + requestId
                                + " len=" + payload.length
                );
            }
        }

        byte[] wrapped = encodeWithVarIntPrefix(payload);
        player.sendPluginMessage(plugin, ClientModProtocol.CHANNEL, wrapped);
    }

    private static byte[] encodeWithVarIntPrefix(byte[] payload) {
        int len = payload == null ? 0 : payload.length;
        int value = len;

        // compute varint length
        int varIntLen = 0;
        do {
            value >>>= 7;
            varIntLen++;
        } while (value != 0);

        byte[] out = new byte[varIntLen + len];

        // write varint
        value = len;
        int idx = 0;
        do {
            int temp = value & 0x7F;
            value >>>= 7;
            if (value != 0) temp |= 0x80;
            out[idx++] = (byte) temp;
        } while (value != 0);

        if (len > 0) System.arraycopy(payload, 0, out, idx, len);
        return out;
    }

    private static String hexPreview(byte[] payload, int maxBytes) {
        if (payload == null || payload.length == 0) {
            return "";
        }

        int max = Math.max(0, Math.min(maxBytes, payload.length));
        StringBuilder sb = new StringBuilder(max * 3 + 3);
        for (int i = 0; i < max; i++) {
            sb.append(String.format("%02X", payload[i] & 0xFF));
            if (i < max - 1) {
                sb.append(' ');
            }
        }
        if (payload.length > max) {
            sb.append("...");
        }
        return sb.toString();
    }

    private void completePending(ClientModSessionManager.SessionState session, int requestId, Map<String, Object> body) {
        session.takeRequestBody(requestId);
        CompletableFuture<Map<String, Object>> future = session.pending().remove(requestId);
        if (future != null) {
            future.complete(body == null ? Map.of("status", "ok") : body);
        } else {
            int pendingSize = session.pending().size();
            // Duplicate or late/forged responses are expected under attack; do not
            // emit a warning per message.
            plugin.getLogger().fine("No pending client_mod request found for req=" + requestId
                    + " (pendingSize=" + pendingSize + ")");
        }
    }

    /**
     * Handle a server-side synthetic permission decision (e.g. from chat/click).
     * This reconstructs the PERMISSION_DECISION payload and completes the
     * pending request as if the client had sent the plugin-channel frame.
     *
     * @return true only when a matching pending request owned by {@code player}
     *         existed and was completed.
     */
    public boolean handlePermissionDecisionFromChat(Player player, int requestId, boolean allowed, boolean remember) {
        if (player == null) return false;
        ClientModSessionManager.SessionState session = sessions.get(player.getUniqueId());
        if (session == null || !session.pending().containsKey(requestId)) {
            return false;
        }

        Map<String, Object> original = session.takeRequestBody(requestId);
        if (original == null) {
            // Stale request: drop any recorded pending future without claiming success.
            completePending(session, requestId, Map.of(
                    "status", "fail",
                    "code", "REQUEST_STALE",
                    "message", "Permission request is no longer pending"
            ));
            return false;
        }

        java.util.List<String> granted = new ArrayList<>();
        if (allowed && original.get("capabilities") instanceof java.util.List<?> caps) {
            for (Object v : caps) {
                if (v != null) granted.add(String.valueOf(v));
            }
        }

        Map<String, Object> payload = new LinkedHashMap<>();
        payload.put("status", "ok");
        payload.put("allowed", allowed);
        payload.put("remember", remember);
        payload.put("granted_capabilities", allowed ? granted : List.of());

        // Update session and complete pending future just like an incoming frame
        updateGrantedCapabilities(session, payload);
        completePending(session, requestId, payload);
        plugin.emitClientModPermissionEvent(player, payload);
        return true;
    }

    /**
     * Consent is tracked per session as advisory client state only. It must not
     * be used to authorise server-side privileged operations; those must check
     * the player's real server permissions independently.
     */
    private void updateGrantedCapabilities(ClientModSessionManager.SessionState session, Map<String, Object> payload) {
        if (payload == null) {
            return;
        }

        // A decision replaces the previous consent set. A deny (or a decision
        // without a grant list) must clear old grants, not leave them stale.
        session.grantedCapabilities().clear();
        Object grantedObj = payload.get("granted_capabilities");
        if (grantedObj instanceof List<?> list) {
            for (Object value : list) {
                if (value != null) {
                    session.grantedCapabilities().add(String.valueOf(value));
                }
            }
        }
    }

    /**
     * Restrict a client-reported grant list to capabilities the server actually
     * requested, so a stale/hostile client cannot claim arbitrary grants.
     */
    private Map<String, Object> withRequestedCapabilities(ClientModSessionManager.SessionState session,
            int requestId, Map<String, Object> body) {
        Map<String, Object> original = session.requestBody(requestId);
        if (original == null || !(original.get("capabilities") instanceof List<?> requested)) {
            return body == null ? Map.of() : body;
        }
        Map<String, Object> filtered = new LinkedHashMap<>(body == null ? Map.of() : body);
        if (filtered.get("granted_capabilities") instanceof List<?> claimed) {
            java.util.Set<String> allowed = new java.util.HashSet<>();
            for (Object cap : requested) {
                if (cap != null) allowed.add(String.valueOf(cap));
            }
            List<String> granted = new ArrayList<>();
            for (Object cap : claimed) {
                if (cap != null && allowed.contains(String.valueOf(cap))) {
                    granted.add(String.valueOf(cap));
                }
            }
            filtered.put("granted_capabilities", granted);
        }
        return filtered;
    }
}
