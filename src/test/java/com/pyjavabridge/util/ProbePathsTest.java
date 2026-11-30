package com.pyjavabridge.util;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class ProbePathsTest {

    @TempDir
    Path temp;

    @Test
    void acceptsOnlyConservativeIdentifiers() {
        assertTrue(ProbePaths.isValidRequestId("case-1234-abcd"));
        assertTrue(ProbePaths.isValidRequestId("A_b-0"));
        assertFalse(ProbePaths.isValidRequestId(""));
        assertFalse(ProbePaths.isValidRequestId("../etc/passwd"));
        assertFalse(ProbePaths.isValidRequestId("/etc/passwd"));
        assertFalse(ProbePaths.isValidRequestId("a/b"));
        assertFalse(ProbePaths.isValidRequestId("a\\b"));
        assertFalse(ProbePaths.isValidRequestId("a..b"));
        assertFalse(ProbePaths.isValidRequestId("x".repeat(129)));
        assertFalse(ProbePaths.isValidRequestId("case\u0000"));
    }

    @Test
    void rejectsTraversalNestedAndAbsolutePaths() throws Exception {
        Path base = Files.createDirectories(temp.resolve("requests"));

        assertThrows(IllegalArgumentException.class,
                () -> ProbePaths.resolveFile(base, "../secret", ".json"));
        assertThrows(IllegalArgumentException.class,
                () -> ProbePaths.resolveFile(base, "/etc/passwd", ".json"));
        assertThrows(IllegalArgumentException.class,
                () -> ProbePaths.resolveFile(base, "nested/path", ".json"));
        assertThrows(IllegalArgumentException.class,
                () -> ProbePaths.resolveFile(base, "..\\..\\win", ".json"));
        assertThrows(IllegalArgumentException.class,
                () -> ProbePaths.resolveFile(base, "valid", "/../evil"));
        assertThrows(IllegalArgumentException.class,
                () -> ProbePaths.resolveFile(base, "valid", ".json/../../evil"));
    }

    @Test
    void resolvesDirectChildInsideFixedDirectory() throws Exception {
        Path base = Files.createDirectories(temp.resolve("requests"));
        Path resolved = ProbePaths.resolveFile(base, "case-1", ".json");
        assertEquals(base.toRealPath().resolve("case-1.json"), resolved);
    }

    @Test
    void rejectsSymlinkEscape() throws Exception {
        Path base = Files.createDirectories(temp.resolve("requests"));
        Path outside = Files.createDirectories(temp.resolve("outside"));
        Files.writeString(outside.resolve("secret.json"), "secret");
        Path link = base.resolve("case-1.json");
        try {
            Files.createSymbolicLink(link, outside.resolve("secret.json"));
        } catch (UnsupportedOperationException | IOException e) {
            return; // filesystem does not support symlinks
        }

        assertThrows(IOException.class, () -> ProbePaths.resolveFile(base, "case-1", ".json"));
    }

    @Test
    void atomicWriteReplacesWithoutLeavingTempFiles() throws Exception {
        Path base = Files.createDirectories(temp.resolve("results"));
        Path target = ProbePaths.resolveFile(base, "case-1", ".json");

        ProbePaths.writeAtomically(target, "first".getBytes(java.nio.charset.StandardCharsets.UTF_8));
        ProbePaths.writeAtomically(target, "second".getBytes(java.nio.charset.StandardCharsets.UTF_8));

        assertEquals("second", Files.readString(target));
        try (Stream<Path> entries = Files.list(base)) {
            assertEquals(1, entries.count(), "no temporary files should remain");
        }
    }
}
