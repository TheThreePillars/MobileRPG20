import { create } from 'zustand';

export const useGameStore = create((set, get) => ({
  // Campaign state
  currentCampaign: null,
  currentSession: null,

  // Game state
  partyMembers: [],
  currentTurn: null,
  turnOrder: [],
  gameMode: 'freeform', // 'freeform', 'strict_initiative', 'quick_resolution'

  // Narration
  narration: [],
  isNarrating: false,

  // Dice
  lastRoll: null,
  rollHistory: [],

  // WebSocket connection
  isConnected: false,

  // Actions
  setCampaign: (campaign) => set({ currentCampaign: campaign }),

  setSession: (session) => set({ currentSession: session }),

  updatePartyMembers: (members) => set({ partyMembers: members }),

  setTurnOrder: (order) => set({ turnOrder: order }),

  setCurrentTurn: (playerId) => set({ currentTurn: playerId }),

  setGameMode: (mode) => set({ gameMode: mode }),

  addNarration: (entry) =>
    set((state) => ({
      narration: [...state.narration, entry],
    })),

  clearNarration: () => set({ narration: [] }),

  setLastRoll: (roll) =>
    set((state) => ({
      lastRoll: roll,
      rollHistory: [...state.rollHistory, roll].slice(-50), // Keep last 50 rolls
    })),

  setConnected: (connected) => set({ isConnected: connected }),

  reset: () =>
    set({
      currentCampaign: null,
      currentSession: null,
      partyMembers: [],
      currentTurn: null,
      turnOrder: [],
      gameMode: 'freeform',
      narration: [],
      isNarrating: false,
      lastRoll: null,
      rollHistory: [],
      isConnected: false,
    }),
}));
