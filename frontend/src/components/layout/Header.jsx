import { Link } from 'react-router-dom';
import { useAuthStore } from '../../store/authStore';

function Header() {
  const { player, logout } = useAuthStore();

  return (
    <header className="bg-dark-800 border-b border-dark-600 px-4 py-3">
      <div className="flex items-center justify-between max-w-4xl mx-auto">
        <Link to="/hub" className="flex items-center gap-2">
          <span className="text-2xl">🏰</span>
          <span className="font-medieval text-lg text-accent-gold">AI DM</span>
        </Link>

        <div className="flex items-center gap-4">
          {player && (
            <>
              <span className="text-dark-200 text-sm">{player.name}</span>
              <button
                onClick={logout}
                className="text-dark-300 hover:text-white text-sm"
              >
                Logout
              </button>
            </>
          )}
        </div>
      </div>
    </header>
  );
}

export default Header;
