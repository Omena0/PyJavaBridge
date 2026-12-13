package com.pyjavabridge;

import static org.junit.jupiter.api.Assertions.assertNotNull;

import java.io.BufferedReader;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;

import org.junit.jupiter.api.Test;

class BridgePackageManifestTest {
    @Test
    void everyManifestEntryHasAClasspathResource() throws Exception {
        ClassLoader loader = getClass().getClassLoader();
        try (InputStream stream = loader.getResourceAsStream("python/bridge/MANIFEST")) {
            assertNotNull(stream, "bridge package manifest must be packaged");
            try (BufferedReader reader = new BufferedReader(
                    new InputStreamReader(stream, StandardCharsets.UTF_8))) {
                String line;
                while ((line = reader.readLine()) != null) {
                    String path = line.trim();
                    if (path.isEmpty() || path.startsWith("#")) continue;
                    assertNotNull(loader.getResource("python/bridge/" + path),
                            "missing bridge package resource: " + path);
                }
            }
        }
    }
}
