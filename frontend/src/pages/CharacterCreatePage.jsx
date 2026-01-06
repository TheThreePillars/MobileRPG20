import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { useCharacterStore } from '../store/characterStore';

// Quick Start archetype data (matches backend templates)
const ARCHETYPES = {
  fighter: {
    name: 'Fighter',
    race: 'Human',
    description: 'A sturdy warrior skilled in combat. High HP and attack power.',
    icon: '⚔️',
    stats: { STR: 16, DEX: 14, CON: 14, INT: 10, WIS: 12, CHA: 10 },
    hp: 12,
    ac: 16,
  },
  wizard: {
    name: 'Wizard',
    race: 'Human',
    description: 'A master of arcane magic. Powerful spells but fragile.',
    icon: '🔮',
    stats: { STR: 8, DEX: 14, CON: 12, INT: 16, WIS: 14, CHA: 10 },
    hp: 6,
    ac: 12,
  },
  rogue: {
    name: 'Rogue',
    race: 'Halfling',
    description: 'A nimble trickster. High dexterity and sneak attack.',
    icon: '🗡️',
    stats: { STR: 10, DEX: 16, CON: 12, INT: 14, WIS: 12, CHA: 14 },
    hp: 8,
    ac: 14,
  },
  cleric: {
    name: 'Cleric',
    race: 'Dwarf',
    description: 'A divine healer and warrior. Balanced combat and magic.',
    icon: '✨',
    stats: { STR: 14, DEX: 10, CON: 14, INT: 10, WIS: 16, CHA: 12 },
    hp: 10,
    ac: 16,
  },
};

