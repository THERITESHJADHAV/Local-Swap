import { useState, useEffect, useCallback } from 'react';
import { useNavigate, useLocation } from 'react-router-dom';
import {
  FiMapPin, FiCheckCircle, FiStar, FiSearch, FiX, FiBookmark, FiMessageSquare
} from 'react-icons/fi';
import {
  getCategories,
  getUsers,
  toggleUserBookmark,
  createConversation,
} from '../services/api';
import { useToast } from '../context/ToastContext';
import ProposeSwapModal from '../components/ProposeSwapModal';
import './ExplorePage.css';

const categoryIcons = {
  'Home & Repair work': '🔧',
  'Education & Tutoring': '📚',
  'Creative & Design': '🎨',
  'Tech & Digital Help': '💻',
  'Health & Wellness': '🧘',
  'Handmade & Craft Skills': '✂️',
  'Language & Cultural Exchange': '🌍',
};

export default function ExplorePage() {
  const navigate = useNavigate();
  const location = useLocation();
  const toast = useToast();

  const [categories, setCategories] = useState([]);
  const [users, setUsers] = useState([]);
  const [activeCategory, setActiveCategory] = useState(null);
  const [searchQuery, setSearchQuery] = useState(() => {
    return new URLSearchParams(location.search).get('q') || '';
  });
  const [levelFilter, setLevelFilter] = useState('');
  const [sortBy, setSortBy] = useState('');
  const [bookmarkedOnly, setBookmarkedOnly] = useState(false);
  const [loading, setLoading] = useState(true);
  const [swapTarget, setSwapTarget] = useState(null);

  useEffect(() => {
    const qParam = new URLSearchParams(location.search).get('q') || '';
    setSearchQuery(qParam);
  }, [location.search]);

  useEffect(() => {
    getCategories()
      .then((res) => setCategories(res.data))
      .catch(() => toast.error('Failed to load categories.'));
  }, []);

  const loadUsers = useCallback(async () => {
    try {
      const params = {};
      if (activeCategory) params.category = activeCategory;
      if (searchQuery.trim()) params.q = searchQuery.trim();
      if (levelFilter) params.level = levelFilter;
      if (sortBy) params.sort = sortBy;
      if (bookmarkedOnly) params.bookmarked = 'true';

      const res = await getUsers(params);
      setUsers(res.data);
    } catch (err) {
      console.error('Failed to load explore users:', err);
      toast.error('Failed to load community members.');
    } finally {
      setLoading(false);
    }
  }, [activeCategory, searchQuery, levelFilter, sortBy, bookmarkedOnly]);

  useEffect(() => {
    const timer = setTimeout(() => {
      loadUsers();
    }, 180);
    return () => clearTimeout(timer);
  }, [loadUsers]);

  const handleCategoryClick = (categoryId) => {
    setActiveCategory((prev) => (categoryId === prev ? null : categoryId));
  };

  const handleResetFilters = () => {
    setActiveCategory(null);
    setSearchQuery('');
    setLevelFilter('');
    setSortBy('');
    setBookmarkedOnly(false);
    if (location.search) navigate('/', { replace: true });
  };

  const handleToggleBookmark = async (userId) => {
    try {
      const res = await toggleUserBookmark(userId);
      setUsers((prev) =>
        prev.map((u) =>
          u._id === userId ? { ...u, is_bookmarked: res.data.is_bookmarked } : u
        )
      );
      toast.success(res.data.is_bookmarked ? 'User saved to bookmarks' : 'Removed from bookmarks');
    } catch (err) {
      toast.error(err.response?.data?.error || 'Could not update bookmark');
    }
  };

  const handleStartConversation = async (user) => {
    try {
      const res = await createConversation({
        recipient_id: user._id,
        exchange_summary: `Chat with ${user.display_name}`,
      });
      navigate(`/messages?conv=${res.data._id}`);
    } catch (err) {
      toast.error(err.response?.data?.error || 'Could not start conversation');
    }
  };

  const hasActiveFilters = Boolean(
    activeCategory || searchQuery.trim() || levelFilter || sortBy || bookmarkedOnly
  );

  if (loading) {
    return (
      <div className="explore-page">
        <p style={{ color: 'var(--gray-500)', padding: '2rem 0' }}>Loading community skills...</p>
      </div>
    );
  }

  return (
    <div className="explore-page">
      {/* Hero */}
      <div className="explore-hero">
        <h1>
          Unlock Your <span className="highlight">Skills</span>.!
          <br />
          Trade Your Way Forward.
        </h1>
      </div>

      {/* Categories */}
      <div className="category-slider">
        <div
          className={`category-card ${activeCategory === null ? 'active' : ''}`}
          onClick={() => handleCategoryClick(null)}
        >
          <div
            className="category-card-img"
            style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              fontSize: '4rem',
              background: 'transparent',
            }}
          >
            🌟
          </div>
          <div className="category-card-name">All</div>
        </div>

        {categories.map((cat) => (
          <div
            key={cat._id}
            className={`category-card ${activeCategory === cat._id ? 'active' : ''}`}
            onClick={() => handleCategoryClick(cat._id)}
          >
            {cat.image_url ? (
              <img src={cat.image_url} alt={cat.name} className="category-card-img" />
            ) : (
              <div
                className="category-card-img"
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  fontSize: '2rem',
                  background: '#eef2ff',
                }}
              >
                {categoryIcons[cat.name] || '📦'}
              </div>
            )}
            <div className="category-card-name">{cat.name}</div>
          </div>
        ))}
      </div>

      {/* Search & Filter Toolbar */}
      <div className="explore-toolbar">
        <div className="explore-search-wrap">
          <FiSearch className="explore-search-icon" />
          <input
            type="text"
            placeholder="Search by name, skill, or location..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
          />
          {searchQuery && (
            <button
              className="explore-clear-btn"
              onClick={() => setSearchQuery('')}
              aria-label="Clear search"
            >
              <FiX />
            </button>
          )}
        </div>

        <div className="explore-filters">
          <select
            value={levelFilter}
            onChange={(e) => setLevelFilter(e.target.value)}
            aria-label="Filter by experience level"
          >
            <option value="">All Levels</option>
            <option value="Level 1">Level 1 Barterer</option>
            <option value="Level 2">Level 2 Barterer</option>
            <option value="Level 3">Level 3 Barterer</option>
            <option value="Level 4">Level 4 Barterer</option>
            <option value="Level 5">Level 5 Barterer</option>
          </select>

          <select
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value)}
            aria-label="Sort members"
          >
            <option value="">Sort: Default</option>
            <option value="rating">Highest Rated</option>
            <option value="distance">Nearest</option>
            <option value="swaps">Most Swaps</option>
            <option value="name">Name (A–Z)</option>
          </select>

          <button
            className={`explore-filter-pill ${bookmarkedOnly ? 'active' : ''}`}
            onClick={() => setBookmarkedOnly((prev) => !prev)}
          >
            <FiBookmark /> Saved
          </button>

          {hasActiveFilters && (
            <button className="explore-reset-btn" onClick={handleResetFilters}>
              Reset
            </button>
          )}
        </div>
      </div>

      {/* User Cards */}
      {users.length === 0 ? (
        <div className="explore-empty">
          <p>No members match your current search or filters.</p>
          {hasActiveFilters && (
            <button className="btn btn-outline" onClick={handleResetFilters}>
              Reset Filters
            </button>
          )}
        </div>
      ) : (
        <div className="user-cards-grid">
          {users.map((user) => (
            <UserCard
              key={user._id}
              user={user}
              navigate={navigate}
              onProposeSwap={() => setSwapTarget(user)}
              onMessage={() => handleStartConversation(user)}
              onToggleBookmark={() => handleToggleBookmark(user._id)}
            />
          ))}
        </div>
      )}

      <ProposeSwapModal
        isOpen={Boolean(swapTarget)}
        targetUser={swapTarget}
        onClose={() => setSwapTarget(null)}
      />
    </div>
  );
}

