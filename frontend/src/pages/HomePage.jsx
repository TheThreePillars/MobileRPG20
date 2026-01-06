import { useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuthStore } from '../store/authStore';

function HomePage() {
  const navigate = useNavigate();
  const { isAuthenticated } = useAuthStore();

  useEffect(() => {
    if (isAuthenticated) {
      navigate('/hub');
    }
  }, [isAuthenticated, navigate]);

  return (
    <div className="min-h-screen flex flex-col items-center justify-center p-6 bg-gradient-dark">
      <div className="text-center mb-8">
        <span className="text-6xl mb-4 block">🏰</span>
        <h1 className="font-medieval text-4xl text-accent-gold mb-2">
          AI Dungeon Master
        </h1>
        <p className="text-dark-200 text-lg">Pathfinder 1st Edition</p>
      </div>

      <div className="w-full max-w-sm space-y-4">
        <button
          onClick={() => navigate('/register')}
          className="btn-primary w-full py-3 text-lg"
        >
          Start Your Adventure
        </button>

        <p className="text-center text-dark-300 text-sm">
          Free AI-powered tabletop RPG experience
        </p>
      </div>

      <div className="mt-12 grid grid-cols-3 gap-6 text-center text-dark-300">
        <div>
          <span className="text-2xl block mb-1">🎭</span>
          <span className="text-xs">AI Narration</span>
        </div>
        <div>
          <span className="text-2xl block mb-1">🎲</span>
          <span className="text-xs">Dice Rolling</span>
        </div>
        <div>
          <span className="text-2xl block mb-1">👥</span>
          <span className="text-xs">Multiplayer</span>
        </div>
      </div>
    </div>
  );
}

export default HomePage;
