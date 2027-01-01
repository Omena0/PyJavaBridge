package com.pyjavabridge;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class ServerBootGateTest {
    @Test
    void startupScriptReceivesServerBootOnlyOnceAfterStartup() {
        ServerBootGate gate = new ServerBootGate(true);

        assertFalse(gate.claimDelivery(false));
        assertTrue(gate.claimDelivery(true));
        assertFalse(gate.claimDelivery(true));
    }

    @Test
    void reloadedScriptDoesNotReceiveServerBoot() {
        ServerBootGate gate = new ServerBootGate(false);

        assertFalse(gate.claimDelivery(false));
        assertFalse(gate.claimDelivery(true));
    }
}