function UserCard({ user, navigate, onProposeSwap, onMessage, onToggleBookmark }) {
  return (
    <div className="user-card">
      {/* Header */}
      <div className="user-card-header">
        <img
          src={user.avatar_url || '/default-avatar.png'}
          alt={user.display_name}
          className="user-card-avatar"
          style={{ cursor: 'pointer' }}
          onClick={() => navigate(`/user/${user._id}`)}
        />
        <div style={{ flex: 1, minWidth: 0 }}>
          <div className="user-card-name" style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 6 }}>
            <span
              className="truncate"
              style={{ cursor: 'pointer' }}
              onClick={() => navigate(`/user/${user._id}`)}
            >
              {user.display_name}
            </span>
            <div style={{ display: 'flex', alignItems: 'center', gap: 6, flexShrink: 0 }}>
              {user.is_verified && (
                <div className="user-card-verified">
                  <FiCheckCircle className="verified-icon" />
                  VERIFIED
                </div>
              )}
              {!user.is_self && (
                <button
                  className={`bookmark-icon-btn ${user.is_bookmarked ? 'active' : ''}`}
                  onClick={onToggleBookmark}
                  title={user.is_bookmarked ? 'Remove bookmark' : 'Save user'}
                  aria-label={user.is_bookmarked ? 'Remove bookmark' : 'Save user'}
                >
                  <FiBookmark />
                </button>
              )}
            </div>
          </div>
          <div className="user-card-meta">
            <FiStar className="user-card-rating" />
            <span>{user.rating || 0}</span>
            <span>·</span>
            <span>{user.total_swaps || 0} swaps</span>
            <div className="user-card-distance" style={{ marginLeft: 'auto', marginBottom: 0 }}>
              <FiMapPin size={13} />
              {user.distance ?? 0} miles away
            </div>
          </div>
        </div>
      </div>

      {/* Skills */}
      <div className="user-card-skills">
        {user.skills_offering?.length > 0 && (
          <div className="skill-row">
            <span className="skill-label">Offering</span>
            {user.skills_offering.map((skill, i) => (
              <span key={i} className="skill-tag">🔧 {skill}</span>
            ))}
          </div>
        )}
        {user.skills_seeking?.length > 0 && (
          <div className="skill-row">
            <span className="skill-label">Seeking</span>
            {user.skills_seeking.map((skill, i) => (
              <span key={i} className="skill-tag seeking">🔍 {skill}</span>
            ))}
          </div>
        )}
      </div>

      {/* Bio */}
      <p className="user-card-bio">{user.bio || 'No bio added yet.'}</p>

      {/* Actions */}
      <div className="user-card-actions">
        <button
          className="btn btn-outline"
          style={{ flex: 1 }}
          onClick={() => navigate(`/user/${user._id}`)}
        >
          View Profile
        </button>
        {user.is_self ? (
          <button
            className="btn btn-primary"
            style={{ flex: 1 }}
            onClick={() => navigate('/profile')}
          >
            Edit Profile
          </button>
        ) : (
          <>
            <button
              className="btn btn-outline"
              onClick={onMessage}
              title={`Message ${user.display_name}`}
              aria-label={`Message ${user.display_name}`}
            >
              <FiMessageSquare />
            </button>
            <button
              className="btn btn-primary"
              style={{ flex: 1 }}
              onClick={onProposeSwap}
            >
              Propose Swap
            </button>
          </>
        )}
      </div>
    </div>
  );
}
