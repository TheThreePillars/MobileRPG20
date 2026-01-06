import { create } from 'zustand';
import { persist } from 'zustand/middleware';
import api from '../services/api';

export const useAuthStore = create(
  persist(
    (set, get) => ({
      // State
      player: null,
      token: null,
      isAuthenticated: false,
      isLoading: false,
      error: null,

      // Initialize API token from stored state (called on app load)
      initializeAuth: () => {
        const { token } = get();
        if (token) {
          api.setToken(token);
        }
      },

      // Actions
      register: async (name) => {
        set({ isLoading: true, error: null });
        try {
          const response = await api.post('/auth/register', { name });
          const { player, token } = response.data;
          set({
            player,
            token,
            isAuthenticated: true,
            isLoading: false,
          });
          api.setToken(token);
          return { success: true };
        } catch (error) {
          set({
            error: error.response?.data?.detail || 'Registration failed',
            isLoading: false,
          });
          return { success: false, error: error.message };
        }
      },

      login: async (credentials) => {
        set({ isLoading: true, error: null });
        try {
          const response = await api.post('/auth/login', credentials);
          const { player, token } = response.data;
          set({
            player,
            token,
            isAuthenticated: true,
            isLoading: false,
          });
          api.setToken(token);
          return { success: true };
        } catch (error) {
          set({
            error: error.response?.data?.detail || 'Login failed',
            isLoading: false,
          });
          return { success: false, error: error.message };
        }
      },

      logout: () => {
        set({
          player: null,
          token: null,
          isAuthenticated: false,
        });
        api.setToken(null);
      },

      clearError: () => set({ error: null }),
    }),
    {
      name: 'auth-storage',
      partialize: (state) => ({
        player: state.player,
        token: state.token,
        isAuthenticated: state.isAuthenticated,
      }),
    }
  )
);
