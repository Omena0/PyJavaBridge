from bridge.wrappers._core import ProxyBase
class ChatFacade(ProxyBase):
    """Chat helper facade."""
    def broadcast(self, message: str) -> None:
        """Broadcast a message to all players. Fire-and-forget; returns immediately."""
        self._call_ff("broadcast", message)

