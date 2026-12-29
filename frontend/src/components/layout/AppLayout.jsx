import { useState, useEffect } from 'react';
import { Outlet, useLocation } from 'react-router-dom';
import { MotionConfig } from 'motion/react';
import { useAuth } from '../../context/AuthContext';
import { getConversations } from '../../services/api';
import Sidebar from './Sidebar';
import TopBar from './TopBar';
import PageTransition from '../PageTransition';

export default function AppLayout() {
  const { currentUser } = useAuth();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [unreadMessages, setUnreadMessages] = useState(0);
  const location = useLocation();

  useEffect(() => {
    let active = true;
    async function loadUnread() {
      if (!currentUser) return;
      try {
        const res = await getConversations();
        const total = res.data.reduce((sum, c) => sum + (c.unread_count || 0), 0);
        if (active) setUnreadMessages(total);
      } catch {
        // ignore background poll error
      }
    }
    loadUnread();

    const handleRefresh = () => loadUnread();
    window.addEventListener('localswap:refresh-unread', handleRefresh);
    return () => {
      active = false;
      window.removeEventListener('localswap:refresh-unread', handleRefresh);
    };
  }, [currentUser, location.pathname]);

  return (
    <MotionConfig reducedMotion="user">
      <div className="app-layout">
        {sidebarOpen && (
          <div
            className="sidebar-backdrop"
            onClick={() => setSidebarOpen(false)}
            aria-hidden="true"
          />
        )}
        <Sidebar
          currentUser={currentUser}
          unreadMessages={unreadMessages}
          isOpen={sidebarOpen}
          onClose={() => setSidebarOpen(false)}
        />
        <div className="app-main">
          <TopBar
            currentUser={currentUser}
            onMenuClick={() => setSidebarOpen((prev) => !prev)}
          />
          <main className="app-content">
            <PageTransition key={location.pathname}>
              <Outlet />
            </PageTransition>
          </main>
        </div>
      </div>
    </MotionConfig>
  );
}
