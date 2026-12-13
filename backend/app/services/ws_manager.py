from collections import defaultdict
import json
from typing import Any

from fastapi import WebSocket


class ConnectionManager:
    """In-process WebSocket hub for submission progress and interview rooms."""

    def __init__(self) -> None:
        self._channels: dict[str, set[WebSocket]] = defaultdict(set)

    async def connect(self, channel: str, websocket: WebSocket) -> None:
        """Accept a WebSocket connection and subscribe it to `channel`."""
        await websocket.accept()
        self._channels[channel].add(websocket)

    def disconnect(self, channel: str, websocket: WebSocket) -> None:
        """Remove a WebSocket connection from `channel`."""
        subscribers = self._channels.get(channel)
        if not subscribers:
            return
        subscribers.discard(websocket)
        if not subscribers:
            self._channels.pop(channel, None)

    async def broadcast(self, channel: str, payload: dict[str, Any]) -> None:
        """Send JSON payload to every live subscriber on `channel`."""
        subscribers = list(self._channels.get(channel, ()))
        if not subscribers:
            return
        message = json.dumps(payload, default=str)
        stale: list[WebSocket] = []
        for ws in subscribers:
            try:
                await ws.send_text(message)
            except Exception:
                stale.append(ws)
        for ws in stale:
            self.disconnect(channel, ws)


ws_manager = ConnectionManager()
