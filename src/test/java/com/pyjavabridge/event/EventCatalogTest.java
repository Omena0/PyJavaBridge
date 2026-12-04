package com.pyjavabridge.event;

import org.bukkit.event.Event;
import org.junit.jupiter.api.Test;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * Keeps the developer-facing event catalogue aligned with the Paper API
 * version used by this build. The CLI is intentionally a static index, while
 * subscriptions resolve against the classes available at runtime.
 */
class EventCatalogTest {
    private static final Pattern EVENT_ENTRY = Pattern.compile(
            "^    \"([a-z0-9_]+)\": \\{",
            Pattern.MULTILINE
    );

    private static final Set<String> SYNTHETIC_EVENTS = Set.of("tick");

    @Test
    void everyCliEventResolvesToAnEventClass() throws Exception {
        String cli = Files.readString(Path.of("pjb"));
        Matcher matcher = EVENT_ENTRY.matcher(cli);
        List<String> unresolved = new ArrayList<>();
        int count = 0;

        while (matcher.find()) {
            String name = matcher.group(1);
            count++;
            if (SYNTHETIC_EVENTS.contains(name)) {
                continue;
            }

            try {
                Class<? extends Event> resolved = EventSubscription.resolveEventClass(name);
                if (resolved == null) {
                    unresolved.add(name + " (null)");
                }
            } catch (ClassNotFoundException exception) {
                unresolved.add(name + " (" + exception.getMessage() + ")");
            }
        }

        assertTrue(count >= 400, "The Paper 1.21.11 event catalogue unexpectedly shrank: " + count);
        assertTrue(unresolved.isEmpty(),
                "CLI event names that cannot be subscribed to: " + String.join(", ", unresolved));
    }

    @Test
    void eventCatalogueContainsNoDuplicateNames() throws Exception {
        String cli = Files.readString(Path.of("pjb"));
        Matcher matcher = EVENT_ENTRY.matcher(cli);
        List<String> names = new ArrayList<>();

        while (matcher.find()) {
            names.add(matcher.group(1));
        }

        Set<String> unique = new HashSet<>(names);
        assertEquals(names.size(), unique.size(), "Duplicate keys in the CLI event catalogue");
    }

    @Test
    void compatibilityAliasesResolveToTheirPaperEventTypes() throws Exception {
        assertEquals(
                "org.bukkit.event.server.ServerLoadEvent",
                EventSubscription.resolveEventClass("server_boot").getName()
        );
        assertEquals(
                "org.bukkit.event.player.PlayerRegisterChannelEvent",
                EventSubscription.resolveEventClass("player_channel_register").getName()
        );
        assertEquals(
                "org.bukkit.event.player.PlayerUnregisterChannelEvent",
                EventSubscription.resolveEventClass("player_channel_unregister").getName()
        );
        assertEquals(
                "org.bukkit.event.block.TNTPrimeEvent",
                EventSubscription.resolveEventClass("tnt_prime").getName()
        );
    }
}
