import { create } from 'zustand';
import api from '../services/api';

export const useCharacterStore = create((set, get) => ({
  // State
  characters: [],
  currentCharacter: null,
  isLoading: false,
  error: null,

  // Computed
  characterCount: () => get().characters.length,
  canCreateCharacter: () => get().characters.length < 2,

  // Actions
  fetchCharacters: async () => {
    set({ isLoading: true, error: null });
    try {
      const response = await api.get('/characters');
      // Backend returns array directly
      set({ characters: response.data, isLoading: false });
    } catch (error) {
      set({
        error: error.response?.data?.detail || 'Failed to fetch characters',
        isLoading: false,
      });
    }
  },

  fetchCharacter: async (id) => {
    set({ isLoading: true, error: null });
    try {
      const response = await api.get(`/characters/${id}`);
      set({ currentCharacter: response.data, isLoading: false });
      return response.data;
    } catch (error) {
      set({
        error: error.response?.data?.detail || 'Failed to fetch character',
        isLoading: false,
      });
      return null;
    }
  },

  createCharacter: async (characterData) => {
    set({ isLoading: true, error: null });
    try {
      const response = await api.post('/characters', characterData);
      set((state) => ({
        characters: [...state.characters, response.data],
        isLoading: false,
      }));
      return { success: true, character: response.data };
    } catch (error) {
      set({
        error: error.response?.data?.detail || 'Failed to create character',
        isLoading: false,
      });
      return { success: false, error: error.message };
    }
  },

  updateCharacter: async (id, updates) => {
    set({ isLoading: true, error: null });
    try {
      const response = await api.put(`/characters/${id}`, updates);
      set((state) => ({
        characters: state.characters.map((c) =>
          c.id === id ? response.data : c
        ),
        currentCharacter:
          state.currentCharacter?.id === id
            ? response.data
            : state.currentCharacter,
        isLoading: false,
      }));
      return { success: true };
    } catch (error) {
      set({
        error: error.response?.data?.detail || 'Failed to update character',
        isLoading: false,
      });
      return { success: false, error: error.message };
    }
  },

  deleteCharacter: async (id) => {
    set({ isLoading: true, error: null });
    try {
      await api.delete(`/characters/${id}`);
      set((state) => ({
        characters: state.characters.filter((c) => c.id !== id),
        currentCharacter:
          state.currentCharacter?.id === id ? null : state.currentCharacter,
        isLoading: false,
      }));
      return { success: true };
    } catch (error) {
      set({
        error: error.response?.data?.detail || 'Failed to delete character',
        isLoading: false,
      });
      return { success: false, error: error.message };
    }
  },

  setCurrentCharacter: (character) => set({ currentCharacter: character }),

  clearError: () => set({ error: null }),
}));
