package com.pyjavabridge;

import com.google.gson.JsonObject;
import org.bukkit.Bukkit;
import org.bukkit.command.Command;
import org.bukkit.command.CommandMap;
import org.bukkit.command.CommandSender;
import org.bukkit.command.SimpleCommandMap;

import java.lang.reflect.Field;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.logging.Logger;

/**
 * A dynamically registered Bukkit command that forwards execution and
 * tab-completion to the connected Python script via the bridge.
 */
class ScriptCommand extends Command {
    private volatile BridgeInstance instance;
    private String permission;
    private final Map<Integer, List<String>> completions = new HashMap<>();
    private volatile boolean hasDynamicTabComplete = false;

    ScriptCommand(String name, BridgeInstance instance, String description, List<String> aliases, String usage) {
        super(name);
        this.instance = instance;
        setAliases(aliases != null ? aliases : List.of());
        setUsage(usage != null && !usage.isBlank() ? usage : "/" + name);
        if (description != null && !description.isBlank()) {
            setDescription(description);
        }
    }

    void setInstance(BridgeInstance instance) {
        this.instance = instance;
    }

    String getScriptPermission() {
        return permission;
    }

    void setScriptPermission(String permission) {
        this.permission = permission;
    }

    void setCompletions(Map<Integer, List<String>> completions) {
        this.completions.clear();
        if (completions != null) {
            for (Map.Entry<Integer, List<String>> entry : completions.entrySet()) {
                List<String> copied = new ArrayList<>(entry.getValue().size());
                for (String s : entry.getValue()) {
                    copied.add(s);
                }
                this.completions.put(entry.getKey(), copied);
            }
        }
    }

    void setDynamicTabComplete(boolean dynamic) {
        this.hasDynamicTabComplete = dynamic;
    }

    static synchronized void registerScriptCommand(String name, BridgeInstance instance, String permission, Map<Integer, List<String>> completions, boolean hasDynamicTabComplete, String description, List<String> aliases, String usage, Logger logger) {
        CommandMap map = getCommandMap(logger);

        if (map == null) {
            logger.warning("Could not register command: " + name);
            return;
        }

        String commandName = name.toLowerCase(Locale.ROOT);
        boolean rebound = rebindExistingScriptCommands(map, commandName, instance, permission, completions,
                hasDynamicTabComplete, description, aliases, usage, logger);
        if (rebound) {
            return;
        }

        Command existing = map.getCommand(commandName);

        if (existing != null) {
            logger.warning("Command /" + commandName + " already registered by another plugin.");
        }

        ScriptCommand cmd = new ScriptCommand(commandName, instance, description, aliases, usage);
        cmd.setScriptPermission(permission);
        cmd.setCompletions(completions);
        cmd.setDynamicTabComplete(hasDynamicTabComplete);
        map.register("pyjavabridge", cmd);
    }

    @SuppressWarnings("unchecked")
    private static boolean rebindExistingScriptCommands(CommandMap map, String commandName,
            BridgeInstance instance, String permission, Map<Integer, List<String>> completions,
            boolean hasDynamicTabComplete, String description, List<String> aliases, String usage, Logger logger) {
        Command existing = map.getCommand(commandName);
        if (existing instanceof ScriptCommand directScriptCommand
                && !directScriptCommand.getName().equalsIgnoreCase(commandName)) {
            existing = null; // The requested label is only an alias of another command.
        }
        if (!(existing instanceof ScriptCommand)) {
            existing = map.getCommand("pyjavabridge:" + commandName);
        }
        if (!(existing instanceof ScriptCommand scriptCommand)
                || !scriptCommand.getName().equalsIgnoreCase(commandName)) {
            // A script command alias is not a command registration with this
            // canonical name. Never let a new command silently steal its owner.
            return false;
        }

        try {
            if (map instanceof SimpleCommandMap simpleMap) {
                Field knownCommandsField = SimpleCommandMap.class.getDeclaredField("knownCommands");
                knownCommandsField.setAccessible(true);
                Map<String, Command> knownCommands = (Map<String, Command>) knownCommandsField.get(simpleMap);
                knownCommands.entrySet().removeIf(entry -> entry.getValue() == scriptCommand);
            }

            scriptCommand.unregister(map);
            applyRegistration(scriptCommand, instance, permission, completions, hasDynamicTabComplete, description, aliases, usage);
            map.register("pyjavabridge", scriptCommand);
            return true;
        } catch (Exception e) {
            logger.fine("Could not rebind script command /" + commandName + ": " + e.getMessage());
            return false;
        }
    }

    private static void applyRegistration(ScriptCommand scriptCommand, BridgeInstance instance,
            String permission, Map<Integer, List<String>> completions, boolean hasDynamicTabComplete, String description, List<String> aliases, String usage) {
        scriptCommand.setInstance(instance);
        scriptCommand.setScriptPermission(permission);
        scriptCommand.setCompletions(completions);
        scriptCommand.setDynamicTabComplete(hasDynamicTabComplete);
        scriptCommand.setDescription(description != null ? description : "");
        scriptCommand.setAliases(aliases != null ? aliases : List.of());
        scriptCommand.setUsage(usage != null && !usage.isBlank() ? usage : "/" + scriptCommand.getName());
    }

    private static CommandMap getCommandMap(Logger logger) {
        try {
            Field field = Bukkit.getServer().getClass().getDeclaredField("commandMap");
            field.setAccessible(true);

            return (CommandMap) field.get(Bukkit.getServer());

        } catch (Exception e) {
            logger.warning("Failed to access commandMap: " + e.getMessage());
            return null;
        }
    }

