package com.pyjavabridge.client;

import com.pyjavabridge.PyJavaBridgePlugin;

import org.bukkit.Bukkit;
import org.bukkit.entity.Player;

import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.net.SocketException;
import java.net.SocketTimeoutException;
import java.security.SecureRandom;
import java.util.Base64;
import java.util.HexFormat;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;

/**
 * proto-v2 TCP endpoint. Carries the unchanged logical client_mod packets and
 * also answers authenticated custom server-list status requests.
 */
public final class ClientModTcpServer {
    private final PyJavaBridgePlugin plugin;
    private final Set<ClientModConnection> connections = ConcurrentHashMap.newKeySet();
    private static final long NONCE_TTL_MS = 60_000L;
    private static final int MAX_ISSUED_NONCES = 8_192;
    private static final long STATUS_WINDOW_TTL_MS = 10 * 60_000L;
    private static final int MAX_STATUS_WINDOWS = 4_096;

    private record NonceGrant(String username, UUID uuid, String sourceHost, long expiresAtMs) { }

    private final java.util.concurrent.ConcurrentHashMap<String, NonceGrant> issuedNonces = new java.util.concurrent.ConcurrentHashMap<>();
    private final java.util.concurrent.ConcurrentHashMap<String, RateWindow> statusWindows = new java.util.concurrent.ConcurrentHashMap<>();
    private long statusRequestCount;
    private long nonceIssueCount;
    private final SecureRandom random = new SecureRandom();
    private final AtomicBoolean running = new AtomicBoolean(false);
    private final AtomicInteger activeBindings = new AtomicInteger();
    private ExecutorService acceptThread;
    private ServerSocket serverSocket;
    private volatile int boundPort;

    public ClientModTcpServer(PyJavaBridgePlugin plugin) {
        this.plugin = plugin;
    }

    public void start(String bindAddress, String configuredPort) throws IOException {
        int port = resolvePort(configuredPort);
        ServerSocket socket = new ServerSocket();
        socket.setReuseAddress(true);
        socket.bind(new InetSocketAddress(bindAddress == null || bindAddress.isBlank() ? "0.0.0.0" : bindAddress, port), 64);
        this.serverSocket = socket;
        this.boundPort = socket.getLocalPort();
        running.set(true);
        acceptThread = Executors.newSingleThreadExecutor(runnable -> {
            Thread thread = new Thread(runnable, "PyJavaBridge-ClientModTCP");
            thread.setDaemon(true);
            return thread;
        });
        acceptThread.submit(this::acceptLoop);
        plugin.getLogger().info("Client mod TCP transport listening on "
                + socket.getInetAddress().getHostAddress() + ":" + boundPort);
    }

    private int resolvePort(String configured) {
        String value = configured == null ? "auto" : configured.trim();
        if (value.isEmpty() || value.equalsIgnoreCase("auto")) {
            return Bukkit.getServer().getPort() + ClientModProtocol.TCP_DEFAULT_PORT_OFFSET;
        }
        int parsed = Integer.parseInt(value);
        if (parsed < 1 || parsed > 65535) {
            throw new IllegalArgumentException("client-mod.tcp.port must be 1..65535 or auto, got " + parsed);
        }
        return parsed;
    }

    public int boundPort() {
        return boundPort;
    }

    private void acceptLoop() {
        while (running.get()) {
            try {
                Socket socket = serverSocket.accept();
                if (connections.size() >= plugin.getClientModMaxConnections()) {
                    socket.close();
                    continue;
                }
                ClientModConnection connection = new ClientModConnection(socket);
                connections.add(connection);
                Thread thread = new Thread(connection::serve, "PyJavaBridge-ClientModConn");
                thread.setDaemon(true);
                thread.start();
            } catch (SocketException closed) {
                return;
            } catch (IOException ex) {
                if (running.get()) plugin.getLogger().warning("Client mod TCP accept failed: " + ex.getMessage());
            }
        }
    }

