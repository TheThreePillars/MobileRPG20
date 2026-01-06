import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import api from '../services/api';
import { useCharacterStore } from '../store/characterStore';

function CampaignJoinPage() {
  const navigate = useNavigate();
  const [code, setCode] = useState('');
  const [error, setError] = useState('');
  const [isSearching, setIsSearching] = useState(false);
  const [isJoining, setIsJoining] = useState(false);
  const [campaign, setCampaign] = useState(null);
  const [selectedCharacterId, setSelectedCharacterId] = useState('');

  const { characters, fetchCharacters, isLoading: loadingCharacters } = useCharacterStore();

  // Fetch characters on mount
  useEffect(() => {
    fetchCharacters();
  }, [fetchCharacters]);

  const handleSearch = async (e) => {
    e.preventDefault();
    if (code.length !== 4) {
      setError('Please enter a 4-letter code');
      return;
    }

    setIsSearching(true);
    setError('');
    setCampaign(null);

    try {
      const response = await api.get(`/campaigns/${code.toUpperCase()}`);
      setCampaign(response.data);

      // Auto-select first character if available
      if (characters.length > 0 && !selectedCharacterId) {
        setSelectedCharacterId(characters[0].id);
      }
    } catch (err) {
      const message = err.response?.data?.detail || 'Campaign not found';
      setError(message);
    } finally {
      setIsSearching(false);
    }
  };

  const handleJoin = async () => {
    if (!selectedCharacterId) {
      setError('Please select a character');
      return;
    }

    setIsJoining(true);
    setError('');

    try {
      await api.post(`/campaigns/${campaign.code}/join`, {
        character_id: selectedCharacterId,
      });

      // Navigate to the game session
      navigate(`/game/${campaign.id}`);
    } catch (err) {
      const message = err.response?.data?.detail || 'Failed to join campaign';
      setError(message);
    } finally {
      setIsJoining(false);
    }
  };

  const handleReset = () => {
    setCampaign(null);
    setCode('');
    setError('');
    setSelectedCharacterId('');
  };

  return (
    <div className="p-4 max-w-md mx-auto">
      <h1 className="font-medieval text-2xl text-accent-gold mb-6 text-center">
        Join Campaign
      </h1>

      {error && (
        <div className="bg-red-900/30 border border-red-500 text-red-300 px-4 py-3 rounded-lg mb-4">
          {error}
        </div>
      )}

      {!campaign ? (
        // Code Entry Form
        <form onSubmit={handleSearch} className="space-y-6">
          <div>
            <label className="block text-sm text-dark-300 mb-2 text-center">
              Enter 4-letter campaign code
            </label>
            <input
              type="text"
              value={code}
              onChange={(e) => {
                setCode(e.target.value.toUpperCase().slice(0, 4));
                setError('');
              }}
              className="input text-center text-3xl tracking-[0.5em] font-mono uppercase"
              placeholder="XXXX"
              maxLength={4}
              autoFocus
              disabled={isSearching}
            />
          </div>

          <div className="space-y-3">
            <button
              type="submit"
              disabled={code.length !== 4 || isSearching}
              className="btn-primary w-full disabled:opacity-50"
            >
              {isSearching ? 'Searching...' : 'Find Campaign'}
            </button>
            <button
              type="button"
              onClick={() => navigate('/hub')}
              className="btn-secondary w-full"
              disabled={isSearching}
            >
              Cancel
            </button>
          </div>
        </form>
      ) : (
        // Campaign Found - Join Form
        <div className="space-y-6">
          {/* Campaign Info */}
          <div className="bg-dark-800 rounded-lg p-4 border border-dark-600">
            <div className="flex justify-between items-start mb-2">
              <h2 className="font-medieval text-xl text-accent-gold">
                {campaign.name}
              </h2>
              <span className="text-dark-400 font-mono text-sm">
                {campaign.code}
              </span>
            </div>

            {campaign.description && (
              <p className="text-dark-300 text-sm mb-3">{campaign.description}</p>
            )}

            <div className="grid grid-cols-2 gap-2 text-sm">
              <div className="text-dark-400">
                Players: <span className="text-dark-200">{campaign.player_count}/{campaign.max_players}</span>
              </div>
              <div className="text-dark-400">
                Difficulty: <span className="text-dark-200 capitalize">{campaign.settings?.difficulty || 'normal'}</span>
              </div>
              <div className="text-dark-400">
                Status: <span className="text-dark-200 capitalize">{campaign.status}</span>
              </div>
              <div className="text-dark-400">
                Level: <span className="text-dark-200">{campaign.starting_level || 1}</span>
              </div>
            </div>
          </div>

          {/* Character Selection */}
          <div>
            <label className="block text-sm text-dark-300 mb-2">
              Select Your Character
            </label>

            {loadingCharacters ? (
              <div className="text-dark-400 text-center py-4">Loading characters...</div>
            ) : characters.length === 0 ? (
              <div className="bg-dark-800 rounded-lg p-4 text-center">
                <p className="text-dark-400 mb-3">You don't have any characters yet.</p>
                <button
                  onClick={() => navigate('/character/create')}
                  className="btn-primary"
                >
                  Create Character
                </button>
              </div>
            ) : (
              <div className="space-y-2">
                {characters.map((char) => (
                  <button
                    key={char.id}
                    onClick={() => setSelectedCharacterId(char.id)}
                    className={`w-full p-3 rounded-lg text-left transition-colors ${
                      selectedCharacterId === char.id
                        ? 'bg-primary-600 border-2 border-primary-400'
                        : 'bg-dark-800 border-2 border-transparent hover:border-dark-500'
                    }`}
                  >
                    <div className="font-medium">{char.name}</div>
                    <div className="text-sm text-dark-300">
                      Level {char.level} {char.race} {char.class || char.class_}
                    </div>
                  </button>
                ))}
              </div>
            )}
          </div>

          {/* Action Buttons */}
          <div className="space-y-3">
            <button
              onClick={handleJoin}
              disabled={!selectedCharacterId || isJoining || characters.length === 0}
              className="btn-primary w-full disabled:opacity-50"
            >
              {isJoining ? 'Joining...' : 'Join Campaign'}
            </button>
            <button
              onClick={handleReset}
              className="btn-secondary w-full"
              disabled={isJoining}
            >
              Search Different Code
            </button>
          </div>
        </div>
      )}

      <p className="text-dark-400 text-sm text-center mt-8">
        Ask your party leader for the 4-letter code
      </p>
    </div>
  );
}

export default CampaignJoinPage;
