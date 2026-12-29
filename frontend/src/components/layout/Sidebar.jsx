import { NavLink } from 'react-router-dom';
import { 
  FiCompass, FiMessageSquare, FiUsers, FiRefreshCw, FiX 
} from 'react-icons/fi';
import { LuArrowLeftRight } from 'react-icons/lu';

const navItems = [
  { path: '/', label: 'Explore', icon: FiCompass },
  { path: '/exchanges', label: 'My Exchanges', icon: LuArrowLeftRight },
  { path: '/messages', label: 'Messages', icon: FiMessageSquare, badge: 2 },
  { path: '/community', label: 'Community', icon: FiUsers },
  { path: '/skill-loops', label: 'Skill Loops', icon: FiRefreshCw, badgeNew: '1 New' },
];

export default function Sidebar({ currentUser, isOpen, onClose }) {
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
            {item.badge && <span className="nav-badge">{item.badge}</span>}
            {item.badgeNew && <span className="nav-badge-new">{item.badgeNew}</span>}
          </NavLink>
        ))}
      </nav>

      {/* Current user */}
      {currentUser && (
        <NavLink to="/user/me" onClick={onClose} className="sidebar-user" style={{textDecoration: 'none'}}>
          <img
            src={currentUser.avatar_url || '/default-avatar.png'}
            alt={currentUser.display_name}
            className="sidebar-user-avatar"
          />
          <div className="sidebar-user-info">
            <div className="sidebar-user-name">{currentUser.display_name}</div>
            <div className="sidebar-user-level">{currentUser.level}</div>
          </div>
        </NavLink>
      )}
    </aside>
  );
}
