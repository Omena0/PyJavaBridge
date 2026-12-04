from typing import Any, Dict, List, Optional
from bridge.wrappers._core import *
from bridge.wrappers.chat import ChatFacade
from bridge.wrappers.server import Server
from bridge.wrappers.server import Server
from bridge.wrappers.chat import ChatFacade
class ReflectFacade(ProxyBase):
    """Reflection helper facade."""
    def clazz(self, name: str) -> Any:
        """Set the Java class to reflect on."""
        return self._call("clazz", name)

# Module-level singleton instances
server = Server(target="server")
chat = ChatFacade(target="chat")
reflect = ReflectFacade(target="reflect")

