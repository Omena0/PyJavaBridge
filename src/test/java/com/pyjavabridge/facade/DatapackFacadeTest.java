package com.pyjavabridge.facade;

import com.google.gson.JsonObject;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

class DatapackFacadeTest {
    @TempDir
    Path tempDir;

    @Test
    void registersWorldgenUnderNamespacedCategoryAndPath() {
        DatapackFacade facade = new DatapackFacade(null);
        JsonObject json = new JsonObject();
        json.addProperty("feature", "minecraft:ore");

        facade.registerWorldgen("placed_feature", "example_pack:ores/diamond", json);

        assertEquals(json, facade.worldgenEntries().get("example_pack:placed_feature:ores/diamond"));
    }

    @Test
    void registersTagsWithReplaceAndValues() {
        DatapackFacade facade = new DatapackFacade(null);

        facade.registerTag("item", "example_pack:custom_gems", List.of("minecraft:diamond", "minecraft:emerald"), true);

        JsonObject json = facade.tagEntries().get("example_pack:item:custom_gems");
        assertTrue(json.get("replace").getAsBoolean());
        assertEquals(2, json.getAsJsonArray("values").size());
        assertEquals("minecraft:diamond", json.getAsJsonArray("values").get(0).getAsString());
        assertEquals("minecraft:emerald", json.getAsJsonArray("values").get(1).getAsString());
    }

    @Test
    void rejectsInvalidWorldgenNamesAndTagValues() {
        DatapackFacade facade = new DatapackFacade(null);

        assertThrows(IllegalArgumentException.class,
                () -> facade.registerWorldgen("biome", ":missing_namespace", new JsonObject()));
        assertThrows(IllegalArgumentException.class,
                () -> facade.registerTag("block", "example_pack:bad", List.of(""), false));
        assertThrows(IllegalArgumentException.class,
                () -> facade.registerWorldgen("placed_feature", "example_pack:../../outside", new JsonObject()));
        assertThrows(IllegalArgumentException.class,
                () -> facade.registerWorldgen("../outside", "example_pack:bad", new JsonObject()));
    }

    @Test
    void writesWorldgenAndTagEntriesToDatapackLocations() throws IOException {
        DatapackFacade facade = new DatapackFacade(null);
        JsonObject worldgen = new JsonObject();
        worldgen.addProperty("type", "minecraft:placed_feature");
        facade.registerWorldgen("placed_feature", "example_pack:ores/diamond", worldgen);
        facade.registerTag("item", "example_pack:custom_gems", List.of("minecraft:diamond"), false);

        assertTrue(facade.writeWorldgenAndTagEntries(tempDir));
        assertEquals(worldgen.toString(), Files.readString(tempDir.resolve(
                "data/example_pack/worldgen/placed_feature/ores/diamond.json")));
        assertEquals("{\"replace\":false,\"values\":[\"minecraft:diamond\"]}",
                Files.readString(tempDir.resolve("data/example_pack/tags/item/custom_gems.json")));
    }
}
