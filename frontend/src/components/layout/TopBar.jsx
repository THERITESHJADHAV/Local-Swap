import { FiSearch, FiBell, FiPlus, FiMenu } from 'react-icons/fi';
import { Link } from 'react-router-dom';

export default function TopBar({ currentUser, onMenuClick }) {
  return (
    <header className="topbar">
      <button
        className="topbar-menu-btn"
        onClick={onMenuClick}
        aria-label="Open navigation menu"
      >
        <FiMenu />
      </button>

      {/* Search */}
      <div className="topbar-search">
        <FiSearch className="topbar-search-icon" />
        <input type="text" placeholder="Search your exchanges" />
      </div>

      {/* Right side */}
      <div className="topbar-right">
        <button className="topbar-bell" aria-label="Notifications">
          <FiBell />
        </button>
        <button className="topbar-new-exchange">
          <FiPlus />
          <span className="topbar-new-exchange-text">New Exchange Request</span>
          <span className="topbar-new-exchange-short">New</span>
        </button>
        <Link to="/user/me" className="topbar-avatar-link">
          <img
            src={currentUser?.avatar_url || '/default-avatar.png'}
            alt="Profile"
            className="topbar-avatar"
          />
        </Link>
      </div>
    </header>
  );
}
