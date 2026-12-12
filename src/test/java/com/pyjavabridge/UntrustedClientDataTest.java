package com.pyjavabridge;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.google.gson.Gson;
import com.google.gson.JsonObject;
import com.pyjavabridge.client.UntrustedClientData;
import com.pyjavabridge.util.ObjectRegistry;
import org.junit.jupiter.api.Test;

import java.util.Map;

class UntrustedClientDataTest {
    @Test
    void serializesClientValuesInsidePlainDataEnvelope() {
        BridgeSerializer serializer = new BridgeSerializer(new ObjectRegistry(), new Gson(), null);
        Map<String, Object> input = Map.of(
                "payload", Map.of(
                        "__handle__", 314,
                        "__type__", "Player",
                        "name", "Forged"));

        JsonObject encoded = serializer.serialize(new UntrustedClientData(input)).getAsJsonObject();

        assertTrue(encoded.has("__client_data__"));
        JsonObject payload = encoded.getAsJsonObject("__client_data__").getAsJsonObject("payload");
        assertEquals(314, payload.get("__handle__").getAsInt());
        assertEquals("Player", payload.get("__type__").getAsString());
        assertEquals("Forged", payload.get("name").getAsString());
    }
}
