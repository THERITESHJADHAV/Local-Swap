import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { FiMapPin, FiCheckCircle, FiStar } from 'react-icons/fi';
import { FaHammer, FaBook, FaPaintBrush, FaLaptopCode, FaHeartbeat, FaHandPaper, FaGlobeAmericas } from 'react-icons/fa';
import { getCategories, getUsers } from '../services/api';
import './ExplorePage.css';

// Fallback category images (emoji-style icons mapped to categories)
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
  const [categories, setCategories] = useState([]);
  const [users, setUsers] = useState([]);
  const [activeCategory, setActiveCategory] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    loadData();
  }, []);

  async function loadData() {
    try {
      const [catRes, userRes] = await Promise.all([
        getCategories(),
        getUsers(),
      ]);
      setCategories(catRes.data);
      setUsers(userRes.data);
    } catch (err) {
      console.error('Failed to load explore data:', err);
    } finally {
      setLoading(false);
    }
  }

  async function handleCategoryClick(categoryId) {
    setActiveCategory(categoryId === activeCategory ? null : categoryId);
    try {
      const params = categoryId === activeCategory ? {} : { category: categoryId };
      const res = await getUsers(params);
      setUsers(res.data);
    } catch (err) {
      console.error('Failed to filter users:', err);
    }
  }

  if (loading) {
    return <div className="explore-page"><p>Loading...</p></div>;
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
        {/* All Category Box */}
        <div 
          className={`category-card ${activeCategory === null ? 'active' : ''}`}
          onClick={() => handleCategoryClick(null)}
        >
          <div className="category-card-img" style={{ 
            display: 'flex', alignItems: 'center', justifyContent: 'center',
            fontSize: '4rem', background: 'transparent'
          }}>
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
              <div className="category-card-img" style={{ 
                display: 'flex', alignItems: 'center', justifyContent: 'center',
                fontSize: '2rem', background: '#eef2ff'
              }}>
                {categoryIcons[cat.name] || '📦'}
              </div>
            )}
            <div className="category-card-name">{cat.name}</div>
          </div>
        ))}
      </div>

      {/* User Cards */}
      <div className="user-cards-grid">
        {users.map((user) => (
          <UserCard key={user._id} user={user} navigate={navigate} />
        ))}
      </div>
    </div>
  );
}

function UserCard({ user, navigate }) {
  return (
    <div className="user-card">
      {/* Header */}
      <div className="user-card-header">
        <img
          src={user.avatar_url || '/default-avatar.png'}
          alt={user.display_name}
          className="user-card-avatar"
          style={{cursor: 'pointer'}}
          onClick={(e) => { e.stopPropagation(); navigate(`/user/${user._id}`); }}
        />
        <div style={{ flex: 1, minWidth: 0 }}>
          <div className="user-card-name" style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
            <span 
              className="truncate" 
              style={{cursor: 'pointer'}}
              onClick={(e) => { e.stopPropagation(); navigate(`/user/${user._id}`); }}
            >
              {user.display_name}
            </span>
            {user.is_verified && (
              <div className="user-card-verified">
                <FiCheckCircle className="verified-icon" />
                VERIFIED
              </div>
            )}
          </div>
          <div className="user-card-meta">
            <FiStar className="user-card-rating" />
            <span>{user.rating}</span>
            <span>·</span>
            <span>{user.total_swaps} swaps</span>
            <div className="user-card-distance" style={{ marginLeft: 'auto', marginBottom: 0 }}>
              <FiMapPin size={13} />
              {user.distance} miles away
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
      <p className="user-card-bio">{user.bio}</p>

      {/* Actions */}
      <div className="user-card-actions">
        <button className="btn btn-outline" style={{ flex: 1 }}>View Profile</button>
        <button className="btn btn-primary" style={{ flex: 1 }}>Propose Swap</button>
      </div>
    </div>
  );
}
