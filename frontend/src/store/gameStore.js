import { create } from 'zustand';
import { useShallow } from 'zustand/react/shallow';
import api from '../services/api';

const MAX_NARRATION = 200;

// Memoized selectors for performance - prevents unnecessary re-renders
// Use these instead of selecting the entire store
export const useNarration = () => useGameStore(useShallow(state => ({
  narration: state.narration,
  addNarration: state.addNarration,
  clearNarration: state.clearNarration,
})));

export const useCombatState = () => useGameStore(useShallow(state => ({
  combatState: state.combatState,
  setCombatState: state.setCombatState,
  updateCombatState: state.updateCombatState,
  clearCombatState: state.clearCombatState,
})));

export const useTurnState = () => useGameStore(useShallow(state => ({
  currentTurn: state.currentTurn,
  turnOrder: state.turnOrder,
  currentTurnCharacterId: state.currentTurnCharacterId,
  initiativeOrder: state.initiativeOrder,
  setCurrentTurn: state.setCurrentTurn,
  setTurnOrder: state.setTurnOrder,
})));

export const useConnectionState = () => useGameStore(state => state.isConnected);

export const useDiceState = () => useGameStore(useShallow(state => ({
  lastRoll: state.lastRoll,
  rollHistory: state.rollHistory,
  setLastRoll: state.setLastRoll,
})));

