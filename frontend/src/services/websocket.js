/**
 * WebSocket service for real-time game communication.
 */

const isDev = import.meta.env.DEV;

class WebSocketService {
  constructor() {
    this.ws = null;
    this.reconnectAttempts = 0;
    this.maxReconnectAttempts = 5;
    this.reconnectDelay = 1000;
    this.listeners = new Map();
    this.campaignId = null;
    this.isManuallyClosing = false;
    this.pendingDisconnect = false;
  }

  connect(campaignId, token) {
    // Prevent duplicate connections to same campaign
    if (
      this.ws &&
      this.campaignId === campaignId &&
      (this.ws.readyState === WebSocket.OPEN || this.ws.readyState === WebSocket.CONNECTING)
    ) {
      if (this.pendingDisconnect) {
        this.pendingDisconnect = false;
      }
      if (isDev) console.log('WebSocket already connected');
      return;
    }

    // Close any existing connection
    if (this.ws) {
      this.isManuallyClosing = true;
      this.ws.close(1000, 'Reconnecting');
      this.ws = null;
    }

    // Clear listeners when switching campaigns to prevent memory leak
    if (this.campaignId && this.campaignId !== campaignId) {
      this.listeners.clear();
      if (isDev) console.log('Cleared listeners for campaign switch');
    }

    this.campaignId = campaignId;
    this.token = token;

    const wsUrl = `${window.location.protocol === 'https:' ? 'wss:' : 'ws:'}//${
      window.location.host
    }/ws/game/${campaignId}?token=${token}`;

    this.ws = new WebSocket(wsUrl);

    this.ws.onopen = () => {
      if (isDev) console.log('WebSocket connected');
      this.isManuallyClosing = false;
      if (this.pendingDisconnect) {
        this.pendingDisconnect = false;
        this.isManuallyClosing = true;
        this.ws.close(1000, 'User disconnected');
        return;
      }
      this.reconnectAttempts = 0;
      this.emit('connected', { campaignId });
    };

    this.ws.onmessage = (event) => {
      try {
        const message = JSON.parse(event.data);
        this.emit(message.type, message.data);
      } catch (error) {
        if (isDev) console.error('Failed to parse WebSocket message:', error);
      }
    };

    this.ws.onerror = (error) => {
      if (this.isManuallyClosing) {
        return;
      }
      if (isDev) console.error('WebSocket error:', error);
      this.emit('error', error);
    };

    this.ws.onclose = (event) => {
      if (isDev) console.log('WebSocket closed:', event.code, event.reason);
      this.isManuallyClosing = false;
      this.emit('disconnected', { code: event.code, reason: event.reason });

      // Attempt reconnection if not a normal close
      if (event.code !== 1000 && this.reconnectAttempts < this.maxReconnectAttempts) {
        this.reconnectAttempts++;
        const delay = this.reconnectDelay * Math.pow(2, this.reconnectAttempts - 1);
        if (isDev) console.log(`Reconnecting in ${delay}ms (attempt ${this.reconnectAttempts})`);
        setTimeout(() => this.connect(campaignId, token), delay);
      }
    };
  }

  disconnect() {
    if (this.ws) {
      if (this.ws.readyState === WebSocket.CONNECTING) {
        this.pendingDisconnect = true;
        return;
      }
      this.isManuallyClosing = true;
      this.ws.close(1000, 'User disconnected');
      this.ws = null;
    }
    // Reset state on disconnect
    this.reconnectAttempts = 0;
    this.campaignId = null;
  }

  // Clear all event listeners (call when leaving game session)
  clearListeners() {
    this.listeners.clear();
  }

  send(typeOrMessage, data) {
    if (this.ws && this.ws.readyState === WebSocket.OPEN) {
      // Support both send({ type, data }) and send(type, data) calling conventions
      if (typeof typeOrMessage === 'object' && typeOrMessage.type) {
        this.ws.send(JSON.stringify(typeOrMessage));
      } else {
        this.ws.send(JSON.stringify({ type: typeOrMessage, data }));
      }
    } else {
      if (isDev) console.warn('WebSocket is not connected');
    }
  }

  // Event listener management
  on(event, callback) {
    if (!this.listeners.has(event)) {
      this.listeners.set(event, new Set());
    }
    this.listeners.get(event).add(callback);
  }

  off(event, callback) {
    if (this.listeners.has(event)) {
      this.listeners.get(event).delete(callback);
    }
  }

  emit(event, data) {
    if (this.listeners.has(event)) {
      this.listeners.get(event).forEach((callback) => callback(data));
    }
  }

  // Game-specific methods
  sendPlayerAction(action) {
    this.send('player_action', action);
  }

  sendDiceRoll(roll) {
    this.send('dice_roll', roll);
  }

  sendEndTurn() {
    this.send('end_turn', {});
  }

  sendReadyCheck() {
    this.send('ready_check', {});
  }

  sendChatMessage(message) {
    this.send('chat_message', { message });
  }
}

export const wsService = new WebSocketService();
export default wsService;
