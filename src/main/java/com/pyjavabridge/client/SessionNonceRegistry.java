package com.pyjavabridge.client;

import java.security.SecureRandom;
import java.util.HashMap;
import java.util.Map;
import java.util.UUID;

/** Bounded, expiring, single-use grants for binding TCP sockets to players. */
final class SessionNonceRegistry {
    static final long TTL_MS = 60_000L;
    static final int MAX_ENTRIES = 8_192;

    private record Grant(String username, UUID uuid, String sourceHost, long expiresAtMs) { }

    private final Map<String, Grant> grants = new HashMap<>();
    private final SecureRandom random = new SecureRandom();
    private long issueCount;

    synchronized String issue(String username, UUID uuid, String sourceHost, long nowMs) {
        if (username == null || username.isBlank() || uuid == null
                || sourceHost == null || sourceHost.isBlank()) return null;

        if ((++issueCount & 0x3fL) == 0L || grants.size() >= MAX_ENTRIES) {
            grants.entrySet().removeIf(entry -> entry.getValue().expiresAtMs() <= nowMs);
        }
        grants.entrySet().removeIf(entry -> entry.getValue().uuid().equals(uuid));
        if (grants.size() >= MAX_ENTRIES) return null;

        byte[] token = new byte[16];
        random.nextBytes(token);
        String nonce = java.util.HexFormat.of().formatHex(token);
        grants.put(nonce, new Grant(username, uuid, sourceHost, nowMs + TTL_MS));
        return nonce;
    }

    synchronized boolean consume(String nonce, Object username, Object uuid, String sourceHost, long nowMs) {
        if (nonce == null) return false;
        Grant grant = grants.remove(nonce);
        if (grant == null || grant.expiresAtMs() <= nowMs) return false;
        return grant.username().equals(username)
                && grant.uuid().toString().equalsIgnoreCase(String.valueOf(uuid))
                && grant.sourceHost().equals(sourceHost);
    }

    synchronized void revokePlayer(UUID uuid) {
        grants.entrySet().removeIf(entry -> entry.getValue().uuid().equals(uuid));
    }

    synchronized void clear() {
        grants.clear();
    }
}
