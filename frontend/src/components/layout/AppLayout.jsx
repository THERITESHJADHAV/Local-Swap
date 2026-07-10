import { Outlet } from 'react-router-dom';
import Sidebar from './Sidebar';
import TopBar from './TopBar';

export default function AppLayout({ currentUser }) {
  return (
    <div className="app-layout">
      <Sidebar currentUser={currentUser} />
      <div className="app-main">
        <TopBar currentUser={currentUser} />
        <main className="app-content">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
