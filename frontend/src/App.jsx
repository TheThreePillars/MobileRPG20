import { useEffect } from 'react';
import { Routes, Route } from 'react-router-dom';

// Pages
import HomePage from './pages/HomePage';
import RegisterPage from './pages/RegisterPage';
import HubPage from './pages/HubPage';
import CharacterCreatePage from './pages/CharacterCreatePage';
import CharacterViewPage from './pages/CharacterViewPage';
import CampaignCreatePage from './pages/CampaignCreatePage';
import CampaignJoinPage from './pages/CampaignJoinPage';
import GameSessionPage from './pages/GameSessionPage';
import ReferencePage from './pages/ReferencePage';

// Layout
import Layout from './components/layout/Layout';

// Store
import { useAuthStore } from './store/authStore';

function App() {
  const initializeAuth = useAuthStore((state) => state.initializeAuth);

  // Initialize auth token on app load
  useEffect(() => {
    initializeAuth();
  }, [initializeAuth]);

  return (
    <Routes>
      {/* Public routes */}
      <Route path="/" element={<HomePage />} />
      <Route path="/register" element={<RegisterPage />} />

      {/* Protected routes */}
      <Route element={<Layout />}>
        <Route path="/hub" element={<HubPage />} />
        <Route path="/character/create" element={<CharacterCreatePage />} />
        <Route path="/character/:id" element={<CharacterViewPage />} />
        <Route path="/campaign/create" element={<CampaignCreatePage />} />
        <Route path="/campaign/join" element={<CampaignJoinPage />} />
        <Route path="/game/:campaignId" element={<GameSessionPage />} />
        <Route path="/reference" element={<ReferencePage />} />
        <Route path="/reference/:category" element={<ReferencePage />} />
      </Route>
    </Routes>
  );
}

export default App;
