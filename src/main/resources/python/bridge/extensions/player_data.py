"""PlayerDataStore extension — persistent per-player key/value storage."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, Optional


def _resolve_playerdata_dir() -> str:
    """Resolve an absolute playerdata directory for all runtime layouts."""
    base_dir = os.environ.get("PJB_DATA_DIR")
    if base_dir:
        return str(Path(base_dir).resolve() / "playerdata")

    script_path = os.environ.get("PYJAVABRIDGE_SCRIPT")
    if script_path:
        script = Path(script_path).resolve()
        scripts_dir = script.parent
        if scripts_dir.name == "scripts":
            return str((scripts_dir.parent / "playerdata").resolve())

    # Fallback for legacy environments without bridge env vars.
    return str((Path("plugins") / "PyJavaBridge" / "playerdata").resolve())

class PlayerDataStore:
    """Global per-player data store with dict-style access.

    Data is automatically saved to ``plugins/PyJavaBridge/playerdata/<name>/<uuid>.json``.

    Example::
        store = PlayerDataStore("stats")
        store[player]["kills"] = 10
        print(store[player]["kills"])  # 10
    """

    _DATA_DIR = _resolve_playerdata_dir()
    __slots__ = ("name", "_data", "_dir")

    def __init__(self, name: str = "default") -> None:
        """Initialise a new PlayerDataStore."""
        if (not isinstance(name, str) or "/" in name or "\\" in name
                or ".." in name or name in (".", "..")):
            raise ValueError(f"Invalid player data store name: {name!r}")
        self.name = name
        self._data: Dict[str, Dict[str, Any]] = {}
        self._dir = os.path.join(self._DATA_DIR, name)
        os.makedirs(self._dir, exist_ok=True)

    def _key(self, player: Any) -> str:
        """Handle key."""
        uid = getattr(player, "uuid", None)
        if uid is None:
            uid = str(player)

        return str(uid)

    def _path(self, key: str) -> str:
        """Handle path."""
        safe = key.replace("/", "_").replace("\\", "_").replace("..", "_")
        return os.path.join(self._dir, f"{safe}.json")

    def _load(self, key: str) -> Dict[str, Any]:
        """Load data from storage."""
        if key in self._data:
            return self._data[key]

        path = self._path(key)
        if os.path.isfile(path):
            try:
                with open(path, "r") as f:
                    loaded = json.load(f)
                    self._data[key] = dict(loaded) if isinstance(loaded, dict) else {}
            except (OSError, json.JSONDecodeError, TypeError):
                self._data[key] = {}
        else:
            self._data[key] = {}

        return self._data[key]

    def _save(self, key: str) -> None:
        """Save data to storage."""
        path = self._path(key)
        with open(path, "w") as f:
            json.dump(self._data.get(key, {}), f, indent=2, default=str)

    def __getitem__(self, player: Any) -> "_PlayerView":
        """Get an item by key or index."""
        key = self._key(player)
        return _PlayerView(self, key)

    def __setitem__(self, player: Any, value: Dict[str, Any]) -> None:
        """Set an item by key or index."""
        key = self._key(player)
        self._data[key] = dict(value)
        self._save(key)

    def get(self, player: Any, field: str, default: Any = None) -> Any:
        """Get by key."""
        key = self._key(player)
        return self._load(key).get(field, default)

    def set(self, player: Any, field: str, value: Any) -> None:
        """Handle set."""
        key = self._key(player)
        data = self._load(key)
        data[field] = value
        self._save(key)

    def delete(self, player: Any, field: Optional[str] = None) -> None:
        """Handle delete."""
        key = self._key(player)
        if field is None:
            self._data.pop(key, None)
            path = self._path(key)
            if os.path.isfile(path):
                os.remove(path)
        else:
            data = self._load(key)
            data.pop(field, None)
            self._save(key)

    def all_data(self, player: Any) -> Dict[str, Any]:
        """Handle all data."""
        return dict(self._load(self._key(player)))

class _PlayerView:
    """Proxy returned by ``store[player]`` for dict-like field access."""
    __slots__ = ("_store", "_key")

    def __init__(self, store: PlayerDataStore, key: str) -> None:
        """Initialise a new _PlayerView."""
        self._store = store
        self._key = key

    def __getitem__(self, field: str) -> Any:
        """Get an item by key or index."""
        return self._store._load(self._key).get(field)

    def __setitem__(self, field: str, value: Any) -> None:
        """Set an item by key or index."""
        data = self._store._load(self._key)
        data[field] = value
        self._store._save(self._key)

    def __delitem__(self, field: str) -> None:
        """Delete an item by key or index."""
        data = self._store._load(self._key)
        data.pop(field, None)
        self._store._save(self._key)

    def __contains__(self, field: str) -> bool:
        """Check membership."""
        return field in self._store._load(self._key)

    def get(self, field: str, default: Any = None) -> Any:
        """Get by key."""
        return self._store._load(self._key).get(field, default)

    def __repr__(self) -> str:
        """Return a string representation."""
        return repr(self._store._load(self._key))
