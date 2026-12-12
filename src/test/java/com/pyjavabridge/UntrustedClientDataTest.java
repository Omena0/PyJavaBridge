package com.pyjavabridge;

import static org.junit.jupiter.api.Assertions.assertSame;

import com.pyjavabridge.client.UntrustedClientData;
import org.junit.jupiter.api.Test;

import java.util.Map;

class UntrustedClientDataTest {
    @Test
    void retainsTheOriginalClientPayload() {
        Map<String, Object> input = Map.of("__handle__", 314, "__type__", "Player");
        assertSame(input, new UntrustedClientData(input).value());
    }
}
