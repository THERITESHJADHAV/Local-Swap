import { useState, useEffect, useRef } from 'react';
import { FiSearch, FiBell, FiPlus, FiMenu, FiCheck } from 'react-icons/fi';
import { Link, useNavigate, useLocation } from 'react-router-dom';
import { getNotifications, markNotificationRead, markAllNotificationsRead } from '../../services/api';
import ProposeSwapModal from '../ProposeSwapModal';

export default function TopBar({ currentUser, onMenuClick }) {
  const navigate = useNavigate();
  const location = useLocation();
  const [searchQuery, setSearchQuery] = useState('');
  const [showNotifs, setShowNotifs] = useState(false);
  const [notifications, setNotifications] = useState([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [showSwapModal, setShowSwapModal] = useState(false);
  const notifRef = useRef(null);

  useEffect(() => {
    const params = new URLSearchParams(location.search);
    if (location.pathname === '/') {
      setSearchQuery(params.get('q') || '');
    }
  }, [location]);

  useEffect(() => {
    loadNotifications();
    const timer = setInterval(loadNotifications, 15000);
    return () => clearInterval(timer);
  }, [currentUser]);

  useEffect(() => {
    function handleClickOutside(e) {
      if (notifRef.current && !notifRef.current.contains(e.target)) {
        setShowNotifs(false);
      }
    }
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  async function loadNotifications() {
    if (!currentUser) return;
    try {
      const res = await getNotifications();
      setNotifications(res.data.notifications || []);
      setUnreadCount(res.data.unread_count || 0);
    } catch {
      // ignore polling errors
    }
  }

  const handleSearchChange = (e) => {
    const val = e.target.value;
    setSearchQuery(val);
    if (location.pathname === '/') {
      const next = val.trim() ? `/?q=${encodeURIComponent(val)}` : '/';
      navigate(next, { replace: true });
    }
  };

  const handleSearchSubmit = (e) => {
    e.preventDefault();
    const next = searchQuery.trim() ? `/?q=${encodeURIComponent(searchQuery.trim())}` : '/';
    navigate(next);
  };

  const handleNotificationClick = async (notif) => {
    if (!notif.is_read) {
      try {
        await markNotificationRead(notif._id);
        setNotifications((prev) =>
          prev.map((n) => (n._id === notif._id ? { ...n, is_read: true } : n))
        );
        setUnreadCount((c) => Math.max(0, c - 1));
      } catch {
        // ignore
      }
    }
    setShowNotifs(false);
    if (notif.link) navigate(notif.link);
  };

  const handleMarkAllRead = async () => {
    try {
      await markAllNotificationsRead();
      setNotifications((prev) => prev.map((n) => ({ ...n, is_read: true })));
      setUnreadCount(0);
    } catch {
      // ignore
    }
  };

  return (
    <>
      <header className="topbar">
        <button
          className="topbar-menu-btn"
          onClick={onMenuClick}
          aria-label="Open navigation menu"
        >
          <FiMenu />
        </button>

        {/* Search */}
        <form className="topbar-search" onSubmit={handleSearchSubmit}>
          <FiSearch className="topbar-search-icon" />
          <input
            type="text"
            placeholder="Search skills, people, or exchanges..."
            value={searchQuery}
            onChange={handleSearchChange}
          />
        </form>

        {/* Right side */}
        <div className="topbar-right">
          <div className="topbar-notif-wrap" ref={notifRef}>
            <button
              className="topbar-bell"
              onClick={() => {
                setShowNotifs((prev) => !prev);
                loadNotifications();
              }}
              aria-label="Notifications"
            >
              <FiBell />
              {unreadCount > 0 && (
                <span className="topbar-bell-badge">{unreadCount > 9 ? '9+' : unreadCount}</span>
              )}
            </button>

            {showNotifs && (
              <div className="notif-dropdown">
                <div className="notif-header">
                  <span>Notifications</span>
                  {unreadCount > 0 && (
                    <button className="notif-mark-all" onClick={handleMarkAllRead}>
                      <FiCheck size={13} /> Mark all read
                    </button>
                  )}
                </div>
                <div className="notif-list">
                  {notifications.length === 0 ? (
                    <div className="notif-empty">No notifications yet.</div>
                  ) : (
                    notifications.map((n) => (
                      <button
                        key={n._id}
                        className={`notif-item ${n.is_read ? '' : 'unread'}`}
                        onClick={() => handleNotificationClick(n)}
                      >
                        <div className="notif-item-title">{n.title}</div>
                        <div className="notif-item-msg">{n.message}</div>
                      </button>
                    ))
                  )}
                </div>
              </div>
            )}
          </div>

          <button
            className="topbar-new-exchange"
            onClick={() => setShowSwapModal(true)}
          >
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

      <ProposeSwapModal
        isOpen={showSwapModal}
        onClose={() => setShowSwapModal(false)}
        onSuccess={() => {
          if (location.pathname === '/exchanges') {
            window.dispatchEvent(new CustomEvent('localswap:refresh-exchanges'));
          }
        }}
      />
    </>
  );
}
