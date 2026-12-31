#!/usr/bin/env python3
"""
WebSocket server for live app updates.

This server listens for connections and allows sending React component code
to connected clients via WebSocket messages.
"""

import asyncio
import json
import logging
import websockets
from websockets.asyncio.server import ServerConnection

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Store connected clients with their GUIDs
connected_clients: dict[str, ServerConnection] = {}


async def register_client(websocket: ServerConnection, client_guid: str):
    """Register a new client connection with a GUID."""
    connected_clients[client_guid] = websocket
    logger.info(
        f"Client {websocket.remote_address} connected with GUID {client_guid}. Total clients: {len(connected_clients)}"
    )


async def unregister_client(
    websocket: ServerConnection, client_guid: str | None = None
):
    """Unregister a client connection."""
    if client_guid and connected_clients.get(client_guid) is websocket:
        del connected_clients[client_guid]
        logger.info(
            f"Client {websocket.remote_address} (GUID: {client_guid}) disconnected. Total clients: {len(connected_clients)}"
        )
    else:
        # Fallback: remove by websocket if GUID not found
        for guid, ws in list(connected_clients.items()):
            if ws == websocket:
                del connected_clients[guid]
                logger.info(
                    f"Client {websocket.remote_address} (GUID: {guid}) disconnected. Total clients: {len(connected_clients)}"
                )
                break


async def handle_client(websocket: ServerConnection):
    """Handle a client connection."""
    # Extract GUID from path (e.g., /client/abc-123-def)
    # In websockets 15.0+, the path is accessed through the request
    path = (
        websocket.request.path
        if hasattr(websocket, "request")
        else getattr(websocket, "path", "/")
    )
    client_guid = None
    if path.startswith("/client/"):
        client_guid = path[8:]  # Remove '/client/' prefix

    if not client_guid:
        logger.warning(
            f"Client {websocket.remote_address} connected without GUID in path: {path}"
        )
        await websocket.close(code=4000, reason="GUID required in path")
        return

    await register_client(websocket, client_guid)
    try:
        # Keep the connection alive and handle incoming messages
        async for message in websocket:
            logger.info(
                f"Received message from {websocket.remote_address} (GUID: {client_guid}): {message[:100]}..."
            )

            try:
                # Parse the message as JSON
                data = json.loads(message)
                logger.info(f"Parsed message type: {data.get('type', 'unknown')}")

                # Handle different message types
                if data.get("type") == "ping":
                    await websocket.send(json.dumps({"type": "pong"}))
                elif data.get("type") == "runReactComponent":
                    # Send the component to the specific client if targetGuid is provided
                    target_guid = data.get("targetGuid")
                    app_code = data.get("appCode", "")
                    if app_code and target_guid:
                        await send_react_component_to_client(app_code, target_guid)
                        logger.info(
                            f"Sent runReactComponent to client {target_guid} with {len(app_code)} characters"
                        )
                    else:
                        await websocket.send(json.dumps({"type": "error", "message": "appCode and targetGuid are required"}))

            except json.JSONDecodeError:
                logger.warning(
                    f"Received non-JSON message from {websocket.remote_address}"
                )

    except websockets.exceptions.ConnectionClosed:
        logger.info(
            f"Client {websocket.remote_address} (GUID: {client_guid}) connection closed"
        )
    except Exception as e:
        logger.error(
            f"Error handling client {websocket.remote_address} (GUID: {client_guid}): {e}"
        )
    finally:
        await unregister_client(websocket, client_guid)


async def send_react_component_to_client(app_code: str, target_guid: str):
    """Send React component code to a specific client by GUID."""
    if target_guid not in connected_clients:
        logger.warning(f"Target client {target_guid} not found")
        return

    client = connected_clients[target_guid]
    message = json.dumps({"type": "runReactComponent", "appCode": app_code})

    try:
        await client.send(message)
        logger.info(f"Sent component to client {target_guid} ({client.remote_address})")
    except websockets.exceptions.ConnectionClosed:
        logger.warning(f"Client {target_guid} disconnected during send")
        del connected_clients[target_guid]
    except Exception as e:
        logger.error(f"Error sending to client {target_guid}: {e}")


async def main():
    """Main server function."""
    host = "localhost"
    port = 8765

    logger.info(f"Starting WebSocket server on {host}:{port}")

    # Start the WebSocket server
    server = await websockets.serve(handle_client, host, port)
    logger.info(f"WebSocket server is running on ws://{host}:{port}")

    try:
        await server.wait_closed()
    except KeyboardInterrupt:
        logger.info("Received keyboard interrupt, shutting down...")
    finally:
        server.close()
        await server.wait_closed()
        logger.info("Server shut down")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nServer stopped by user")
