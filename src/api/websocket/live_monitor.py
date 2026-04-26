"""
WebSocket endpoint for real-time transaction and alert streaming.
Clients subscribe to channels and receive push notifications.
"""

import asyncio
import json
from datetime import datetime, timezone
from typing import Set

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

router = APIRouter()


class ConnectionManager:
    """Manages active WebSocket connections and channel subscriptions."""

    def __init__(self):
        self.active: Set[WebSocket] = set()
        self.subscriptions: dict[WebSocket, set[str]] = {}

    async def connect(self, ws: WebSocket):
        await ws.accept()
        self.active.add(ws)
        self.subscriptions[ws] = {"alerts", "transactions"}

    def disconnect(self, ws: WebSocket):
        self.active.discard(ws)
        self.subscriptions.pop(ws, None)

    async def broadcast(self, channel: str, data: dict):
        """Send message to all clients subscribed to a channel."""
        message = json.dumps({"channel": channel, "data": data, "timestamp": datetime.now(timezone.utc).isoformat()})
        dead = set()
        for ws in self.active:
            if channel in self.subscriptions.get(ws, set()):
                try:
                    await ws.send_text(message)
                except Exception:
                    dead.add(ws)
        for ws in dead:
            self.disconnect(ws)

    async def send_personal(self, ws: WebSocket, data: dict):
        await ws.send_text(json.dumps(data))


manager = ConnectionManager()


@router.websocket("/ws/live")
async def websocket_endpoint(ws: WebSocket):
    """Main WebSocket endpoint for real-time monitoring."""
    await manager.connect(ws)
    try:
        while True:
            data = await ws.receive_text()
            try:
                msg = json.loads(data)
                msg_type = msg.get("type")

                if msg_type == "subscribe_alerts":
                    manager.subscriptions[ws].add("alerts")
                    await manager.send_personal(ws, {"type": "subscribed", "channel": "alerts"})

                elif msg_type == "subscribe_transactions":
                    manager.subscriptions[ws].add("transactions")
                    await manager.send_personal(ws, {"type": "subscribed", "channel": "transactions"})

                elif msg_type == "unsubscribe":
                    channel = msg.get("channel", "")
                    manager.subscriptions[ws].discard(channel)

                elif msg_type == "ping":
                    await manager.send_personal(ws, {"type": "pong"})

            except json.JSONDecodeError:
                await manager.send_personal(ws, {"type": "error", "message": "Invalid JSON"})

    except WebSocketDisconnect:
        manager.disconnect(ws)


# Helper functions for other modules to push events
async def notify_new_transaction(transaction_data: dict):
    """Push a new transaction event to all subscribed clients."""
    await manager.broadcast("transactions", {
        "event": "new_transaction",
        **transaction_data,
    })


async def notify_alert(alert_data: dict):
    """Push an alert event to all subscribed clients."""
    await manager.broadcast("alerts", {
        "event": "alert_triggered",
        **alert_data,
    })


async def notify_model_update(model_data: dict):
    """Push a model training update."""
    await manager.broadcast("models", {
        "event": "model_update",
        **model_data,
    })
