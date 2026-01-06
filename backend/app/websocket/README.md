# WebSocket Handler Documentation

Real-time gameplay communication for AI Dungeon Master.

## Overview

The WebSocket handler enables real-time, bidirectional communication between players in a campaign. It manages:

- Live player connections per campaign
- Turn-based gameplay coordination
- Real-time dice rolling
- Player chat messages
- Game state synchronization

## Architecture

### Components

1. **connection_manager.py** - Manages WebSocket connections
   - Tracks active connections per campaign and player
   - Supports multiple connections per player (reconnection, multi-device)
   - Broadcasts messages to campaigns or specific players

2. **game_handler.py** - Processes game messages
   - Handles player actions, dice rolls, turn management
   - Maintains game state per campaign
   - Coordinates turn order and ready checks

3. **router.py** - WebSocket endpoint
   - Endpoint: `WS /ws/game/{campaign_id}`
   - Authenticates via JWT token query parameter
   - Validates player membership in campaign

## Connection

### Endpoint

```
ws://localhost:8000/ws/game/{campaign_id}?token={jwt_token}
```

### Authentication

Pass JWT access token as query parameter:

```javascript
const ws = new WebSocket(
  `ws://localhost:8000/ws/game/${campaignId}?token=${accessToken}`
);
```

### Connection Flow

1. Client connects with JWT token
2. Server authenticates and validates campaign membership
3. Connection accepted, player added to campaign connections
4. Server sends current game state to player
5. Server broadcasts "player_joined" to other players
6. Client can now send/receive messages

## Message Format

### Incoming Messages (Client → Server)

All messages must follow this structure:

```json
{
  "type": "message_type",
  "data": { /* message-specific data */ }
}
```

#### Message Types

**1. player_action** - Submit a player action

```json
{
  "type": "player_action",
  "data": {
    "action": "I attack the goblin with my longsword"
  }
}
```

**2. dice_roll** - Request a dice roll

```json
{
  "type": "dice_roll",
  "data": {
    "dice": "1d20",
    "modifier": 5,
    "roll_type": "attack"
  }
}
```

**3. end_turn** - End current turn, advance to next player

```json
{
  "type": "end_turn",
  "data": {}
}
```

**4. ready_check** - Update ready status

```json
{
  "type": "ready_check",
  "data": {
    "ready": true
  }
}
```

**5. chat_message** - Send chat message to all players

```json
{
  "type": "chat_message",
  "data": {
    "message": "Let's attack from the north entrance"
  }
}
```

**6. ping** - Keep-alive heartbeat

```json
{
  "type": "ping",
  "data": {}
}
```

### Outgoing Messages (Server → Client)

All messages include a timestamp:

```json
{
  "type": "message_type",
  "data": { /* message-specific data */ },
  "timestamp": "2024-01-15T14:30:00.000Z"
}
```

#### Message Types

**1. player_joined** - A player connected

```json
{
  "type": "player_joined",
  "data": {
    "player_id": "550e8400-e29b-41d4-a716-446655440000",
    "character_name": "Thorin Oakenshield"
  },
  "timestamp": "2024-01-15T14:30:00.000Z"
}
```

**2. player_left** - A player disconnected

```json
{
  "type": "player_left",
  "data": {
    "player_id": "550e8400-e29b-41d4-a716-446655440000",
    "character_name": "Thorin Oakenshield"
  },
  "timestamp": "2024-01-15T14:30:00.000Z"
}
```

**3. player_action** - Broadcast of player action

```json
{
  "type": "player_action",
  "data": {
    "player_id": "550e8400-e29b-41d4-a716-446655440000",
    "character_name": "Thorin Oakenshield",
    "character_id": "660e8400-e29b-41d4-a716-446655440000",
    "action": "I attack the goblin with my longsword"
  },
  "timestamp": "2024-01-15T14:30:00.000Z"
}
```

**4. dice_result** - Result of dice roll

```json
{
  "type": "dice_result",
  "data": {
    "player_id": "550e8400-e29b-41d4-a716-446655440000",
    "character_name": "Thorin Oakenshield",
    "dice": "1d20",
    "raw_result": [15],
    "modifier": 5,
    "total": 20,
    "roll_type": "attack",
    "critical": false
  },
  "timestamp": "2024-01-15T14:30:00.000Z"
}
```

**5. turn_update** - Turn changed

```json
{
  "type": "turn_update",
  "data": {
    "current_turn_player": "550e8400-e29b-41d4-a716-446655440001",
    "turn_number": 15,
    "reason": "Previous player disconnected"  // optional
  },
  "timestamp": "2024-01-15T14:30:00.000Z"
}
```

**6. ready_status** - Player ready status changed

```json
{
  "type": "ready_status",
  "data": {
    "player_id": "550e8400-e29b-41d4-a716-446655440000",
    "ready": true,
    "ready_count": 3,
    "total_players": 4
  },
  "timestamp": "2024-01-15T14:30:00.000Z"
}
```

**7. chat_message** - Chat message from player

```json
{
  "type": "chat_message",
  "data": {
    "player_id": "550e8400-e29b-41d4-a716-446655440000",
    "sender_name": "Thorin Oakenshield",
    "message": "Let's attack from the north entrance"
  },
  "timestamp": "2024-01-15T14:30:00.000Z"
}
```

**8. game_state** - Current game state (sent on connect)

```json
{
  "type": "game_state",
  "data": {
    "current_turn_player": "550e8400-e29b-41d4-a716-446655440000",
    "turn_number": 15,
    "in_combat": true,
    "active_player_count": 4
  },
  "timestamp": "2024-01-15T14:30:00.000Z"
}
```

**9. error** - Error message

```json
{
  "type": "error",
  "data": {
    "message": "It's not your turn"
  },
  "timestamp": "2024-01-15T14:30:00.000Z"
}
```

**10. pong** - Response to ping

```json
{
  "type": "pong",
  "data": {},
  "timestamp": "2024-01-15T14:30:00.000Z"
}
```

## Frontend Integration Example

### React/React Native

```javascript
import { useEffect, useState, useRef } from 'react';

