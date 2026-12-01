package com.pyjavabridge.client;

import org.junit.jupiter.api.Test;

import java.util.HashSet;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicInteger;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class SessionBindPolicyTest {
    private static final UUID ALICE = UUID.fromString("11111111-2222-3333-4444-555555555555");
    private static final UUID MALLORY = UUID.fromString("99999999-8888-7777-6666-555555555555");
    private static final String ALICE_IP = "10.0.0.2";

    private static Set<String> issued(String... nonces) {
        return new HashSet<>(Set.of(nonces));
    }

    private static SessionBindPolicy.Outcome bind(boolean onlineMode, boolean allowOffline, Object nonce,
            Set<String> nonces, Object name, Object uuid,
            SessionBindPolicy.OnlinePlayer player, String sourceHost) {
        return SessionBindPolicy.evaluate(onlineMode, allowOffline, nonce,
                nonces::remove, name, uuid,
                requested -> player != null && requested.equals("alice") ? player : null,
                sourceHost);
    }

    private static SessionBindPolicy.OnlinePlayer alice(String address) {
        return new SessionBindPolicy.OnlinePlayer(ALICE, address);
    }

    @Test
    void validSessionBindsOnlinePlayer() {
        SessionBindPolicy.Outcome out = bind(true, false, "n1", issued("n1"), "alice", ALICE.toString(),
                alice(ALICE_IP), ALICE_IP);
        assertTrue(out.bound());
        assertEquals("ok", out.toBody("alice").get("status"));
    }

    @Test
    void uuidComparisonIgnoresCase() {
        SessionBindPolicy.Outcome out = bind(true, false, "n1", issued("n1"), "alice",
                ALICE.toString().toUpperCase(), alice(ALICE_IP), ALICE_IP);
        assertTrue(out.bound());
    }

    @Test
    void offlineModeRefusedByDefaultWithoutConsumingNonce() {
        Set<String> nonces = issued("n1");
        AtomicInteger consumed = new AtomicInteger();
        SessionBindPolicy.Outcome out = SessionBindPolicy.evaluate(false, false, "n1",
                nonce -> {
                    consumed.incrementAndGet();
                    return nonces.remove(nonce);
                },
                "alice", ALICE.toString(), requested -> alice(ALICE_IP), ALICE_IP);
        assertFalse(out.bound());
        assertEquals("OFFLINE_MODE_UNSUPPORTED", out.code());
        assertEquals(0, consumed.get());
        assertTrue(nonces.contains("n1"));
    }

    @Test
    void offlineModeAllowedOnlyWhenProxyOptIn() {
        SessionBindPolicy.Outcome out = bind(false, true, "n1", issued("n1"), "alice", ALICE.toString(),
                alice(ALICE_IP), ALICE_IP);
        assertTrue(out.bound());
    }

    @Test
    void unauthenticatedSessionWithoutNonceIsRejected() {
        SessionBindPolicy.Outcome out = bind(true, false, null, issued("n1"), "alice", ALICE.toString(),
                alice(ALICE_IP), ALICE_IP);
        assertFalse(out.bound());
        assertEquals("INVALID_NONCE", out.code());
    }

    @Test
    void nonceNeverIssuedIsRejected() {
        SessionBindPolicy.Outcome out = bind(true, false, "forged", issued("n1"), "alice", ALICE.toString(),
                alice(ALICE_IP), ALICE_IP);
        assertEquals("INVALID_NONCE", out.code());
    }

    @Test
    void reusedNonceIsRejectedAndReconnectNeedsFreshNonce() {
        Set<String> nonces = issued("n1", "n2");
        assertTrue(bind(true, false, "n1", nonces, "alice", ALICE.toString(), alice(ALICE_IP), ALICE_IP).bound());
        SessionBindPolicy.Outcome replay = bind(true, false, "n1", nonces, "alice", ALICE.toString(),
                alice(ALICE_IP), ALICE_IP);
        assertEquals("INVALID_NONCE", replay.code());
        assertTrue(bind(true, false, "n2", nonces, "alice", ALICE.toString(), alice(ALICE_IP), ALICE_IP).bound());
    }

    @Test
    void spoofedUsernameWithAnotherUuidIsRejected() {
        SessionBindPolicy.Outcome out = bind(true, false, "n1", issued("n1"), "alice", MALLORY.toString(),
                alice(ALICE_IP), ALICE_IP);
        assertFalse(out.bound());
        assertEquals("PLAYER_NOT_ONLINE", out.code());
    }

    @Test
    void offlinePlayerIsRejected() {
        SessionBindPolicy.Outcome out = bind(true, false, "n1", issued("n1"), "bob", ALICE.toString(),
                alice(ALICE_IP), ALICE_IP);
        assertEquals("PLAYER_NOT_ONLINE", out.code());
    }

    @Test
    void wrongSourceAddressIsRejected() {
        SessionBindPolicy.Outcome out = bind(true, false, "n1", issued("n1"), "alice", ALICE.toString(),
                alice(ALICE_IP), "10.0.0.9");
        assertFalse(out.bound());
        assertEquals("SOURCE_ADDRESS_MISMATCH", out.code());
    }

    @Test
    void unknownPlayerAddressIsBestEffortAndDoesNotBlockBind() {
        SessionBindPolicy.Outcome out = bind(true, false, "n1", issued("n1"), "alice", ALICE.toString(),
                alice(null), "10.0.0.9");
        assertTrue(out.bound());
    }

    @Test
    void missingNameOrUuidIsInvalidSession() {
        assertEquals("INVALID_SESSION", bind(true, false, "n1", issued("n1"), null, ALICE.toString(),
                alice(ALICE_IP), ALICE_IP).code());
        assertEquals("INVALID_SESSION", bind(true, false, "n2", issued("n2"), "alice", null,
                alice(ALICE_IP), ALICE_IP).code());
    }
}
