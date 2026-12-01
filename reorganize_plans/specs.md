# Section: specs

Status: Partial.

- Done: `capabilities.py` validates every capability name before anything is sent. Unknown names raise `InvalidArgumentError`.
- Not done: a declarative `CapabilitySpec[Args, Result]` per capability, with a codec derived from dataclass annotations. Each typed method still builds its argument dict by hand.

Next: introduce `CapabilitySpec` for the capabilities that have typed methods, and derive argument validation from it. This removes the hand-written dicts in `world.py`, `audio.py`, `ui.py`, and `prefs.py`.