    public void shutdown() {
        running.set(false);
        try {
            if (serverSocket != null) serverSocket.close();
        } catch (IOException ignored) {
        }
        for (ClientModConnection connection : connections) {
            connection.close();
        }
        connections.clear();
        if (acceptThread != null) acceptThread.shutdownNow();
        issuedNonces.clear();
        plugin.getLogger().info("Client mod TCP transport stopped");
    }

    private static final class RateWindow {
        private long minute = -1L;
        private int count;
        private long lastAccessMs;

        boolean consume(long nowMs) {
            lastAccessMs = nowMs;
            long currentMinute = nowMs / 60_000L;
            if (currentMinute != minute) {
                minute = currentMinute;
                count = 0;
            }
            if (count >= 120) return true;
            count++;
            return false;
        }
    }

    private final class ClientModConnection {
        private final Socket socket;
        private final AtomicBoolean closed = new AtomicBoolean(false);
        private final String remote;
        private volatile boolean handedOff;

        private ClientModConnection(Socket socket) {
            this.socket = socket;
            this.remote = socket.getRemoteSocketAddress() == null ? "unknown" : socket.getRemoteSocketAddress().toString();
        }

        private void serve() {
            try {
                socket.setSoTimeout((int) Math.min(Integer.MAX_VALUE, plugin.getClientModTcpIdleTimeoutMs()));
                InputStream in = socket.getInputStream();
                OutputStream out = socket.getOutputStream();
                boolean first = true;
                while (running.get() && !socket.isClosed()) {
                    byte[] frame = ClientModTcpCodec.readFrame(in);
                    if (frame == null) return;
                    ClientModTcpCodec.Decoded decoded = ClientModTcpCodec.decode(frame);
                    if (first && decoded.packetType() != ClientModProtocol.STATUS_REQUEST
                            && decoded.packetType() != ClientModProtocol.SESSION_HELLO) {
                        reply(out, ClientModProtocol.ERROR, decoded.requestId(), Map.of(
                                "status", "fail", "code", "TRANSPORT_HANDSHAKE_REQUIRED",
                                "message", "First frame must be STATUS_REQUEST or SESSION_HELLO"));
                        return;
                    }
                    first = false;
                    if (!handle(decoded, out)) return;
                }
            } catch (SocketTimeoutException timeout) {
                plugin.getLogger().fine("client-mod TCP idle timeout remote=" + remote);
            } catch (Exception ex) {
                if (running.get()) plugin.getLogger().fine("client-mod TCP connection error remote=" + remote + ": " + ex.getMessage());
            } finally {
                if (!handedOff) {
                    close();
                }
            }
        }

        private boolean handle(ClientModTcpCodec.Decoded decoded, OutputStream out) throws IOException {
            switch (decoded.packetType()) {
                case ClientModProtocol.STATUS_REQUEST -> {
                    reply(out, ClientModProtocol.STATUS_RESPONSE, decoded.requestId(), statusBody(decoded.body()));
                    return false;
                }
                case ClientModProtocol.SESSION_HELLO -> {
                    Map<String, Object> bind = bindSession(decoded.body());
                    reply(out, ClientModProtocol.SESSION_BIND, decoded.requestId(), bind);
                    if ("ok".equals(String.valueOf(bind.get("status")))) {
                        // The bridge reader owns the socket from here. Do not let
                        // serve()'s finally close the just-bound play session.
                        handedOff = true;
                        // Sync only after SESSION_BIND has been written; otherwise
                        // the script manifest is read as the bind response.
                        Player bound = Bukkit.getPlayerExact(String.valueOf(decoded.body().get("name")));
                        if (bound != null && plugin.getClientModBridge() != null) {
                            plugin.getClientModBridge().syncScripts(bound);
                        }
                    }
                    return false;
                }
                case ClientModProtocol.HEARTBEAT -> {
                    Map<String, Object> echo = new LinkedHashMap<>();
                    echo.put("status", "ok");
                    echo.put("server_time", System.currentTimeMillis());
                    reply(out, ClientModProtocol.HEARTBEAT, decoded.requestId(), echo);
                    return true;
                }
                default -> {
                    // Play-session packets keep their v1 bodies; bridge integration
                    // arrives in the next phase of this branch.
                    reply(out, ClientModProtocol.ERROR, decoded.requestId(), Map.of(
                            "status", "fail", "code", "SESSION_NOT_BOUND",
                            "message", "Bind a play session before sending client_mod packets"));
                    return false;
                }
            }
        }

