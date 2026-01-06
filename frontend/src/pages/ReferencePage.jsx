import { useState, useEffect, useCallback } from 'react';
import { useParams, Link } from 'react-router-dom';
import api from '../services/api';

const categories = [
  { id: 'spells', name: 'Spells', icon: '📜', endpoint: '/reference/spells', dataKey: 'spells' },
  { id: 'feats', name: 'Feats', icon: '🎯', endpoint: '/reference/feats', dataKey: 'feats' },
  { id: 'equipment', name: 'Equipment', icon: '⚔️', endpoint: '/reference/equipment', dataKey: 'equipment' },
  { id: 'monsters', name: 'Monsters', icon: '🐉', endpoint: '/reference/monsters', dataKey: 'monsters' },
];

function ReferencePage() {
  const { category } = useParams();
  const [searchQuery, setSearchQuery] = useState('');
  const [items, setItems] = useState([]);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState(null);
  const [expandedItem, setExpandedItem] = useState(null);

  const currentCategory = categories.find((c) => c.id === category);

  const fetchData = useCallback(async () => {
    if (!currentCategory) return;

    setIsLoading(true);
    setError(null);
    try {
      const params = searchQuery ? { search: searchQuery } : {};
      const response = await api.get(currentCategory.endpoint, { params });
      setItems(response.data[currentCategory.dataKey] || []);
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to fetch data');
    } finally {
      setIsLoading(false);
    }
  }, [currentCategory, searchQuery]);

  useEffect(() => {
    if (category) {
      fetchData();
    }
  }, [category, fetchData]);

  // Debounced search
  useEffect(() => {
    const timer = setTimeout(() => {
      if (category) {
        fetchData();
      }
    }, 300);
    return () => clearTimeout(timer);
  }, [searchQuery]);

  if (!category) {
    return (
      <div className="p-4 max-w-2xl mx-auto">
        <h1 className="font-medieval text-2xl text-accent-gold mb-6">
          Reference Library
        </h1>

        <div className="grid grid-cols-2 gap-4">
          {categories.map((cat) => (
            <Link
              key={cat.id}
              to={`/reference/${cat.id}`}
              className="card-hover flex flex-col items-center py-8"
            >
              <span className="text-4xl mb-2">{cat.icon}</span>
              <span className="font-semibold">{cat.name}</span>
            </Link>
          ))}
        </div>

        <p className="text-dark-400 text-sm text-center mt-8">
          Pathfinder 1st Edition SRD Reference
        </p>
      </div>
    );
  }

  const renderSpell = (spell) => (
    <div className="text-sm space-y-1">
      <div className="flex gap-4 text-dark-400">
        <span>Level {spell.level}</span>
        <span>{spell.school}</span>
      </div>
      <div className="text-dark-400">
        <span className="text-dark-500">Classes:</span>{' '}
        {Object.entries(spell.class_levels || {}).map(([cls, lvl]) => `${cls} ${lvl}`).join(', ')}
      </div>
      <div className="text-dark-400">
        <span className="text-dark-500">Casting:</span> {spell.casting_time} |{' '}
        <span className="text-dark-500">Range:</span> {spell.range}
      </div>
      <p className="text-dark-300 mt-2">{spell.description}</p>
    </div>
  );

  const renderFeat = (feat) => (
    <div className="text-sm space-y-1">
      <div className="text-dark-400">
        <span className="bg-dark-600 px-2 py-0.5 rounded text-xs">{feat.type}</span>
      </div>
      {feat.prerequisites && feat.prerequisites !== 'None' && (
        <div className="text-dark-400">
          <span className="text-dark-500">Prerequisites:</span> {feat.prerequisites}
        </div>
      )}
      <p className="text-dark-300 mt-2">{feat.benefit}</p>
    </div>
  );

  const renderEquipment = (item) => (
    <div className="text-sm space-y-1">
      <div className="flex gap-4 text-dark-400">
        <span className="bg-dark-600 px-2 py-0.5 rounded text-xs">{item.category}</span>
        {item.subcategory && (
          <span className="text-dark-500">{item.subcategory}</span>
        )}
      </div>
      <div className="text-dark-400">
        <span className="text-dark-500">Cost:</span> {item.cost} |{' '}
        <span className="text-dark-500">Weight:</span> {item.weight}
      </div>
      <p className="text-dark-300 mt-2">{item.description}</p>
    </div>
  );

  const renderMonster = (monster) => (
    <div className="text-sm space-y-1">
      <div className="flex gap-4 text-dark-400">
        <span className="bg-primary-700 px-2 py-0.5 rounded text-xs">CR {monster.cr}</span>
        <span>{monster.size} {monster.type}</span>
      </div>
      <div className="text-dark-400">
        <span className="text-dark-500">HP:</span> {monster.hp} |{' '}
        <span className="text-dark-500">AC:</span> {monster.ac}
      </div>
      <div className="text-dark-400">
        <span className="text-dark-500">Attacks:</span> {monster.attacks}
      </div>
      {monster.special_abilities && (
        <div className="text-dark-400">
          <span className="text-dark-500">Special:</span> {monster.special_abilities}
        </div>
      )}
      <p className="text-dark-300 mt-2">{monster.description}</p>
    </div>
  );

  const renderItem = (item) => {
    switch (category) {
      case 'spells': return renderSpell(item);
      case 'feats': return renderFeat(item);
      case 'equipment': return renderEquipment(item);
      case 'monsters': return renderMonster(item);
      default: return <p>{JSON.stringify(item)}</p>;
    }
  };

  return (
    <div className="p-4 max-w-2xl mx-auto">
      {/* Header */}
      <div className="flex items-center gap-3 mb-4">
        <Link to="/reference" className="text-dark-300 hover:text-white text-xl">
          ←
        </Link>
        <h1 className="font-medieval text-2xl text-accent-gold">
          {currentCategory?.icon} {currentCategory?.name}
        </h1>
        <span className="text-dark-400 text-sm ml-auto">
          {items.length} items
        </span>
      </div>

      {/* Search */}
      <div className="mb-4">
        <input
          type="search"
          value={searchQuery}
          onChange={(e) => setSearchQuery(e.target.value)}
          placeholder={`Search ${currentCategory?.name.toLowerCase()}...`}
          className="input"
        />
      </div>

      {/* Error */}
      {error && (
        <div className="bg-red-900/30 border border-red-500 text-red-300 p-3 rounded mb-4">
          {error}
        </div>
      )}

      {/* Loading */}
      {isLoading ? (
        <div className="text-center py-12 text-dark-400">
          <span className="text-4xl block mb-2 animate-pulse">{currentCategory?.icon}</span>
          <p>Loading...</p>
        </div>
      ) : items.length === 0 ? (
        <div className="text-center py-12 text-dark-400">
          <span className="text-4xl block mb-2">{currentCategory?.icon}</span>
          <p>No results found</p>
          {searchQuery && (
            <button
              onClick={() => setSearchQuery('')}
              className="text-primary-400 text-sm mt-2 hover:underline"
            >
              Clear search
            </button>
          )}
        </div>
      ) : (
        <div className="space-y-2">
          {items.map((item, index) => (
            <div
              key={item.name || index}
              className="card cursor-pointer hover:bg-dark-700 transition-colors"
              onClick={() => setExpandedItem(expandedItem === index ? null : index)}
            >
              <div className="flex items-center justify-between">
                <h3 className="font-semibold text-dark-100">{item.name}</h3>
                <span className="text-dark-400 text-sm">
                  {expandedItem === index ? '−' : '+'}
                </span>
              </div>
              {expandedItem === index && (
                <div className="mt-3 pt-3 border-t border-dark-600">
                  {renderItem(item)}
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export default ReferencePage;