function CharacterCreatePage() {
  const [mode, setMode] = useState(null); // 'quick', 'custom', 'import'
  const [selectedArchetype, setSelectedArchetype] = useState(null);
  const [characterName, setCharacterName] = useState('');
  const [error, setError] = useState('');
  const navigate = useNavigate();

  const { createCharacter, isLoading, characters, fetchCharacters } = useCharacterStore();

  // Check character limit
  useEffect(() => {
    fetchCharacters();
  }, [fetchCharacters]);

  const canCreate = characters.length < 2;

  const handleQuickCreate = async () => {
    if (!characterName.trim()) {
      setError('Please enter a character name');
      return;
    }

    if (!selectedArchetype) {
      setError('Please select an archetype');
      return;
    }

    setError('');

    const result = await createCharacter({
      archetype: selectedArchetype,
      name: characterName.trim(),
    });

    if (result.success) {
      navigate('/hub');
    } else {
      setError(result.error || 'Failed to create character');
    }
  };

  // Mode selection screen
  if (!mode) {
    return (
      <div className="p-4 max-w-md mx-auto">
        <h1 className="font-medieval text-2xl text-accent-gold mb-6 text-center">
          Create Character
        </h1>

        {!canCreate && (
          <div className="bg-amber-900/30 border border-amber-500 text-amber-300 px-4 py-3 rounded-lg mb-4">
            You already have 2 characters (maximum). Delete one to create a new character.
          </div>
        )}

        <div className="space-y-4">
          <button
            onClick={() => setMode('quick')}
            className="card-hover w-full text-left disabled:opacity-50"
            disabled={!canCreate}
          >
            <div className="flex items-start gap-3">
              <span className="text-2xl">⚡</span>
              <div>
                <h3 className="font-semibold">Quick Start</h3>
                <p className="text-dark-300 text-sm">
                  Pre-generated optimized builds. Ready to play in 5 minutes.
                </p>
              </div>
            </div>
          </button>

          <button
            onClick={() => setMode('custom')}
            className="card-hover w-full text-left disabled:opacity-50"
            disabled={!canCreate}
          >
            <div className="flex items-start gap-3">
              <span className="text-2xl">🎨</span>
              <div>
                <h3 className="font-semibold">Custom Build</h3>
                <p className="text-dark-300 text-sm">
                  Full Pathfinder 1e character creation with all options.
                </p>
              </div>
            </div>
          </button>

          <button
            onClick={() => setMode('import')}
            className="card-hover w-full text-left disabled:opacity-50"
            disabled={!canCreate}
          >
            <div className="flex items-start gap-3">
              <span className="text-2xl">📥</span>
              <div>
                <h3 className="font-semibold">Import Character</h3>
                <p className="text-dark-300 text-sm">
                  Upload from Hero Lab or paste character sheet.
                </p>
              </div>
            </div>
          </button>
        </div>

        <button
          onClick={() => navigate('/hub')}
          className="btn-secondary w-full mt-6"
        >
          Cancel
        </button>
      </div>
    );
  }

  // Quick Start mode
  if (mode === 'quick') {
    return (
      <div className="p-4 max-w-md mx-auto">
        <h1 className="font-medieval text-2xl text-accent-gold mb-6 text-center">
          Quick Start
        </h1>

        {error && (
          <div className="bg-red-900/30 border border-red-500 text-red-300 px-4 py-3 rounded-lg mb-4">
            {error}
          </div>
        )}

        {/* Character Name */}
        <div className="mb-6">
          <label className="block text-sm text-dark-300 mb-2">
            Character Name
          </label>
          <input
            type="text"
            value={characterName}
            onChange={(e) => setCharacterName(e.target.value)}
            className="input"
            placeholder="Enter your character's name"
            disabled={isLoading}
          />
        </div>

        {/* Archetype Selection */}
        <div className="mb-6">
          <label className="block text-sm text-dark-300 mb-2">
            Choose Your Class
          </label>
          <div className="space-y-3">
            {Object.entries(ARCHETYPES).map(([key, archetype]) => (
              <button
                key={key}
                onClick={() => setSelectedArchetype(key)}
                disabled={isLoading}
                className={`w-full p-4 rounded-lg text-left transition-all ${
                  selectedArchetype === key
                    ? 'bg-primary-600 border-2 border-primary-400 scale-[1.02]'
                    : 'bg-dark-800 border-2 border-transparent hover:border-dark-500'
                } disabled:opacity-50`}
              >
                <div className="flex items-start gap-3">
                  <span className="text-2xl">{archetype.icon}</span>
                  <div className="flex-1">
                    <div className="flex justify-between items-center">
                      <h3 className="font-semibold">{archetype.name}</h3>
                      <span className="text-sm text-dark-400">{archetype.race}</span>
                    </div>
                    <p className="text-dark-300 text-sm mt-1">{archetype.description}</p>
                    <div className="flex gap-2 mt-2 text-xs">
                      <span className="px-2 py-1 bg-dark-700 rounded">HP: {archetype.hp}</span>
                      <span className="px-2 py-1 bg-dark-700 rounded">AC: {archetype.ac}</span>
                    </div>
                  </div>
                </div>
              </button>
            ))}
          </div>
        </div>

        {/* Selected Archetype Stats */}
        {selectedArchetype && (
          <div className="mb-6 p-4 bg-dark-800 rounded-lg">
            <h4 className="text-sm text-dark-300 mb-2">Ability Scores</h4>
            <div className="grid grid-cols-6 gap-2 text-center">
              {Object.entries(ARCHETYPES[selectedArchetype].stats).map(([stat, value]) => (
                <div key={stat} className="bg-dark-700 rounded p-2">
                  <div className="text-xs text-dark-400">{stat}</div>
                  <div className="font-bold">{value}</div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Action Buttons */}
        <div className="space-y-3">
          <button
            onClick={handleQuickCreate}
            disabled={isLoading || !characterName.trim() || !selectedArchetype}
            className="btn-primary w-full disabled:opacity-50"
          >
            {isLoading ? 'Creating...' : 'Create Character'}
          </button>
          <button
            onClick={() => {
              setMode(null);
              setSelectedArchetype(null);
              setCharacterName('');
              setError('');
            }}
            className="btn-secondary w-full"
            disabled={isLoading}
          >
            Back
          </button>
        </div>
      </div>
    );
  }

  // Custom build mode (placeholder)
  if (mode === 'custom') {
    return (
      <div className="p-4 max-w-md mx-auto">
        <h1 className="font-medieval text-2xl text-accent-gold mb-6 text-center">
          Custom Build
        </h1>
        <div className="bg-dark-800 rounded-lg p-6 text-center mb-6">
          <span className="text-4xl block mb-3">🎨</span>
          <p className="text-dark-300">
            Full custom character creation coming soon!
          </p>
          <p className="text-dark-400 text-sm mt-2">
            For now, use Quick Start to create a character, then customize it in-game.
          </p>
        </div>
        <button
          onClick={() => setMode(null)}
          className="btn-secondary w-full"
        >
          Back
        </button>
      </div>
    );
  }

  // Import mode (placeholder)
  if (mode === 'import') {
    return (
      <div className="p-4 max-w-md mx-auto">
        <h1 className="font-medieval text-2xl text-accent-gold mb-6 text-center">
          Import Character
        </h1>
        <div className="bg-dark-800 rounded-lg p-6 text-center mb-6">
          <span className="text-4xl block mb-3">📥</span>
          <p className="text-dark-300">
            Character import coming soon!
          </p>
          <p className="text-dark-400 text-sm mt-2">
            We're working on Hero Lab and character sheet import support.
          </p>
        </div>
        <button
          onClick={() => setMode(null)}
          className="btn-secondary w-full"
        >
          Back
        </button>
      </div>
    );
  }

  return null;
}

export default CharacterCreatePage;
