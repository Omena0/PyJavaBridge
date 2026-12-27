package com.pyjavabridge.event;

import org.bukkit.event.Event;
import org.bukkit.event.HandlerList;
import org.junit.jupiter.api.Test;

import java.lang.reflect.Modifier;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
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

    private static final Map<String, String> EVENT_NAME_ALIASES = Map.of(
            "org.bukkit.event.player.PlayerRegisterChannelEvent", "player_channel_register",
            "org.bukkit.event.player.PlayerUnregisterChannelEvent", "player_channel_unregister",
            "org.bukkit.event.block.TNTPrimeEvent", "bukkit_tnt_prime",
            "org.bukkit.event.entity.EntityKnockbackByEntityEvent", "bukkit_entity_knockback_by_entity",
            "org.bukkit.event.inventory.PrepareGrindstoneEvent", "bukkit_prepare_grindstone",
            "org.bukkit.event.player.PlayerRecipeBookClickEvent", "bukkit_player_recipe_book_click",
            "org.bukkit.event.block.BellRingEvent", "bukkit_bell_ring",
            "org.bukkit.event.entity.EntityKnockbackEvent", "bukkit_entity_knockback",
            "com.destroystokyo.paper.event.server.GS4QueryEvent", "gs4_query"
    );

    @Test
    void everyCliEventResolvesToAnEventClass() throws Exception {
        Set<String> names = readCliEvents();
        List<String> unresolved = new ArrayList<>();

        for (String name : names) {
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

        assertTrue(names.size() >= 400,
                "The Paper 1.21.11 event catalogue unexpectedly shrank: " + names.size());
        assertTrue(unresolved.isEmpty(),
                "CLI event names that cannot be subscribed to: " + String.join(", ", unresolved));
    }

    @Test
    void eventCatalogueContainsNoDuplicateNames() throws Exception {
        List<String> names = readCliEventList();
        Set<String> unique = new HashSet<>(names);
        assertEquals(names.size(), unique.size(), "Duplicate keys in the CLI event catalogue");
    }

    @Test
    void everyConcretePaperEventWithAHandlerListAppearsInTheCli() throws Exception {
        Set<String> cliNames = readCliEvents();
        List<String> missing = new ArrayList<>();
        List<String> unresolved = new ArrayList<>();

        for (String className : paperEventClasses()) {
            String name = EVENT_NAME_ALIASES.getOrDefault(className, toSnakeCase(className));
            if (!cliNames.contains(name)) {
                missing.add(className + " (expected CLI name: " + name + ")");
                continue;
            }

            try {
                String resolved = EventSubscription.resolveEventClass(name).getName();
                if (!className.equals(resolved)) {
                    unresolved.add(name + " resolved to " + resolved + " instead of " + className);
                }
            } catch (ClassNotFoundException exception) {
                unresolved.add(name + " could not resolve: " + exception.getMessage());
            }
        }

        assertTrue(missing.isEmpty(),
                "Paper event classes missing from ./pjb events: " + String.join(", ", missing));
        assertTrue(unresolved.isEmpty(),
                "Paper event classes not correctly resolved by the subscription system: "
                        + String.join(", ", unresolved));
    }

    @Test
    void explicitEventTypesRequireAConcreteEventWithAStaticHandlerList() throws Exception {
        assertEquals(
                org.bukkit.event.player.PlayerJoinEvent.class,
                EventSubscription.resolveExplicitEventClass(
                        org.bukkit.event.player.PlayerJoinEvent.class.getName(), Event.class.getClassLoader())
        );
        assertThrows(ClassNotFoundException.class, () ->
                EventSubscription.resolveExplicitEventClass(String.class.getName(), Event.class.getClassLoader()));
        assertThrows(ClassNotFoundException.class, () ->
                EventSubscription.resolveExplicitEventClass(Event.class.getName(), Event.class.getClassLoader()));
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
                "com.destroystokyo.paper.event.block.TNTPrimeEvent",
                EventSubscription.resolveEventClass("tnt_prime").getName()
        );
        assertEquals(
                "org.bukkit.event.block.TNTPrimeEvent",
                EventSubscription.resolveEventClass("bukkit_tnt_prime").getName()
        );
        assertEquals(
                "com.destroystokyo.paper.event.server.GS4QueryEvent",
                EventSubscription.resolveEventClass("gs4_query").getName()
        );
        assertEquals(
                "org.bukkit.event.world.ChunkPopulateEvent",
                EventSubscription.resolveEventClass("chunk_generate").getName()
        );
    }

    private static Set<String> readCliEvents() throws Exception {
        return new TreeSet<>(readCliEventList());
    }

    private static List<String> readCliEventList() throws Exception {
        String cli = Files.readString(Path.of("pjb"));
        Matcher matcher = EVENT_ENTRY.matcher(cli);
        List<String> names = new ArrayList<>();

        while (matcher.find()) {
            names.add(matcher.group(1));
        }

        return names;
    }

    private static List<String> paperEventClasses() throws Exception {
        Path paperApi = Path.of(
                Event.class.getProtectionDomain().getCodeSource().getLocation().toURI()
        );
        List<String> events = new ArrayList<>();

        try (ZipFile jar = new ZipFile(paperApi.toFile())) {
            var entries = jar.entries();
            while (entries.hasMoreElements()) {
                ZipEntry entry = entries.nextElement();
                String path = entry.getName();

                if (!path.endsWith("Event.class") || path.contains("$")
                        || !isPaperEventPackage(path)) {
                    continue;
                }

                String className = path.substring(0, path.length() - ".class".length())
                        .replace('/', '.');
                Class<?> candidate;
                try {
                    candidate = Class.forName(className, false, Event.class.getClassLoader());
                } catch (LinkageError | ClassNotFoundException ignored) {
                    continue;
                }

                if (!Event.class.isAssignableFrom(candidate)
                        || Modifier.isAbstract(candidate.getModifiers())) {
                    continue;
                }

                try {
                    var handlerList = candidate.getMethod("getHandlerList");
                    if (!Modifier.isStatic(handlerList.getModifiers())
                            || !HandlerList.class.isAssignableFrom(handlerList.getReturnType())) {
                        continue;
                    }
                } catch (NoSuchMethodException ignored) {
                    continue;
                }

                events.add(className);
            }
        }

        return events;
    }

    private static boolean isPaperEventPackage(String path) {
        return path.startsWith("org/bukkit/event/")
                || path.startsWith("org/spigotmc/event/")
                || path.startsWith("io/papermc/paper/")
                || path.startsWith("com/destroystokyo/paper/");
    }

    private static String toSnakeCase(String className) {
        String simpleName = className.substring(className.lastIndexOf('.') + 1);
        String value = simpleName.substring(0, simpleName.length() - "Event".length());
        value = value.replaceAll("([A-Z]+)([A-Z][a-z])", "$1_$2");
        value = value.replaceAll("([a-z0-9])([A-Z])", "$1_$2");
        return value.toLowerCase(Locale.ROOT);
    }
}
