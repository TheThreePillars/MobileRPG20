import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import api from '../services/api';

function CampaignCreatePage() {
  const navigate = useNavigate();
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState('');
  const [formData, setFormData] = useState({
    name: '',
    description: '',
    starting_level: 1,
    difficulty: 'normal',
    max_players: 4,
    narration_length: 'medium',
  });

  const handleSubmit = async (e) => {
    e.preventDefault();
    setIsLoading(true);
    setError('');

    try {
      const response = await api.post('/campaigns', formData);
      const campaign = response.data;

      // Show success alert with the campaign code, then navigate to hub
      // User still needs to select a character before joining the game
      alert(`Campaign created! Share this code with your party: ${campaign.code}`);
      navigate('/hub');
    } catch (err) {
      const message = err.response?.data?.detail || 'Failed to create campaign';
      setError(message);
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="p-4 max-w-md mx-auto">
      <h1 className="font-medieval text-2xl text-accent-gold mb-6 text-center">
        Create Campaign
      </h1>

      {error && (
        <div className="bg-red-900/30 border border-red-500 text-red-300 px-4 py-3 rounded-lg mb-4">
          {error}
        </div>
      )}

      <form onSubmit={handleSubmit} className="space-y-4">
        <div>
          <label className="block text-sm text-dark-300 mb-1">
            Campaign Name
          </label>
          <input
            type="text"
            value={formData.name}
            onChange={(e) =>
              setFormData({ ...formData, name: e.target.value })
            }
            className="input"
            placeholder="e.g., Tomb of Horrors"
            required
            disabled={isLoading}
          />
        </div>

        <div>
          <label className="block text-sm text-dark-300 mb-1">
            Description (optional)
          </label>
          <textarea
            value={formData.description}
            onChange={(e) =>
              setFormData({ ...formData, description: e.target.value })
            }
            className="input h-24 resize-none"
            placeholder="What's this campaign about?"
            disabled={isLoading}
          />
        </div>

        <div className="grid grid-cols-2 gap-4">
          <div>
            <label className="block text-sm text-dark-300 mb-1">
              Starting Level
            </label>
            <select
              value={formData.starting_level}
              onChange={(e) =>
                setFormData({
                  ...formData,
                  starting_level: parseInt(e.target.value),
                })
              }
              className="input"
              disabled={isLoading}
            >
              {[...Array(20)].map((_, i) => (
                <option key={i + 1} value={i + 1}>
                  Level {i + 1}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-sm text-dark-300 mb-1">
              Max Players
            </label>
            <select
              value={formData.max_players}
              onChange={(e) =>
                setFormData({
                  ...formData,
                  max_players: parseInt(e.target.value),
                })
              }
              className="input"
              disabled={isLoading}
            >
              {[2, 3, 4, 5, 6].map((n) => (
                <option key={n} value={n}>
                  {n} players
                </option>
              ))}
            </select>
          </div>
        </div>

        <div>
          <label className="block text-sm text-dark-300 mb-1">Difficulty</label>
          <div className="grid grid-cols-4 gap-2">
            {['easy', 'normal', 'hard', 'brutal'].map((diff) => (
              <button
                key={diff}
                type="button"
                onClick={() => setFormData({ ...formData, difficulty: diff })}
                disabled={isLoading}
                className={`py-2 rounded-lg text-sm capitalize transition-colors ${
                  formData.difficulty === diff
                    ? 'bg-primary-600 text-white'
                    : 'bg-dark-700 text-dark-300 hover:bg-dark-600'
                } disabled:opacity-50`}
              >
                {diff}
              </button>
            ))}
          </div>
        </div>

        <div>
          <label className="block text-sm text-dark-300 mb-1">
            Narration Length
          </label>
          <div className="grid grid-cols-3 gap-2">
            {['short', 'medium', 'long'].map((length) => (
              <button
                key={length}
                type="button"
                onClick={() =>
                  setFormData({ ...formData, narration_length: length })
                }
                disabled={isLoading}
                className={`py-2 rounded-lg text-sm capitalize transition-colors ${
                  formData.narration_length === length
                    ? 'bg-primary-600 text-white'
                    : 'bg-dark-700 text-dark-300 hover:bg-dark-600'
                } disabled:opacity-50`}
              >
                {length}
              </button>
            ))}
          </div>
        </div>

        <div className="pt-4 space-y-3">
          <button
            type="submit"
            className="btn-primary w-full disabled:opacity-50"
            disabled={isLoading || !formData.name.trim()}
          >
            {isLoading ? 'Creating...' : 'Create Campaign'}
          </button>
          <button
            type="button"
            onClick={() => navigate('/hub')}
            className="btn-secondary w-full"
            disabled={isLoading}
          >
            Cancel
          </button>
        </div>
      </form>
    </div>
  );
}

export default CampaignCreatePage;
