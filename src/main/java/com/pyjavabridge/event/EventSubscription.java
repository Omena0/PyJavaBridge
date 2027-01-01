package com.pyjavabridge.event;

import com.pyjavabridge.PyJavaBridgePlugin;
import com.pyjavabridge.BridgeInstance;

import org.bukkit.event.Event;
import org.bukkit.event.EventPriority;
import org.bukkit.event.HandlerList;
import org.bukkit.event.Listener;
import org.bukkit.plugin.EventExecutor;
import org.bukkit.plugin.RegisteredListener;

import java.lang.reflect.Method;
import java.lang.reflect.Modifier;
import java.util.Locale;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.TimeUnit;

public class EventSubscription implements Listener {
    // Cache resolved event classes to avoid repeated Class.forName() calls.
    private static final ConcurrentHashMap<String, Class<? extends Event>> eventClassCache = new ConcurrentHashMap<>();

    // Historical event names and acronym-heavy names do not always follow the
    // normal snake_case -> PascalCase conversion. Keep their compatibility
    // aliases explicit instead of leaking those irregularities into callers.
    private static final Map<String, String> EVENT_CLASS_ALIASES = Map.of(
            "player_channel_register", "PlayerRegisterChannelEvent",
            "player_channel_unregister", "PlayerUnregisterChannelEvent",
            "gs4_query", "GS4QueryEvent",
            "chunk_generate", "ChunkPopulateEvent"
    );

    // Paper and Bukkit sometimes publish concrete event classes with the same
    // simple name. Resolve those names to an explicit class so package-search
    // order cannot silently select the wrong event type.
    private static final Map<String, String> EVENT_CLASS_FQCN_ALIASES = Map.ofEntries(
            Map.entry("tnt_prime", "com.destroystokyo.paper.event.block.TNTPrimeEvent"),
            Map.entry("bukkit_tnt_prime", "org.bukkit.event.block.TNTPrimeEvent"),
            Map.entry("entity_knockback_by_entity", "com.destroystokyo.paper.event.entity.EntityKnockbackByEntityEvent"),
            Map.entry("bukkit_entity_knockback_by_entity", "org.bukkit.event.entity.EntityKnockbackByEntityEvent"),
            Map.entry("prepare_grindstone", "com.destroystokyo.paper.event.inventory.PrepareGrindstoneEvent"),
            Map.entry("bukkit_prepare_grindstone", "org.bukkit.event.inventory.PrepareGrindstoneEvent"),
            Map.entry("player_recipe_book_click", "com.destroystokyo.paper.event.player.PlayerRecipeBookClickEvent"),
            Map.entry("bukkit_player_recipe_book_click", "org.bukkit.event.player.PlayerRecipeBookClickEvent"),
            Map.entry("bell_ring", "io.papermc.paper.event.block.BellRingEvent"),
            Map.entry("bukkit_bell_ring", "org.bukkit.event.block.BellRingEvent"),
            Map.entry("entity_knockback", "io.papermc.paper.event.entity.EntityKnockbackEvent"),
            Map.entry("bukkit_entity_knockback", "org.bukkit.event.entity.EntityKnockbackEvent")
    );

    private final PyJavaBridgePlugin pluginRef;
    private final Class<?> eventClass;
    private final EventPriority priority;
    private final AtomicLong lastTick = new AtomicLong(-1);
    private final AtomicLong lastDispatchNano = new AtomicLong(Long.MIN_VALUE);
    private final EventExecutor executor;
    private final boolean ignoreCancelled;

    public EventSubscription(PyJavaBridgePlugin plugin, BridgeInstance instance, String eventName,
            boolean oncePerTick, EventPriority priority, long throttleMs)
            throws ClassNotFoundException {
        this(plugin, instance, eventName, oncePerTick, priority, throttleMs, null, false);
    }

    public EventSubscription(PyJavaBridgePlugin plugin, BridgeInstance instance, String eventName,
            boolean oncePerTick, EventPriority priority, long throttleMs, Class<? extends Event> overrideClass)
            throws ClassNotFoundException {
        this(plugin, instance, eventName, oncePerTick, priority, throttleMs, overrideClass, false);
    }

