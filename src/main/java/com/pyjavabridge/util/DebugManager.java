package com.pyjavabridge.util;

import org.bukkit.Bukkit;
import org.bukkit.entity.Player;
import org.bukkit.plugin.Plugin;

import java.util.ArrayList;
import java.util.List;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.CopyOnWriteArraySet;
import java.util.logging.Logger;

public class DebugManager {
    // CopyOnWriteArraySet — writes are rare (toggle debug), reads (broadcast) are frequent
    private final Set<UUID> debugPlayers = new CopyOnWriteArraySet<>();
    private volatile boolean consoleDebug = false;
    private volatile Logger logger;
    private volatile Plugin plugin;

    public void setLogger(Logger logger) {
        this.logger = logger;
    }

    public void setPlugin(Plugin plugin) {
        this.plugin = plugin;
    }

    public void addDebugPlayer(UUID playerId) {
        debugPlayers.add(playerId);
    }

    public void removeDebugPlayer(UUID playerId) {
        debugPlayers.remove(playerId);
    }

    public boolean isDebugPlayer(UUID playerId) {
        return debugPlayers.contains(playerId);
    }

    public void setConsoleDebug(boolean enabled) {
        this.consoleDebug = enabled;
    }

    public boolean isConsoleDebug() {
        return consoleDebug;
    }

    public void broadcastErrorToDebugPlayers(String message) {
        deliverToPlayers("\u00a7c[PyJavaBridge] " + message);
    }

    public void broadcastDebug(String message) {
        if (consoleDebug && logger != null) {
            logger.info(message);
        }
        deliverToPlayers("\u00a77" + message);
    }

    /**
     * Bukkit player lookups and messages are not thread-safe. Bridge threads and
     * writer callbacks call this method, so delivery is scheduled on the server
     * thread when necessary.
     */
    private void deliverToPlayers(String message) {
        if (debugPlayers.isEmpty()) {
            return;
        }
        List<UUID> recipients = new ArrayList<>(debugPlayers);
        Runnable task = () -> {
            for (UUID uuid : recipients) {
                Player player = Bukkit.getPlayer(uuid);
                if (player != null) {
                    player.sendMessage(message);
                }
            }
        };
        if (Bukkit.isPrimaryThread()) {
            task.run();
            return;
        }
        Plugin current = plugin;
        if (current == null || !current.isEnabled()) {
            return;
        }
        try {
            Bukkit.getScheduler().runTask(current, task);
        } catch (IllegalStateException ignored) {
            // Server is shutting down; dropping a debug line is preferable to
            // touching Bukkit state from a bridge thread.
        }
    }

    public Set<UUID> getDebugPlayerUuids() {
        return java.util.Collections.unmodifiableSet(new java.util.HashSet<>(debugPlayers));
    }

    public boolean isDebugEnabled() {
        return consoleDebug || !debugPlayers.isEmpty();
    }
}
