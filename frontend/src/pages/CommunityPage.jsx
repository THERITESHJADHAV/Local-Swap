import { useState, useEffect, useRef, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  FiImage, FiCalendar, FiHeart, FiMessageCircle, FiShare2,
  FiX, FiSearch, FiEdit2, FiTrash2, FiSend, FiCheck
} from 'react-icons/fi';
import {
  getCommunityPosts,
  createCommunityPost,
  updateCommunityPost,
  deleteCommunityPost,
  togglePostLike,
  getPostComments,
  addPostComment,
  deletePostComment,
  getCommunityEvents,
  toggleEventRsvp,
  getTopContributors,
  uploadCommunityImage,
} from '../services/api';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import ConfirmModal from '../components/ConfirmModal';
import '../components/Modal.css';
import './CommunityPage.css';

const TABS = ['All Posts', 'Discussions', 'Events', 'Showcase'];

export default function CommunityPage() {
  const navigate = useNavigate();
  const { currentUser } = useAuth();
  const toast = useToast();

  const [posts, setPosts] = useState([]);
  const [events, setEvents] = useState([]);
  const [contributors, setContributors] = useState([]);
  const [activeTab, setActiveTab] = useState('All Posts');
  const [searchQuery, setSearchQuery] = useState('');
  const [sortBy, setSortBy] = useState('recent');
  const [newPostContent, setNewPostContent] = useState('');
  const [postType, setPostType] = useState('discussion');
  const [selectedImage, setSelectedImage] = useState(null);
  const [previewUrl, setPreviewUrl] = useState('');
  const [isPosting, setIsPosting] = useState(false);

  // Edit / Delete / Comments / Calendar states
  const [editingPostId, setEditingPostId] = useState(null);
  const [editingContent, setEditingContent] = useState('');
  const [deletePostId, setDeletePostId] = useState(null);
  const [openComments, setOpenComments] = useState({});
  const [commentsByPost, setCommentsByPost] = useState({});
  const [commentInputs, setCommentInputs] = useState({});
  const [showCalendarModal, setShowCalendarModal] = useState(false);

  const fileInputRef = useRef(null);

  const loadPosts = useCallback(async () => {
    try {
      const typeMap = {
        'All Posts': 'all',
        Discussions: 'discussion',
        Events: 'event',
        Showcase: 'showcase',
      };
      const params = { type: typeMap[activeTab] || 'all', sort: sortBy };
      if (searchQuery.trim()) params.q = searchQuery.trim();
      const res = await getCommunityPosts(params);
      setPosts(res.data);
    } catch (err) {
      console.error('Failed to load posts:', err);
      toast.error('Failed to load community posts.');
    }
  }, [activeTab, searchQuery, sortBy]);

  useEffect(() => {
    const timer = setTimeout(() => {
      loadPosts();
    }, 150);
    return () => clearTimeout(timer);
  }, [loadPosts]);

  useEffect(() => {
    loadSidebarData();
  }, []);

  async function loadSidebarData() {
    try {
      const [eventsRes, contribRes] = await Promise.all([
        getCommunityEvents(),
        getTopContributors(),
      ]);
      setEvents(eventsRes.data);
      setContributors(contribRes.data);
    } catch (err) {
      console.error('Failed to load community sidebar data:', err);
    }
  }

  function handleImageSelect() {
    fileInputRef.current?.click();
  }

  function handleFileChange(e) {
    const file = e.target.files?.[0];
    if (file) {
      if (previewUrl) URL.revokeObjectURL(previewUrl);
      setSelectedImage(file);
      setPreviewUrl(URL.createObjectURL(file));
      setPostType('showcase');
    }
  }

  function clearImage() {
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setSelectedImage(null);
    setPreviewUrl('');
    if (fileInputRef.current) fileInputRef.current.value = '';
  }

  useEffect(() => {
    return () => {
      if (previewUrl) URL.revokeObjectURL(previewUrl);
    };
  }, [previewUrl]);

  async function handlePost() {
    if ((!newPostContent.trim() && !selectedImage) || isPosting) return;
    setIsPosting(true);
    try {
      let imageUrl = '';
      if (selectedImage) {
        const uploadRes = await uploadCommunityImage(selectedImage);
        imageUrl = uploadRes.data.image_url;
      }

      await createCommunityPost({
        content: newPostContent.trim(),
        post_type: selectedImage ? 'showcase' : postType,
        image_url: imageUrl,
      });

      setNewPostContent('');
      setPostType('discussion');
      clearImage();
      toast.success('Post published successfully!');
      loadPosts();
    } catch (err) {
      toast.error(err.response?.data?.error || 'Failed to publish post.');
    } finally {
      setIsPosting(false);
    }
  }

  function handleKeyPress(e) {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handlePost();
    }
  }

  async function handleToggleLike(postId) {
    try {
      const res = await togglePostLike(postId);
      setPosts((prev) =>
        prev.map((p) =>
          p._id === postId
            ? { ...p, is_liked: res.data.is_liked, likes_count: res.data.likes_count }
            : p
        )
      );
    } catch {
      toast.error('Could not update like.');
    }
  }

  async function handleSaveEdit(postId) {
    if (!editingContent.trim()) {
      toast.error('Post content cannot be empty.');
      return;
    }
    try {
      const res = await updateCommunityPost(postId, { content: editingContent.trim() });
      setPosts((prev) => prev.map((p) => (p._id === postId ? res.data : p)));
      setEditingPostId(null);
      setEditingContent('');
      toast.success('Post updated');
    } catch (err) {
      toast.error(err.response?.data?.error || 'Failed to update post.');
    }
  }

  async function handleConfirmDeletePost() {
    if (!deletePostId) return;
    try {
      await deleteCommunityPost(deletePostId);
      setPosts((prev) => prev.filter((p) => p._id !== deletePostId));
      toast.info('Post deleted');
    } catch (err) {
      toast.error(err.response?.data?.error || 'Failed to delete post.');
    } finally {
      setDeletePostId(null);
    }
  }

  async function toggleCommentsSection(postId) {
    const nextOpen = !openComments[postId];
    setOpenComments((prev) => ({ ...prev, [postId]: nextOpen }));
    if (nextOpen && !commentsByPost[postId]) {
      try {
        const res = await getPostComments(postId);
        setCommentsByPost((prev) => ({ ...prev, [postId]: res.data }));
      } catch {
        toast.error('Failed to load comments.');
      }
    }
  }

  async function handleAddComment(postId) {
    const text = (commentInputs[postId] || '').trim();
    if (!text) return;
    try {
      const res = await addPostComment(postId, { content: text });
      setCommentsByPost((prev) => ({
        ...prev,
        [postId]: [...(prev[postId] || []), res.data],
      }));
      setCommentInputs((prev) => ({ ...prev, [postId]: '' }));
      setPosts((prev) =>
        prev.map((p) =>
          p._id === postId ? { ...p, comments_count: (p.comments_count || 0) + 1 } : p
        )
      );
    } catch (err) {
      toast.error(err.response?.data?.error || 'Failed to add comment.');
    }
  }

  async function handleDeleteComment(postId, commentId) {
    try {
      await deletePostComment(commentId);
      setCommentsByPost((prev) => ({
        ...prev,
        [postId]: (prev[postId] || []).filter((c) => c._id !== commentId),
      }));
      setPosts((prev) =>
        prev.map((p) =>
          p._id === postId
            ? { ...p, comments_count: Math.max(0, (p.comments_count || 1) - 1) }
            : p
        )
      );
      toast.info('Comment deleted');
    } catch {
      toast.error('Could not delete comment.');
    }
  }

  async function handleShare(post) {
    const shareText = `${post.author?.display_name}: "${post.content.slice(0, 100)}" — LocalSwap Community`;
    try {
      await navigator.clipboard.writeText(`${window.location.origin}/community`);
      toast.success('Community link copied to clipboard!');
    } catch {
      toast.info(shareText);
    }
  }

  async function handleEventRsvp(eventId) {
    try {
      const res = await toggleEventRsvp(eventId);
      setEvents((prev) =>
        prev.map((ev) =>
          ev._id === eventId
            ? {
                ...ev,
                is_attending: res.data.is_attending,
                attendees_count: res.data.attendees_count,
              }
            : ev
        )
      );
      toast.success(res.data.is_attending ? 'RSVP confirmed!' : 'RSVP cancelled');
    } catch {
      toast.error('Could not update RSVP.');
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

      {/* Search & Sort Bar */}
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 12, marginBottom: 20 }}>
        <div style={{ position: 'relative', flex: 1, minWidth: 220 }}>
          <FiSearch style={{ position: 'absolute', left: 12, top: '50%', transform: 'translateY(-50%)', color: 'var(--gray-400)' }} />
          <input
            type="text"
            placeholder="Search posts or authors..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            style={{
              width: '100%',
              padding: '9px 34px 9px 36px',
              background: 'var(--white)',
              border: '1px solid var(--gray-200)',
              borderRadius: 'var(--radius-md)',
              fontSize: '0.9rem',
            }}
          />
          {searchQuery && (
            <button
              onClick={() => setSearchQuery('')}
              aria-label="Clear search"
              style={{ position: 'absolute', right: 10, top: '50%', transform: 'translateY(-50%)', color: 'var(--gray-400)' }}
            >
              <FiX />
            </button>
          )}
        </div>
        <select
          value={sortBy}
          onChange={(e) => setSortBy(e.target.value)}
          aria-label="Sort posts"
          style={{
            padding: '9px 12px',
            background: 'var(--white)',
            border: '1px solid var(--gray-200)',
            borderRadius: 'var(--radius-md)',
            fontSize: '0.88rem',
            color: 'var(--gray-700)',
          }}
        >
          <option value="recent">Most Recent</option>
          <option value="popular">Most Popular</option>
        </select>
      </div>

      <div className="community-content">
        {/* Left Column (Main Feed) */}
        <div className="community-main">
          {/* Composer */}
          <div className="comm-card composer-card">
            <div className="composer-top">
              <img
                src={currentUser?.avatar_url || '/default-avatar.png'}
                alt="Your avatar"
                className="comm-avatar"
              />
              <input
                type="text"
                className="composer-input"
                placeholder="Share something with the community..."
                value={newPostContent}
                onChange={(e) => setNewPostContent(e.target.value)}
                onKeyPress={handleKeyPress}
              />
            </div>

            <input
              type="file"
              ref={fileInputRef}
              onChange={handleFileChange}
              accept="image/*"
              style={{ display: 'none' }}
            />

            {previewUrl && (
              <div className="composer-preview">
                <img src={previewUrl} alt="Upload preview" className="composer-preview-img" />
                <button className="composer-preview-remove" onClick={clearImage} title="Remove image">
                  <FiX size={16} />
                </button>
              </div>
            )}

            <div className="composer-actions">
              <div className="composer-actions-left">
                <button className="composer-btn" onClick={handleImageSelect}>
                  <FiImage size={16} /> Photo
                </button>
                <button
                  className="composer-btn"
                  style={{ color: postType === 'event' ? 'var(--primary)' : undefined }}
                  onClick={() => setPostType((p) => (p === 'event' ? 'discussion' : 'event'))}
                >
                  <FiCalendar size={16} /> {postType === 'event' ? 'Event ✓' : 'Event'}
                </button>
              </div>
              <button
                className="btn-post"
                onClick={handlePost}
                disabled={isPosting || (!newPostContent.trim() && !selectedImage)}
              >
                {isPosting ? 'Posting...' : 'Post'}
              </button>
            </div>
          </div>

          {/* Posts */}
          <div key={activeTab} className="tab-fade-in" style={{ display: 'flex', flexDirection: 'column', gap: '20px' }}>
            {posts.length === 0 ? (
              <div className="comm-card" style={{ textAlign: 'center', color: 'var(--gray-500)', padding: 36 }}>
                No community posts found. Be the first to share something!
              </div>
            ) : (
              posts.map((post) => (
                <div key={post._id} className="comm-card post-card">
                  <div className="post-header">
                    <img
                      src={post.author?.avatar_url || '/default-avatar.png'}
                      alt={post.author?.display_name}
                      className="comm-avatar"
                      style={{ cursor: 'pointer' }}
                      onClick={() => post.author?._id && navigate(`/user/${post.author._id}`)}
                    />
                    <div className="post-author-info">
                      <div
                        className="post-author-name"
                        style={{ cursor: 'pointer' }}
                        onClick={() => post.author?._id && navigate(`/user/${post.author._id}`)}
                      >
                        {post.author?.display_name}
                      </div>
                      <div className="post-time">
                        {post.time_display} {post.edited ? '· (edited)' : ''}
                      </div>
                    </div>

                    <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                      <span
                        className={`post-badge ${
                          post.post_type === 'discussion' ? 'badge-blue' : 'badge-orange'
                        }`}
                      >
                        {(post.post_type || 'discussion').toUpperCase()}
                      </span>
                      {post.is_owner && (
                        <>
                          <button
                            onClick={() => {
                              setEditingPostId(post._id);
                              setEditingContent(post.content);
                            }}
                            title="Edit post"
                            aria-label="Edit post"
                            style={{ color: 'var(--gray-500)', padding: 4 }}
                          >
                            <FiEdit2 size={15} />
                          </button>
                          <button
                            onClick={() => setDeletePostId(post._id)}
                            title="Delete post"
                            aria-label="Delete post"
                            style={{ color: 'var(--red)', padding: 4 }}
                          >
                            <FiTrash2 size={15} />
                          </button>
                        </>
                      )}
                    </div>
                  </div>

                  <div className="post-body">
                    {editingPostId === post._id ? (
                      <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                        <textarea
                          rows={3}
                          value={editingContent}
                          onChange={(e) => setEditingContent(e.target.value)}
                          style={{
                            width: '100%',
                            padding: 10,
                            border: '1px solid var(--primary)',
                            borderRadius: 'var(--radius-md)',
                          }}
                        />
                        <div style={{ display: 'flex', gap: 8, justifyContent: 'flex-end' }}>
                          <button className="btn btn-outline btn-sm" onClick={() => setEditingPostId(null)}>
                            Cancel
                          </button>
                          <button className="btn btn-primary btn-sm" onClick={() => handleSaveEdit(post._id)}>
                            Save
                          </button>
                        </div>
                      </div>
                    ) : (
                      <p>{post.content}</p>
                    )}
                    {post.image_url && (
                      <img src={post.image_url} alt="Post" className="post-image" />
                    )}
                  </div>

                  <div className="post-footer">
                    <button
                      className="post-action-btn"
                      style={{ color: post.is_liked ? 'var(--primary)' : undefined, fontWeight: post.is_liked ? 600 : undefined }}
                      onClick={() => handleToggleLike(post._id)}
                    >
                      <FiHeart size={16} /> {post.likes_count || 0} Likes
                    </button>
                    <button
                      className="post-action-btn"
                      onClick={() => toggleCommentsSection(post._id)}
                    >
                      <FiMessageCircle size={16} /> {post.comments_count || 0} Comments
                    </button>
                    <button className="post-action-btn" onClick={() => handleShare(post)}>
                      <FiShare2 size={16} /> Share
                    </button>
                  </div>

                  {openComments[post._id] && (
                    <div style={{ marginTop: 14, paddingTop: 14, borderTop: '1px solid var(--gray-100)' }}>
                      <div style={{ display: 'flex', flexDirection: 'column', gap: 10, marginBottom: 12 }}>
                        {(commentsByPost[post._id] || []).length === 0 ? (
                          <div style={{ fontSize: '0.85rem', color: 'var(--gray-400)' }}>No comments yet.</div>
                        ) : (
                          (commentsByPost[post._id] || []).map((c) => (
                            <div
                              key={c._id}
                              style={{
                                display: 'flex',
                                alignItems: 'flex-start',
                                gap: 10,
                                background: 'var(--gray-50)',
                                padding: '8px 12px',
                                borderRadius: 'var(--radius-md)',
                              }}
                            >
                              <img
                                src={c.author?.avatar_url || '/default-avatar.png'}
                                alt={c.author?.display_name}
                                style={{ width: 28, height: 28, borderRadius: '50%', objectFit: 'cover' }}
                              />
                              <div style={{ flex: 1 }}>
                                <div style={{ fontSize: '0.82rem', fontWeight: 600, color: 'var(--gray-900)' }}>
                                  {c.author?.display_name}
                                </div>
                                <div style={{ fontSize: '0.88rem', color: 'var(--gray-700)' }}>{c.content}</div>
                              </div>
                              {c.is_owner && (
                                <button
                                  onClick={() => handleDeleteComment(post._id, c._id)}
                                  aria-label="Delete comment"
                                  style={{ color: 'var(--gray-400)', padding: 2 }}
                                >
                                  <FiTrash2 size={13} />
                                </button>
                              )}
                            </div>
                          ))
                        )}
                      </div>

                      <div style={{ display: 'flex', gap: 8 }}>
                        <input
                          type="text"
                          placeholder="Write a comment..."
                          value={commentInputs[post._id] || ''}
                          onChange={(e) =>
                            setCommentInputs((prev) => ({ ...prev, [post._id]: e.target.value }))
                          }
                          onKeyDown={(e) => {
                            if (e.key === 'Enter') handleAddComment(post._id);
                          }}
                          style={{
                            flex: 1,
                            padding: '8px 12px',
                            background: 'var(--gray-100)',
                            borderRadius: 'var(--radius-full)',
                            fontSize: '0.88rem',
                          }}
                        />
                        <button
                          className="btn btn-primary btn-sm"
                          onClick={() => handleAddComment(post._id)}
                          aria-label="Submit comment"
                        >
                          <FiSend size={14} />
                        </button>
                      </div>
                    </div>
                  )}
                </div>
              ))
            )}
          </div>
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
                  <button
                    className={`btn btn-sm ${event.is_attending ? 'btn-primary' : 'btn-outline'}`}
                    onClick={() => handleEventRsvp(event._id)}
                  >
                    {event.is_attending ? <><FiCheck size={12} /> Going</> : 'RSVP'}
                  </button>
                </div>
              ))}
            </div>

            <button className="btn-outline-full" onClick={() => setShowCalendarModal(true)}>
              View Calendar
            </button>
          </div>

          {/* Top Contributors */}
          <div className="comm-card widget-card">
            <h3 className="widget-title">💎 Top Contributors</h3>
            <div className="contributor-list">
              {contributors.map((contributor) => (
                <div
                  key={contributor._id}
                  className="contributor-item"
                  style={{ cursor: 'pointer' }}
                  onClick={() => contributor.user_id && navigate(`/user/${contributor.user_id}`)}
                >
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

      {/* Delete Post Confirmation */}
      <ConfirmModal
        isOpen={Boolean(deletePostId)}
        title="Delete Post"
        message="Are you sure you want to delete this community post?"
        confirmLabel="Delete"
        onConfirm={handleConfirmDeletePost}
        onCancel={() => setDeletePostId(null)}
      />

      {/* Events Calendar Modal */}
      {showCalendarModal && (
        <div className="ls-modal-overlay" onClick={() => setShowCalendarModal(false)}>
          <div className="ls-modal" onClick={(e) => e.stopPropagation()}>
            <div className="ls-modal-header">
              <h3>Community Events Calendar</h3>
              <button className="ls-modal-close" onClick={() => setShowCalendarModal(false)}>
                <FiX />
              </button>
            </div>
            <div className="ls-modal-body">
              {events.length === 0 ? (
                <p style={{ color: 'var(--gray-500)' }}>No upcoming events scheduled.</p>
              ) : (
                events.map((event) => (
                  <div
                    key={event._id}
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'space-between',
                      gap: 12,
                      padding: 12,
                      border: '1px solid var(--gray-200)',
                      borderRadius: 'var(--radius-md)',
                    }}
                  >
                    <div>
                      <div style={{ fontWeight: 700 }}>{event.name}</div>
                      <div style={{ fontSize: '0.85rem', color: 'var(--gray-500)' }}>
                        {event.month} {event.day} · {event.time} · {event.location}
                      </div>
                      <div style={{ fontSize: '0.78rem', color: 'var(--primary)', marginTop: 2 }}>
                        {event.attendees_count || 0} attending
                      </div>
                    </div>
                    <button
                      className={`btn btn-sm ${event.is_attending ? 'btn-primary' : 'btn-outline'}`}
                      onClick={() => handleEventRsvp(event._id)}
                    >
                      {event.is_attending ? 'Going ✓' : 'RSVP'}
                    </button>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
