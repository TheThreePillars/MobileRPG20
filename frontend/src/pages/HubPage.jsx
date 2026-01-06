import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { useAuthStore } from '../store/authStore';
import { useCharacterStore } from '../store/characterStore';
import api from '../services/api';

function HubPage() {
  const { player } = useAuthStore();
  const { characters, fetchCharacters, isLoading: loadingCharacters } = useCharacterStore();
  const [campaigns, setCampaigns] = useState([]);
  const [loadingCampaigns, setLoadingCampaigns] = useState(true);

  useEffect(() => {
    fetchCharacters();
    fetchCampaigns();
  }, [fetchCharacters]);

  const fetchCampaigns = async () => {
    try {
      const response = await api.get('/campaigns');
      setCampaigns(response.data);
    } catch (error) {
      console.error('Failed to fetch campaigns:', error);
    } finally {
      setLoadingCampaigns(false);
    }
  };

  return (
    <div className="p-4 max-w-2xl mx-auto">
      {/* Welcome */}
      <div className="mb-6">
        <h1 className="font-medieval text-2xl text-accent-gold">
          Welcome back, {player?.name}!
        </h1>
      </div>

      {/* Characters Section */}
      <section className="mb-8">
        <h2 className="text-lg font-semibold mb-3 flex items-center gap-2">
          <span>👥</span>
          My Characters ({characters.length}/2 slots)
        </h2>
        <div className="grid grid-cols-2 gap-3">
          {loadingCharacters ? (
            <div className="col-span-2 text-dark-400 text-center py-4">Loading...</div>
          ) : (
            <>
              {characters.map((char) => (
                <Link
                  key={char.id}
                  to={`/character/${char.id}`}
                  className="card-hover"
                >
                  <h3 className="font-semibold">{char.name}</h3>
                  <p className="text-dark-300 text-sm">
                    {char.race} {char.class || char.class_} • Lvl {char.level}
                  </p>
                  <div className="mt-2 text-xs">
                    <span className={char.is_alive ? 'text-green-400' : 'text-red-400'}>
                      HP: {char.current_hp}/{char.max_hp}
                    </span>
                  </div>
                </Link>
              ))}

              {characters.length < 2 && (
                <Link
                  to="/character/create"
                  className="card-hover border-dashed flex flex-col items-center justify-center py-6"
                >
                  <span className="text-3xl mb-2">➕</span>
                  <span className="text-dark-300">Create Character</span>
                </Link>
              )}
            </>
          )}
        </div>
      </section>

      {/* Active Campaigns Section */}
      {campaigns.length > 0 && (
        <section className="mb-8">
          <h2 className="text-lg font-semibold mb-3 flex items-center gap-2">
            <span>⚔️</span>
            My Campaigns
          </h2>
          <div className="space-y-3">
            {campaigns.map((campaign) => (
              <Link
                key={campaign.id}
                to={`/game/${campaign.id}`}
                className="card-hover block"
              >
                <div className="flex justify-between items-start">
                  <div>
                    <h3 className="font-semibold">{campaign.name}</h3>
                    <p className="text-dark-300 text-sm">
                      Code: <span className="font-mono">{campaign.code}</span>
                    </p>
                  </div>
                  <div className="text-right text-sm">
                    <span className={`px-2 py-1 rounded text-xs ${
                      campaign.status === 'active' ? 'bg-green-900/50 text-green-400' :
                      campaign.status === 'setup' ? 'bg-amber-900/50 text-amber-400' :
                      'bg-dark-600 text-dark-400'
                    }`}>
                      {campaign.status}
                    </span>
                    <p className="text-dark-400 mt-1">
                      {campaign.player_count}/{campaign.max_players} players
                    </p>
                  </div>
                </div>
              </Link>
            ))}
          </div>
        </section>
      )}

      {/* Campaign Actions */}
      <section className="mb-8">
        <h2 className="text-lg font-semibold mb-3 flex items-center gap-2">
          <span>🎲</span>
          {campaigns.length > 0 ? 'Start New Campaign' : 'Campaigns'}
        </h2>
        <div className="grid grid-cols-2 gap-3">
          <Link
            to="/campaign/create"
            className="card-hover flex flex-col items-center justify-center py-6"
          >
            <span className="text-3xl mb-2">🆕</span>
            <span className="text-dark-300">Create Campaign</span>
          </Link>
          <Link
            to="/campaign/join"
            className="card-hover flex flex-col items-center justify-center py-6"
          >
            <span className="text-3xl mb-2">🔗</span>
            <span className="text-dark-300">Join with Code</span>
          </Link>
        </div>
      </section>

      {/* Reference Library */}
      <section>
        <h2 className="text-lg font-semibold mb-3 flex items-center gap-2">
          <span>📚</span>
          Reference Library
        </h2>
        <div className="grid grid-cols-4 gap-2">
          <Link to="/reference/spells" className="card-hover text-center py-4">
            <span className="text-2xl block mb-1">📜</span>
            <span className="text-xs text-dark-300">Spells</span>
          </Link>
          <Link to="/reference/equipment" className="card-hover text-center py-4">
            <span className="text-2xl block mb-1">⚔️</span>
            <span className="text-xs text-dark-300">Items</span>
          </Link>
          <Link to="/reference/feats" className="card-hover text-center py-4">
            <span className="text-2xl block mb-1">🎯</span>
            <span className="text-xs text-dark-300">Feats</span>
          </Link>
          <Link to="/reference/monsters" className="card-hover text-center py-4">
            <span className="text-2xl block mb-1">🐉</span>
            <span className="text-xs text-dark-300">Monsters</span>
          </Link>
        </div>
      </section>
    </div>
  );
}

export default HubPage;
