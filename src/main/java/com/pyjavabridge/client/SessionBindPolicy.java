package com.pyjavabridge.client;

import java.util.Map;
import java.util.UUID;
import java.util.function.Function;
import java.util.function.Predicate;

/** Decides whether a TCP SESSION_HELLO may bind to an online player. Pure logic, no Bukkit types. */
public final class SessionBindPolicy {
    private SessionBindPolicy() {
    }

    public record OnlinePlayer(UUID uuid, String address) {
    }

    public record Outcome(boolean bound, String code, String message) {
        public Map<String, Object> toBody(String name) {
            if (bound) {
                return Map.of("status", "ok", "player", name, "bound", true);
            }
            return Map.of("status", "fail", "code", code, "message", message);
        }
    }

    public static Outcome evaluate(boolean onlineMode, boolean allowOfflineMode, Object nonce,
            Predicate<String> consumeNonce, Object name, Object uuid,
            Function<String, OnlinePlayer> onlinePlayer, String sourceHost) {
        if (!onlineMode && !allowOfflineMode) {
            return fail("OFFLINE_MODE_UNSUPPORTED", "Client mod sessions are not supported on offline-mode servers");
        }
        if (!(nonce instanceof String issued) || !consumeNonce.test(issued)) {
            return fail("INVALID_NONCE", "Status nonce missing, unknown, or already used");
        }
        if (!(name instanceof String playerName) || !(uuid instanceof String uuidText)) {
            return fail("INVALID_SESSION", "SESSION_HELLO requires name and uuid");
        }
        OnlinePlayer player = onlinePlayer.apply(playerName);
        if (player == null || player.uuid() == null || !player.uuid().toString().equalsIgnoreCase(uuidText)) {
            return fail("PLAYER_NOT_ONLINE", "No matching online player for this session");
        }
        String expectedHost = player.address() == null ? "" : player.address();
        if (!expectedHost.isEmpty() && sourceHost != null && !sourceHost.isEmpty() && !expectedHost.equals(sourceHost)) {
            return fail("SOURCE_ADDRESS_MISMATCH", "TCP source address does not match the Minecraft connection");
        }
        return new Outcome(true, null, null);
    }

    private static Outcome fail(String code, String message) {
        return new Outcome(false, code, message);
    }
}
