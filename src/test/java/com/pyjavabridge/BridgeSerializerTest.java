package com.pyjavabridge;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertInstanceOf;

import com.google.gson.Gson;
import com.google.gson.JsonParser;
import com.pyjavabridge.util.ObjectRegistry;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;

class BridgeSerializerTest {
    @Test
    void deserializeArgsObjectConvertsNestedObjectsAndArraysToMaps() {
        BridgeSerializer serializer = new BridgeSerializer(new ObjectRegistry(), new Gson(), null);
        Map<String, Object> args = serializer.deserializeArgsObject(
                JsonParser.parseString("{\"effects\":[{\"colors\":[\"RED\",[255,0,0]],\"flicker\":true}],\"power\":2}")
                        .getAsJsonObject());

        List<?> effects = assertInstanceOf(List.class, args.get("effects"));
        Map<?, ?> effect = assertInstanceOf(Map.class, effects.get(0));
        List<?> colors = assertInstanceOf(List.class, effect.get("colors"));
        assertEquals("RED", colors.get(0));
        List<?> rgb = assertInstanceOf(List.class, colors.get(1));
        assertEquals(255, ((Number) rgb.get(0)).intValue());
        assertEquals(0, ((Number) rgb.get(1)).intValue());
        assertEquals(0, ((Number) rgb.get(2)).intValue());
        assertEquals(true, effect.get("flicker"));
        assertEquals(2, ((Number) args.get("power")).intValue());
    }
}