    public EventSubscription(PyJavaBridgePlugin plugin, BridgeInstance instance, String eventName,
            boolean oncePerTick, EventPriority priority, long throttleMs, Class<? extends Event> overrideClass,
            boolean ignoreCancelled)
            throws ClassNotFoundException {
        this(plugin, instance, eventName, oncePerTick, priority, throttleMs, overrideClass, ignoreCancelled, null);
    }

    public EventSubscription(PyJavaBridgePlugin plugin, BridgeInstance instance, String eventName,
            boolean oncePerTick, EventPriority priority, long throttleMs, Class<? extends Event> overrideClass,
            boolean ignoreCancelled, Long syncTimeoutOverrideMs)
            throws ClassNotFoundException {
        this.pluginRef = plugin;
        this.eventClass = overrideClass != null ? overrideClass : resolveEventClass(eventName);
        this.priority = priority != null ? priority : EventPriority.NORMAL;
        this.ignoreCancelled = ignoreCancelled;
        final BridgeInstance instanceRef = instance;
        final String eventNameRef = eventName;
        final boolean oncePerTickRef = oncePerTick;
        final long throttleMsRef = throttleMs;
        final Long syncTimeoutOverrideMsRef = syncTimeoutOverrideMs;
        this.executor = (listener, event) -> {
            if (!eventClass.isInstance(event)) {
                return;
            }
            if (!instanceRef.isRunning()) {
                return;
            }
            if (oncePerTickRef) {
                long tick = pluginRef.getCurrentTick();
                long previous = lastTick.getAndSet(tick);
                if (tick == previous) {
                    return;
                }
            }
            if (throttleMsRef > 0) {
                long now = System.nanoTime();
                long throttleNanos = TimeUnit.MILLISECONDS.toNanos(throttleMsRef);
                while (true) {
                    long previous = lastDispatchNano.get();
                    if (previous != Long.MIN_VALUE && now - previous < throttleNanos) {
                        return;
                    }
                    if (lastDispatchNano.compareAndSet(previous, now)) {
                        break;
                    }
                }
            }
            instanceRef.sendEvent(event, eventNameRef, syncTimeoutOverrideMsRef);
        };
    }

    public void register() {
        HandlerList handlerList = resolveHandlerList(this.eventClass);
        RegisteredListener listener = new RegisteredListener(this, this.executor, this.priority, this.pluginRef, this.ignoreCancelled);
        handlerList.register(listener);
    }

    public void unregister() {
        HandlerList.unregisterAll(this);
    }

    public static Class<? extends Event> resolveExplicitEventClass(String className, ClassLoader classLoader)
            throws ClassNotFoundException {
        Class<?> clazz = Class.forName(className, false, classLoader);
        if (!Event.class.isAssignableFrom(clazz) || Modifier.isAbstract(clazz.getModifiers())) {
            throw new ClassNotFoundException(className + " is not a concrete Bukkit event type");
        }
        try {
            Method handlerList = clazz.getDeclaredMethod("getHandlerList");
            if (!Modifier.isPublic(handlerList.getModifiers()) || !Modifier.isStatic(handlerList.getModifiers())
                    || !HandlerList.class.isAssignableFrom(handlerList.getReturnType())) {
                throw new ClassNotFoundException(className + " does not expose a static HandlerList getHandlerList()");
            }
        } catch (NoSuchMethodException ex) {
            throw new ClassNotFoundException(className + " does not expose a static HandlerList getHandlerList()", ex);
        }
        @SuppressWarnings("unchecked")
        Class<? extends Event> eventType = (Class<? extends Event>) clazz;
        return eventType;
    }

