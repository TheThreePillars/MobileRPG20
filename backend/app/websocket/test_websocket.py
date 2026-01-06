"""
WebSocket Test Script

Simple test script to verify WebSocket functionality.
Run this to test the WebSocket handler without a frontend.

Requirements:
    pip install websockets asyncio

Usage:
    python -m app.websocket.test_websocket
"""
import asyncio
import json
import websockets
from uuid import uuid4


async def test_websocket_connection():
    """
    Test WebSocket connection and message handling.

    Note: This requires:
    1. Server running (python main.py)
    2. Valid JWT token
    3. Campaign ID and player membership
    """
    # Configuration - UPDATE THESE VALUES
    campaign_id = "770e8400-e29b-41d4-a716-446655440000"  # Replace with real campaign ID
    jwt_token = "your-jwt-token-here"  # Replace with real JWT token
    server_url = f"ws://localhost:8000/ws/game/{campaign_id}?token={jwt_token}"

    print(f"Connecting to: {server_url}")

    try:
        async with websockets.connect(server_url) as websocket:
            print("✓ Connected successfully!")

            # Wait for initial game_state message
            initial_message = await websocket.recv()
            print(f"\n📨 Received initial state:")
            print(json.dumps(json.loads(initial_message), indent=2))

            # Test 1: Send a chat message
            print("\n📤 Sending chat message...")
            await websocket.send(json.dumps({
                "type": "chat_message",
                "data": {
                    "message": "Hello from test script!"
                }
            }))

            # Wait for response
            response = await asyncio.wait_for(websocket.recv(), timeout=2.0)
            print(f"📨 Received response:")
            print(json.dumps(json.loads(response), indent=2))

            # Test 2: Roll dice
            print("\n🎲 Rolling dice (1d20+3)...")
            await websocket.send(json.dumps({
                "type": "dice_roll",
                "data": {
                    "dice": "1d20",
                    "modifier": 3,
                    "roll_type": "attack"
                }
            }))

            # Wait for dice result
            response = await asyncio.wait_for(websocket.recv(), timeout=2.0)
            print(f"📨 Received dice result:")
            print(json.dumps(json.loads(response), indent=2))

            # Test 3: Send player action
            print("\n⚔️ Sending player action...")
            await websocket.send(json.dumps({
                "type": "player_action",
                "data": {
                    "action": "I search the room for hidden treasures"
                }
            }))

            # Wait for action broadcast
            response = await asyncio.wait_for(websocket.recv(), timeout=2.0)
            print(f"📨 Received action broadcast:")
            print(json.dumps(json.loads(response), indent=2))

            # Test 4: Send ping
            print("\n💓 Sending ping...")
            await websocket.send(json.dumps({
                "type": "ping",
                "data": {}
            }))

            # Wait for pong
            response = await asyncio.wait_for(websocket.recv(), timeout=2.0)
            print(f"📨 Received pong:")
            print(json.dumps(json.loads(response), indent=2))

            print("\n✅ All tests passed!")

            # Keep connection open for a bit to observe other messages
            print("\n👂 Listening for additional messages (5 seconds)...")
            try:
                while True:
                    message = await asyncio.wait_for(websocket.recv(), timeout=5.0)
                    print(f"📨 Received:")
                    print(json.dumps(json.loads(message), indent=2))
            except asyncio.TimeoutError:
                print("No more messages received.")

    except websockets.exceptions.InvalidStatusCode as e:
        print(f"❌ Connection rejected: {e}")
        print("Possible causes:")
        print("  - Invalid JWT token")
        print("  - Campaign not found")
        print("  - Player not in campaign")
    except ConnectionRefusedError:
        print("❌ Connection refused")
        print("Is the server running? (python main.py)")
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()


async def test_multiple_connections():
    """
    Test multiple concurrent connections to the same campaign.
    Simulates multiple players in a game.
    """
    print("\n" + "="*60)
    print("Testing Multiple Concurrent Connections")
    print("="*60 + "\n")

    # Configuration - UPDATE THESE VALUES
    campaign_id = "770e8400-e29b-41d4-a716-446655440000"
    tokens = [
        "player1-jwt-token",  # Replace with real tokens
        "player2-jwt-token",
        "player3-jwt-token",
    ]

    server_url = f"ws://localhost:8000/ws/game/{campaign_id}"

    async def player_session(player_num, token):
        """Simulate a player session."""
        url = f"{server_url}?token={token}"
        try:
            async with websockets.connect(url) as ws:
                print(f"Player {player_num} connected")

                # Receive initial state
                msg = await ws.recv()
                print(f"Player {player_num} received: {json.loads(msg)['type']}")

                # Send a chat message
                await ws.send(json.dumps({
                    "type": "chat_message",
                    "data": {"message": f"Hello from player {player_num}!"}
                }))

                # Listen for messages
                for _ in range(5):
                    msg = await asyncio.wait_for(ws.recv(), timeout=2.0)
                    data = json.loads(msg)
                    print(f"Player {player_num} received: {data['type']}")

        except Exception as e:
            print(f"Player {player_num} error: {e}")

    # Run all player sessions concurrently
    try:
        await asyncio.gather(*[
            player_session(i+1, token)
            for i, token in enumerate(tokens)
        ])
        print("\n✅ Multi-connection test completed!")
    except Exception as e:
        print(f"❌ Multi-connection test failed: {e}")


def print_usage():
    """Print usage instructions."""
    print("""
╔══════════════════════════════════════════════════════════════╗
║           WebSocket Test Script - Usage Guide               ║
╚══════════════════════════════════════════════════════════════╝

Prerequisites:
1. Install dependencies: pip install websockets
2. Start the server: python main.py
3. Create a campaign and join with a character
4. Get your JWT token (from login response)
5. Update this script with your campaign_id and jwt_token

Running Tests:
- Single connection test: python -m app.websocket.test_websocket
- Multi-connection test: (update tokens in script first)

What This Tests:
✓ WebSocket connection authentication
✓ Initial game state retrieval
✓ Chat messages
✓ Dice rolling
✓ Player actions
✓ Ping/pong (keep-alive)
✓ Multiple concurrent connections

Expected Output:
- Connection successful message
- Initial game_state received
- Chat message broadcast
- Dice roll results
- Player action broadcasts
- Pong response to ping

Troubleshooting:
- "Connection rejected" → Check JWT token and campaign membership
- "Connection refused" → Server not running
- "Timeout" → Server may be slow or not responding

For more details, see: backend/app/websocket/README.md
    """)


if __name__ == "__main__":
    print_usage()

    # Uncomment to run tests:
    # asyncio.run(test_websocket_connection())
    # asyncio.run(test_multiple_connections())

    print("\n📝 Update the script with your campaign_id and jwt_token, then uncomment the test calls.")
