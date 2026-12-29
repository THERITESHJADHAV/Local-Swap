import { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { FiCheckCircle, FiCheck, FiArrowLeft, FiBookmark } from 'react-icons/fi';
import {
  getUser,
  getCurrentUser,
  getExchanges,
  getCommunityPosts,
  createConversation,
  toggleUserBookmark,
} from '../services/api';
import { useToast } from '../context/ToastContext';
import ProposeSwapModal from '../components/ProposeSwapModal';
import './PublicProfilePage.css';

export default function PublicProfilePage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const toast = useToast();

  const [user, setUser] = useState(null);
  const [barters, setBarters] = useState([]);
  const [posts, setPosts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState('Posts');
  const [showSwapModal, setShowSwapModal] = useState(false);

  const isMe = id === 'me' || user?.is_self;

  useEffect(() => {
    loadUser();
  }, [id]);

  async function loadUser() {
    try {
      setLoading(true);
      const res = id === 'me' ? await getCurrentUser() : await getUser(id);
      const fetchedUser = res.data;
      setUser(fetchedUser);

      if (fetchedUser?._id) {
        try {
          const [exRes, postsRes] = await Promise.all([
            getExchanges({ user_id: fetchedUser._id }),
            getCommunityPosts({ user_id: fetchedUser._id }),
          ]);
          setBarters(exRes.data);
          setPosts(postsRes.data);
        } catch (exErr) {
          console.error('Failed to load exchanges/posts', exErr);
        }
      }
    } catch (err) {
      console.error('Failed to load user', err);
      setUser(null);
    } finally {
      setLoading(false);
    }
  }

  const handleStartConversation = async () => {
    if (!user?._id) return;
    try {
      const res = await createConversation({
        recipient_id: user._id,
        exchange_summary: `Chat with ${user.display_name}`,
      });
      navigate(`/messages?conv=${res.data._id}`);
    } catch (err) {
      toast.error(err.response?.data?.error || 'Could not start conversation.');
    }
  };

  const handleToggleBookmark = async () => {
    if (!user?._id) return;
    try {
      const res = await toggleUserBookmark(user._id);
      setUser((prev) => ({ ...prev, is_bookmarked: res.data.is_bookmarked }));
      toast.success(res.data.is_bookmarked ? 'Saved to bookmarks' : 'Removed from bookmarks');
    } catch (err) {
      toast.error(err.response?.data?.error || 'Could not update bookmark.');
    }
  };

  if (loading) {
    return <div style={{ padding: '2rem', textAlign: 'center', color: 'var(--gray-500)' }}>Loading profile...</div>;
  }

  if (!user) {
    return (
      <div style={{ padding: '3rem 1rem', textAlign: 'center' }}>
        <p style={{ color: 'var(--gray-600)', marginBottom: 16 }}>User not found.</p>
        <button className="btn btn-outline" onClick={() => navigate('/')}>
          <FiArrowLeft /> Back to Explore
        </button>
      </div>
    );
  }

  const tabs = ['Posts', 'Barters', 'Photos', 'Reviews'];

  return (
    <div className="public-profile-page">
      <div className="public-profile-main">
        <div style={{ marginBottom: 12 }}>
          <button
            className="btn btn-outline btn-sm"
            onClick={() => navigate('/')}
          >
            <FiArrowLeft /> Back to Explore
          </button>
        </div>

        {/* Profile Header Card */}
        <div className="pp-card">
          <div className="pp-header">
            <div className="pp-user-info">
              <img src={user.avatar_url || '/avatars/avatar_1.png'} alt="Profile" className="pp-avatar" />
              <div>
                <div className="pp-name-row">
                  <h1 className="pp-name">{user.display_name}</h1>
                  {user.is_verified && (
                    <span className="pp-verified">
                      <FiCheckCircle style={{ fontSize: '14px' }} /> VERIFIED
                    </span>
                  )}
                </div>
                <div className="pp-meta">
                  <span>{user.level || 'Member'}</span>
                  <span>•</span>
                  <span>📍 {user.location_name || 'Local Community'}</span>
                </div>
              </div>
            </div>
            <div className="pp-actions">
              {isMe ? (
                <button className="pp-btn-msg" onClick={() => navigate('/profile')}>
                  Edit Profile
                </button>
              ) : (
                <>
                  <button
                    className="pp-btn-msg"
                    onClick={handleToggleBookmark}
                    title={user.is_bookmarked ? 'Remove bookmark' : 'Save user'}
                  >
                    <FiBookmark style={{ verticalAlign: 'middle' }} /> {user.is_bookmarked ? 'Saved' : 'Save'}
                  </button>
                  <button className="pp-btn-msg" onClick={handleStartConversation}>
                    Message
                  </button>
                  <button className="pp-btn-swap" onClick={() => setShowSwapModal(true)}>
                    Propose Swap
                  </button>
                </>
              )}
            </div>
          </div>

          <p className="pp-bio">
            {user.bio || 'This user has not added a bio yet.'}
          </p>

          <div className="pp-links">
            <div className="pp-link-item">
              <span className="pp-link-label">🌐 PORTFOLIO LINK</span>
              {user.portfolio_link ? (
                <a
                  href={user.portfolio_link.startsWith('http') ? user.portfolio_link : `https://${user.portfolio_link}`}
                  className="pp-link-value"
                  target="_blank"
                  rel="noopener noreferrer"
                >
                  {user.portfolio_link}
                </a>
              ) : (
                <span className="pp-link-value" style={{ color: '#888' }}>Not provided</span>
              )}
            </div>
            <div className="pp-link-item">
              <span className="pp-link-label">⭐ RATING</span>
              <div className="pp-rating">
                {user.rating || 0} <span style={{ color: '#f59e0b' }}>★</span>
                <span className="pp-rating-count">({user.reviews?.length || user.total_swaps || 0} reviews)</span>
              </div>
            </div>
          </div>

          <div className="pp-stats">
            <div className="pp-stat">
              <span className="pp-stat-val">{user.total_exchanges ?? user.total_swaps ?? 0}</span>
              <span className="pp-stat-label">Total Exchanges</span>
            </div>
            <div className="pp-stat">
              <span className="pp-stat-val">{user.active_exchanges ?? 0}</span>
              <span className="pp-stat-label">Active Swaps</span>
            </div>
            <div className="pp-stat">
              <span className="pp-stat-val">{user.completed_exchanges ?? user.barters_performed ?? 0}</span>
              <span className="pp-stat-label">Barters Completed</span>
            </div>
          </div>
        </div>

        {/* Tabs */}
        <div className="pp-tabs">
          {tabs.map((tab) => (
            <button
              key={tab}
              className={`pp-tab ${activeTab === tab ? 'active' : ''}`}
              onClick={() => setActiveTab(tab)}
            >
              {tab}
            </button>
          ))}
        </div>

        {/* Tab Content */}
        <div key={activeTab} className="pp-tab-content tab-fade-in">
          {activeTab === 'Posts' && (
            <div className="pp-posts-list">
              {posts.length > 0 ? (
                posts.map((post) => (
                  <div key={post._id} className="pp-barter-card" style={{ flexDirection: 'column', alignItems: 'flex-start' }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', width: '100%', marginBottom: '1rem' }}>
                      <div className="pp-barter-user">
                        <img src={post.author?.avatar_url || '/default-avatar.png'} alt={post.author?.display_name || 'User'} />
                        <div>
                          <div className="pp-barter-name">{post.author?.display_name || 'Anonymous'}</div>
                          <div className="pp-barter-date">{post.time_display}</div>
                        </div>
                      </div>
                      {post.post_type && (
                        <span className={`post-badge ${post.post_type === 'discussion' ? 'badge-blue' : 'badge-orange'}`}>
                          {post.post_type.toUpperCase()}
                        </span>
                      )}
                    </div>
                    <div style={{ color: '#444', lineHeight: '1.5', marginBottom: '1rem' }}>{post.content}</div>
                    {post.image_url && (
                      <img src={post.image_url} alt="Post" style={{ maxWidth: '100%', borderRadius: '8px', marginBottom: '1rem' }} />
                    )}
                    <div style={{ display: 'flex', gap: '1rem', color: '#666', fontSize: '0.875rem' }}>
                      <span>❤️ {post.likes_count} Likes</span>
                      <span>💬 {post.comments_count} Comments</span>
                    </div>
                  </div>
                ))
              ) : (
                <div style={{ color: '#888', padding: '2rem 0' }}>No posts yet.</div>
              )}
            </div>
          )}

          {activeTab === 'Photos' && (
            <div className="pp-tab-empty">
              {user.photos?.length > 0 || posts.some((p) => p.image_url) ? (
                <div className="pp-photos-grid">
                  {(user.photos || []).map((photo, i) => (
                    <img key={`up-${i}`} src={photo} alt={`Portfolio ${i}`} />
                  ))}
                  {posts
                    .filter((p) => p.image_url)
                    .map((p, i) => (
                      <img key={`pp-${i}`} src={p.image_url} alt="Post media" />
                    ))}
                </div>
              ) : (
                <div style={{ color: '#888', padding: '2rem 0' }}>No photos yet.</div>
              )}
            </div>
          )}

          {activeTab === 'Reviews' && (
            <div className="pp-barters-list">
              {user.reviews?.length > 0 ? (
                user.reviews.map((rev) => (
                  <div key={rev._id} className="pp-barter-card">
                    <div className="pp-review-stars">
                      <span style={{ fontWeight: 600, color: '#222', marginRight: 8 }}>{rev.reviewer_name}</span>
                      {'★'.repeat(rev.rating)}{'☆'.repeat(5 - rev.rating)}
                    </div>
                    <div className="pp-review-text">
                      {rev.comment || 'Great skill exchange!'}
                    </div>
                  </div>
                ))
              ) : (
                <div style={{ color: '#888', padding: '2rem 0' }}>No reviews yet.</div>
              )}
            </div>
          )}

          {activeTab === 'Barters' && (
            <div className="pp-barters-list">
              {barters.length > 0 ? (
                barters.map((barter) => (
                  <div key={barter._id} className="pp-barter-card">
                    <div className="pp-barter-header">
                      <div className="pp-barter-user">
                        <img src={barter.other_user?.avatar_url || '/default-avatar.png'} alt={barter.other_user?.display_name || 'User'} />
                        <div>
                          <div className="pp-barter-name">Swapped with {barter.other_user?.display_name || 'Member'}</div>
                          <div className="pp-barter-date">{barter.time_display || 'Recently'}</div>
                        </div>
                      </div>
                      <div
                        className="pp-barter-status"
                        style={{
                          color: barter.status === 'completed' ? '#10b981' : '#f59e0b',
                          backgroundColor: barter.status === 'completed' ? '#d1fae5' : '#fef3c7',
                        }}
                      >
                        {barter.status === 'completed' && <FiCheck style={{ fontSize: '16px' }} />}
                        {' '}
                        {barter.status_display || barter.status}
                      </div>
                    </div>

                    <div className="pp-barter-exchange">
                      <div className="pp-exchange-side">
                        <div className="pp-exchange-label">OFFERED</div>
                        <div className="pp-exchange-value">{barter.offering_skill}</div>
                      </div>
                      <div className="pp-exchange-arrows">⇄</div>
                      <div className="pp-exchange-side">
                        <div className="pp-exchange-label">RECEIVED</div>
                        <div className="pp-exchange-value">{barter.receiving_skill}</div>
                      </div>
                    </div>
                  </div>
                ))
              ) : (
                <div style={{ color: '#888', padding: '2rem 0' }}>No barters yet.</div>
              )}
            </div>
          )}
        </div>
      </div>

      <div className="public-profile-sidebar">
        <div className="pp-sidebar-card">
          <div className="pp-sidebar-header">
            <h3>Skills Offered</h3>
          </div>
          <div className="pp-sidebar-subtitle">Skills this user offers</div>

          <div className="pp-skill-list">
            {(user.skills_offering || []).map((skill, idx) => {
              const name = typeof skill === 'string' ? skill : skill.name;
              const level = (typeof skill === 'object' && skill.level) ? skill.level : 'Intermediate';
              const icon = (typeof skill === 'object' && skill.icon) ? skill.icon : '✨';

              return (
                <div key={idx} className="pp-skill-item">
                  <div className="pp-skill-name">
                    <span>{icon}</span> {name}
                  </div>
                  <div className="pp-skill-level">{level}</div>
                </div>
              );
            })}
          </div>

          {user.skills_seeking?.length > 0 && (
            <>
              <div className="pp-sidebar-header" style={{ marginTop: 24 }}>
                <h3>Skills Wanted</h3>
              </div>
              <div className="pp-sidebar-subtitle">Looking to learn</div>
              <div className="pp-skill-list">
                {user.skills_seeking.map((skill, idx) => (
                  <div key={idx} className="pp-skill-item" style={{ background: '#fff7ed', borderColor: '#fed7aa' }}>
                    <div className="pp-skill-name" style={{ color: '#9a3412' }}>
                      <span>🔍</span> {typeof skill === 'string' ? skill : skill.name}
                    </div>
                  </div>
                ))}
              </div>
            </>
          )}
        </div>
      </div>

      <ProposeSwapModal
        isOpen={showSwapModal}
        targetUser={user}
        onClose={() => setShowSwapModal(false)}
      />
    </div>
  );
}
