import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuthStore } from '../store/authStore';

function RegisterPage() {
  const [name, setName] = useState('');
  const navigate = useNavigate();
  const { register, isLoading, error } = useAuthStore();

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (name.trim().length < 2) return;

    const result = await register(name.trim());
    if (result.success) {
      navigate('/hub');
    }
  };

  return (
    <div className="min-h-screen flex flex-col items-center justify-center p-6 bg-gradient-dark">
      <div className="text-center mb-8">
        <span className="text-5xl mb-4 block">👤</span>
        <h1 className="font-medieval text-2xl text-accent-gold mb-2">
          Create Your Profile
        </h1>
        <p className="text-dark-300">Enter your player name to begin</p>
      </div>

      <form onSubmit={handleSubmit} className="w-full max-w-sm space-y-4">
        <div>
          <input
            type="text"
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Your name (2-30 characters)"
            className="input text-center text-lg"
            minLength={2}
            maxLength={30}
            required
            autoFocus
          />
        </div>

        {error && (
          <p className="text-red-400 text-sm text-center">{error}</p>
        )}

        <button
          type="submit"
          disabled={isLoading || name.trim().length < 2}
          className="btn-primary w-full py-3 text-lg disabled:opacity-50"
        >
          {isLoading ? 'Creating...' : 'Create Profile'}
        </button>
      </form>
    </div>
  );
}

export default RegisterPage;
