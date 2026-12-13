package com.pyjavabridge;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import org.junit.jupiter.api.Test;

class UntrustedClientDataTest {
    @Test
    void returnEnvelopeMarksClientDataAsUntrusted() {
        JsonObject result = JsonParser.parseString("{\"__handle__\":314,\"__type__\":\"Player\"}").getAsJsonObject();

        JsonObject response = BridgeInstance.buildReturnMessage(7, result, true);

        assertEquals("return", response.get("type").getAsString());
        assertEquals(7, response.get("id").getAsInt());
        assertEquals(result, response.getAsJsonObject("result"));
        assertTrue(response.get("result_untrusted").getAsBoolean());
    }
}
