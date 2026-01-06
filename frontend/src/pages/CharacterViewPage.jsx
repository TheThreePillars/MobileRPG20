import { useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { useCharacterStore } from '../store/characterStore';

function CharacterViewPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { currentCharacter, fetchCharacter, isLoading } = useCharacterStore();

  useEffect(() => {
    fetchCharacter(id);
  }, [id, fetchCharacter]);

  if (isLoading) {
    return (
      <div className="p-4 flex items-center justify-center">
        <p className="text-dark-300">Loading character...</p>
      </div>
    );
  }

  if (!currentCharacter) {
    return (
      <div className="p-4 text-center">
        <p className="text-dark-300 mb-4">Character not found</p>
        <button onClick={() => navigate('/hub')} className="btn-secondary">
          Back to Hub
        </button>
      </div>
    );
  }

  return (
    <div className="p-4 max-w-2xl mx-auto">
      {/* Header */}
      <div className="mb-6">
        <h1 className="font-medieval text-2xl text-accent-gold">
          {currentCharacter.name}
        </h1>
        <p className="text-dark-300">
          {currentCharacter.race} {currentCharacter.class} • Level{' '}
          {currentCharacter.level}
        </p>
      </div>

      {/* Stats */}
      <div className="grid grid-cols-3 gap-2 mb-6">
        <div className="stat-box">
          <div className="text-dark-300 text-xs">HP</div>
          <div className="text-xl font-bold">
            {currentCharacter.hp_current}/{currentCharacter.hp_max}
          </div>
        </div>
        <div className="stat-box">
          <div className="text-dark-300 text-xs">AC</div>
          <div className="text-xl font-bold">{currentCharacter.ac_total}</div>
        </div>
        <div className="stat-box">
          <div className="text-dark-300 text-xs">BAB</div>
          <div className="text-xl font-bold">
            +{currentCharacter.base_attack_bonus}
          </div>
        </div>
      </div>

      {/* Ability Scores */}
      <section className="card mb-4">
        <h2 className="font-semibold mb-3">Ability Scores</h2>
        <div className="grid grid-cols-6 gap-2 text-center">
          {['STR', 'DEX', 'CON', 'INT', 'WIS', 'CHA'].map((ability) => (
            <div key={ability} className="stat-box">
              <div className="text-dark-400 text-xs">{ability}</div>
              <div className="font-bold">
                {currentCharacter[ability.toLowerCase()] || 10}
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* Saving Throws */}
      <section className="card mb-4">
        <h2 className="font-semibold mb-3">Saving Throws</h2>
        <div className="grid grid-cols-3 gap-2 text-center">
          <div className="stat-box">
            <div className="text-dark-400 text-xs">FORT</div>
            <div className="font-bold">+{currentCharacter.fortitude_save || 0}</div>
          </div>
          <div className="stat-box">
            <div className="text-dark-400 text-xs">REF</div>
            <div className="font-bold">+{currentCharacter.reflex_save || 0}</div>
          </div>
          <div className="stat-box">
            <div className="text-dark-400 text-xs">WILL</div>
            <div className="font-bold">+{currentCharacter.will_save || 0}</div>
          </div>
        </div>
      </section>

      {/* Skills */}
      <section className="card mb-4">
        <h2 className="font-semibold mb-2">Skills</h2>
        {currentCharacter.skills && Object.keys(currentCharacter.skills).length > 0 ? (
          <div className="grid grid-cols-2 gap-2 text-sm">
            {Object.entries(currentCharacter.skills).map(([skill, bonus]) => (
              <div key={skill} className="flex justify-between bg-dark-700 px-2 py-1 rounded">
                <span className="text-dark-300">{skill}</span>
                <span className="font-medium">+{bonus}</span>
              </div>
            ))}
          </div>
        ) : (
          <p className="text-dark-400 text-sm">No trained skills</p>
        )}
      </section>

      {/* Feats */}
      <section className="card mb-4">
        <h2 className="font-semibold mb-2">Feats</h2>
        {currentCharacter.feats && currentCharacter.feats.length > 0 ? (
          <div className="flex flex-wrap gap-2">
            {currentCharacter.feats.map((feat, index) => (
              <span key={index} className="bg-dark-700 px-2 py-1 rounded text-sm">
                {feat}
              </span>
            ))}
          </div>
        ) : (
          <p className="text-dark-400 text-sm">No feats</p>
        )}
      </section>

      {/* Equipment */}
      <section className="card mb-4">
        <h2 className="font-semibold mb-2">Equipment</h2>
        {currentCharacter.equipment && currentCharacter.equipment.length > 0 ? (
          <ul className="space-y-1 text-sm">
            {currentCharacter.equipment.map((item, index) => (
              <li key={index} className="flex items-center gap-2">
                <span className="text-accent-gold">•</span>
                <span>{typeof item === 'string' ? item : item.name || JSON.stringify(item)}</span>
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-dark-400 text-sm">No equipment</p>
        )}
      </section>

      {/* Background */}
      {currentCharacter.background && (
        <section className="card mb-4">
          <h2 className="font-semibold mb-2">Background</h2>
          <p className="text-dark-300 text-sm">{currentCharacter.background}</p>
        </section>
      )}

      <button onClick={() => navigate('/hub')} className="btn-secondary w-full">
        Back to Hub
      </button>
    </div>
  );
}

export default CharacterViewPage;
