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
    private final Map<UUID, String> tokensByPlayer = new HashMap<>();
    private final SecureRandom random = new SecureRandom();
    private long issueCount;

    synchronized String issue(String username, UUID uuid, String sourceHost, long nowMs) {
        if (username == null || username.isBlank() || uuid == null
                || sourceHost == null || sourceHost.isBlank()) return null;

        if ((++issueCount & 0x3fL) == 0L || grants.size() >= MAX_ENTRIES) {
            pruneExpired(nowMs);
        }
        String previous = tokensByPlayer.remove(uuid);
        if (previous != null) grants.remove(previous);
        if (grants.size() >= MAX_ENTRIES) return null;

        byte[] token = new byte[16];
        random.nextBytes(token);
        String nonce = java.util.HexFormat.of().formatHex(token);
        grants.put(nonce, new Grant(username, uuid, sourceHost, nowMs + TTL_MS));
        tokensByPlayer.put(uuid, nonce);
        return nonce;
    }

    synchronized boolean consume(String nonce, Object username, Object uuid, String sourceHost, long nowMs) {
        if (nonce == null) return false;
        Grant grant = grants.remove(nonce);
        if (grant == null) return false;
        tokensByPlayer.remove(grant.uuid(), nonce);
        if (grant.expiresAtMs() <= nowMs) return false;
        return grant.username().equals(username)
                && grant.uuid().toString().equalsIgnoreCase(String.valueOf(uuid))
                && grant.sourceHost().equals(sourceHost);
    }

    private void pruneExpired(long nowMs) {
        grants.entrySet().removeIf(entry -> {
            if (entry.getValue().expiresAtMs() > nowMs) return false;
            tokensByPlayer.remove(entry.getValue().uuid(), entry.getKey());
            return true;
        });
    }

    synchronized void revokePlayer(UUID uuid) {
        String nonce = tokensByPlayer.remove(uuid);
        if (nonce != null) grants.remove(nonce);
    }

    synchronized void clear() {
        grants.clear();
        tokensByPlayer.clear();
    }
}
