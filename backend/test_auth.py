"""
Simple test script to verify authentication endpoints.
Run this after starting the server to test the auth flow.
"""
import requests
import json

BASE_URL = "http://localhost:8000/api/auth"


def test_register():
    """Test player registration."""
    print("\n=== Testing Registration ===")

    payload = {"name": "TestPlayer"}
    response = requests.post(f"{BASE_URL}/register", json=payload)

    print(f"Status Code: {response.status_code}")
    print(f"Response: {json.dumps(response.json(), indent=2)}")

    if response.status_code == 201:
        data = response.json()
        return data["player"]["id"], data["token"]
    return None, None


def test_login(player_id):
    """Test player login."""
    print("\n=== Testing Login ===")

    payload = {"player_id": player_id}
    response = requests.post(f"{BASE_URL}/login", json=payload)

    print(f"Status Code: {response.status_code}")
    print(f"Response: {json.dumps(response.json(), indent=2)}")

    if response.status_code == 200:
        data = response.json()
        return data["token"]
    return None


def test_get_me(token):
    """Test getting current player info."""
    print("\n=== Testing Get Current Player ===")

    headers = {"Authorization": f"Bearer {token}"}
    response = requests.get(f"{BASE_URL}/me", headers=headers)

    print(f"Status Code: {response.status_code}")
    print(f"Response: {json.dumps(response.json(), indent=2)}")


def test_invalid_token():
    """Test with invalid token."""
    print("\n=== Testing Invalid Token ===")

    headers = {"Authorization": "Bearer invalid_token_here"}
    response = requests.get(f"{BASE_URL}/me", headers=headers)

    print(f"Status Code: {response.status_code}")
    print(f"Response: {json.dumps(response.json(), indent=2)}")


def test_missing_token():
    """Test without token."""
    print("\n=== Testing Missing Token ===")

    response = requests.get(f"{BASE_URL}/me")

    print(f"Status Code: {response.status_code}")
    print(f"Response: {json.dumps(response.json(), indent=2)}")


if __name__ == "__main__":
    print("Starting Authentication Tests...")
    print(f"Base URL: {BASE_URL}")

    try:
        # Test registration
        player_id, register_token = test_register()

        if player_id and register_token:
            print(f"\nPlayer ID: {player_id}")
            print(f"Token (first 20 chars): {register_token[:20]}...")

            # Test login with the same player
            login_token = test_login(player_id)

            if login_token:
                # Test getting current player info
                test_get_me(login_token)

            # Test invalid scenarios
            test_invalid_token()
            test_missing_token()
        else:
            print("\nRegistration failed, skipping other tests")

    except requests.exceptions.ConnectionError:
        print("\nError: Could not connect to server.")
        print("Make sure the server is running: uvicorn main:app --reload")
    except Exception as e:
        print(f"\nUnexpected error: {e}")
