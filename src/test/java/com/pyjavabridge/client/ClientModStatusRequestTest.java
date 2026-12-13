package com.pyjavabridge.client;

import org.junit.jupiter.api.Test;

import java.util.Map;
import java.util.UUID;

import static org.junit.jupiter.api.Assertions.*;

class ClientModStatusRequestTest {
    @Test
    void acceptsThePjbClientStatusRequestShape() {
        assertTrue(ClientModStatusRequest.isValid(Map.of(
                "username", "Steve",
                "uuid", "12345678-1234-5678-1234-567812345678",
                "client", Map.of("version", "pjb_client", "protocol", ClientModProtocol.TCP_PROTOCOL_VERSION))));
    }

    @Test
    void acceptsStatusOnlyProbeWithoutUuid() {
        assertTrue(ClientModStatusRequest.isValid(Map.of(
                "username", "",
                "client", Map.of("version", "pjb_client", "protocol", ClientModProtocol.TCP_PROTOCOL_VERSION))));
    }

    @Test
    void rejectsOldNestedClientShapeAndInvalidUuid() {
        assertFalse(ClientModStatusRequest.isValid(Map.of(
                "client", Map.of("username", "Steve", "client", Map.of(
                        "version", "pjb_client", "protocol", ClientModProtocol.TCP_PROTOCOL_VERSION)))));
        assertFalse(ClientModStatusRequest.isValid(Map.of(
                "username", "Steve",
                "uuid", "not-a-uuid",
                "client", Map.of("version", "pjb_client", "protocol", ClientModProtocol.TCP_PROTOCOL_VERSION))));
    }

    @Test
    void nonceIsSingleUseAndBoundToIdentityAndSourceAddress() {
        SessionNonceRegistry registry = new SessionNonceRegistry();
        UUID uuid = UUID.randomUUID();
        String rejected = registry.issue("Steve", uuid, "192.0.2.10", 1_000L);
        assertNotNull(rejected);
        assertFalse(registry.consume(rejected, "Alex", uuid.toString(), "192.0.2.10", 1_001L));

        String accepted = registry.issue("Steve", uuid, "192.0.2.10", 1_002L);
        assertNotNull(accepted);
        assertTrue(registry.consume(accepted, "Steve", uuid.toString(), "192.0.2.10", 1_003L));
        assertFalse(registry.consume(accepted, "Steve", uuid.toString(), "192.0.2.10", 1_004L));
    }

    @Test
    void expiredNonceCannotBeConsumed() {
        SessionNonceRegistry registry = new SessionNonceRegistry();
        UUID uuid = UUID.randomUUID();
        String nonce = registry.issue("Steve", uuid, "192.0.2.10", 1_000L);
        assertNotNull(nonce);
        assertFalse(registry.consume(nonce, "Steve", uuid.toString(), "192.0.2.10",
                1_000L + SessionNonceRegistry.TTL_MS));
    }

    @Test
    void freshTokenReplacesPreviousTokenAndQuitRevokesIt() {
        SessionNonceRegistry registry = new SessionNonceRegistry();
        UUID uuid = UUID.randomUUID();
        String first = registry.issue("Steve", uuid, "192.0.2.10", 1_000L);
        String second = registry.issue("Steve", uuid, "192.0.2.10", 1_001L);

        assertNotNull(first);
        assertNotNull(second);
        assertFalse(registry.consume(first, "Steve", uuid.toString(), "192.0.2.10", 1_002L));
        assertTrue(registry.consume(second, "Steve", uuid.toString(), "192.0.2.10", 1_003L));

        String afterReissue = registry.issue("Steve", uuid, "192.0.2.10", 1_004L);
        registry.revokePlayer(uuid);
        assertFalse(registry.consume(afterReissue, "Steve", uuid.toString(), "192.0.2.10", 1_005L));
    }

    @Test
    void nonceRegistryIsBounded() {
        SessionNonceRegistry registry = new SessionNonceRegistry();
        for (int i = 0; i < SessionNonceRegistry.MAX_ENTRIES; i++) {
            assertNotNull(registry.issue("Player" + i, UUID.randomUUID(), "192.0.2.10", 1_000L));
        }
        assertNull(registry.issue("Overflow", UUID.randomUUID(), "192.0.2.10", 1_001L));
    }
}