        private Map<String, Object> bindSession(Map<String, Object> body) {
            plugin.getLogger().fine("client-mod SESSION_HELLO remote=" + remote + " body=" + body);
            ClientModChannelBridge bridge = plugin.getClientModBridge();
            if (bridge == null) {
                return Map.of("status", "fail", "code", "CLIENT_MOD_DISABLED", "message", "Client mod is disabled");
            }
            Object nameValue = body.get("name");
            String sourceHost = socket.getInetAddress() == null ? "" : socket.getInetAddress().getHostAddress();
            SessionBindPolicy.Outcome outcome = SessionBindPolicy.evaluate(
                    Bukkit.getOnlineMode(),
                    plugin.getConfig().getBoolean("client-mod.tcp.allow-offline-mode", false),
                    body.get("nonce"),
                    nonce -> consumeNonce(nonce, nameValue, body.get("uuid"), sourceHost),
                    nameValue,
                    body.get("uuid"),
                    name -> {
                        Player online = Bukkit.getPlayerExact(name);
                        if (online == null) return null;
                        String address = online.getAddress() == null ? null
                                : online.getAddress().getAddress().getHostAddress();
                        return new SessionBindPolicy.OnlinePlayer(online.getUniqueId(), address);
                    },
                    sourceHost);
            if (!outcome.bound()) {
                return outcome.toBody(String.valueOf(nameValue));
            }
            Player player = Bukkit.getPlayerExact(String.valueOf(nameValue));
            bridge.bindTcpSession(player, this, socket);
            bridge.startTcpReader(player, socket);
            activeBindings.incrementAndGet();
            return outcome.toBody(String.valueOf(nameValue));
        }

        private boolean statusRateLimited() {
            String host = socket.getInetAddress() == null ? remote : socket.getInetAddress().getHostAddress();
            long now = System.currentTimeMillis();
            synchronized (ClientModTcpServer.this) {
                if ((++statusRequestCount & 0x7fL) == 0L) {
                    statusWindows.entrySet().removeIf(entry ->
                            now - entry.getValue().lastAccessMs > STATUS_WINDOW_TTL_MS);
                }

                RateWindow window = statusWindows.get(host);
                if (window == null) {
                    if (statusWindows.size() >= MAX_STATUS_WINDOWS) return true;
                    window = new RateWindow();
                    statusWindows.put(host, window);
                }
                return window.consume(now);
            }
        }

        private String issueNonce(Map<String, Object> request) {
            Object usernameValue = request.get("username");
            Object uuidValue = request.get("uuid");
            if (!(usernameValue instanceof String username) || username.isBlank()
                    || !(uuidValue instanceof String uuidText)) {
                return null;
            }

            UUID uuid;
            try {
                uuid = UUID.fromString(uuidText);
            } catch (IllegalArgumentException invalidUuid) {
                return null;
            }

            Player player = Bukkit.getPlayerExact(username);
            if (player == null || !player.getUniqueId().equals(uuid)) return null;
            String playerHost = player.getAddress() == null ? ""
                    : player.getAddress().getAddress().getHostAddress();
            String sourceHost = socket.getInetAddress() == null ? "" : socket.getInetAddress().getHostAddress();
            if (playerHost.isBlank() || !playerHost.equals(sourceHost)) return null;

            long now = System.currentTimeMillis();
            synchronized (ClientModTcpServer.this) {
                if ((++nonceIssueCount & 0x3fL) == 0L) {
                    issuedNonces.entrySet().removeIf(entry -> entry.getValue().expiresAtMs() <= now);
                }
                if (issuedNonces.size() >= MAX_ISSUED_NONCES) {
                    issuedNonces.entrySet().removeIf(entry -> entry.getValue().expiresAtMs() <= now);
                    if (issuedNonces.size() >= MAX_ISSUED_NONCES) return null;
                }

                byte[] token = new byte[16];
                random.nextBytes(token);
                String nonce = HexFormat.of().formatHex(token);
                issuedNonces.put(nonce, new NonceGrant(username, uuid, sourceHost, now + NONCE_TTL_MS));
                return nonce;
            }
        }