    static Class<? extends Event> resolveEventClass(String eventName) throws ClassNotFoundException {
        String key = eventName.toLowerCase(Locale.ROOT);
        Class<? extends Event> cached = eventClassCache.get(key);
        if (cached != null) return cached;

        if (key.equals("server_boot")) {
            eventClassCache.put(key, org.bukkit.event.server.ServerLoadEvent.class);
            return org.bukkit.event.server.ServerLoadEvent.class;
        }

        String classKey = key.endsWith("_event") ? key.substring(0, key.length() - "_event".length()) : key;
        String eventClassName = EVENT_CLASS_ALIASES.getOrDefault(
                key,
                EVENT_CLASS_ALIASES.getOrDefault(classKey, toPascalCase(classKey) + "Event")
        );

        String fullyQualifiedName = EVENT_CLASS_FQCN_ALIASES.get(key);
        if (fullyQualifiedName != null) {
            try {
                Class<?> clazz = Class.forName(fullyQualifiedName);
                if (!Event.class.isAssignableFrom(clazz)) {
                    throw new ClassNotFoundException(fullyQualifiedName + " is not a Bukkit event");
                }
                @SuppressWarnings("unchecked")
                Class<? extends Event> resolved = (Class<? extends Event>) clazz;
                eventClassCache.put(key, resolved);
                return resolved;
            } catch (ClassNotFoundException exception) {
                throw new ClassNotFoundException(
                        "Event class " + fullyQualifiedName + " for alias " + eventName + " was not found",
                        exception
                );
            }
        }
        String[] packages = new String[] {
                // Bukkit / Spigot API packages.
                "org.bukkit.event.player.",
                "org.bukkit.event.block.",
                "org.bukkit.event.entity.",
                "org.bukkit.event.inventory.",
                "org.bukkit.event.server.",
                "org.bukkit.event.world.",
                "org.bukkit.event.weather.",
                "org.bukkit.event.vehicle.",
                "org.bukkit.event.hanging.",
                "org.bukkit.event.enchantment.",
                "org.bukkit.event.command.",
                "org.bukkit.event.raid.",
                "org.bukkit.event.",
                "org.spigotmc.event.player.",

                // Paper API packages. More specific packages precede their parents.
                "io.papermc.paper.event.connection.configuration.",
                "io.papermc.paper.event.connection.",
                "io.papermc.paper.event.packet.",
                "io.papermc.paper.event.player.",
                "io.papermc.paper.event.block.",
                "io.papermc.paper.event.entity.",
                "io.papermc.paper.event.inventory.",
                "io.papermc.paper.event.server.",
                "io.papermc.paper.event.world.border.",
                "io.papermc.paper.event.world.",
                "io.papermc.paper.event.",
                "io.papermc.paper.threadedregions.",

                // Legacy Paper package names remain part of the 1.21.11 API.
                "com.destroystokyo.paper.event.brigadier.",
                "com.destroystokyo.paper.event.profile.",
                "com.destroystokyo.paper.loottable.",
                "com.destroystokyo.paper.event.block.",
                "com.destroystokyo.paper.event.entity.",
                "com.destroystokyo.paper.event.inventory.",
                "com.destroystokyo.paper.event.player.",
                "com.destroystokyo.paper.event.server.",
                "com.destroystokyo.paper.event."
        };

        for (String pkg : packages) {
            try {
                Class<?> clazz = Class.forName(pkg + eventClassName);
                if (Event.class.isAssignableFrom(clazz)) {
                    @SuppressWarnings("unchecked")
                    Class<? extends Event> resolved = (Class<? extends Event>) clazz;
                    eventClassCache.put(key, resolved);
                    return resolved;
                }
            } catch (ClassNotFoundException ignored) { }
        }
        throw new ClassNotFoundException("Event not found for " + eventName);
    }

    private static HandlerList resolveHandlerList(Class<?> type) {
        if (!Event.class.isAssignableFrom(type)) {
            throw new IllegalStateException("Type is not a Bukkit event: " + type.getName());
        }

        try {
            Method method = type.getMethod("getHandlerList");
            if (!Modifier.isStatic(method.getModifiers())
                    || !HandlerList.class.isAssignableFrom(method.getReturnType())) {
                throw new IllegalStateException("Event type has an invalid getHandlerList(): " + type.getName());
            }
            Object value = method.invoke(null);
            if (value instanceof HandlerList) {
                return (HandlerList) value;
            }
        } catch (ReflectiveOperationException ex) {
            throw new IllegalStateException("Unable to resolve handler list for event type: " + type.getName(), ex);
        }

        throw new IllegalStateException("Event type does not expose static getHandlerList(): " + type.getName());
    }

    static String toPascalCase(String value) {
        StringBuilder builder = new StringBuilder();
        for (String part : value.split("_")) {
            if (part.isEmpty()) {
                continue;
            }
            builder.append(part.substring(0, 1).toUpperCase(Locale.ROOT)).append(part.substring(1));
        }
        return builder.toString();
    }
}
