from typing import Any, Dict, List

from bridge.wrappers._core import ProxyBase

class Datapack(ProxyBase):
    """Runtime datapack API proxy.

    Use this to register datapack-like definitions at runtime without writing files.
    Methods send JSON-like structures to the Java side for (future) application to
    server registries.
    """

    def __init__(self, target: str = "datapack") -> None:
        """Initialize the instance."""
        super().__init__(target=target)

    def register_model(self, namespace: str, path: str, model_json: Dict[str, Any]) -> Any:
        """Register model."""
        return self._call("registerModel", namespace, path, model_json)

    def register_advancement(self, namespace: str, path: str, advancement_json: Dict[str, Any]) -> Any:
        """Register advancement."""
        return self._call("registerAdvancement", namespace, path, advancement_json)

    def register_predicate(self, namespace: str, path: str, predicate_json: Dict[str, Any]) -> Any:
        """Register predicate."""
        return self._call("registerPredicate", namespace, path, predicate_json)

    def register_worldgen(self, namespace: str, category: str, path: str, json_obj: Dict[str, Any]) -> Any:
        """Register worldgen."""
        return self._call("registerWorldgen", namespace, category, path, json_obj)

    def register_tag(self, namespace: str, tag_type: str, tag_id: str, values: List[str], replace: bool = False) -> Any:
        """Register tag."""
        return self._call("registerTag", namespace, tag_type, tag_id, values, replace)

    def register_registry_entry(self, namespace: str, registry: str, path: str, entry_json: Dict[str, Any]) -> Any:
        """Register registry entry."""
        return self._call("registerRegistryEntry", namespace, registry, path, entry_json)

    def register_damage_type(self, namespace: str, id: str, json_obj: Dict[str, Any]) -> Any:
        """Register damage type."""
        return self._call("registerDamageType", namespace, id, json_obj)

    def register_chat_type(self, namespace: str, id: str, json_obj: Dict[str, Any]) -> Any:
        """Register chat type."""
        return self._call("registerChatType", namespace, id, json_obj)

    def apply_all(self) -> Any:
        """Request the Java side to apply all registered entries to the server.

        Note: runtime application may be best-effort depending on server capabilities.
        """
        return self._call("applyAll")