        private boolean consumeNonce(String nonce, Object nameValue, Object uuidValue, String sourceHost) {
            if (nonce == null) return false;
            NonceGrant grant = issuedNonces.remove(nonce);
            if (grant == null || grant.expiresAtMs() <= System.currentTimeMillis()) return false;
            return grant.username().equals(nameValue)
                    && grant.uuid().toString().equalsIgnoreCase(String.valueOf(uuidValue))
                    && grant.sourceHost().equals(sourceHost);
        }

        private Map<String, Object> statusBody(Map<String, Object> request) {
            Map<String, Object> req = request == null ? Map.of() : request;
            if (statusRateLimited()) {
                return Map.of("status", "fail", "code", "RATE_LIMITED",
                        "message", "Too many status requests from this address; retry later");
            }
            if (!validateStatusRequest(req)) {
                return Map.of("status", "fail", "code", "INVALID_STATUS_REQUEST",
                        "message", "STATUS_REQUEST requires username and a valid client protocol/version");
            }
            Map<String, Object> custom = plugin.requestClientModStatus(remote, req);
            String nonce = issueNonce(req);
            Map<String, Object> response = plugin.clientStatusSnapshot();
            response.putAll(custom);
            if (nonce != null) response.put("nonce", nonce);
            response.put("protocol", ClientModProtocol.TCP_PROTOCOL_VERSION);
            response.put("features", List.of("proto-v2", "tcp-status", "custom-status"));
            response.put("client_reported", req.get("client") == null ? Map.of() : req.get("client"));
            response.put("username", req.get("username") == null ? "" : req.get("username"));
            return response;
        }

        /**
         * Validate a STATUS_REQUEST body. The expected shape is:
         *   { "uuid": "<valid UUID>",
         *     "client": { "username": "<non-blank>",
         *                 "client": { "protocol": 2, "version": "<non-blank>" } } }
         * Returns false for anything malformed so callers can rate-limit.
         */
        private boolean validateStatusRequest(Map<String, Object> request) {
            if (request == null || !(request instanceof Map<?, ?>)) {
                return false;
            }

            // The UUID is optional for status-only probes, but required later
            // before a session-binding nonce can be issued.
            Object uuidObj = request.get("uuid");
            if (uuidObj != null) {
                if (!(uuidObj instanceof String uuidStr) || uuidStr.isBlank()) return false;
                try {
                    UUID.fromString(uuidStr);
                } catch (IllegalArgumentException invalidUuid) {
                    return false;
                }
            }

            Object usernameObj = request.get("username");
            if (!(usernameObj instanceof String)) return false;

            // Match the PJBClient STATUS_REQUEST wire shape:
            // { username, uuid?, client: { protocol, version } }.
            Object clientObj = request.get("client");
            if (!(clientObj instanceof Map<?, ?> clientMap)) return false;
            Object protocolObj = clientMap.get("protocol");
            if (!(protocolObj instanceof Number)
                    || ((Number) protocolObj).intValue() != ClientModProtocol.TCP_PROTOCOL_VERSION) return false;
            Object versionObj = clientMap.get("version");
            if (!(versionObj instanceof String version) || version.isBlank()) return false;

            return true;
        }

        private void reply(OutputStream out, int packetType, int requestId, Map<String, Object> body) throws IOException {
            ClientModTcpCodec.writeFrame(out, ClientModTcpCodec.encode(packetType, 0, requestId, body));
        }

        private void close() {
            if (!closed.compareAndSet(false, true)) return;
            connections.remove(this);
            try {
                socket.close();
            } catch (IOException ignored) {
            }
        }
    }
}
