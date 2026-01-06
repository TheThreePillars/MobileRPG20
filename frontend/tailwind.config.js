/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        // Dark fantasy theme
        primary: {
          50: '#f5f3ff',
          100: '#ede9fe',
          200: '#ddd6fe',
          300: '#c4b5fd',
          400: '#a78bfa',
          500: '#8b5cf6',
          600: '#7c3aed',
          700: '#6d28d9',
          800: '#5b21b6',
          900: '#4c1d95',
        },
        dark: {
          100: '#d5d5d5',
          200: '#aaaaaa',
          300: '#808080',
          400: '#555555',
          500: '#2b2b2b',
          600: '#232323',
          700: '#1a1a2e',
          800: '#16162a',
          900: '#0f0f1a',
        },
        accent: {
          gold: '#ffd700',
          crimson: '#dc143c',
          emerald: '#50c878',
          sapphire: '#0f52ba',
        }
      },
      fontFamily: {
        medieval: ['MedievalSharp', 'cursive'],
        body: ['Inter', 'system-ui', 'sans-serif'],
      },
      backgroundImage: {
        'parchment': "url('/assets/images/parchment.png')",
        'stone': "url('/assets/images/stone-texture.png')",
      },
      animation: {
        'dice-roll': 'spin 0.5s ease-out',
        'pulse-glow': 'pulse 2s cubic-bezier(0.4, 0, 0.6, 1) infinite',
      }
    },
  },
  plugins: [],
}
