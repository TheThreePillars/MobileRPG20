"""
WebSocket Connection Manager

Manages active WebSocket connections for real-time gameplay.
Tracks connections per campaign and provides methods to broadcast messages.
Includes message batching for high-frequency combat updates.
"""
import asyncio
import logging
from typing import Dict, List, Optional, Set
from uuid import UUID
from collections import defaultdict
from fastapi import WebSocket

logger = logging.getLogger(__name__)

# Message batching interval in seconds
BATCH_INTERVAL_MS = 50  # 50ms batching window


class ConnectionManager:
    """
    Manages WebSocket connections for campaigns.

    Features:
    - Track active connections per campaign
    - Support multiple connections per player (reconnection, multiple devices)
    - Broadcast to campaign or send to specific player
    - Clean up disconnected connections
    """

    def __init__(self):
        # Structure: {campaign_id: {player_id: [websockets]}}
        self.active_connections: Dict[UUID, Dict[UUID, List[WebSocket]]] = {}

        # Track which player owns which connection for quick lookup
        # Structure: {websocket: (campaign_id, player_id)}
        self.connection_map: Dict[WebSocket, tuple[UUID, UUID]] = {}

        # Message batching for high-frequency updates (combat, HP changes)
        # Structure: {campaign_id: [pending_messages]}
        self._message_batches: Dict[UUID, List[dict]] = defaultdict(list)
        self._batch_tasks: Dict[UUID, asyncio.Task] = {}
        self._batch_locks: Dict[UUID, asyncio.Lock] = defaultdict(asyncio.Lock)

    async def connect(
        self,
        websocket: WebSocket,
        campaign_id: UUID,
        player_id: UUID
    ) -> None:
        """
        Accept and register a new WebSocket connection.

        Args:
            websocket: The WebSocket connection
            campaign_id: Campaign identifier
            player_id: Player identifier
        """
        await websocket.accept()

        # Initialize campaign dict if not exists
        if campaign_id not in self.active_connections:
            self.active_connections[campaign_id] = {}

        # Initialize player list if not exists
        if player_id not in self.active_connections[campaign_id]:
            self.active_connections[campaign_id][player_id] = []

        # Add connection
        self.active_connections[campaign_id][player_id].append(websocket)
        self.connection_map[websocket] = (campaign_id, player_id)

        connection_count = len(self.active_connections[campaign_id][player_id])
        logger.info(
            f"Player {player_id} connected to campaign {campaign_id} "
            f"(connections: {connection_count})"
        )

    async def disconnect(self, websocket: WebSocket) -> Optional[tuple[UUID, UUID]]:
        """
        Remove a WebSocket connection and clean up.

        Args:
            websocket: The WebSocket connection to remove

        Returns:
            Tuple of (campaign_id, player_id) if found, None otherwise
        """
        # Look up connection info
        connection_info = self.connection_map.get(websocket)

        if not connection_info:
            logger.warning("Attempted to disconnect unknown websocket")
            return None

        campaign_id, player_id = connection_info

        # Remove from connection map
        del self.connection_map[websocket]

        # Remove from active connections
        if campaign_id in self.active_connections:
            if player_id in self.active_connections[campaign_id]:
                connections = self.active_connections[campaign_id][player_id]
                if websocket in connections:
                    connections.remove(websocket)

                # Clean up empty lists
                if not connections:
                    del self.active_connections[campaign_id][player_id]
                    logger.info(f"Player {player_id} fully disconnected from campaign {campaign_id}")

            # Clean up empty campaign dict
            if not self.active_connections[campaign_id]:
                del self.active_connections[campaign_id]
                logger.info(f"Campaign {campaign_id} has no active connections")

        return (campaign_id, player_id)

    async def send_to_player(
        self,
        campaign_id: UUID,
        player_id: UUID,
        message: dict
    ) -> int:
        """
        Send a message to a specific player in a campaign.
        Sends to all connections for that player.

        Args:
            campaign_id: Campaign identifier
            player_id: Player identifier
            message: Message dictionary to send as JSON

        Returns:
            Number of connections the message was sent to
        """
        sent_count = 0

        if campaign_id not in self.active_connections:
            logger.warning(f"Campaign {campaign_id} has no active connections")
            return sent_count

        if player_id not in self.active_connections[campaign_id]:
            logger.debug(f"Player {player_id} not connected to campaign {campaign_id}")
            return sent_count

        # Send to all player's connections
        connections = self.active_connections[campaign_id][player_id].copy()
        for websocket in connections:
            try:
                await websocket.send_json(message)
                sent_count += 1
            except Exception as e:
                logger.error(
                    f"Error sending message to player {player_id}: {e}",
                    exc_info=True
                )
                # Connection is broken, will be cleaned up on disconnect

        return sent_count

    async def broadcast_to_campaign(
        self,
        campaign_id: UUID,
        message: dict,
        exclude_player: Optional[UUID] = None
    ) -> int:
        """
        Broadcast a message to all players in a campaign.

        Args:
            campaign_id: Campaign identifier
            message: Message dictionary to send as JSON
            exclude_player: Optional player ID to exclude from broadcast

        Returns:
            Number of connections the message was sent to
        """
        sent_count = 0

        if campaign_id not in self.active_connections:
            logger.debug(f"Campaign {campaign_id} has no active connections")
            return sent_count

        # Send to all players in campaign
        for player_id, connections in self.active_connections[campaign_id].items():
            # Skip excluded player
            if exclude_player and player_id == exclude_player:
                continue

            # Send to all connections for this player
            for websocket in connections.copy():
                try:
                    await websocket.send_json(message)
                    sent_count += 1
                except Exception as e:
                    logger.error(
                        f"Error broadcasting to player {player_id}: {e}",
                        exc_info=True
                    )
                    # Connection is broken, will be cleaned up on disconnect

        logger.debug(f"Broadcast to campaign {campaign_id}: {sent_count} connections")
        return sent_count

    def get_active_players(self, campaign_id: UUID) -> Set[UUID]:
        """
        Get set of active player IDs for a campaign.

        Args:
            campaign_id: Campaign identifier

        Returns:
            Set of player UUIDs currently connected
        """
        if campaign_id not in self.active_connections:
            return set()

        return set(self.active_connections[campaign_id].keys())

    def is_player_connected(self, campaign_id: UUID, player_id: UUID) -> bool:
        """
        Check if a player is currently connected to a campaign.

        Args:
            campaign_id: Campaign identifier
            player_id: Player identifier

        Returns:
            True if player has at least one active connection
        """
        return (
            campaign_id in self.active_connections and
            player_id in self.active_connections[campaign_id] and
            len(self.active_connections[campaign_id][player_id]) > 0
        )

    def get_connection_count(self, campaign_id: UUID) -> int:
        """
        Get total number of active connections for a campaign.

        Args:
            campaign_id: Campaign identifier

        Returns:
            Total number of WebSocket connections
        """
        if campaign_id not in self.active_connections:
            return 0

        total = 0
        for connections in self.active_connections[campaign_id].values():
            total += len(connections)

        return total

    async def queue_batch_message(
        self,
        campaign_id: UUID,
        message: dict,
        exclude_player: Optional[UUID] = None
    ) -> None:
        """
        Queue a message for batched delivery. Use for high-frequency updates
        like combat state changes, HP updates, etc.

        Messages are collected for BATCH_INTERVAL_MS and sent together.

        Args:
            campaign_id: Campaign identifier
            message: Message to queue
            exclude_player: Optional player to exclude
        """
        async with self._batch_locks[campaign_id]:
            # Add exclude info to message
            batch_msg = {**message, "_exclude": str(exclude_player) if exclude_player else None}
            self._message_batches[campaign_id].append(batch_msg)

            # Start batch flush task if not running
            if campaign_id not in self._batch_tasks or self._batch_tasks[campaign_id].done():
                self._batch_tasks[campaign_id] = asyncio.create_task(
                    self._flush_batch(campaign_id)
                )

    async def _flush_batch(self, campaign_id: UUID) -> None:
        """Flush batched messages after delay."""
        await asyncio.sleep(BATCH_INTERVAL_MS / 1000.0)

        async with self._batch_locks[campaign_id]:
            messages = self._message_batches[campaign_id]
            if not messages:
                return

            # Clear the batch
            self._message_batches[campaign_id] = []

        # Group messages by exclude_player
        grouped: Dict[Optional[str], List[dict]] = defaultdict(list)
        for msg in messages:
            exclude = msg.pop("_exclude", None)
            grouped[exclude].append(msg)

        # Send batched messages
        for exclude_str, batch in grouped.items():
            # Safely parse exclude_player UUID
            exclude_player = None
            if exclude_str:
                try:
                    exclude_player = UUID(exclude_str)
                except (ValueError, TypeError):
                    logger.warning(f"Invalid exclude player UUID: {exclude_str}")

            if len(batch) == 1:
                # Single message, send directly
                await self.broadcast_to_campaign(campaign_id, batch[0], exclude_player)
            else:
                # Multiple messages, send as batch
                batch_message = {
                    "type": "batch",
                    "data": {"messages": batch}
                }
                await self.broadcast_to_campaign(campaign_id, batch_message, exclude_player)

        logger.debug(f"Flushed {len(messages)} batched messages for campaign {campaign_id}")


# Global connection manager instance
connection_manager = ConnectionManager()
