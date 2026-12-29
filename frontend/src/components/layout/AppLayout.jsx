import { useState } from 'react';
import { Outlet, useLocation } from 'react-router-dom';
import { MotionConfig } from 'motion/react';
import Sidebar from './Sidebar';
import TopBar from './TopBar';
import PageTransition from '../PageTransition';

export default function AppLayout({ currentUser }) {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const location = useLocation();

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