function useGameWebSocket(campaignId, accessToken) {
  const [ws, setWs] = useState(null);
  const [messages, setMessages] = useState([]);
  const [connectionStatus, setConnectionStatus] = useState('disconnected');
  const wsRef = useRef(null);

  useEffect(() => {
    if (!campaignId || !accessToken) return;

    // Connect to WebSocket
    const websocket = new WebSocket(
      `ws://localhost:8000/ws/game/${campaignId}?token=${accessToken}`
    );

    websocket.onopen = () => {
      console.log('WebSocket connected');
      setConnectionStatus('connected');
    };

    websocket.onmessage = (event) => {
      const message = JSON.parse(event.data);
      console.log('Received message:', message);

      setMessages(prev => [...prev, message]);

      // Handle specific message types
      switch (message.type) {
        case 'player_joined':
          console.log(`${message.data.character_name} joined`);
          break;
        case 'dice_result':
          console.log(`Rolled ${message.data.total}`);
          break;
        case 'turn_update':
          console.log(`Turn ${message.data.turn_number}`);
          break;
        case 'error':
          console.error('Error:', message.data.message);
          break;
      }
    };

    websocket.onerror = (error) => {
      console.error('WebSocket error:', error);
      setConnectionStatus('error');
    };

    websocket.onclose = () => {
      console.log('WebSocket disconnected');
      setConnectionStatus('disconnected');
    };

    wsRef.current = websocket;
    setWs(websocket);

    // Cleanup on unmount
    return () => {
      if (websocket.readyState === WebSocket.OPEN) {
        websocket.close();
      }
    };
  }, [campaignId, accessToken]);

  // Send message function
  const sendMessage = (type, data) => {
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ type, data }));
    } else {
      console.error('WebSocket not connected');
    }
  };

  // Helper functions
  const sendAction = (action) => {
    sendMessage('player_action', { action });
  };

  const rollDice = (dice, modifier = 0, rollType = 'generic') => {
    sendMessage('dice_roll', { dice, modifier, roll_type: rollType });
  };

  const endTurn = () => {
    sendMessage('end_turn', {});
  };

  const sendChat = (message) => {
    sendMessage('chat_message', { message });
  };

  const setReady = (ready) => {
    sendMessage('ready_check', { ready });
  };

  return {
    ws,
    connectionStatus,
    messages,
    sendAction,
    rollDice,
    endTurn,
    sendChat,
    setReady,
    sendMessage,
  };
}

