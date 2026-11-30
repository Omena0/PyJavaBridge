package com.pyjavabridge.client;

import org.junit.jupiter.api.Test;

import java.util.HashSet;
import java.util.Set;

import static org.junit.jupiter.api.Assertions.*;

/** Protocol constant invariants (shared client/server wire contract). */
class ClientModProtocolTest {

    @Test
    void magicAndVersionPinned() {
        assertEquals(0x504A, ClientModProtocol.MAGIC, "MAGIC is part of the wire contract");
        assertEquals(1, ClientModProtocol.PROTOCOL_VERSION, "PROTOCOL_VERSION change is a breaking change");
        assertTrue(ClientModProtocol.MAX_BODY_BYTES > 0);
    }

    @Test
    void packetTypesAreUniqueAndInByteRange() {
        int[] types = {
                ClientModProtocol.HELLO, ClientModProtocol.HELLO_ACK,
                ClientModProtocol.COMMAND_REQUEST, ClientModProtocol.COMMAND_RESPONSE,
                ClientModProtocol.PERMISSION_REQUEST, ClientModProtocol.PERMISSION_DECISION,
                ClientModProtocol.SCRIPT_REGISTER, ClientModProtocol.SCRIPT_RESULT,
                ClientModProtocol.CUSTOM_DATA, ClientModProtocol.ERROR, ClientModProtocol.HEARTBEAT,
        };
        Set<Integer> seen = new HashSet<>();
        for (int t : types) {
            assertTrue(t >= 0 && t <= 0xFF, "packet type in u8 range: " + t);
            assertTrue(seen.add(t), "duplicate packet type: " + t);
        }
    }
}
