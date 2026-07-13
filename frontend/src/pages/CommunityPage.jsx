import { useState, useEffect } from 'react';
import {
  FiImage, FiCalendar, FiHeart, FiMessageCircle, FiShare2
} from 'react-icons/fi';
import {
  getCommunityPosts, createCommunityPost,
  getCommunityEvents, getTopContributors, getCurrentUser
} from '../services/api';
import './CommunityPage.css';

const TABS = ['All Posts', 'Discussions', 'Events', 'Showcase'];
const TAB_TO_TYPE = {
  'All Posts': 'all',
  'Discussions': 'discussion',
  'Events': 'event',
  'Showcase': 'showcase',
};

export default function CommunityPage() {
  const [posts, setPosts] = useState([]);
  const [events, setEvents] = useState([]);
  const [contributors, setContributors] = useState([]);
  const [activeTab, setActiveTab] = useState('All Posts');
  const [newPostContent, setNewPostContent] = useState('');
  const [currentUser, setCurrentUser] = useState(null);

  useEffect(() => {
    loadCurrentUser();
    loadEvents();
    loadContributors();
  }, []);

  useEffect(() => {
    loadPosts();
  }, [activeTab]);

  async function loadCurrentUser() {
    try {
      const res = await getCurrentUser();
      setCurrentUser(res.data);
    } catch (err) {
      console.error('Failed to load current user:', err);
    }
  }

  async function loadPosts() {
    try {
      const type = TAB_TO_TYPE[activeTab];
      const params = type !== 'all' ? { type } : {};
      const res = await getCommunityPosts(params);
      setPosts(res.data);
    } catch (err) {
      console.error('Failed to load posts:', err);
    }
  }

  async function loadEvents() {
    try {
      const res = await getCommunityEvents();
      setEvents(res.data);
    } catch (err) {
      console.error('Failed to load events:', err);
    }
  }

  async function loadContributors() {
    try {
      const res = await getTopContributors();
      setContributors(res.data);
    } catch (err) {
      console.error('Failed to load contributors:', err);
    }
  }

  async function handlePost() {
    if (!newPostContent.trim()) return;
    try {
      await createCommunityPost({
        content: newPostContent,
        post_type: 'discussion',
        author_name: currentUser?.display_name || 'Anonymous',
        author_avatar: currentUser?.avatar_url || '',
      });
      setNewPostContent('');
      loadPosts();
    } catch (err) {
      console.error('Failed to create post:', err);
    }
  }

  function handleKeyPress(e) {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handlePost();
    }
  }

  return (
    <div className="community-page">
      {/* Header */}
      <div className="community-header">
        <div className="community-header-left">
          <h1>Community Hub</h1>
          <p>Connect, learn, and grow with your local barterers.</p>
        </div>
        <div className="community-tabs">
          {TABS.map((tab) => (
            <button
              key={tab}
              className={`comm-tab ${activeTab === tab ? 'active' : ''}`}
              onClick={() => setActiveTab(tab)}
            >
              {tab}
            </button>
          ))}
        </div>
      </div>

      <div className="community-content">
        {/* Left Column (Feed) */}
        <div className="community-main">
          {/* Composer */}
          <div className="comm-card composer-card">
            <div className="composer-top">
              <img
                src={currentUser?.avatar_url || 'https://api.dicebear.com/7.x/avataaars/svg?seed=default'}
                alt=""
                className="comm-avatar"
              />
              <input
                type="text"
                placeholder="Share something with the community..."
                className="composer-input"
                value={newPostContent}
                onChange={(e) => setNewPostContent(e.target.value)}
                onKeyPress={handleKeyPress}
              />
            </div>
            <div className="composer-actions">
              <div className="composer-actions-left">
                <button className="composer-btn"><FiImage size={16} /> Photo</button>
                <button className="composer-btn"><FiCalendar size={16} /> Event</button>
              </div>
              <button className="btn-post" onClick={handlePost}>Post</button>
            </div>
          </div>

          {/* Posts */}
          {posts.map((post) => (
            <div key={post._id} className="comm-card post-card">
              <div className="post-header">
                <img
                  src={post.author?.avatar_url || '/default-avatar.png'}
                  alt={post.author?.display_name}
                  className="comm-avatar"
                />
                <div className="post-author-info">
                  <div className="post-author-name">{post.author?.display_name}</div>
                  <div className="post-time">{post.time_display}</div>
                </div>
                {post.post_type && (
                  <span className={`post-badge ${post.post_type === 'discussion' ? 'badge-blue' : 'badge-orange'}`}>
                    {post.post_type.toUpperCase()}
                  </span>
                )}
              </div>
              <div className="post-body">
                <p>{post.content}</p>
                {post.image_url && (
                  <img src={post.image_url} alt="Post image" className="post-image" />
                )}
              </div>
              <div className="post-footer">
                <button className="post-action-btn"><FiHeart size={16} /> {post.likes_count} Likes</button>
                <button className="post-action-btn"><FiMessageCircle size={16} /> {post.comments_count} Comments</button>
                <button className="post-action-btn"><FiShare2 size={16} /> Share</button>
              </div>
            </div>
          ))}
        </div>

        {/* Right Column (Sidebar) */}
        <div className="community-sidebar">
          {/* Upcoming Events */}
          <div className="comm-card widget-card">
            <h3 className="widget-title"><FiCalendar className="widget-icon" /> Upcoming Events</h3>

            <div className="event-list">
              {events.map((event) => (
                <div key={event._id} className="event-item">
                  <div className="event-date">
                    <span className="event-day">{event.day}</span>
                    <span className="event-month">{event.month}</span>
                  </div>
                  <div className="event-details">
                    <div className="event-name">{event.name}</div>
                    <div className="event-meta">{event.time} • {event.location}</div>
                  </div>
                </div>
              ))}
            </div>

            <button className="btn-outline-full">View Calendar</button>
          </div>

          {/* Top Contributors */}
          <div className="comm-card widget-card">
            <h3 className="widget-title">💎 Top Contributors</h3>
            <div className="contributor-list">
              {contributors.map((contributor) => (
                <div key={contributor._id} className="contributor-item">
                  <span className="contributor-rank">{contributor.rank}</span>
                  <img
                    src={contributor.avatar_url}
                    alt={contributor.display_name}
                    className="contributor-avatar"
                  />
                  <span className="contributor-name">{contributor.display_name}</span>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