// Usage in component
function GameScreen({ campaignId, accessToken }) {
  const {
    connectionStatus,
    messages,
    sendAction,
    rollDice,
    endTurn,
    sendChat,
  } = useGameWebSocket(campaignId, accessToken);

  const handleAttack = () => {
    sendAction('I attack the goblin with my longsword');
    rollDice('1d20', 5, 'attack');
  };

  return (
    <div>
      <p>Status: {connectionStatus}</p>
      <button onClick={handleAttack}>Attack</button>
      <button onClick={() => endTurn()}>End Turn</button>
      <div>
        {messages.map((msg, i) => (
          <div key={i}>{JSON.stringify(msg)}</div>
        ))}
      </div>
    </div>
  );
}
```

### Reconnection Logic

```javascript
function useReconnectingWebSocket(campaignId, accessToken) {
  const [connectionStatus, setConnectionStatus] = useState('disconnected');
  const reconnectTimeoutRef = useRef(null);
  const reconnectAttemptsRef = useRef(0);
  const maxReconnectAttempts = 5;

  const connect = useCallback(() => {
    const websocket = new WebSocket(
      `ws://localhost:8000/ws/game/${campaignId}?token=${accessToken}`
    );

    websocket.onopen = () => {
      setConnectionStatus('connected');
      reconnectAttemptsRef.current = 0; // Reset attempts on successful connection
    };

    websocket.onclose = () => {
      setConnectionStatus('disconnected');

      // Attempt reconnection
      if (reconnectAttemptsRef.current < maxReconnectAttempts) {
        const delay = Math.min(1000 * Math.pow(2, reconnectAttemptsRef.current), 30000);
        console.log(`Reconnecting in ${delay}ms...`);

        reconnectTimeoutRef.current = setTimeout(() => {
          reconnectAttemptsRef.current += 1;
          connect();
        }, delay);
      } else {
        console.error('Max reconnection attempts reached');
        setConnectionStatus('failed');
      }
    };

    return websocket;
  }, [campaignId, accessToken]);

  useEffect(() => {
    const ws = connect();

    return () => {
      if (reconnectTimeoutRef.current) {
        clearTimeout(reconnectTimeoutRef.current);
      }
      ws.close();
    };
  }, [connect]);

  return { connectionStatus };
}
```

## Testing

### Manual Testing with wscat

Install wscat:
```bash
npm install -g wscat
```

Connect to WebSocket:
```bash
wscat -c "ws://localhost:8000/ws/game/YOUR_CAMPAIGN_ID?token=YOUR_JWT_TOKEN"
```

Send messages:
```
> {"type": "player_action", "data": {"action": "I search the room"}}
> {"type": "dice_roll", "data": {"dice": "1d20", "modifier": 3, "roll_type": "skill"}}
> {"type": "chat_message", "data": {"message": "Hello everyone!"}}
```

### Status Endpoint

Check campaign WebSocket status:

```bash
GET /ws/status/{campaign_id}
```

Response:
```json
{
  "campaign_id": "770e8400-e29b-41d4-a716-446655440000",
  "campaign_code": "ABCD",
  "campaign_name": "The Lost Mines",
  "active_player_count": 3,
  "total_connections": 4,
  "players": [
    {
      "player_id": "550e8400-e29b-41d4-a716-446655440000",
      "character_name": "Thorin Oakenshield",
      "is_creator": true
    }
  ]
}
```

## Best Practices

### Client Side

1. **Always handle disconnections** - Implement reconnection logic
2. **Validate messages before sending** - Check message structure
3. **Handle all message types** - Don't assume you'll only receive expected messages
4. **Implement heartbeat** - Send periodic ping messages to keep connection alive
5. **Show connection status** - Display connection state to users
6. **Queue messages when disconnected** - Store and resend on reconnection

### Server Side

The server already implements:
- Automatic cleanup on disconnect
- Per-player connection tracking
- Broadcast to campaign with exclusions
- Error handling and logging
- Turn management

## Error Handling

### Common Errors

1. **Invalid token** - Connection rejected with code 1008
2. **Not in campaign** - Connection rejected with code 1008
3. **Invalid message format** - Error message sent to client
4. **Not your turn** - Error message sent when trying to end someone else's turn

### Error Response Format

```json
{
  "type": "error",
  "data": {
    "message": "Description of what went wrong"
  },
  "timestamp": "2024-01-15T14:30:00.000Z"
}
```

## Performance Considerations

- Each campaign maintains its own connection pool
- Players can have multiple connections (multi-device support)
- Game state is stored in-memory per campaign
- Broadcasts are non-blocking and asynchronous
- Failed sends are logged but don't block other sends

## Future Enhancements

Potential additions:
- AI DM narration responses via WebSocket
- Voice message streaming
- Real-time character sheet updates
- Typing indicators for chat
- Read receipts for actions
- Session recording/replay
- Spectator mode (read-only connections)
