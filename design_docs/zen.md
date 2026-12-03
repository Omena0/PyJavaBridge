# The Zen of PyJavaBridge

> **Write Python for Minecraft. Don't write Java through Python.**

PyJavaBridge exists so Python developers can build complete Minecraft experiences without learning Java or the APIs behind the server or client. PJB owns its abstractions. Runtimes, backends, transports, and serialization are implementation details.

## The API

### Be Pythonic, not Java-shaped.

Use Python as a language, not as Java with different syntax. Prefer properties, decorators, context managers, expressive typing, and familiar Python behavior. Use generators when values arrive over time, not merely because a collection exists.

### Start with almost nothing.

A typical script should need little more than `from bridge import *`. Keep the common namespace broad but curated; place specialist functionality in focused modules and extensions. Avoid boilerplate and ceremony.

### Own the abstractions.

Bukkit, Spigot, Paper, and client internals are implementation backends, not blueprints. Do not inherit their awkwardness or limitations. If a backend cannot provide something PJB should support, implement the abstraction another way. Reflection is an unsupported escape hatch, never the expected public solution.

### Let code describe itself.

Use precise event types and infer event registration from handler names. Infer command names, arguments, accepted types, and result handling from function signatures. Use docstrings or decorator arguments for descriptions.

### Make state feel like state.

Expose values as synchronous properties. A property read must return the current, valid value—not an awaitable or a stale cache entry. PJB owns the work needed to guarantee that. A value copied by user code is only a snapshot; the original property remains authoritative.

### Make operations asynchronous.

Bridge operations begin when called and return awaitables for their eventual result or exception. Await them now or later, or deliberately leave them as fire-and-forget operations. Surface failures as Python exceptions. Property reads are synchronous; operations are asynchronous.

### Deliver events faithfully.

Invoke every registered handler unless its declaration explicitly opts into rate limiting. Do not silently drop work to hide overload. Where the server must wait for Python, make that wait bounded and configurable without cancelling the handler itself.

### Respect the game loop.

Minecraft's tick lifecycle is fundamental and should be represented directly in PJB. Expose the actual vanilla tick phases through a public PJB API, without making users depend on Bukkit-shaped abstractions.

## Server scripts

### A script is just a file.

Server scripts are ordinary Python files. Loading executes the module from top to bottom; the module body is the load operation. Shared code belongs in a common library, not in a web of script-to-script imports.

### A script owns what it registers.

PJB-managed handlers, commands, subscriptions, tasks, and callbacks belong to the script that created them. Unloading removes that script's registrations and ongoing work. Reloading means unloading and executing the file again.

### Do not pretend loading is transactional.

If loading fails, clean up the script's PJB-managed work and leave it unloaded. Do not claim to roll back external effects such as world changes or entities already created.

## Client scripts

### Think of a client script as the server on the client.

A client script is a server-provided program running on a player's machine. It extends the server into the client; it is not a Python server script moved across the network or a conventional client mod.

### Keep the client programmable.

Use JavaScript and WebAssembly so server features can run close to client-side data and actions. Players should not need a different installed mod for every server or feature.

### Keep lifetimes independent.

Client scripts persist across reconnects until explicitly unregistered. Stopping a script ends its execution but preserves its registration; unregistering removes it. Server-side Python scripts and client scripts have independent lifetimes, even when a Python script registered one.

### Make permissions explicit.

Permissions are grants made by the player to a particular server. Declare requirements clearly, request additional capabilities deliberately, and never silently broaden the server's permissions.

## The test

Can a Python developer build the feature without learning Java, Bukkit, reflection, or bridge internals? Does every property return valid state? Are events delivered as promised? Does unloading remove the work owned by that script without unexpectedly affecting client scripts? Can client behavior run where it belongs without requiring a custom client mod? If not, improve PJB—not the user's workaround.

## Inspiration and context

- [The Zen of Spacetime](https://spacetimedb.com/docs/intro/zen/)
- [PEP 20 – The Zen of Python](https://peps.python.org/pep-0020/)
- [PyJavaBridge documentation](https://omena0.dev/PyJavaBridge/)
- [PyJavaBridge](https://github.com/Omena0/PyJavaBridge)
- [PJBClient](https://github.com/Omena0/PJBClient)