    @SuppressWarnings("unchecked")
    static void unregisterAllScriptCommands(Logger logger) {
        CommandMap map = getCommandMap(logger);
        if (!(map instanceof SimpleCommandMap simpleMap)) {
            return;
        }

        try {
            Field knownCommandsField = SimpleCommandMap.class.getDeclaredField("knownCommands");
            knownCommandsField.setAccessible(true);
            Map<String, Command> knownCommands = (Map<String, Command>) knownCommandsField.get(simpleMap);

            Set<String> keysToRemove = new java.util.HashSet<>();
            for (Map.Entry<String, Command> entry : knownCommands.entrySet()) {
                if (entry.getValue() instanceof ScriptCommand) {
                    keysToRemove.add(entry.getKey());
                }
            }

            for (String key : keysToRemove) {
                Command command = knownCommands.get(key);
                if (command instanceof ScriptCommand scriptCommand) {
                    try {
                        scriptCommand.unregister(simpleMap);
                    } catch (Exception e) {
                        logger.fine("Failed to unregister script command '" + scriptCommand.getName() + "': " + e.getMessage());
                    }
                }
                try {
                    knownCommands.remove(key);
                } catch (UnsupportedOperationException ignored) {
                    // Some server implementations expose unmodifiable map views.
                }
            }
        } catch (Exception e) {
            logger.warning("Failed to unregister script commands: " + e.getMessage());
        }
    }

    @SuppressWarnings("unchecked")
    static synchronized void unregisterScriptCommands(BridgeInstance instance, Logger logger) {
        CommandMap map = getCommandMap(logger);
        if (!(map instanceof SimpleCommandMap simpleMap) || instance == null) {
            return;
        }

        try {
            Field knownCommandsField = SimpleCommandMap.class.getDeclaredField("knownCommands");
            knownCommandsField.setAccessible(true);
            Map<String, Command> knownCommands = (Map<String, Command>) knownCommandsField.get(simpleMap);

            Set<String> keysToRemove = new java.util.HashSet<>();
            for (Map.Entry<String, Command> entry : knownCommands.entrySet()) {
                if (entry.getValue() instanceof ScriptCommand scriptCommand
                        && scriptCommand.isBoundTo(instance)) {
                    keysToRemove.add(entry.getKey());
                }
            }
            for (String key : keysToRemove) {
                Command command = knownCommands.get(key);
                if (command instanceof ScriptCommand scriptCommand) {
                    try {
                        scriptCommand.unregister(simpleMap);
                    } catch (Exception e) {
                        logger.fine("Failed to unregister script command '" + scriptCommand.getName() + "': " + e.getMessage());
                    }
                }
                try {
                    knownCommands.remove(key);
                } catch (UnsupportedOperationException ignored) {
                    // Some server implementations expose unmodifiable map views.
                }
            }
        } catch (Exception e) {
            logger.warning("Failed to unregister script commands for " + instance.getName() + ": " + e.getMessage());
        }
    }

    boolean isBoundTo(BridgeInstance instance) {
        return this.instance == instance;
    }

    @Override
    public boolean execute(CommandSender sender, String label, String[] args) {
        BridgeInstance current = this.instance;

        if (current == null || !current.isRunning()) {
            sender.sendMessage("\u00a7cScript is not running.");
            return true;
        }

        if (permission != null && !sender.hasPermission(permission)) {
            // Bukkit treats unknown permission nodes as denied even for ops.
            // Script-declared permissions default to operator access unless a
            // plugin has explicitly registered the node with another default.
            boolean unregisteredOpPermission = Bukkit.getPluginManager().getPermission(permission) == null
                    && sender.isOp();
            if (!unregisteredOpPermission) {
                sender.sendMessage("\u00a7cYou don't have permission to use this command.");
                return true;
            }
        }

        JsonObject payload = new JsonObject();

        payload.add("event", current.serialize(sender));
        payload.add("sender", current.serialize(sender));

        if (sender instanceof org.bukkit.entity.Player player) {
            payload.add("player", current.serialize(player));
            payload.add("location", current.serialize(player.getLocation()));
            payload.add("world", current.serialize(player.getWorld()));
        } else {
            payload.add("player", com.google.gson.JsonNull.INSTANCE);
            payload.add("location", com.google.gson.JsonNull.INSTANCE);
            payload.add("world", com.google.gson.JsonNull.INSTANCE);
        }

        payload.addProperty("label", label);
        payload.add("args", current.getGson().toJsonTree(args));
        payload.addProperty("command", getName());

        current.sendEventNonBlocking("command_" + getName(), payload);
        return true;
    }

    @Override
    public List<String> tabComplete(CommandSender sender, String alias, String[] args) {
        if (args.length == 0) return List.of();

        // Dynamic tab completion via Python callback
        if (hasDynamicTabComplete) {
            BridgeInstance current = this.instance;
            if (current != null && current.isRunning()) {
                return current.requestTabComplete(getName(), args, sender);
            }
            return List.of();
        }

        // Static tab completion from registered completions map
        int argIndex = args.length - 1;
        String partial = args[argIndex].toLowerCase(Locale.ROOT);

        List<String> options = completions.get(argIndex);
        if (options == null) {
            options = completions.get(-1);
        }
        if (options == null) return List.of();

        List<String> results = new ArrayList<>(options.size());
        for (String option : options) {
            if (option.toLowerCase(Locale.ROOT).startsWith(partial)) {
                results.add(option);
            }
        }
        return results;
    }
}
