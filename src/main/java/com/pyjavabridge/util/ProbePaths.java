package com.pyjavabridge.util;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.regex.Pattern;

/**
 * Filesystem helpers for the test-only probe interfaces.
 *
 * <p>Request identifiers are never allowed to select arbitrary paths. They are
 * restricted to a conservative token alphabet, resolved directly under a fixed
 * directory, and verified to stay inside that directory after symlink
 * resolution.</p>
 */
public final class ProbePaths {
    /** Safe request identifier: letters, digits, underscore and dash only. */
    public static final Pattern REQUEST_ID = Pattern.compile("[A-Za-z0-9_-]{1,128}");

    /** Safe probe case name: letters, digits and underscore only. */
    public static final Pattern CASE_NAME = Pattern.compile("[A-Za-z0-9_]{1,64}");

    private ProbePaths() {
    }

    public static boolean isValidRequestId(String id) {
        return id != null && REQUEST_ID.matcher(id).matches();
    }

    public static boolean isValidCaseName(String name) {
        return name != null && CASE_NAME.matcher(name).matches();
    }

    public static void requireValidRequestId(String id) {
        if (!isValidRequestId(id)) {
            throw new IllegalArgumentException("Invalid probe request id");
        }
    }

    public static void requireValidCaseName(String name) {
        if (!isValidCaseName(name)) {
            throw new IllegalArgumentException("Invalid probe case name");
        }
    }

    /**
     * Resolve {@code id + suffix} directly under {@code directory}, rejecting
     * traversal, nested paths, and symlink escapes.
     *
     * @param directory existing fixed directory
     * @param id        validated request identifier
     * @param suffix    fixed suffix such as {@code ".json"}
     */
    public static Path resolveFile(Path directory, String id, String suffix) throws IOException {
        requireValidRequestId(id);
        if (suffix == null || suffix.contains("/") || suffix.contains("\\") || suffix.contains("..")) {
            throw new IllegalArgumentException("Invalid probe file suffix");
        }

        Path base = directory.toAbsolutePath().normalize();
        Path fileName = Path.of(id + suffix);
        Path candidate = base.resolve(fileName).normalize();

        if (!candidate.getParent().equals(base)) {
            throw new IOException("Resolved probe path escaped its directory");
        }

        Files.createDirectories(base);
        Path realBase = base.toRealPath();

        if (Files.isSymbolicLink(candidate)) {
            throw new IOException("Probe path is a symbolic link");
        }
        if (Files.exists(candidate, LinkOption.NOFOLLOW_LINKS)) {
            Path realCandidate = candidate.toRealPath();
            if (!realCandidate.getParent().equals(realBase)) {
                throw new IOException("Probe path escaped its directory");
            }
            return realCandidate;
        }
        return realBase.resolve(fileName.toString());
    }

    /** Atomically replace {@code target} with {@code contents}. */
    public static void writeAtomically(Path target, byte[] contents) throws IOException {
        Path parent = target.toAbsolutePath().getParent();
        if (parent == null) {
            throw new IOException("Probe target has no parent directory");
        }
        Files.createDirectories(parent);
        Path tmp = Files.createTempFile(parent, ".pjb-probe-", ".tmp");
        try {
            Files.write(tmp, contents);
            try {
                Files.move(tmp, target, StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING);
            } catch (java.nio.file.AtomicMoveNotSupportedException e) {
                Files.move(tmp, target, StandardCopyOption.REPLACE_EXISTING);
            }
        } finally {
            Files.deleteIfExists(tmp);
        }
    }
}