export const useGameStore = create((set, get) => ({
  // Campaign state
  currentCampaign: null,
  currentSession: null,

  // Session management
  availableSessions: [],
  isLoadingSession: false,
  isSavingSession: false,
  lastSaveTime: null,
  autoSaveEnabled: true,

  // Game state
  partyMembers: [],
  currentTurn: null,
  turnOrder: [],
  gameMode: 'freeform', // 'freeform', 'strict_initiative', 'quick_resolution'

  // Multi-character session state
  myCharactersInSession: [], // Player's 1-2 characters in this campaign
  currentTurnCharacterId: null, // Whose turn it is (from initiative)
  initiativeOrder: [], // Full initiative order with all combatants

  // Combat state
  combatState: null, // Combat tracker state from backend

  // Narration
  narration: [],
  isNarrating: false,

  // Dice
  lastRoll: null,
  rollHistory: [],

  // WebSocket connection
  isConnected: false,

  // Conflict resolution state
  stateVersion: 0,
  pendingActions: [],
  conflictWarning: null,

  // Actions
  setCampaign: (campaign) => set({ currentCampaign: campaign }),

  setSession: (session) => set({ currentSession: session }),

  updatePartyMembers: (members) => {
    // Handle both array of member objects and array of character objects
    const normalizedMembers = members.map(m => {
      if (m.character_id || m.id) {
        return {
          id: m.character_id || m.id,
          name: m.character_name || m.name,
          hp_current: m.hp_current,
          hp_max: m.hp_max,
          level: m.level,
          race: m.race,
          class: m.class || m.class_,
          conditions: m.conditions || [],
        };
      }
      return m;
    });
    set({ partyMembers: normalizedMembers });
  },

  setTurnOrder: (order) => set({ turnOrder: order }),

  setCurrentTurn: (playerId) => set({ currentTurn: playerId }),

  setGameMode: (mode) => set({ gameMode: mode }),

  // Multi-character session actions
  setMyCharactersInSession: (characters) => set({ myCharactersInSession: characters }),

  setCurrentTurnCharacterId: (characterId) => set({ currentTurnCharacterId: characterId }),

  setInitiativeOrder: (order) => set({ initiativeOrder: order }),

  // Computed-like getters (memoized via selector pattern)
  // Use these sparingly - prefer the exported selector hooks above
  getActiveCharacter: () => {
    const { myCharactersInSession, currentTurnCharacterId } = get();
    // Early return for common case
    if (!myCharactersInSession.length) return null;
    if (myCharactersInSession.length === 1) return myCharactersInSession[0];
    return myCharactersInSession.find(c => c.id === currentTurnCharacterId) || myCharactersInSession[0];
  },

  isMyTurn: () => {
    const { myCharactersInSession, currentTurnCharacterId } = get();
    if (!currentTurnCharacterId) return true; // No turn tracking = always allowed
    // Use Set for O(1) lookup if we have multiple characters
    if (myCharactersInSession.length <= 2) {
      return myCharactersInSession.some(c => c.id === currentTurnCharacterId);
    }
    const charIds = new Set(myCharactersInSession.map(c => c.id));
    return charIds.has(currentTurnCharacterId);
  },

  // Handle turn update from WebSocket
  handleTurnUpdate: (data) => set((state) => {
    const { character_id, initiative_order } = data;
    return {
      currentTurnCharacterId: character_id,
      initiativeOrder: initiative_order || state.initiativeOrder,
    };
  }),

  addNarration: (entry) =>
    set((state) => {
      // Optimize: only slice if we're at capacity
      const newNarration = state.narration.length >= MAX_NARRATION
        ? [...state.narration.slice(1), entry]
        : [...state.narration, entry];
      return { narration: newNarration };
    }),

  clearNarration: () => set({ narration: [] }),

  // Restore session history from WebSocket (on reconnect)
  restoreSessionHistory: (events) => set((state) => {
    // Convert events to narration entries
    const narrationEntries = events
      .filter(e => e.event_type === 'narration' || e.event_type === 'player_action' || e.event_type === 'dice_roll')
      .map(e => ({
        id: e.id,
        speaker: e.speaker,
        content: e.content,
        timestamp: e.timestamp,
        type: e.event_type,
        metadata: e.metadata || {},
      }));

    // Only restore if we have fewer entries (avoid duplicates on reconnect)
    if (narrationEntries.length > state.narration.length) {
      return { narration: narrationEntries };
    }
    return {};
  }),

  // Handle game state restoration from WebSocket
  restoreGameState: (savedState) => {
    if (!savedState) return;

    set((state) => ({
      partyMembers: savedState.party_members || state.partyMembers,
      currentTurn: savedState.current_turn_player_id || state.currentTurn,
      turnOrder: savedState.combat?.initiative_order || state.turnOrder,
      combatState: savedState.combat?.in_combat ? {
        inCombat: true,
        roundNumber: savedState.combat.round_number || 0,
        currentTurnIndex: savedState.combat.current_turn_index || 0,
      } : state.combatState,
    }));
  },

  setLastRoll: (roll) =>
    set((state) => {
      // Optimize: only slice if we're at capacity
      const maxHistory = 50;
      const newHistory = state.rollHistory.length >= maxHistory
        ? [...state.rollHistory.slice(1), roll]
        : [...state.rollHistory, roll];
      return { lastRoll: roll, rollHistory: newHistory };
    }),

  setConnected: (connected) => set({ isConnected: connected }),

  // State version and conflict resolution
  setStateVersion: (version) => set({ stateVersion: version }),

  handleStateUpdate: (update) => set((state) => ({
    stateVersion: update.version,
    // Clear conflict warning on successful state update
    conflictWarning: null,
  })),

  handleStateConflict: (conflict) => set({
    conflictWarning: {
      message: conflict.message,
      currentVersion: conflict.current_version,
      actionVersion: conflict.action_version,
      timestamp: new Date().toISOString(),
    }
  }),

  clearConflictWarning: () => set({ conflictWarning: null }),

  addPendingAction: (action) => set((state) => ({
    pendingActions: [...state.pendingActions, action],
  })),

  removePendingAction: (actionId) => set((state) => ({
    pendingActions: state.pendingActions.filter(a => a.id !== actionId),
  })),

  clearPendingActions: () => set({ pendingActions: [] }),

  // Combat actions
  setCombatState: (combatState) => set({ combatState }),

  updateCombatState: (updates) =>
    set((state) => ({
      combatState: state.combatState
        ? { ...state.combatState, ...updates }
        : null,
    })),

  clearCombatState: () => set({ combatState: null }),

  // Session persistence methods
  saveSession: async (description = null) => {
    const { currentCampaign, partyMembers, currentTurn, turnOrder, narration } = get();

    if (!currentCampaign) {
      return { success: false, error: 'No active campaign' };
    }

    set({ isSavingSession: true });

    try {
      // Build game state snapshot
      const gameState = {
        party_members: partyMembers.map(member => ({
          character_id: member.id,
          character_name: member.name,
          hp_current: member.hp_current || member.hp_max || 0,
          hp_max: member.hp_max || 0,
          conditions: member.conditions || [],
          temporary_effects: member.temporaryEffects || [],
        })),
        combat: {
          in_combat: false,
          round_number: 0,
          initiative_order: turnOrder || [],
          current_turn_index: 0,
        },
        current_location: 'Adventure Location', // Could be enhanced
        active_quest: null,
        quest_flags: {},
        current_turn_player_id: currentTurn,
        turn_number: 0,
        recent_narration: narration.slice(-10).map(n => ({
          speaker: n.speaker,
          content: n.content,
          timestamp: n.timestamp instanceof Date ? n.timestamp.toISOString() : n.timestamp,
        })),
        custom_data: {},
      };

      const response = await api.post('/sessions/save', {
        campaign_id: currentCampaign.id,
        description,
        game_state: gameState,
      });

      set({
        currentSession: response.data,
        lastSaveTime: new Date(),
        isSavingSession: false,
      });

      return { success: true, session: response.data };
    } catch (error) {
      console.error('Error saving session:', error);
      set({ isSavingSession: false });

      // Handle error detail which may be a string or array of validation errors
      let errorMessage = 'Failed to save session';
      const detail = error.response?.data?.detail;
      if (typeof detail === 'string') {
        errorMessage = detail;
      } else if (Array.isArray(detail)) {
        // Pydantic validation errors are arrays of objects with 'msg' field
        errorMessage = detail.map(e => e.msg || e.message || JSON.stringify(e)).join(', ');
      } else if (detail) {
        errorMessage = JSON.stringify(detail);
      }

      return {
        success: false,
        error: errorMessage
      };
    }
  },

  loadSession: async (sessionId) => {
    set({ isLoadingSession: true });

    try {
      const response = await api.get(`/sessions/${sessionId}`);
      const sessionData = response.data;

      // Restore game state from session
      const gameState = sessionData.game_state;

      if (gameState) {
        set({
          currentSession: sessionData,
          partyMembers: gameState.party_members || [],
          currentTurn: gameState.current_turn_player_id,
          turnOrder: gameState.combat?.initiative_order || [],
          narration: gameState.recent_narration || [],
          isLoadingSession: false,
        });
      } else {
        set({
          currentSession: sessionData,
          isLoadingSession: false,
        });
      }

      // Load session events into narration
      if (sessionData.events && sessionData.events.length > 0) {
        const narrationEntries = sessionData.events
          .filter(e => e.event_type === 'narration' || e.event_type === 'player_action')
          .map(e => ({
            speaker: e.speaker,
            content: e.content,
            timestamp: e.timestamp,
            type: e.event_type,
          }));

        set({ narration: narrationEntries });
      }

      return { success: true, session: sessionData };
    } catch (error) {
      console.error('Error loading session:', error);
      set({ isLoadingSession: false });
      return {
        success: false,
        error: error.response?.data?.detail || 'Failed to load session'
      };
    }
  },

  listCampaignSessions: async (campaignId) => {
    try {
      const response = await api.get(`/sessions/campaign/${campaignId}/sessions`);
      set({ availableSessions: response.data.sessions });
      return { success: true, sessions: response.data.sessions };
    } catch (error) {
      console.error('Error listing sessions:', error);
      return {
        success: false,
        error: error.response?.data?.detail || 'Failed to list sessions'
      };
    }
  },

  endSession: async (sessionId) => {
    try {
      await api.post(`/sessions/${sessionId}/end`);
      set({ currentSession: null });
      return { success: true };
    } catch (error) {
      console.error('Error ending session:', error);
      return {
        success: false,
        error: error.response?.data?.detail || 'Failed to end session'
      };
    }
  },

  setAutoSaveEnabled: (enabled) => set({ autoSaveEnabled: enabled }),

  reset: () =>
    set({
      currentCampaign: null,
      currentSession: null,
      availableSessions: [],
      isLoadingSession: false,
      isSavingSession: false,
      lastSaveTime: null,
      autoSaveEnabled: true,
      partyMembers: [],
      currentTurn: null,
      turnOrder: [],
      gameMode: 'freeform',
      myCharactersInSession: [],
      currentTurnCharacterId: null,
      initiativeOrder: [],
      combatState: null,
      narration: [],
      isNarrating: false,
      lastRoll: null,
      rollHistory: [],
      isConnected: false,
      stateVersion: 0,
      pendingActions: [],
      conflictWarning: null,
    }),
}));
