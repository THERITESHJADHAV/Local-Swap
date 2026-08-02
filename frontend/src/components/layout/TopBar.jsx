import { FiSearch, FiBell, FiPlus } from 'react-icons/fi';
import { Link } from 'react-router-dom';

export default function TopBar({ currentUser }) {
  return (
    <header className="topbar">
      {/* Search */}
      <div className="topbar-search">
        <FiSearch className="topbar-search-icon" />
        <input type="text" placeholder="Search your exchanges" />
      </div>

      {/* Right side */}
      <div className="topbar-right">
        <button className="topbar-bell">
          <FiBell />
        </button>
        <button className="topbar-new-exchange">
          <FiPlus />
          New Exchange Request
        </button>
        <Link to="/user/me">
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
