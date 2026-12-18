import asyncio
import json
from typing import List, Dict, Any, Set, Optional
from fastapi import WebSocket
from app.utils.logger import get_logger

logger = get_logger("WebSocketManager")

class ConnectionManager:
    def __init__(self):
        self.monitoring_connections: Set[WebSocket] = set()
        self.alert_connections: Set[WebSocket] = set()
        self.main_loop: Optional[asyncio.AbstractEventLoop] = None

    def set_loop(self, loop: asyncio.AbstractEventLoop):
        self.main_loop = loop
        logger.info("Main event loop attached to WebSocketManager")

    async def connect_monitoring(self, websocket: WebSocket):
        await websocket.accept()
        self.monitoring_connections.add(websocket)
        logger.info(f"Monitoring WS client connected. Total: {len(self.monitoring_connections)}")

    def disconnect_monitoring(self, websocket: WebSocket):
        if websocket in self.monitoring_connections:
            self.monitoring_connections.remove(websocket)
            logger.info(f"Monitoring WS client disconnected. Total: {len(self.monitoring_connections)}")

    async def broadcast_monitoring(self, data: Dict[str, Any]):
        message = json.dumps(data)
        dead_sockets = []
        for connection in list(self.monitoring_connections):
            try:
                await connection.send_text(message)
            except Exception:
                dead_sockets.append(connection)
        for dead in dead_sockets:
            self.disconnect_monitoring(dead)

    def broadcast_monitoring_from_thread(self, data: Dict[str, Any]):
        if self.main_loop and self.main_loop.is_running():
            try:
                asyncio.run_coroutine_threadsafe(self.broadcast_monitoring(data), self.main_loop)
            except Exception as e:
                logger.error(f"Error dispatching monitoring update: {e}")

    async def connect_alerts(self, websocket: WebSocket):
        await websocket.accept()
        self.alert_connections.add(websocket)
        logger.info(f"Alert WS client connected. Total: {len(self.alert_connections)}")

    def disconnect_alerts(self, websocket: WebSocket):
        if websocket in self.alert_connections:
            self.alert_connections.remove(websocket)
            logger.info(f"Alert WS client disconnected. Total: {len(self.alert_connections)}")

    async def broadcast_alert(self, alert_data: Dict[str, Any]):
        message = json.dumps(alert_data)
        dead_sockets = []
        for connection in list(self.alert_connections):
            try:
                await connection.send_text(message)
            except Exception:
                dead_sockets.append(connection)
        for dead in dead_sockets:
            self.disconnect_alerts(dead)

    def broadcast_alert_from_thread(self, alert_data: Dict[str, Any]):
        if self.main_loop and self.main_loop.is_running():
            try:
                asyncio.run_coroutine_threadsafe(self.broadcast_alert(alert_data), self.main_loop)
            except Exception as e:
                logger.error(f"Error dispatching alert: {e}")

ws_manager = ConnectionManager()
