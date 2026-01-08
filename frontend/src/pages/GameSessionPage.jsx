import { useEffect, useState, useCallback, useRef, useMemo } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { List } from 'react-window';
import { useGameStore } from '../store/gameStore';
import { useAuthStore } from '../store/authStore';
import { useCharacterStore } from '../store/characterStore';
import wsService from '../services/websocket';
import api from '../services/api';
import { useVoiceRecording, useTextToSpeech } from '../hooks/useVoiceRecording';
import CombatTracker from '../components/CombatTracker';
import SpellCastingModal from '../components/SpellCastingModal';
import InventoryPanel from '../components/InventoryPanel';
import CharacterSheetModal from '../components/CharacterSheetModal';
import DMPanel from '../components/DMPanel';
import AchievementToast from '../components/AchievementToast';

function GameSessionPage() {
  const { campaignId } = useParams();
  const navigate = useNavigate();
  const [inputText, setInputText] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [showSessionMenu, setShowSessionMenu] = useState(false);
  const [showSessionList, setShowSessionList] = useState(false);
  const [showSpellModal, setShowSpellModal] = useState(false);
  const [showInventory, setShowInventory] = useState(false);
  const [showAttackModal, setShowAttackModal] = useState(false);
  const [attackTarget, setAttackTarget] = useState({ name: 'Enemy', ac: 15 });
  const [selectedWeapon, setSelectedWeapon] = useState(null);
  const [showRollModal, setShowRollModal] = useState(false);
  const [rollType, setRollType] = useState('saving_throw'); // saving_throw, skill_check, ability_check
  const [rollConfig, setRollConfig] = useState({
    saveType: 'fortitude',
    skillName: 'Perception',
    abilityName: 'strength',
    dc: '',
    reason: ''
  });
  const [readyPlayers, setReadyPlayers] = useState(new Set());
  const [showReadyCheck, setShowReadyCheck] = useState(false);
  const [achievementToast, setAchievementToast] = useState(null);
  const [showCharacterSheet, setShowCharacterSheet] = useState(false);
  const [selectedCharacterId, setSelectedCharacterId] = useState(null);
  const [showDMPanel, setShowDMPanel] = useState(false);
  const [isDM, setIsDM] = useState(false);

  const { token, isAuthenticated } = useAuthStore();
  const { characters, fetchCharacters } = useCharacterStore();

  // Multi-character state from game store
  const {
    myCharactersInSession,
    currentTurnCharacterId,
    initiativeOrder,
    setMyCharactersInSession,
    getActiveCharacter,
    isMyTurn,
    handleTurnUpdate: handleTurnUpdateStore,
  } = useGameStore();

  // Get the active character - the one whose turn it is (or first character if no turn tracking)
  const activeCharacter = getActiveCharacter();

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
  const perfLoggingEnabled = import.meta.env.VITE_PERF_LOGGING === 'true';

  const {
    narration,
    partyMembers,
    currentTurn,
    isConnected,
    lastRoll,
    currentSession,
    currentCampaign,
    availableSessions,
    isSavingSession,
    isLoadingSession,
    lastSaveTime,
    combatState,
    addNarration,
    clearNarration,
    setConnected,
    setLastRoll,
    setCurrentTurn,
    updatePartyMembers,
    setCampaign,
    saveSession,
    loadSession,
    listCampaignSessions,
    endSession,
    setCombatState,
    updateCombatState,
    clearCombatState,
    reset,
    restoreSessionHistory,
    restoreGameState,
  } = useGameStore();

  // WebSocket event handlers
  const handleConnected = useCallback(() => {
    setConnected(true);
    // Don't clear narration here - session_history will be sent with saved events
    addNarration({
      speaker: 'system',
      content: 'Connected to game session.',
      timestamp: new Date().toISOString(),
    });
  }, [setConnected, addNarration]);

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
      voiceSegments: data.voice_segments,
      timestamp: new Date().toISOString(),
    });

    // Auto-play TTS if enabled
    if (autoPlayVoice && data.narration) {
      // If we have voice segments, use them for multi-voice TTS
      if (data.voice_segments && data.voice_segments.length > 0) {
        // For now, just use the primary DM voice
        // Future: implement sequential playback of different voices
        speak(data.narration, data.voice_profile_id || 'dm');
      } else {
        speak(data.narration, data.voice_profile_id || 'dm');
      }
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
    // Also update character turn tracking
    if (data.current_character_id) {
      handleTurnUpdateStore({
        character_id: data.current_character_id,
        initiative_order: data.initiative_order,
      });
    }
    addNarration({
      speaker: 'system',
      content: `Turn ${data.turn_number}: Next player's turn.`,
      timestamp: new Date().toISOString(),
    });
  }, [setCurrentTurn, addNarration, handleTurnUpdateStore]);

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
    // Restore saved game state if available
    if (data.saved_state) {
      restoreGameState(data.saved_state);
    }
  }, [setCurrentTurn, restoreGameState]);

  // Handle session history restoration (on reconnect)
  const handleSessionHistory = useCallback((data) => {
    if (data.events && data.events.length > 0) {
      // Clear existing narration and restore from server
      clearNarration();
      restoreSessionHistory(data.events);
      addNarration({
        speaker: 'system',
        content: `Session restored with ${data.events.length} events.`,
        timestamp: new Date().toISOString(),
      });
    }
  }, [clearNarration, restoreSessionHistory, addNarration]);

  const handleError = useCallback((data) => {
    addNarration({
      speaker: 'error',
      content: data.message || 'An error occurred.',
      timestamp: new Date().toISOString(),
    });
    setIsLoading(false);
  }, [addNarration]);

  // Combat event handlers
  const handleCombatStarted = useCallback((data) => {
    addNarration({
      speaker: 'system',
      content: data.message || 'Combat has begun!',
      timestamp: new Date().toISOString(),
    });
  }, [addNarration]);

  const handleCombatEnded = useCallback((data) => {
    clearCombatState();
    addNarration({
      speaker: 'system',
      content: data.message || 'Combat has ended.',
      timestamp: new Date().toISOString(),
    });
  }, [addNarration, clearCombatState]);

  const handleCombatStateUpdate = useCallback((data) => {
    setCombatState(data);
  }, [setCombatState]);

  const handleInitiativeRolled = useCallback((data) => {
    addNarration({
      speaker: 'dice',
      content: `${data.character_name} rolled initiative: ${data.roll} + ${data.bonus} = ${data.total}`,
      timestamp: new Date().toISOString(),
    });
  }, [addNarration]);

  const handleTurnChanged = useCallback((data) => {
    if (data.current_combatant) {
      // Update turn tracking with current character
      handleTurnUpdateStore({
        character_id: data.current_combatant.id,
        initiative_order: data.initiative_order,
      });
      addNarration({
        speaker: 'system',
        content: `It's ${data.current_combatant.name}'s turn! (Round ${data.round_number})`,
        timestamp: new Date().toISOString(),
      });
    }
  }, [addNarration, handleTurnUpdateStore]);

  const handleRoundStarted = useCallback((data) => {
    addNarration({
      speaker: 'system',
      content: `--- Round ${data.round_number} ---`,
      timestamp: new Date().toISOString(),
    });
  }, [addNarration]);

  const handleDamageDealt = useCallback((data) => {
    const stateMsg = data.state_message ? ` - ${data.state_message}` : '';
    addNarration({
      speaker: 'system',
      content: `${data.target_name} takes ${data.damage} ${data.is_nonlethal ? 'nonlethal ' : ''}damage (${data.hp_current}/${data.hp_max} HP)${stateMsg}`,
      timestamp: new Date().toISOString(),
    });
  }, [addNarration]);

  const handleHealingApplied = useCallback((data) => {
    const stateMsg = data.state_message ? ` - ${data.state_message}` : '';
    addNarration({
      speaker: 'system',
      content: `${data.target_name} heals ${data.amount} HP (${data.hp_current}/${data.hp_max} HP)${stateMsg}`,
      timestamp: new Date().toISOString(),
    });
  }, [addNarration]);

  const handleSpellCast = useCallback((data) => {
    addNarration({
      speaker: data.character_name,
      content: `casts ${data.spell_name} (level ${data.spell_level})`,
      timestamp: new Date().toISOString(),
    });
  }, [addNarration]);

  const handleRestCompleted = useCallback((data) => {
    addNarration({
      speaker: 'system',
      content: data.message,
      timestamp: new Date().toISOString(),
    });
    if (data.spell_slots_recovered) {
      addNarration({
        speaker: 'system',
        content: 'All spell slots have been recovered!',
        timestamp: new Date().toISOString(),
      });
    }
    // Refresh character data to show updated HP
    fetchCharacters();
  }, [addNarration, fetchCharacters]);

  const handleAttackResult = useCallback((data) => {
    const hitText = data.hit
      ? data.is_critical
        ? 'CRITICAL HIT!'
        : 'Hit!'
      : 'Miss!';
    const damageText = data.hit ? ` Deals ${data.damage} damage!` : '';
    const rollBreakdown = `(${data.attack_roll} + ${data.attack_modifier} = ${data.attack_total} vs AC ${data.target_ac})`;

    addNarration({
      speaker: data.attacker_name,
      content: `attacks ${data.target_name} with ${data.weapon_name}: ${hitText}${damageText} ${rollBreakdown}`,
      timestamp: new Date().toISOString(),
      rollData: {
        hit: data.hit,
        is_critical: data.is_critical,
        damage: data.damage,
        attack_roll: data.attack_roll,
        attack_total: data.attack_total,
        target_ac: data.target_ac,
      },
    });
  }, [addNarration]);

  const handleSavingThrowResult = useCallback((data) => {
    const resultIcon = data.success === true ? '✓' : data.success === false ? '✗' : '';
    const natText = data.natural_20 ? ' (Natural 20!)' : data.natural_1 ? ' (Natural 1!)' : '';

    addNarration({
      speaker: 'dice',
      content: `${data.character_name} ${data.save_type} Save: ${data.roll} + ${data.modifier} = ${data.total}${data.dc ? ` vs DC ${data.dc} ${resultIcon}` : ''}${natText}${data.reason ? ` (${data.reason})` : ''}`,
      timestamp: new Date().toISOString(),
      rollData: data,
    });
  }, [addNarration]);

  const handleSkillCheckResult = useCallback((data) => {
    const resultIcon = data.success === true ? '✓' : data.success === false ? '✗' : '';

    addNarration({
      speaker: 'dice',
      content: `${data.character_name} ${data.skill_name}: ${data.roll} + ${data.modifier} = ${data.total}${data.dc ? ` vs DC ${data.dc} ${resultIcon}` : ''}${data.reason ? ` (${data.reason})` : ''}`,
      timestamp: new Date().toISOString(),
      rollData: data,
    });
  }, [addNarration]);

  const handleAbilityCheckResult = useCallback((data) => {
    const resultIcon = data.success === true ? '✓' : data.success === false ? '✗' : '';

    addNarration({
      speaker: 'dice',
      content: `${data.character_name} ${data.ability_name} Check: ${data.roll} + ${data.modifier} = ${data.total}${data.dc ? ` vs DC ${data.dc} ${resultIcon}` : ''}${data.reason ? ` (${data.reason})` : ''}`,
      timestamp: new Date().toISOString(),
      rollData: data,
    });
  }, [addNarration]);

  const handleRollRequest = useCallback((data) => {
    // Show notification
    addNarration({
      speaker: 'dm',
      content: `Roll requested: ${data.roll_type} ${data.skill || data.ability || data.save_type} DC ${data.dc} - ${data.reason}`,
      timestamp: new Date().toISOString(),
    });

    // Pre-fill and open roll modal
    setRollConfig({
      saveType: data.save_type || 'fortitude',
      skillName: data.skill || 'Perception',
      abilityName: data.ability || 'strength',
      dc: data.dc?.toString() || '',
      reason: data.reason || ''
    });
    setRollType(data.roll_type || 'skill_check');
    setShowRollModal(true);
  }, [addNarration]);

  const handlePartyStateUpdate = useCallback((data) => {
    updatePartyMembers(data.members);
  }, [updatePartyMembers]);

  const handleReadyState = useCallback((data) => {
    setReadyPlayers(new Set(data.ready_player_ids));
    setShowReadyCheck(data.show_ready_check);
  }, []);

  const handleAchievementUnlocked = useCallback((data) => {
    // Show achievement toast
    setAchievementToast(data.achievement);

    // Add to narration
    addNarration({
      speaker: 'system',
      content: `Achievement unlocked: ${data.achievement.name} (+${data.achievement.points} points)`,
      timestamp: new Date().toISOString(),
    });
  }, [addNarration]);

  // Ref for auto-scrolling to latest message
  const narrationEndRef = useRef(null);

  // Use ref to store handlers to avoid dependency issues
  const handlersRef = useRef({});
  // State update handler (for conflict resolution)
  const handleStateUpdate = useCallback((data) => {
    useGameStore.getState().handleStateUpdate(data);
  }, []);

  // State conflict handler
  const handleStateConflict = useCallback((data) => {
    useGameStore.getState().handleStateConflict(data);
    // Optionally show a toast or alert
    addNarration({
      type: 'system',
      content: `Game state changed: ${data.message}`,
      timestamp: new Date().toISOString(),
    });
  }, [addNarration]);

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
    handleSessionHistory,
    handleError,
    handleCombatStarted,
    handleCombatEnded,
    handleCombatStateUpdate,
    handleInitiativeRolled,
    handleTurnChanged,
    handleRoundStarted,
    handleDamageDealt,
    handleHealingApplied,
    handleSpellCast,
    handleRestCompleted,
    handleAttackResult,
    handleSavingThrowResult,
    handleSkillCheckResult,
    handleAbilityCheckResult,
    handleRollRequest,
    handlePartyStateUpdate,
    handleReadyState,
    handleStateUpdate,
    handleStateConflict,
    handleAchievementUnlocked,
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
      session_history: (data) => handlersRef.current.handleSessionHistory(data),
      error: (data) => handlersRef.current.handleError(data),
      combat_started: (data) => handlersRef.current.handleCombatStarted(data),
      combat_ended: (data) => handlersRef.current.handleCombatEnded(data),
      combat_state_update: (data) => handlersRef.current.handleCombatStateUpdate(data),
      initiative_rolled: (data) => handlersRef.current.handleInitiativeRolled(data),
      turn_changed: (data) => handlersRef.current.handleTurnChanged(data),
      round_started: (data) => handlersRef.current.handleRoundStarted(data),
      damage_dealt: (data) => handlersRef.current.handleDamageDealt(data),
      healing_applied: (data) => handlersRef.current.handleHealingApplied(data),
      spell_cast: (data) => handlersRef.current.handleSpellCast(data),
      rest_completed: (data) => handlersRef.current.handleRestCompleted(data),
      attack_result: (data) => handlersRef.current.handleAttackResult(data),
      saving_throw_result: (data) => handlersRef.current.handleSavingThrowResult(data),
      skill_check_result: (data) => handlersRef.current.handleSkillCheckResult(data),
      ability_check_result: (data) => handlersRef.current.handleAbilityCheckResult(data),
      roll_request: (data) => handlersRef.current.handleRollRequest(data),
      party_state_update: (data) => handlersRef.current.handlePartyStateUpdate(data),
      ready_state: (data) => handlersRef.current.handleReadyState(data),
      state_update: (data) => handlersRef.current.handleStateUpdate(data),
      state_conflict: (data) => handlersRef.current.handleStateConflict(data),
      achievement_unlocked: (data) => handlersRef.current.handleAchievementUnlocked(data),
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

  // Auto-scroll to bottom when new narration is added
  useEffect(() => {
    if (narrationEndRef.current) {
      narrationEndRef.current.scrollIntoView({ behavior: 'smooth' });
    }
  }, [narration]);

  useEffect(() => {
    if (perfLoggingEnabled) {
      console.log(`[perf] narration entries=${narration.length}`);
    }
  }, [narration.length, perfLoggingEnabled]);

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

  // Session management handlers
  const handleSaveSession = async () => {
    const result = await saveSession();
    if (result.success) {
      addNarration({
        speaker: 'system',
        content: 'Game saved successfully!',
        timestamp: new Date().toISOString(),
      });
      setShowSessionMenu(false);
    } else {
      addNarration({
        speaker: 'error',
        content: `Failed to save: ${result.error}`,
        timestamp: new Date().toISOString(),
      });
    }
  };

  const handleLoadSessionClick = async () => {
    const result = await listCampaignSessions(campaignId);
    if (result.success) {
      setShowSessionList(true);
      setShowSessionMenu(false);
    }
  };

  const handleSelectSession = async (sessionId) => {
    const result = await loadSession(sessionId);
    if (result.success) {
      addNarration({
        speaker: 'system',
        content: `Loaded Session #${result.session.session_number}`,
        timestamp: new Date().toISOString(),
      });
      setShowSessionList(false);
    } else {
      addNarration({
        speaker: 'error',
        content: `Failed to load: ${result.error}`,
        timestamp: new Date().toISOString(),
      });
    }
  };

  const formatTimestamp = (timestamp) => {
    if (!timestamp) return '';
    const date = new Date(timestamp);
    return date.toLocaleString();
  };

  const formatDuration = (minutes) => {
    if (!minutes) return 'In progress';
    const hours = Math.floor(minutes / 60);
    const mins = minutes % 60;
    return hours > 0 ? `${hours}h ${mins}m` : `${mins}m`;
  };

  // Combat action handlers
  const handleRollInitiative = () => {
    if (!isConnected) return;
    wsService.send({
      type: 'roll_initiative',
      data: {}
    });
  };

  const handleNextTurn = () => {
    if (!isConnected) return;
    wsService.send({
      type: 'next_combat_turn',
      data: {}
    });
  };

  const handleEndCombat = () => {
    if (!isConnected) return;
    wsService.send({
      type: 'end_combat',
      data: {}
    });
  };

  // Fetch characters on mount
  useEffect(() => {
    if (isAuthenticated) {
      fetchCharacters();
    }
  }, [isAuthenticated, fetchCharacters]);

  // Load campaign data and set in store for save functionality
  useEffect(() => {
    const loadCampaignData = async () => {
      if (!campaignId || !isAuthenticated) return;

      try {
        // Fetch campaign by ID (need to use participants endpoint to get campaign info)
        const response = await api.get(`/campaigns/${campaignId}/participants`);
        if (response.data) {
          setCampaign({
            id: response.data.campaign_id,
            name: response.data.campaign_name,
          });
        }
      } catch (err) {
        console.error('Failed to load campaign data:', err);
        // Set minimal campaign data so save can work
        setCampaign({ id: campaignId, name: 'Campaign' });
      }
    };

    loadCampaignData();
  }, [campaignId, isAuthenticated, setCampaign]);

  // Load characters for this specific campaign
  useEffect(() => {
    const loadCampaignCharacters = async () => {
      if (!campaignId || !isAuthenticated) return;

      try {
        const response = await api.get(`/campaigns/${campaignId}/my-participation`);
        if (response.data.characters && response.data.characters.length > 0) {
          setMyCharactersInSession(response.data.characters);
        }
        // Check if current user is the campaign creator (DM)
        setIsDM(response.data.is_creator === true);
      } catch (err) {
        console.error('Failed to load campaign participation:', err);
        // Fallback to first 2 characters if endpoint fails
        if (characters.length > 0 && myCharactersInSession.length === 0) {
          setMyCharactersInSession(characters.slice(0, 2));
        }
        setIsDM(false);
      }
    };

    loadCampaignCharacters();
  }, [campaignId, isAuthenticated, characters, myCharactersInSession.length, setMyCharactersInSession]);

  // Spell casting handler - opens modal or sends cast command
  const handleCastSpell = (spellName, spellLevel) => {
    if (!isConnected) return;

    if (!activeCharacter) {
      addNarration({
        speaker: 'error',
        content: 'No character selected. Please select a character first.',
        timestamp: new Date().toISOString(),
      });
      return;
    }

    wsService.send({
      type: 'cast_spell',
      data: {
        character_id: activeCharacter.id,
        spell_level: spellLevel,
        spell_name: spellName
      }
    });
  };

  // Open spell modal
  const handleOpenSpellModal = () => {
    if (!activeCharacter) {
      alert('No character selected. Please create or select a character first.');
      return;
    }
    setShowSpellModal(true);
  };

  // Rest handler
  const handleRest = () => {
    if (!isConnected) return;

    if (!activeCharacter) {
      addNarration({
        speaker: 'error',
        content: 'No character selected. Please join the campaign with a character first.',
        timestamp: new Date().toISOString(),
      });
      return;
    }

    const confirmed = window.confirm(
      'Rest for 8 hours? This will recover HP and spell slots but time will pass in the game.'
    );

    if (!confirmed) return;

    wsService.send({
      type: 'rest',
      data: {
        character_id: activeCharacter.id
      }
    });
  };

  // Attack handler
  const handleAttack = () => {
    if (!isConnected || !activeCharacter) return;

    wsService.send({
      type: 'attack_roll',
      data: {
        target_name: attackTarget.name,
        target_ac: attackTarget.ac,
        weapon_name: selectedWeapon?.name || null,
        other_bonuses: 0,
      }
    });

    setShowAttackModal(false);
  };

  // Get equipped weapons for attack selection
  const getEquippedWeapons = () => {
    if (!activeCharacter?.equipment) return [];
    return activeCharacter.equipment.filter(
      item => item.type === 'weapon' && item.equipped
    );
  };

  // Roll check handler
  const handleRollCheck = () => {
    if (!isConnected || !activeCharacter) return;

    const dc = rollConfig.dc ? parseInt(rollConfig.dc) : null;

    if (rollType === 'saving_throw') {
      wsService.send({
        type: 'saving_throw',
        data: {
          save_type: rollConfig.saveType,
          dc: dc,
          reason: rollConfig.reason
        }
      });
    } else if (rollType === 'skill_check') {
      wsService.send({
        type: 'skill_check',
        data: {
          skill_name: rollConfig.skillName,
          dc: dc,
          reason: rollConfig.reason
        }
      });
    } else if (rollType === 'ability_check') {
      wsService.send({
        type: 'ability_check',
        data: {
          ability_name: rollConfig.abilityName,
          dc: dc,
          reason: rollConfig.reason
        }
      });
    }

    setShowRollModal(false);
    setRollConfig({ ...rollConfig, dc: '', reason: '' });
  };

  // Direct roll handlers for simplified modal
  const handleDirectSavingThrow = (saveType) => {
    if (!isConnected || !activeCharacter) return;
    const dc = rollConfig.dc ? parseInt(rollConfig.dc) : null;
    wsService.send({
      type: 'saving_throw',
      data: {
        save_type: saveType,
        dc: dc,
        reason: rollConfig.reason
      }
    });
    setShowRollModal(false);
    setRollConfig({ saveType, skillName: rollConfig.skillName, abilityName: rollConfig.abilityName, dc: '', reason: '' });
  };

  const handleDirectAbilityCheck = (abilityName) => {
    if (!isConnected || !activeCharacter) return;
    const dc = rollConfig.dc ? parseInt(rollConfig.dc) : null;
    wsService.send({
      type: 'ability_check',
      data: {
        ability_name: abilityName,
        dc: dc,
        reason: rollConfig.reason
      }
    });
    setShowRollModal(false);
    setRollConfig({ saveType: rollConfig.saveType, skillName: rollConfig.skillName, abilityName, dc: '', reason: '' });
  };

  const handleDirectSkillCheck = () => {
    if (!isConnected || !activeCharacter) return;
    const dc = rollConfig.dc ? parseInt(rollConfig.dc) : null;
    wsService.send({
      type: 'skill_check',
      data: {
        skill_name: rollConfig.skillName,
        dc: dc,
        reason: rollConfig.reason
      }
    });
    setShowRollModal(false);
    setRollConfig({ ...rollConfig, dc: '', reason: '' });
  };

  // Pathfinder skill list
  const PATHFINDER_SKILLS = [
    'Acrobatics', 'Appraise', 'Bluff', 'Climb', 'Craft', 'Diplomacy',
    'Disable Device', 'Disguise', 'Escape Artist', 'Fly', 'Handle Animal',
    'Heal', 'Intimidate', 'Knowledge (Arcana)', 'Knowledge (Dungeoneering)',
    'Knowledge (Engineering)', 'Knowledge (Geography)', 'Knowledge (History)',
    'Knowledge (Local)', 'Knowledge (Nature)', 'Knowledge (Nobility)',
    'Knowledge (Planes)', 'Knowledge (Religion)', 'Linguistics', 'Perception',
    'Perform', 'Profession', 'Ride', 'Sense Motive', 'Sleight of Hand',
    'Spellcraft', 'Stealth', 'Survival', 'Swim', 'Use Magic Device'
  ];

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
      {/* Achievement Toast */}
      {achievementToast && (
        <AchievementToast
          achievement={achievementToast}
          onClose={() => setAchievementToast(null)}
        />
      )}
      {/* Header */}
      <div className="bg-dark-800 px-4 py-2 border-b border-dark-600">
        <div className="flex justify-between items-center">
          <div className="flex items-center gap-3">
            <span className="font-medieval text-accent-gold">Campaign</span>
            {currentSession && (
              <span className="text-xs text-dark-400">
                Session #{currentSession.session_number}
              </span>
            )}
          </div>
          <div className="flex items-center gap-3">
            {lastSaveTime && (
              <span className="text-xs text-dark-400" title={formatTimestamp(lastSaveTime)}>
                💾 Saved
              </span>
            )}
            <button
              onClick={() => setShowSessionMenu(!showSessionMenu)}
              className="text-dark-300 hover:text-accent-gold transition-colors px-2 py-1 rounded"
              title="Session menu"
            >
              ⚙️
            </button>
            <span className={`text-xs ${isConnected ? 'text-green-400' : 'text-red-400'}`}>
              {isConnected ? '● Connected' : '● Disconnected'}
            </span>
          </div>
        </div>
      </div>

      {/* Session Menu Dropdown */}
      {showSessionMenu && (
        <div className="absolute top-14 right-4 bg-dark-800 border border-dark-600 rounded-lg shadow-lg z-10 min-w-[200px]">
          <div className="p-2 space-y-1">
            <button
              onClick={handleSaveSession}
              disabled={isSavingSession || !isConnected}
              className="w-full text-left px-3 py-2 rounded hover:bg-dark-700 transition-colors disabled:opacity-50 flex items-center gap-2"
            >
              <span>💾</span>
              <span>{isSavingSession ? 'Saving...' : 'Save Session'}</span>
            </button>
            <button
              onClick={handleLoadSessionClick}
              disabled={isLoadingSession}
              className="w-full text-left px-3 py-2 rounded hover:bg-dark-700 transition-colors disabled:opacity-50 flex items-center gap-2"
            >
              <span>📂</span>
              <span>Load Session</span>
            </button>
            <button
              onClick={() => {
                setShowSessionMenu(false);
                navigate('/hub');
              }}
              className="w-full text-left px-3 py-2 rounded hover:bg-dark-700 transition-colors flex items-center gap-2 text-red-400"
            >
              <span>🚪</span>
              <span>Leave Campaign</span>
            </button>
          </div>
        </div>
      )}

      {/* Session List Modal */}
      {showSessionList && (
        <div className="fixed inset-0 bg-black/80 flex items-center justify-center z-20 p-4">
          <div className="bg-dark-900 rounded-lg border border-dark-600 max-w-lg w-full max-h-[80vh] overflow-hidden flex flex-col">
            <div className="p-4 border-b border-dark-600 flex justify-between items-center">
              <h2 className="text-xl font-medieval text-accent-gold">Load Session</h2>
              <button
                onClick={() => setShowSessionList(false)}
                className="text-dark-400 hover:text-dark-200 text-2xl leading-none"
              >
                ×
              </button>
            </div>
            <div className="overflow-y-auto p-4 space-y-2">
              {availableSessions.length === 0 ? (
                <div className="text-center text-dark-400 py-8">
                  <p>No saved sessions yet</p>
                  <p className="text-sm mt-2">Play and save to create your first session!</p>
                </div>
              ) : (
                availableSessions.map((session) => (
                  <button
                    key={session.id}
                    onClick={() => handleSelectSession(session.id)}
                    disabled={isLoadingSession}
                    className="w-full text-left p-3 rounded-lg bg-dark-800 hover:bg-dark-700 border border-dark-600 transition-colors disabled:opacity-50"
                  >
                    <div className="flex justify-between items-start">
                      <div>
                        <div className="font-bold text-accent-gold">
                          Session #{session.session_number}
                          {session.is_active && (
                            <span className="ml-2 text-xs text-green-400">● Active</span>
                          )}
                        </div>
                        <div className="text-sm text-dark-400 mt-1">
                          {formatTimestamp(session.started_at)}
                        </div>
                        {session.last_location && (
                          <div className="text-sm text-dark-300 mt-1">
                            📍 {session.last_location}
                          </div>
                        )}
                      </div>
                      <div className="text-right text-xs text-dark-400">
                        <div>{formatDuration(session.duration_minutes)}</div>
                        {session.event_count > 0 && (
                          <div className="mt-1">{session.event_count} events</div>
                        )}
                      </div>
                    </div>
                  </button>
                ))
              )}
            </div>
          </div>
        </div>
      )}

      {/* Main Content Area */}
      <div className="flex-1 overflow-y-auto p-4 space-y-4">
        {/* Combat Tracker - shows when in combat */}
        {combatState && combatState.in_combat && (
          <div className="mb-4">
            <CombatTracker
              combatState={combatState}
              onNextTurn={handleNextTurn}
              onEndCombat={handleEndCombat}
              onRollInitiative={handleRollInitiative}
              currentPlayerId={null} // Would need to track this
              isDM={false} // Would need to determine this
            />
          </div>
        )}

        {/* Narration Area - Virtualized for performance */}
        <div className="relative">
        {narration.length === 0 ? (
          <div className="text-center text-dark-400 py-8">
            <span className="text-4xl block mb-2">🎭</span>
            <p>Waiting for the adventure to begin...</p>
            <p className="text-sm mt-2">Type an action below to start!</p>
          </div>
        ) : (
          <>
            {/* Virtualized list for performance with large narration history */}
            {narration.length > 20 ? (
              <List
                height={400}
                itemCount={narration.length}
                itemSize={80}
                width="100%"
                itemData={{ narration, getNarrationStyle, getSpeakerIcon, handlePlayNarration }}
                initialScrollOffset={narration.length * 80}
              >
                {({ index, style, data }) => {
                  const entry = data.narration[index];
                  return (
                    <div style={style} className="px-1">
                      <div className={`p-3 rounded-lg h-full ${data.getNarrationStyle(entry.speaker)}`}>
                        <div className="flex items-center justify-between text-xs text-dark-400 mb-1">
                          <span>
                            {data.getSpeakerIcon(entry.speaker)}{' '}
                            {entry.speaker === 'dm' ? 'Dungeon Master' : entry.speaker}
                          </span>
                          {entry.speaker === 'dm' && (
                            <button
                              onClick={() => data.handlePlayNarration(entry.content)}
                              className="text-dark-400 hover:text-primary-400 transition-colors p-1"
                              title="Play narration"
                            >
                              🔊
                            </button>
                          )}
                        </div>
                        <p className="text-dark-100 whitespace-pre-wrap text-sm line-clamp-2">{entry.content}</p>
                      </div>
                    </div>
                  );
                }}
              </List>
            ) : (
              // For small lists, render normally (better UX for short sessions)
              narration.map((entry, index) => (
                <div
                  key={index}
                  className={`p-3 rounded-lg mb-2 ${getNarrationStyle(entry.speaker)}`}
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
          </>
        )}
        {isLoading && (
          <div className="p-3 rounded-lg bg-dark-700 border-l-4 border-accent-gold animate-pulse">
            <div className="text-xs text-dark-400 mb-1">🎭 Dungeon Master</div>
            <p className="text-dark-400">The DM is composing a response...</p>
          </div>
        )}
        {/* Auto-scroll anchor */}
        <div ref={narrationEndRef} />
        </div>
      </div>

      {/* Party Status */}
      <div className="bg-dark-800 px-4 py-2 border-t border-dark-600">
        <div className="flex gap-2 overflow-x-auto">
          {partyMembers.map((member) => (
            <button
              key={member.id}
              onClick={() => {
                setSelectedCharacterId(member.id);
                setShowCharacterSheet(true);
              }}
              className={`flex-shrink-0 px-3 py-1 rounded-lg text-sm hover:opacity-80 transition-opacity cursor-pointer ${
                currentTurn === member.id
                  ? 'bg-primary-600'
                  : 'bg-dark-700'
              }`}
              title={`View ${member.name}'s character sheet`}
            >
              {member.name}
            </button>
          ))}
          {partyMembers.length === 0 && (
            <span className="text-dark-400 text-sm">Party members will appear here</span>
          )}
        </div>
      </div>

      {/* Input Area */}
      <div className="bg-dark-900 p-4 border-t border-dark-600">
        {/* Ready Check UI */}
        {showReadyCheck && (
          <div className="mb-3 p-3 bg-yellow-900/30 border border-yellow-600 rounded-lg">
            <div className="flex justify-between items-center">
              <span className="text-sm text-yellow-300">Ready check in progress...</span>
              <button
                onClick={() => wsService.send({ type: 'ready_check', data: {} })}
                className={`px-4 py-2 rounded-lg font-semibold transition-colors ${
                  readyPlayers.has(token) ? 'bg-green-600 hover:bg-green-700' : 'bg-yellow-600 hover:bg-yellow-700'
                }`}
              >
                {readyPlayers.has(token) ? '✓ Ready' : 'Ready Up'}
              </button>
            </div>
            <div className="text-xs text-yellow-400 mt-2">
              {readyPlayers.size} player(s) ready
            </div>
          </div>
        )}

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
          <button
            onClick={() => activeCharacter && setShowRollModal(true)}
            disabled={!isConnected || !activeCharacter}
            className="dice-button bg-blue-700 hover:bg-blue-600 px-3 disabled:opacity-50"
            title="Roll a save, skill, or ability check"
          >
            🎯 Check
          </button>
        </div>

        {/* Combat & Action Buttons */}
        <div className="flex gap-2 mt-3">
          <button
            onClick={() => activeCharacter && setShowAttackModal(true)}
            disabled={!isConnected || !activeCharacter}
            className="
              flex-1 px-4 py-2 bg-red-700 hover:bg-red-600
              text-white rounded-lg font-semibold transition-colors
              disabled:opacity-50 disabled:cursor-not-allowed
              flex items-center justify-center gap-2
            "
            title={!activeCharacter ? 'No character selected' : 'Make an attack'}
          >
            <span>⚔️</span>
            Attack
          </button>
          <button
            onClick={handleOpenSpellModal}
            disabled={!isConnected || !activeCharacter}
            className="
              flex-1 px-4 py-2 bg-purple-700 hover:bg-purple-600
              text-white rounded-lg font-semibold transition-colors
              disabled:opacity-50 disabled:cursor-not-allowed
              flex items-center justify-center gap-2
            "
            title={!activeCharacter ? 'No character selected' : 'Cast a spell'}
          >
            <span>✨</span>
            Cast Spell
          </button>
        </div>

        {/* Inventory & Rest Actions */}
        <div className="flex gap-2 mt-2">
          <button
            onClick={() => activeCharacter && setShowInventory(true)}
            disabled={!isConnected || !activeCharacter}
            className="
              flex-1 px-4 py-2 bg-amber-700 hover:bg-amber-600
              text-white rounded-lg font-semibold transition-colors
              disabled:opacity-50 disabled:cursor-not-allowed
              flex items-center justify-center gap-2
            "
            title={!activeCharacter ? 'No character selected' : 'Open inventory'}
          >
            <span>🎒</span>
            Inventory
          </button>
          <button
            onClick={handleRest}
            disabled={!isConnected}
            className="
              flex-1 px-4 py-2 bg-green-700 hover:bg-green-600
              text-white rounded-lg font-semibold transition-colors
              disabled:opacity-50 disabled:cursor-not-allowed
              flex items-center justify-center gap-2
            "
          >
            <span>😴</span>
            Rest
          </button>
        </div>

        {/* DM Controls - Only visible to campaign creator */}
        {isDM && (
          <div className="mt-2">
            <button
              onClick={() => setShowDMPanel(true)}
              disabled={!isConnected}
              className="
                w-full px-4 py-2 bg-purple-700 hover:bg-purple-600
                text-white rounded-lg font-semibold transition-colors
                disabled:opacity-50 disabled:cursor-not-allowed
                flex items-center justify-center gap-2
              "
            >
              <span>🎭</span>
              DM Controls
            </button>
          </div>
        )}
      </div>

      {/* Spell Casting Modal */}
      <SpellCastingModal
        isOpen={showSpellModal}
        onClose={() => setShowSpellModal(false)}
        characterId={activeCharacter?.id}
        onCastSpell={handleCastSpell}
      />

      {/* Inventory Modal */}
      {showInventory && activeCharacter && (
        <div className="fixed inset-0 bg-black/80 flex items-center justify-center z-50 p-4">
          <div className="bg-dark-900 rounded-lg border border-dark-600 max-w-lg w-full max-h-[85vh] overflow-hidden flex flex-col">
            <div className="p-4 border-b border-dark-600 flex justify-between items-center bg-amber-900/30">
              <h2 className="text-xl font-medieval text-amber-300 flex items-center gap-2">
                <span>🎒</span> {activeCharacter.name}'s Inventory
              </h2>
              <button
                onClick={() => setShowInventory(false)}
                className="text-dark-400 hover:text-dark-200 text-2xl leading-none"
              >
                ×
              </button>
            </div>
            <div className="overflow-y-auto flex-1">
              <InventoryPanel characterId={activeCharacter.id} isEditable={true} />
            </div>
          </div>
        </div>
      )}

      {/* Character Sheet Modal */}
      {showCharacterSheet && selectedCharacterId && (
        <CharacterSheetModal
          characterId={selectedCharacterId}
          onClose={() => {
            setShowCharacterSheet(false);
            setSelectedCharacterId(null);
          }}
          isEditable={myCharactersInSession?.some(c => c.id === selectedCharacterId)}
        />
      )}

      {/* DM Panel Modal */}
      {showDMPanel && isDM && (
        <DMPanel
          partyMembers={partyMembers}
          campaignId={campaignId}
          onClose={() => setShowDMPanel(false)}
        />
      )}

      {/* Attack Modal */}
      {showAttackModal && activeCharacter && (
        <div className="fixed inset-0 bg-black/80 flex items-center justify-center z-50 p-4">
          <div className="bg-dark-900 rounded-lg border border-dark-600 max-w-md w-full max-h-[85vh] overflow-hidden flex flex-col">
            {/* Header */}
            <div className="p-4 border-b border-dark-600 flex justify-between items-center bg-red-900/30">
              <h2 className="text-xl font-medieval text-red-300 flex items-center gap-2">
                <span>⚔️</span> Attack
              </h2>
              <button
                onClick={() => setShowAttackModal(false)}
                className="text-dark-400 hover:text-dark-200 text-2xl leading-none"
              >
                ×
              </button>
            </div>

            {/* Content */}
            <div className="p-4 space-y-4 overflow-y-auto flex-1">
              {/* Weapon Selection */}
              <div>
                <label className="block text-sm font-semibold text-red-300 mb-2">
                  Select Weapon
                </label>
                <div className="space-y-2">
                  {getEquippedWeapons().length > 0 ? (
                    getEquippedWeapons().map((weapon, idx) => (
                      <button
                        key={idx}
                        onClick={() => setSelectedWeapon(weapon)}
                        className={`w-full text-left p-3 rounded-lg border transition-all ${
                          selectedWeapon?.name === weapon.name
                            ? 'bg-red-800/50 border-red-500 text-white'
                            : 'bg-dark-800 border-dark-600 hover:bg-dark-700 text-dark-200'
                        }`}
                      >
                        <div className="flex justify-between items-center">
                          <span className="font-semibold">{weapon.name}</span>
                          <span className="text-sm text-dark-400">
                            {weapon.damage} {weapon.critical && `(${weapon.critical})`}
                          </span>
                        </div>
                      </button>
                    ))
                  ) : (
                    <div className="p-3 bg-dark-800 rounded-lg border border-dark-600 text-center text-dark-400">
                      No equipped weapons. Using Unarmed Strike (1d4).
                    </div>
                  )}
                  {/* Unarmed option */}
                  <button
                    onClick={() => setSelectedWeapon(null)}
                    className={`w-full text-left p-3 rounded-lg border transition-all ${
                      selectedWeapon === null
                        ? 'bg-red-800/50 border-red-500 text-white'
                        : 'bg-dark-800 border-dark-600 hover:bg-dark-700 text-dark-200'
                    }`}
                  >
                    <div className="flex justify-between items-center">
                      <span className="font-semibold">Unarmed Strike</span>
                      <span className="text-sm text-dark-400">1d4</span>
                    </div>
                  </button>
                </div>
              </div>

              {/* Target Info */}
              <div>
                <label className="block text-sm font-semibold text-red-300 mb-2">
                  Target
                </label>
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="block text-xs text-dark-400 mb-1">Name</label>
                    <input
                      type="text"
                      value={attackTarget.name}
                      onChange={(e) => setAttackTarget({ ...attackTarget, name: e.target.value })}
                      className="w-full px-3 py-2 bg-dark-800 border border-dark-600 rounded-lg text-white"
                      placeholder="Enemy name"
                    />
                  </div>
                  <div>
                    <label className="block text-xs text-dark-400 mb-1">AC</label>
                    <input
                      type="number"
                      value={attackTarget.ac}
                      onChange={(e) => setAttackTarget({ ...attackTarget, ac: parseInt(e.target.value) || 10 })}
                      className="w-full px-3 py-2 bg-dark-800 border border-dark-600 rounded-lg text-white"
                      min="0"
                      max="50"
                    />
                  </div>
                </div>
              </div>

              {/* Attack Summary */}
              <div className="bg-dark-800 rounded-lg p-3 border border-dark-600">
                <div className="text-sm text-dark-400 mb-1">Attack Roll</div>
                <div className="text-lg text-white">
                  1d20 + {activeCharacter.base_attack_bonus || 0} (BAB) + {
                    Math.floor(((activeCharacter.strength || 10) - 10) / 2)
                  } (STR)
                  {selectedWeapon?.enhancement > 0 && ` + ${selectedWeapon.enhancement} (Enh)`}
                </div>
                <div className="text-sm text-dark-400 mt-2">
                  vs AC {attackTarget.ac}
                </div>
              </div>
            </div>

            {/* Footer */}
            <div className="p-4 border-t border-dark-600 bg-dark-800 flex gap-3">
              <button
                onClick={() => setShowAttackModal(false)}
                className="flex-1 px-4 py-2 bg-dark-700 hover:bg-dark-600 rounded-lg transition-colors"
              >
                Cancel
              </button>
              <button
                onClick={handleAttack}
                disabled={!attackTarget.name}
                className="flex-1 px-4 py-3 bg-red-600 hover:bg-red-500 rounded-lg font-bold text-white transition-colors disabled:opacity-50"
              >
                ⚔️ Attack!
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Roll Check Modal (Simplified Single-Screen) */}
      {showRollModal && activeCharacter && (
        <div className="fixed inset-0 bg-black/80 flex items-center justify-center z-50 p-4">
          <div className="bg-dark-900 rounded-lg border border-dark-600 max-w-md w-full max-h-[85vh] overflow-hidden flex flex-col">
            {/* Header */}
            <div className="p-4 border-b border-dark-600 flex justify-between items-center bg-blue-900/30">
              <h2 className="text-xl font-medieval text-blue-300 flex items-center gap-2">
                <span>🎯</span> Roll Check
              </h2>
              <button
                onClick={() => setShowRollModal(false)}
                className="text-dark-400 hover:text-dark-200 text-2xl leading-none"
              >
                ×
              </button>
            </div>

            {/* Content */}
            <div className="p-4 space-y-4 overflow-y-auto flex-1">
              {/* DC and Reason at top */}
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs text-dark-400 mb-1">DC (optional)</label>
                  <input
                    type="number"
                    value={rollConfig.dc}
                    onChange={(e) => setRollConfig({ ...rollConfig, dc: e.target.value })}
                    className="w-full px-3 py-2 bg-dark-800 border border-dark-600 rounded-lg text-white"
                    placeholder="--"
                    min="0"
                    max="50"
                  />
                </div>
                <div>
                  <label className="block text-xs text-dark-400 mb-1">Reason (optional)</label>
                  <input
                    type="text"
                    value={rollConfig.reason}
                    onChange={(e) => setRollConfig({ ...rollConfig, reason: e.target.value })}
                    className="w-full px-3 py-2 bg-dark-800 border border-dark-600 rounded-lg text-white"
                    placeholder="Why?"
                  />
                </div>
              </div>

              {/* Saving Throws */}
              <div>
                <label className="block text-sm font-semibold text-green-300 mb-2">SAVES</label>
                <div className="grid grid-cols-3 gap-2">
                  {['fortitude', 'reflex', 'will'].map((save) => {
                    const bonus = save === 'fortitude'
                      ? activeCharacter.fortitude_save || Math.floor(((activeCharacter.constitution || 10) - 10) / 2)
                      : save === 'reflex'
                      ? activeCharacter.reflex_save || Math.floor(((activeCharacter.dexterity || 10) - 10) / 2)
                      : activeCharacter.will_save || Math.floor(((activeCharacter.wisdom || 10) - 10) / 2);
                    return (
                      <button
                        key={save}
                        onClick={() => handleDirectSavingThrow(save)}
                        className="p-2 rounded-lg bg-green-700 hover:bg-green-600 border border-green-500 transition-all"
                      >
                        <div className="font-semibold capitalize text-xs">{save.slice(0, 4)}</div>
                        <div className="text-lg font-bold">{bonus >= 0 ? '+' : ''}{bonus}</div>
                      </button>
                    );
                  })}
                </div>
              </div>

              {/* Abilities */}
              <div>
                <label className="block text-sm font-semibold text-purple-300 mb-2">ABILITIES</label>
                <div className="grid grid-cols-3 gap-2">
                  {[
                    { key: 'strength', label: 'STR', attr: 'strength' },
                    { key: 'dexterity', label: 'DEX', attr: 'dexterity' },
                    { key: 'constitution', label: 'CON', attr: 'constitution' },
                    { key: 'intelligence', label: 'INT', attr: 'intelligence' },
                    { key: 'wisdom', label: 'WIS', attr: 'wisdom' },
                    { key: 'charisma', label: 'CHA', attr: 'charisma' },
                  ].map(({ key, label, attr }) => {
                    const bonus = Math.floor(((activeCharacter[attr] || 10) - 10) / 2);
                    return (
                      <button
                        key={key}
                        onClick={() => handleDirectAbilityCheck(key)}
                        className="p-2 rounded-lg bg-purple-700 hover:bg-purple-600 border border-purple-500 transition-all"
                      >
                        <div className="font-bold text-xs">{label}</div>
                        <div className="text-lg font-bold">{bonus >= 0 ? '+' : ''}{bonus}</div>
                      </button>
                    );
                  })}
                </div>
              </div>

              {/* Skills */}
              <div>
                <label className="block text-sm font-semibold text-blue-300 mb-2">SKILLS</label>
                <div className="flex gap-2">
                  <select
                    value={rollConfig.skillName}
                    onChange={(e) => setRollConfig({ ...rollConfig, skillName: e.target.value })}
                    className="flex-1 px-3 py-2 bg-dark-800 border border-dark-600 rounded-lg text-white"
                  >
                    {PATHFINDER_SKILLS.map((skill) => {
                      const bonus = activeCharacter.skills?.[skill] || activeCharacter.skills?.[skill.toLowerCase()] || 0;
                      return (
                        <option key={skill} value={skill}>
                          {skill} ({bonus >= 0 ? '+' : ''}{bonus})
                        </option>
                      );
                    })}
                  </select>
                  <button
                    onClick={handleDirectSkillCheck}
                    className="px-4 py-2 bg-blue-600 hover:bg-blue-500 rounded-lg font-semibold transition-colors"
                  >
                    Roll
                  </button>
                </div>
              </div>
            </div>

            {/* Footer */}
            <div className="p-4 border-t border-dark-600 bg-dark-800">
              <button
                onClick={() => setShowRollModal(false)}
                className="w-full px-4 py-2 bg-dark-700 hover:bg-dark-600 rounded-lg transition-colors"
              >
                Cancel
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default GameSessionPage;
