import { BrowserRouter, Routes, Route } from 'react-router-dom';
import { useState, useEffect } from 'react';
import AppLayout from './components/layout/AppLayout';
import ExplorePage from './pages/ExplorePage';
import MessagesPage from './pages/MessagesPage';
import MyExchangesPage from './pages/MyExchangesPage';
import CommunityPage from './pages/CommunityPage';
import SkillLoopsPage from './pages/SkillLoopsPage';
import ProfilePage from './pages/ProfilePage';
import PublicProfilePage from './pages/PublicProfilePage';
import { getCurrentUser } from './services/api';
import './App.css';

export default function App() {
  const [currentUser, setCurrentUser] = useState(null);

  useEffect(() => {
    loadCurrentUser();
  }, []);

  async function loadCurrentUser() {
    try {
      const res = await getCurrentUser();
      setCurrentUser(res.data);
    } catch (err) {
      console.error('Failed to load current user:', err);
      // Set a default user for demo purposes
      setCurrentUser({
        _id: 'current',
        display_name: 'Maria Garcia',
        level: 'Level 3 Barterer',
        avatar_url: '',
      });
    }
  }

  return (
    <BrowserRouter>
      <Routes>
        <Route element={<AppLayout currentUser={currentUser} />}>
          <Route path="/" element={<ExplorePage />} />
          <Route path="/exchanges" element={<MyExchangesPage />} />
          <Route path="/messages" element={<MessagesPage />} />
          <Route path="/community" element={<CommunityPage />} />
          <Route path="/skill-loops" element={<SkillLoopsPage />} />
          <Route path="/profile" element={<ProfilePage />} />
          <Route path="/user/:id" element={<PublicProfilePage />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
