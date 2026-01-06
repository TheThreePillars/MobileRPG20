import { useEffect, useState, useCallback, useRef } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { useGameStore } from '../store/gameStore';
import { useAuthStore } from '../store/authStore';
import wsService from '../services/websocket';
import { useVoiceRecording, useTextToSpeech } from '../hooks/useVoiceRecording'; // voice integration

function GameSessionPage() {
  const { campaignId } = useParams();
  const navigate = useNavigate();
  const [inputText, setInputText] = useState('');
  const [isLoading, setIsLoading] = useState(false);

  const { token, isAuthenticated } = useAuthStore();

  // Voice recording and TTS
  const {
    isRecording,
    isProcessing: isTranscribing,
    audioLevel,
    error: voiceError,
    startRecording,
    stopRecording,
    cancelRecording,
  } = useVoiceRecording();

  const {
    isPlaying: isSpeaking,
    isLoading: ttsLoading,
    speak,
    stop: stopSpeaking,
  } = useTextToSpeech();

  const [autoPlayVoice, setAutoPlayVoice] = useState(false);

  const {
    narration,
    partyMembers,
    currentTurn,
    isConnected,
    lastRoll,
    addNarration,
    clearNarration,
    setConnected,
    setLastRoll,
    setCurrentTurn,
    updatePartyMembers,
    reset,
  } = useGameStore();

  // WebSocket event handlers
  const handleConnected = useCallback(() => {
    setConnected(true);
    // Clear any old narration when successfully connected
    clearNarration();
    addNarration({
      speaker: 'system',
      content: 'Connected to game session.',
      timestamp: new Date().toISOString(),
    });
  }, [setConnected, clearNarration, addNarration]);

  const handleDisconnected = useCallback(() => {
    setConnected(false);
    addNarration({
      speaker: 'system',
      content: 'Disconnected from game session.',
      timestamp: new Date().toISOString(),
    });
  }, [setConnected, addNarration]);

  const handleDmNarration = useCallback((data) => {
    setIsLoading(false);
    addNarration({
      speaker: 'dm',
      content: data.narration,
      inResponseTo: data.in_response_to,
      timestamp: new Date().toISOString(),
    });
    // Auto-play TTS if enabled
    if (autoPlayVoice && data.narration) {
      speak(data.narration, 'dm');
    }
  }, [addNarration, autoPlayVoice, speak]);

  const handlePlayerAction = useCallback((data) => {
    addNarration({
      speaker: data.character_name,
      content: data.action,
      playerId: data.player_id,
      timestamp: new Date().toISOString(),
    });
  }, [addNarration]);

  const handleDiceResult = useCallback((data) => {
    setLastRoll(data);
    const critText = data.critical ? ' (Critical!)' : '';
    addNarration({
      speaker: 'dice',
      content: `${data.character_name} rolled ${data.dice}: ${data.raw_result.join('+')}${data.modifier !== 0 ? (data.modifier > 0 ? '+' : '') + data.modifier : ''} = ${data.total}${critText}`,
      rollData: data,
      timestamp: new Date().toISOString(),
    });
  }, [setLastRoll, addNarration]);

  const handleTurnUpdate = useCallback((data) => {
    setCurrentTurn(data.current_turn_player);
    addNarration({
      speaker: 'system',
      content: `Turn ${data.turn_number}: Next player's turn.`,
      timestamp: new Date().toISOString(),
    });
  }, [setCurrentTurn, addNarration]);

  const handlePlayerJoined = useCallback((data) => {
    addNarration({
      speaker: 'system',
      content: `${data.character_name} joined the session.`,
      timestamp: new Date().toISOString(),
    });
  }, [addNarration]);

  const handlePlayerLeft = useCallback((data) => {
    addNarration({
      speaker: 'system',
      content: `${data.character_name} left the session.`,
      timestamp: new Date().toISOString(),
    });
  }, [addNarration]);

  const handleGameState = useCallback((data) => {
    if (data.current_turn_player) {
      setCurrentTurn(data.current_turn_player);
    }
  }, [setCurrentTurn]);

  const handleError = useCallback((data) => {
    addNarration({
      speaker: 'error',
      content: data.message || 'An error occurred.',
      timestamp: new Date().toISOString(),
    });
    setIsLoading(false);
  }, [addNarration]);

  // Use ref to store handlers to avoid dependency issues
  const handlersRef = useRef({});
  handlersRef.current = {
    handleConnected,
    handleDisconnected,
    handleDmNarration,
    handlePlayerAction,
    handleDiceResult,
    handleTurnUpdate,
    handlePlayerJoined,
    handlePlayerLeft,
    handleGameState,
    handleError,
  };

  // Connect to WebSocket on mount
  useEffect(() => {
    if (!isAuthenticated || !token) {
      navigate('/');
      return;
    }

    // Create stable handler wrappers
    const handlers = {
      connected: (data) => handlersRef.current.handleConnected(data),
      disconnected: (data) => handlersRef.current.handleDisconnected(data),
      dm_narration: (data) => handlersRef.current.handleDmNarration(data),
      player_action: (data) => handlersRef.current.handlePlayerAction(data),
      dice_result: (data) => handlersRef.current.handleDiceResult(data),
      turn_update: (data) => handlersRef.current.handleTurnUpdate(data),
      player_joined: (data) => handlersRef.current.handlePlayerJoined(data),
      player_left: (data) => handlersRef.current.handlePlayerLeft(data),
      game_state: (data) => handlersRef.current.handleGameState(data),
      error: (data) => handlersRef.current.handleError(data),
    };

    // Set up event listeners
    Object.entries(handlers).forEach(([event, handler]) => {
      wsService.on(event, handler);
    });

    // Connect to WebSocket
    wsService.connect(campaignId, token);

    // Cleanup on unmount
    return () => {
      Object.entries(handlers).forEach(([event, handler]) => {
        wsService.off(event, handler);
      });
      wsService.disconnect();
      reset();
    };
  }, [campaignId, token, isAuthenticated, navigate, reset]);

  const handleSendAction = () => {
    if (!inputText.trim() || !isConnected) return;

    setIsLoading(true);
    wsService.sendPlayerAction({ action: inputText.trim() });
    setInputText('');
  };

  const handleDiceRoll = (dice) => {
    if (!isConnected) return;
    wsService.sendDiceRoll({ dice, modifier: 0, roll_type: 'generic' });
  };

  // Voice recording handlers
  const handleVoiceToggle = async () => {
    if (isRecording) {
      const result = await stopRecording();
      if (result?.text) {
        setInputText(result.text);
      }
    } else {
      startRecording();
    }
  };

  const handlePlayNarration = (content) => {
    if (isSpeaking) {
      stopSpeaking();
    } else {
      speak(content, 'dm');
    }
  };

  const getNarrationStyle = (speaker) => {
    switch (speaker) {
      case 'dm':
        return 'bg-dark-700 border-l-4 border-accent-gold';
      case 'system':
        return 'bg-dark-800/50 text-dark-400 text-sm italic';
      case 'error':
        return 'bg-red-900/30 border-l-4 border-red-500 text-red-300';
      case 'dice':
        return 'bg-primary-900/30 border-l-4 border-primary-500';
      default:
        return 'bg-dark-800';
    }
  };

  const getSpeakerIcon = (speaker) => {
    switch (speaker) {
      case 'dm':
        return '🎭';
      case 'system':
        return '⚙️';
      case 'error':
        return '⚠️';
      case 'dice':
        return '🎲';
      default:
        return '⚔️';
    }
  };

  return (
    <div className="flex flex-col h-[calc(100vh-60px)]">
      {/* Header */}
      <div className="bg-dark-800 px-4 py-2 border-b border-dark-600">
        <div className="flex justify-between items-center">
          <span className="font-medieval text-accent-gold">Campaign</span>
          <span className={`text-xs ${isConnected ? 'text-green-400' : 'text-red-400'}`}>
            {isConnected ? '● Connected' : '● Disconnected'}
          </span>
        </div>
      </div>

      {/* Narration Area */}
      <div className="flex-1 overflow-y-auto p-4 space-y-4">
        {narration.length === 0 ? (
          <div className="text-center text-dark-400 py-8">
            <span className="text-4xl block mb-2">🎭</span>
            <p>Waiting for the adventure to begin...</p>
            <p className="text-sm mt-2">Type an action below to start!</p>
          </div>
        ) : (
          narration.map((entry, index) => (
            <div
              key={index}
              className={`p-3 rounded-lg ${getNarrationStyle(entry.speaker)}`}
            >
              <div className="flex items-center justify-between text-xs text-dark-400 mb-1">
                <span>
                  {getSpeakerIcon(entry.speaker)}{' '}
                  {entry.speaker === 'dm' ? 'Dungeon Master' : entry.speaker}
                </span>
                {entry.speaker === 'dm' && (
                  <button
                    onClick={() => handlePlayNarration(entry.content)}
                    className="text-dark-400 hover:text-primary-400 transition-colors p-1"
                    title="Play narration"
                  >
                    🔊
                  </button>
                )}
              </div>
              <p className="text-dark-100 whitespace-pre-wrap">{entry.content}</p>
            </div>
          ))
        )}
        {isLoading && (
          <div className="p-3 rounded-lg bg-dark-700 border-l-4 border-accent-gold animate-pulse">
            <div className="text-xs text-dark-400 mb-1">🎭 Dungeon Master</div>
            <p className="text-dark-400">The DM is composing a response...</p>
          </div>
        )}
      </div>

      {/* Party Status */}
      <div className="bg-dark-800 px-4 py-2 border-t border-dark-600">
        <div className="flex gap-2 overflow-x-auto">
          {partyMembers.map((member) => (
            <div
              key={member.id}
              className={`flex-shrink-0 px-3 py-1 rounded-lg text-sm ${
                currentTurn === member.id
                  ? 'bg-primary-600'
                  : 'bg-dark-700'
              }`}
            >
              {member.name}
            </div>
          ))}
          {partyMembers.length === 0 && (
            <span className="text-dark-400 text-sm">Party members will appear here</span>
          )}
        </div>
      </div>

      {/* Input Area */}
      <div className="bg-dark-900 p-4 border-t border-dark-600">
        {/* Voice error display */}
        {voiceError && (
          <div className="text-red-400 text-sm mb-2 flex items-center gap-2">
            <span>⚠️</span> {voiceError}
          </div>
        )}

        <div className="flex gap-2">
          {/* Voice recording button */}
          <button
            onClick={handleVoiceToggle}
            disabled={!isConnected || isLoading || isTranscribing}
            className={`px-3 rounded-lg transition-all disabled:opacity-50 ${
              isRecording
                ? 'bg-red-600 hover:bg-red-700 animate-pulse'
                : 'bg-dark-700 hover:bg-dark-600'
            }`}
            title={isRecording ? 'Stop recording' : 'Start voice input'}
          >
            {isTranscribing ? (
              <span className="animate-spin">⏳</span>
            ) : isRecording ? (
              <span style={{ transform: `scale(${1 + audioLevel * 0.5})`, display: 'inline-block' }}>
                🎤
              </span>
            ) : (
              '🎤'
            )}
          </button>

          <input
            type="text"
            value={inputText}
            onChange={(e) => setInputText(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && handleSendAction()}
            placeholder={
              isRecording
                ? 'Listening...'
                : isTranscribing
                ? 'Transcribing...'
                : isConnected
                ? 'Describe your action...'
                : 'Connecting...'
            }
            disabled={!isConnected || isLoading || isRecording}
            className="input flex-1 disabled:opacity-50"
          />
          <button
            onClick={handleSendAction}
            disabled={!isConnected || isLoading || !inputText.trim() || isRecording}
            className="btn-primary px-4 disabled:opacity-50"
          >
            {isLoading ? '...' : 'Send'}
          </button>
        </div>

        {/* Voice controls row */}
        <div className="flex items-center gap-4 mt-2">
          {/* Auto-play toggle */}
          <label className="flex items-center gap-2 text-sm text-dark-400 cursor-pointer">
            <input
              type="checkbox"
              checked={autoPlayVoice}
              onChange={(e) => setAutoPlayVoice(e.target.checked)}
              className="rounded bg-dark-700 border-dark-500"
            />
            <span>🔊 Auto-play DM voice</span>
          </label>

          {/* Speaking indicator */}
          {(isSpeaking || ttsLoading) && (
            <span className="text-sm text-primary-400 flex items-center gap-1">
              {ttsLoading ? '⏳ Loading...' : '🔊 Speaking...'}
              <button
                onClick={stopSpeaking}
                className="text-red-400 hover:text-red-300 ml-1"
                title="Stop"
              >
                ⏹️
              </button>
            </span>
          )}
        </div>

        {/* Quick Dice Buttons */}
        <div className="flex gap-2 mt-2 overflow-x-auto">
          {['1d20', '1d12', '1d10', '1d8', '1d6', '1d4'].map((dice) => (
            <button
              key={dice}
              onClick={() => handleDiceRoll(dice)}
              disabled={!isConnected}
              className="dice-button disabled:opacity-50"
            >
              {dice.replace('1', '')}
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}

export default GameSessionPage;
