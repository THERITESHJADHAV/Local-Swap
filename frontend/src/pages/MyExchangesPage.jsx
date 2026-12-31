import { useState, useEffect, useRef, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  FiPaperclip, FiSend, FiVideo, FiPhone, FiMoreHorizontal,
  FiClock, FiArrowLeft, FiInfo, FiX, FiCheck, FiStar, FiCalendar
} from 'react-icons/fi';
import {
  getExchanges,
  getMessages,
  sendMessage,
  updateExchange,
  submitExchangeReview,
  uploadCommunityImage,
} from '../services/api';
import { useToast } from '../context/ToastContext';
import ConfirmModal from '../components/ConfirmModal';
import '../components/Modal.css';
import './MyExchangesPage.css';

const STATUS_TABS = ['All', 'Pending', 'In progress', 'Scheduled', 'Completed'];

export default function MyExchangesPage() {
  const navigate = useNavigate();
  const toast = useToast();

  const [exchanges, setExchanges] = useState([]);
  const [activeTab, setActiveTab] = useState('All');
  const [activeExchange, setActiveExchange] = useState(null);
  const [messages, setMessages] = useState([]);
  const [newMsg, setNewMsg] = useState('');
  const [sending, setSending] = useState(false);
  const [actionLoading, setActionLoading] = useState(false);
  const [chatOpen, setChatOpen] = useState(false);
  const [detailsOpen, setDetailsOpen] = useState(false);

  // Modals
  const [confirmCancel, setConfirmCancel] = useState(false);
  const [showScheduleModal, setShowScheduleModal] = useState(false);
  const [scheduleForm, setScheduleForm] = useState({ date: '', time: '', description: '' });
  const [showReviewModal, setShowReviewModal] = useState(false);
  const [reviewForm, setReviewForm] = useState({ rating: 5, comment: '' });
  const [showMapModal, setShowMapModal] = useState(false);

  const messagesEndRef = useRef(null);
  const fileInputRef = useRef(null);

  const loadExchanges = useCallback(async () => {
    try {
      const params =
        activeTab !== 'All'
          ? { status: activeTab.toLowerCase().replace(' ', '_') }
          : {};
      const res = await getExchanges(params);
      setExchanges(res.data);
      setActiveExchange((prev) => {
        if (!res.data.length) return null;
        if (prev) {
          const updated = res.data.find((e) => e._id === prev._id);
          if (updated) return updated;
        }
        return res.data[0];
      });
    } catch (err) {
      console.error('Failed to load exchanges:', err);
      toast.error('Failed to load exchanges.');
    }
  }, [activeTab]);

  useEffect(() => {
    loadExchanges();
    const handleRefresh = () => loadExchanges();
    window.addEventListener('localswap:refresh-exchanges', handleRefresh);
    return () => window.removeEventListener('localswap:refresh-exchanges', handleRefresh);
  }, [loadExchanges]);

  const prevMsgCountRef = useRef(0);

  const loadMessages = useCallback(async (convId) => {
    if (!convId) {
      setMessages([]);
      return;
    }
    try {
      const res = await getMessages(convId);
      setMessages(res.data);
    } catch (err) {
      console.error('Failed to load messages:', err);
    }
  }, []);

  useEffect(() => {
    const convId = activeExchange?.conversation_id;
    prevMsgCountRef.current = 0;
    if (!convId) {
      setMessages([]);
      return;
    }
    let active = true;
    const fetchMsgs = async () => {
      try {
        const res = await getMessages(convId);
        if (active) setMessages(res.data);
      } catch (err) {
        console.error('Failed to load messages:', err);
      }
    };
    fetchMsgs();
    const timer = setInterval(fetchMsgs, 6000);
    return () => {
      active = false;
      clearInterval(timer);
    };
  }, [activeExchange?.conversation_id]);

  useEffect(() => {
    if (messages.length > prevMsgCountRef.current) {
      messagesEndRef.current?.scrollIntoView({ behavior: 'auto' });
    }
    prevMsgCountRef.current = messages.length;
  }, [messages]);

  async function handleSend() {
    if (!newMsg.trim() || !activeExchange?.conversation_id || sending) return;
    setSending(true);
    try {
      await sendMessage(activeExchange.conversation_id, { content: newMsg.trim() });
      setNewMsg('');
      await loadMessages(activeExchange.conversation_id);
    } catch (err) {
      toast.error(err.response?.data?.error || 'Failed to send message.');
    } finally {
      setSending(false);
    }
  }

  async function handleAttachment(e) {
    const file = e.target.files?.[0];
    if (!file || !activeExchange?.conversation_id) return;
    try {
      const up = await uploadCommunityImage(file);
      await sendMessage(activeExchange.conversation_id, {
        content: `Shared file: ${file.name}`,
        attachment_url: up.data.image_url,
        attachment_name: file.name,
      });
      toast.success('File shared in chat');
      loadMessages(activeExchange.conversation_id);
    } catch {
      toast.error('Failed to upload attachment.');
    } finally {
      e.target.value = '';
    }
  }

  function handleKeyPress(e) {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  }

  async function handleLifecycleAction(action, extra = {}) {
    if (!activeExchange || actionLoading) return;
    setActionLoading(true);
    try {
      const res = await updateExchange(activeExchange._id, { action, ...extra });
      setActiveExchange(res.data);
      setExchanges((prev) => prev.map((ex) => (ex._id === res.data._id ? res.data : ex)));

      const labels = {
        accept: 'Exchange request accepted!',
        reject: 'Exchange request declined.',
        cancel: 'Exchange cancelled.',
        complete: 'Exchange marked as completed!',
        schedule: 'Session scheduled!',
        confirm_appointment: 'Attendance confirmed!',
      };
      toast.success(labels[action] || 'Exchange updated!');
      loadExchanges();
    } catch (err) {
      toast.error(err.response?.data?.error || 'Could not update exchange.');
    } finally {
      setActionLoading(false);
      setConfirmCancel(false);
    }
  }

  async function handleScheduleSubmit(e) {
    e.preventDefault();
    if (!scheduleForm.date || !scheduleForm.time) {
      toast.error('Please enter both date and time.');
      return;
    }
    await handleLifecycleAction('schedule', scheduleForm);
    setShowScheduleModal(false);
    setScheduleForm({ date: '', time: '', description: '' });
  }

  async function handleReviewSubmit(e) {
    e.preventDefault();
    if (!activeExchange) return;
    setActionLoading(true);
    try {
      await submitExchangeReview(activeExchange._id, reviewForm);
      toast.success('Review submitted! Thank you.');
      setShowReviewModal(false);
      setReviewForm({ rating: 5, comment: '' });
      loadExchanges();
    } catch (err) {
      toast.error(err.response?.data?.error || 'Failed to submit review.');
    } finally {
      setActionLoading(false);
    }
  }

  function groupMessagesByDate(msgs) {
    const groups = [];
    let lastDate = '';
    msgs.forEach((msg) => {
      const date = new Date(msg.timestamp).toLocaleDateString('en-US', {
        weekday: 'long',
        month: 'long',
        day: 'numeric',
      });
      if (date !== lastDate) {
        groups.push({ type: 'date', label: date });
        lastDate = date;
      }
      groups.push({ type: 'message', data: msg });
    });
    return groups;
  }

  const grouped = groupMessagesByDate(messages);
  const activeCount = exchanges.filter((e) => ['in_progress', 'scheduled', 'pending'].includes(e.status)).length;

  return (
    <div className={`exchanges-page ${chatOpen ? 'chat-open' : ''}`}>
      {/* Left Panel - Exchange List */}
      <div className="exchange-list-panel">
        <div className="exchange-list-header">
          <div className="exchange-list-header-top">
            <h2>My Exchanges</h2>
            <span className="active-count">Active · {activeCount}</span>
          </div>
          <p className="exchange-list-desc">
            Track every barter from first message to completion.
          </p>
        </div>

        <div className="exchange-tabs">
          {STATUS_TABS.map((tab) => (
            <button
              key={tab}
              className={`exchange-tab ${activeTab === tab ? 'active' : ''}`}
              onClick={() => setActiveTab(tab)}
            >
              {tab}
            </button>
          ))}
        </div>

        <div key={activeTab} className="exchange-items tab-fade-in">
          {exchanges.length === 0 ? (
            <div style={{ padding: '24px 16px', textAlign: 'center', color: 'var(--gray-500)', fontSize: '0.9rem' }}>
              No exchanges in this view yet.
            </div>
          ) : (
            exchanges.map((ex) => (
              <div
                key={ex._id}
                className={`exchange-item ${activeExchange?._id === ex._id ? 'active' : ''}`}
                onClick={() => {
                  setActiveExchange(ex);
                  setChatOpen(true);
                }}
              >
                <div className="exchange-item-top">
                  <img
                    src={ex.other_user?.avatar_url || '/default-avatar.png'}
                    alt={ex.other_user?.display_name}
                    className="exchange-item-avatar"
                    style={{ cursor: 'pointer' }}
                    onClick={(e) => {
                      e.stopPropagation();
                      if (ex.other_user?._id) navigate(`/user/${ex.other_user._id}`);
                    }}
                  />
                  <span
                    className="exchange-item-name"
                    style={{ cursor: 'pointer' }}
                    onClick={(e) => {
                      e.stopPropagation();
                      if (ex.other_user?._id) navigate(`/user/${ex.other_user._id}`);
                    }}
                  >
                    {ex.other_user?.display_name || 'Member'}
                  </span>
                  <span className="exchange-item-time">{ex.time_display}</span>
                </div>
                <div className="exchange-item-skills">
                  {ex.offering_skill}
                  <span className="skill-arrow">⇄</span>
                  {ex.receiving_skill}
                </div>
                <div className={`exchange-item-status ${ex.status_class || ''}`}>
                  {ex.status === 'pending' && (ex.is_incoming ? 'Incoming request · ' : 'Sent · ')}
                  {ex.status_label || ex.status_display || ex.status}
                </div>
              </div>
            ))
          )}
        </div>
      </div>

      {/* Center - Chat */}
      {activeExchange ? (
        <div className="exchange-chat">
          <div className="exchange-chat-header">
            <button
              className="chat-back-btn"
              onClick={() => setChatOpen(false)}
              aria-label="Back to exchanges"
            >
              <FiArrowLeft />
            </button>
            <img
              src={activeExchange.other_user?.avatar_url || '/default-avatar.png'}
              alt={activeExchange.other_user?.display_name}
              className="exchange-chat-header-avatar"
              style={{ cursor: 'pointer' }}
              onClick={() => {
                if (activeExchange.other_user?._id) navigate(`/user/${activeExchange.other_user._id}`);
              }}
            />
            <div className="exchange-chat-header-info">
              <div
                className="exchange-chat-header-name"
                style={{ cursor: 'pointer' }}
                onClick={() => {
                  if (activeExchange.other_user?._id) navigate(`/user/${activeExchange.other_user._id}`);
                }}
              >
                {activeExchange.other_user?.display_name}
              </div>
              <div className="exchange-chat-header-sub">
                Trading {activeExchange.offering_skill} for {activeExchange.receiving_skill}
              </div>
            </div>
            <div className="exchange-chat-header-actions">
              <button
                aria-label="Video call"
                title="Start video session"
                onClick={() => toast.info(`Video session link ready for ${activeExchange.other_user?.display_name}`)}
              >
                <FiVideo />
              </button>
              <button
                aria-label="Voice call"
                title="Start voice call"
                onClick={() => toast.info(`Calling ${activeExchange.other_user?.display_name}...`)}
              >
                <FiPhone />
              </button>
              <button
                className="chat-details-btn"
                onClick={() => setDetailsOpen(true)}
                aria-label="Agreement details"
              >
                <FiInfo />
              </button>
              <button
                aria-label="Open in Messages"
                title="Open in Messages"
                onClick={() => {
                  if (activeExchange.conversation_id) {
                    navigate(`/messages?conv=${activeExchange.conversation_id}`);
                  }
                }}
              >
                <FiMoreHorizontal />
              </button>
            </div>
          </div>

          <div className="chat-messages">
            {grouped.length === 0 ? (
              <div style={{ textAlign: 'center', color: 'var(--gray-400)', margin: 'auto' }}>
                No messages yet. Say hello to coordinate your swap!
              </div>
            ) : (
              grouped.map((item, i) =>
                item.type === 'date' ? (
                  <div key={`date-${i}`} className="chat-date-divider">
                    {item.label}
                  </div>
                ) : (
                  <div
                    key={item.data._id}
                    className={`chat-bubble-wrap ${item.data.is_mine ? 'sent' : 'received'}`}
                  >
                    <div className={`chat-bubble ${item.data.is_mine ? 'sent' : 'received'}`}>
                      {item.data.content}
                      {item.data.attachment_url && (
                        <div style={{ marginTop: 6 }}>
                          <a
                            href={item.data.attachment_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            style={{ textDecoration: 'underline', color: 'inherit' }}
                          >
                            📎 {item.data.attachment_name || 'View attachment'}
                          </a>
                        </div>
                      )}
                    </div>
                    <span className="chat-bubble-time">
                      {new Date(item.data.timestamp).toLocaleTimeString('en-US', {
                        hour: 'numeric',
                        minute: '2-digit',
                        hour12: true,
                      })}
                    </span>
                  </div>
                )
              )
            )}
            <div ref={messagesEndRef} />
          </div>

          <div className="chat-input-area">
            <input
              type="file"
              ref={fileInputRef}
              style={{ display: 'none' }}
              onChange={handleAttachment}
            />
            <button
              className="chat-input-attach"
              onClick={() => fileInputRef.current?.click()}
              aria-label="Attach file"
            >
              <FiPaperclip />
            </button>
            <input
              type="text"
              placeholder="Type a message to coordinate your exchange..."
              value={newMsg}
              onChange={(e) => setNewMsg(e.target.value)}
              onKeyPress={handleKeyPress}
            />
            <button
              className="chat-send-btn"
              onClick={handleSend}
              disabled={sending || !newMsg.trim()}
              aria-label="Send message"
            >
              <FiSend />
            </button>
          </div>
        </div>
      ) : (
        <div className="exchange-chat" style={{ alignItems: 'center', justifyContent: 'center', color: 'var(--gray-500)', padding: 24 }}>
          Select an exchange or propose a new swap from Explore.
        </div>
      )}

      {/* Right - Agreement Panel */}
      {activeExchange && (
        <>
          {detailsOpen && (
            <div
              className="panel-backdrop"
              onClick={() => setDetailsOpen(false)}
              aria-hidden="true"
            />
          )}
          <div className={`agreement-panel ${detailsOpen ? 'open' : ''}`}>
            <div className="panel-header-mobile">
              <div className="agreement-panel-title" style={{ marginBottom: 0 }}>Current Agreement</div>
              <button
                className="panel-close-btn"
                onClick={() => setDetailsOpen(false)}
                aria-label="Close agreement details"
              >
                <FiX />
              </button>
            </div>
            <div className="agreement-panel-title desktop-only-title">Current Agreement</div>
            <div className="agreement-main-title">
              {activeExchange.offering_skill}
              <span className="agreement-skill-arrow">⇄</span>
              {activeExchange.receiving_skill}
            </div>

            {activeExchange.status && (
              <div style={{ marginBottom: 12 }}>
                <span className={`status-badge ${activeExchange.status.replace('_', '-')}`}>
                  {activeExchange.status_display || activeExchange.status.replace('_', ' ')}
                </span>
              </div>
            )}

            <div className="agreement-details">
              <p>{activeExchange.offering_user_name} offers: {activeExchange.offering_skill}</p>
              <p>In exchange for: {activeExchange.receiving_skill}</p>
              <div className="agreement-value-row">
                Estimated value:
                <span className="value-box green">🟢 {activeExchange.estimated_value}</span>
              </div>
              <p>Skill level: {activeExchange.skill_level}</p>
            </div>

            {/* Lifecycle Action Buttons */}
            <div style={{ display: 'flex', flexDirection: 'column', gap: 8, marginTop: 16 }}>
              {activeExchange.status === 'pending' && activeExchange.is_incoming && (
                <div style={{ display: 'flex', gap: 8 }}>
                  <button
                    className="btn btn-primary btn-sm"
                    style={{ flex: 1 }}
                    disabled={actionLoading}
                    onClick={() => handleLifecycleAction('accept')}
                  >
                    <FiCheck /> Accept
                  </button>
                  <button
                    className="btn btn-outline btn-sm"
                    style={{ flex: 1 }}
                    disabled={actionLoading}
                    onClick={() => handleLifecycleAction('reject')}
                  >
                    Decline
                  </button>
                </div>
              )}

              {['in_progress', 'scheduled'].includes(activeExchange.status) && (
                <>
                  <button
                    className="btn btn-outline btn-sm"
                    onClick={() => setShowScheduleModal(true)}
                  >
                    <FiCalendar /> Schedule Session
                  </button>
                  <button
                    className="btn btn-primary btn-sm"
                    disabled={actionLoading}
                    onClick={() => handleLifecycleAction('complete')}
                  >
                    <FiCheck /> Mark Completed
                  </button>
                </>
              )}

              {['pending', 'in_progress', 'scheduled'].includes(activeExchange.status) && (
                <button
                  className="btn btn-outline btn-sm"
                  style={{ color: 'var(--red)', borderColor: 'var(--red-light)' }}
                  disabled={actionLoading}
                  onClick={() => setConfirmCancel(true)}
                >
                  Cancel Exchange
                </button>
              )}

              {activeExchange.status === 'completed' && (
                <button
                  className="btn btn-primary btn-sm"
                  onClick={() => setShowReviewModal(true)}
                >
                  <FiStar /> Leave Review
                </button>
              )}
            </div>

            {/* Appointments */}
            {activeExchange.appointments?.length > 0 && (
              <div className="exchange-panel-section" style={{ marginTop: 20 }}>
                <div className="agreement-panel-title">Scheduled Appointments</div>
                {activeExchange.appointments.map((apt, i) => (
                  <div key={i} className="appointment-card" style={{ marginBottom: 8 }}>
                    <div className="appointment-date">{apt.date}</div>
                    <div className="appointment-time">
                      <FiClock size={12} />
                      {apt.time}
                    </div>
                    <div className="appointment-type">{apt.description}</div>
                    <div className="appointment-actions">
                      <button
                        className="btn btn-outline btn-sm"
                        onClick={() => setShowScheduleModal(true)}
                      >
                        Reschedule
                      </button>
                      <button
                        className="btn btn-primary btn-sm btn-confirm"
                        disabled={actionLoading}
                        onClick={() => handleLifecycleAction('confirm_appointment', { appointment_index: i })}
                      >
                        Confirm
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}

            {/* Show location */}
            <div className="show-location">
              <div className="show-location-title">Meetup Location</div>
              <button className="btn-map" onClick={() => setShowMapModal(true)}>
                Show on map
              </button>
            </div>
          </div>
        </>
      )}

      {/* Cancel Confirmation */}
      <ConfirmModal
        isOpen={confirmCancel}
        title="Cancel Exchange"
        message="Are you sure you want to cancel this skill exchange? This cannot be undone."
        confirmLabel="Yes, Cancel Exchange"
        loading={actionLoading}
        onConfirm={() => handleLifecycleAction('cancel')}
        onCancel={() => setConfirmCancel(false)}
      />

      {/* Schedule Modal */}
      {showScheduleModal && (
        <div className="ls-modal-overlay" onClick={() => setShowScheduleModal(false)}>
          <div className="ls-modal" onClick={(e) => e.stopPropagation()}>
            <div className="ls-modal-header">
              <h3>Schedule Session</h3>
              <button className="ls-modal-close" onClick={() => setShowScheduleModal(false)}>
                <FiX />
              </button>
            </div>
            <form onSubmit={handleScheduleSubmit}>
              <div className="ls-modal-body">
                <div className="ls-form-row">
                  <div className="ls-form-group">
                    <label>Date</label>
                    <input
                      type="date"
                      value={scheduleForm.date}
                      onChange={(e) => setScheduleForm((p) => ({ ...p, date: e.target.value }))}
                      required
                    />
                  </div>
                  <div className="ls-form-group">
                    <label>Time</label>
                    <input
                      type="time"
                      value={scheduleForm.time}
                      onChange={(e) => setScheduleForm((p) => ({ ...p, time: e.target.value }))}
                      required
                    />
                  </div>
                </div>
                <div className="ls-form-group">
                  <label>Session notes / location</label>
                  <input
                    type="text"
                    placeholder="e.g., Local library or Video call"
                    value={scheduleForm.description}
                    onChange={(e) => setScheduleForm((p) => ({ ...p, description: e.target.value }))}
                  />
                </div>
              </div>
              <div className="ls-modal-footer">
                <button type="button" className="btn btn-outline" onClick={() => setShowScheduleModal(false)}>
                  Cancel
                </button>
                <button type="submit" className="btn btn-primary" disabled={actionLoading}>
                  {actionLoading ? 'Saving...' : 'Save Session'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Review Modal */}
      {showReviewModal && (
        <div className="ls-modal-overlay" onClick={() => setShowReviewModal(false)}>
          <div className="ls-modal" onClick={(e) => e.stopPropagation()}>
            <div className="ls-modal-header">
              <h3>Rate & Review {activeExchange?.other_user?.display_name}</h3>
              <button className="ls-modal-close" onClick={() => setShowReviewModal(false)}>
                <FiX />
              </button>
            </div>
            <form onSubmit={handleReviewSubmit}>
              <div className="ls-modal-body">
                <div className="ls-form-group">
                  <label>Rating (1–5 stars)</label>
                  <select
                    value={reviewForm.rating}
                    onChange={(e) => setReviewForm((p) => ({ ...p, rating: Number(e.target.value) }))}
                  >
                    <option value={5}>★★★★★ (5 - Excellent)</option>
                    <option value={4}>★★★★☆ (4 - Great)</option>
                    <option value={3}>★★★☆☆ (3 - Good)</option>
                    <option value={2}>★★☆☆☆ (2 - Fair)</option>
                    <option value={1}>★☆☆☆☆ (1 - Poor)</option>
                  </select>
                </div>
                <div className="ls-form-group">
                  <label>Your review</label>
                  <textarea
                    rows={3}
                    placeholder="Share how the skill swap went..."
                    value={reviewForm.comment}
                    onChange={(e) => setReviewForm((p) => ({ ...p, comment: e.target.value }))}
                  />
                </div>
              </div>
              <div className="ls-modal-footer">
                <button type="button" className="btn btn-outline" onClick={() => setShowReviewModal(false)}>
                  Cancel
                </button>
                <button type="submit" className="btn btn-primary" disabled={actionLoading}>
                  {actionLoading ? 'Submitting...' : 'Submit Review'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Map / Location Modal */}
      {showMapModal && activeExchange && (
        <div className="ls-modal-overlay" onClick={() => setShowMapModal(false)}>
          <div className="ls-modal" onClick={(e) => e.stopPropagation()}>
            <div className="ls-modal-header">
              <h3>Meetup Area</h3>
              <button className="ls-modal-close" onClick={() => setShowMapModal(false)}>
                <FiX />
              </button>
            </div>
            <div className="ls-modal-body">
              <p style={{ color: 'var(--gray-700)' }}>
                <strong>Partner:</strong> {activeExchange.other_user?.display_name}
              </p>
              <p style={{ color: 'var(--gray-600)' }}>
                <strong>Area:</strong> {activeExchange.other_user?.location_name || 'Local Community Center'}
              </p>
              <a
                className="btn btn-primary"
                href={`https://www.openstreetmap.org/search?query=${encodeURIComponent(
                  activeExchange.other_user?.location_name || 'New York'
                )}`}
                target="_blank"
                rel="noopener noreferrer"
              >
                Open in OpenStreetMap
              </a>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
