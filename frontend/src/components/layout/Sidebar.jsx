import { NavLink, useNavigate } from 'react-router-dom';
import {
  FiCompass, FiMessageSquare, FiUsers, FiRefreshCw, FiX, FiLogOut
} from 'react-icons/fi';
import { LuArrowLeftRight } from 'react-icons/lu';
import { useAuth } from '../../context/AuthContext';
import { useToast } from '../../context/ToastContext';

const navItems = [
  { path: '/', label: 'Explore', icon: FiCompass },
  { path: '/exchanges', label: 'My Exchanges', icon: LuArrowLeftRight },
  { path: '/messages', label: 'Messages', icon: FiMessageSquare, isMessages: true },
  { path: '/community', label: 'Community', icon: FiUsers },
  { path: '/skill-loops', label: 'Skill Loops', icon: FiRefreshCw, badgeNew: '1 New' },
];

export default function Sidebar({ currentUser, unreadMessages = 0, isOpen, onClose }) {
  const { logout } = useAuth();
  const toast = useToast();
  const navigate = useNavigate();

  const handleLogout = async () => {
    await logout();
    toast.info('Signed out');
    onClose();
    navigate('/login', { replace: true });
  };

  return (
    <aside className={`sidebar ${isOpen ? 'open' : ''}`}>
      {/* Logo */}
      <div className="sidebar-logo">
        <div className="sidebar-logo-icon">
          <LuArrowLeftRight />
        </div>
        <span className="sidebar-logo-text">LocalSwap</span>
        <button
          className="sidebar-close-btn"
          onClick={onClose}
          aria-label="Close navigation menu"
        >
          <FiX />
        </button>
      </div>

      {/* Menu label */}
      <div className="sidebar-menu-label">Main Menu</div>

      {/* Navigation */}
      <nav className="sidebar-nav">
        {navItems.map((item) => (
          <NavLink
            key={item.path}
            to={item.path}
            onClick={onClose}
            className={({ isActive }) =>
              `sidebar-nav-item ${isActive ? 'active' : ''}`
            }
            end={item.path === '/'}
          >
            <item.icon className="nav-icon" />
            <span>{item.label}</span>
            {item.isMessages && unreadMessages > 0 && (
              <span className="nav-badge">{unreadMessages}</span>
            )}
            {item.badgeNew && <span className="nav-badge-new">{item.badgeNew}</span>}
          </NavLink>
        ))}
      </nav>

      {/* Current user + Logout */}
      {currentUser && (
        <div className="sidebar-footer">
          <NavLink to="/user/me" onClick={onClose} className="sidebar-user" style={{ textDecoration: 'none' }}>
            <img
              src={currentUser.avatar_url || '/default-avatar.png'}
              alt={currentUser.display_name}
              className="sidebar-user-avatar"
            />
            <div className="sidebar-user-info">
              <div className="sidebar-user-name truncate">{currentUser.display_name}</div>
              <div className="sidebar-user-level truncate">{currentUser.level}</div>
            </div>
          </NavLink>
          <button
            className="sidebar-logout-btn"
            onClick={handleLogout}
            title="Sign out"
            aria-label="Sign out"
          >
            <FiLogOut />
          </button>
        </div>
      )}
    </aside>
  );
}
