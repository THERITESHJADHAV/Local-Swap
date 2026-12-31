import { useState, useEffect, useRef, useCallback } from 'react';
import { useNavigate, useLocation } from 'react-router-dom';
import {
  FiSearch, FiPaperclip, FiSend, FiVideo, FiPhone, FiMoreVertical, FiClock, FiMonitor,
  FiArrowLeft, FiInfo, FiX, FiTrash2
} from 'react-icons/fi';
import {
  getConversations,
  getMessages,
  sendMessage,
  deleteMessage,
  uploadCommunityImage,
} from '../services/api';
import { useToast } from '../context/ToastContext';
import ConfirmModal from '../components/ConfirmModal';
import './MessagesPage.css';

export default function MessagesPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const toast = useToast();

  const [conversations, setConversations] = useState([]);
  const [activeConv, setActiveConv] = useState(null);
  const [messages, setMessages] = useState([]);
  const [newMsg, setNewMsg] = useState('');
  const [sending, setSending] = useState(false);
  const [searchTerm, setSearchTerm] = useState('');
  const [chatOpen, setChatOpen] = useState(false);
  const [detailsOpen, setDetailsOpen] = useState(false);
  const [deleteTargetId, setDeleteTargetId] = useState(null);

  const messagesEndRef = useRef(null);
  const prevMsgCountRef = useRef(0);
  const fileInputRef = useRef(null);

  const loadConversations = useCallback(async () => {
    try {
      const res = await getConversations();
      setConversations(res.data);

      const convParam = new URLSearchParams(location.search).get('conv');
      const matchedParamConv = convParam ? res.data.find((c) => c._id === convParam) : null;
      if (matchedParamConv) {
        setChatOpen(true);
      }
      setActiveConv((prev) => {
        if (matchedParamConv) return matchedParamConv;
        if (prev) {
          const refreshed = res.data.find((c) => c._id === prev._id);
          if (refreshed) return refreshed;
        }
        return res.data[0] || null;
      });
    } catch (err) {
      console.error('Failed to load conversations:', err);
      toast.error('Failed to load conversations.');
    }
  }, [location.search]);

  useEffect(() => {
    loadConversations();
    const timer = setInterval(loadConversations, 8000);
    return () => clearInterval(timer);
  }, [loadConversations]);

  useEffect(() => {
    const convId = activeConv?._id;
    setDetailsOpen(false);
    prevMsgCountRef.current = 0;
    if (!convId) return;

    let active = true;
    const fetchConvMessages = async (notifyUnread = false) => {
      try {
        const res = await getMessages(convId);
        if (!active) return;
        setMessages(res.data);
        if (notifyUnread) {
          window.dispatchEvent(new CustomEvent('localswap:refresh-unread'));
        }
      } catch (err) {
        console.error('Failed to load messages:', err);
      }
    };

    fetchConvMessages(true);
    const timer = setInterval(() => fetchConvMessages(false), 5000);
    return () => {
      active = false;
      clearInterval(timer);
    };
  }, [activeConv?._id]);

  const loadMessages = useCallback(async (convId) => {
    if (!convId) return;
    try {
      const res = await getMessages(convId);
      setMessages(res.data);
    } catch (err) {
      console.error('Failed to load messages:', err);
    }
  }, []);

  useEffect(() => {
    if (messages.length > prevMsgCountRef.current) {
      messagesEndRef.current?.scrollIntoView({ behavior: 'auto' });
    }
    prevMsgCountRef.current = messages.length;
  }, [messages]);

  async function handleSend() {
    if (!newMsg.trim() || !activeConv || sending) return;
    setSending(true);
    try {
      await sendMessage(activeConv._id, { content: newMsg.trim() });
      setNewMsg('');
      await loadMessages(activeConv._id);
      loadConversations();
    } catch (err) {
      toast.error(err.response?.data?.error || 'Failed to send message.');
    } finally {
      setSending(false);
    }
  }

  async function handleAttachment(e) {
    const file = e.target.files?.[0];
    if (!file || !activeConv) return;
    try {
      const up = await uploadCommunityImage(file);
      await sendMessage(activeConv._id, {
        content: `Shared file: ${file.name}`,
        attachment_url: up.data.image_url,
        attachment_name: file.name,
      });
      toast.success('File sent');
      loadMessages(activeConv._id);
      loadConversations();
    } catch {
      toast.error('Failed to upload attachment.');
    } finally {
      e.target.value = '';
    }
  }

  async function handleDeleteMessage() {
    if (!deleteTargetId || !activeConv) return;
    try {
      await deleteMessage(activeConv._id, deleteTargetId);
      setMessages((prev) => prev.filter((m) => m._id !== deleteTargetId));
      toast.info('Message deleted');
    } catch (err) {
      toast.error(err.response?.data?.error || 'Could not delete message.');
    } finally {
      setDeleteTargetId(null);
    }
  }

  function handleKeyPress(e) {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  }

  function selectConversation(conv) {
    setActiveConv(conv);
    setChatOpen(true);
  }

  const filteredConvs = conversations.filter((c) =>
    (c.other_user?.display_name || '').toLowerCase().includes(searchTerm.toLowerCase()) ||
    (c.last_message || '').toLowerCase().includes(searchTerm.toLowerCase())
  );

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

  return (
    <div className={`messages-page ${chatOpen ? 'chat-open' : ''}`}>
      {/* Conversation List */}
      <div className="conv-list">
        <div className="conv-list-header">
          <h2>Messages</h2>
          <div className="conv-search">
            <FiSearch className="conv-search-icon" />
            <input
              type="text"
              placeholder="Search conversations..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
            />
          </div>
        </div>
        <div className="conv-items">
          {filteredConvs.length === 0 ? (
            <div style={{ padding: '24px 16px', textAlign: 'center', color: 'var(--gray-500)', fontSize: '0.88rem' }}>
              No conversations found.
            </div>
          ) : (
            filteredConvs.map((conv) => (
              <div
                key={conv._id}
                className={`conv-item ${activeConv?._id === conv._id ? 'active' : ''}`}
                onClick={() => selectConversation(conv)}
              >
                <img
                  src={conv.other_user?.avatar_url || '/default-avatar.png'}
                  alt={conv.other_user?.display_name}
                  className="conv-item-avatar"
                  style={{ cursor: 'pointer' }}
                  onClick={(e) => {
                    e.stopPropagation();
                    if (conv.other_user?._id) navigate(`/user/${conv.other_user._id}`);
                  }}
                />
                <div className="conv-item-content">
                  <div className="conv-item-top">
                    <span
                      className="conv-item-name"
                      style={{ cursor: 'pointer' }}
                      onClick={(e) => {
                        e.stopPropagation();
                        if (conv.other_user?._id) navigate(`/user/${conv.other_user._id}`);
                      }}
                    >
                      {conv.other_user?.display_name}
                    </span>
                    <span className="conv-item-time">{conv.last_message_time_display}</span>
                  </div>
                  <div className="conv-item-preview">{conv.last_message || 'Start chatting...'}</div>
                </div>
                {conv.unread_count > 0 && <div className="conv-item-unread" />}
              </div>
            ))
          )}
        </div>
      </div>

      {/* Chat Area */}
      {activeConv ? (
        <div className="chat-area">
          <div className="chat-header">
            <button
              className="chat-back-btn"
              onClick={() => setChatOpen(false)}
              aria-label="Back to conversations"
            >
              <FiArrowLeft />
            </button>
            <img
              src={activeConv.other_user?.avatar_url || '/default-avatar.png'}
              alt={activeConv.other_user?.display_name}
              className="chat-header-avatar"
              style={{ cursor: 'pointer' }}
              onClick={() => {
                if (activeConv.other_user?._id) navigate(`/user/${activeConv.other_user._id}`);
              }}
            />
            <div className="chat-header-info">
              <div
                className="chat-header-name"
                style={{ cursor: 'pointer' }}
                onClick={() => {
                  if (activeConv.other_user?._id) navigate(`/user/${activeConv.other_user._id}`);
                }}
              >
                {activeConv.other_user?.display_name}
              </div>
              <div className="chat-header-sub">{activeConv.exchange_summary || ''}</div>
            </div>
            <div className="chat-header-actions">
              <button
                aria-label="Video call"
                onClick={() => toast.info(`Video session link ready for ${activeConv.other_user?.display_name}`)}
              >
                <FiVideo />
              </button>
              <button
                aria-label="Voice call"
                onClick={() => toast.info(`Calling ${activeConv.other_user?.display_name}...`)}
              >
                <FiPhone />
              </button>
              {activeConv?.exchange && (
                <button
                  className="chat-details-btn"
                  onClick={() => setDetailsOpen(true)}
                  aria-label="Exchange details"
                >
                  <FiInfo />
                </button>
              )}
              <button
                aria-label="View profile"
                title="View profile"
                onClick={() => {
                  if (activeConv.other_user?._id) navigate(`/user/${activeConv.other_user._id}`);
                }}
              >
                <FiMoreVertical />
              </button>
            </div>
          </div>

          <div className="chat-messages">
            {grouped.length === 0 ? (
              <div style={{ textAlign: 'center', color: 'var(--gray-400)', margin: 'auto' }}>
                No messages yet. Send the first message!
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
                    <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                      <span className="chat-bubble-time">
                        {new Date(item.data.timestamp).toLocaleTimeString('en-US', {
                          hour: 'numeric',
                          minute: '2-digit',
                          hour12: true,
                        })}
                      </span>
                      {item.data.is_mine && (
                        <button
                          onClick={() => setDeleteTargetId(item.data._id)}
                          title="Delete message"
                          aria-label="Delete message"
                          style={{ color: 'var(--gray-400)', fontSize: '0.75rem', padding: '2px' }}
                        >
                          <FiTrash2 />
                        </button>
                      )}
                    </div>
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
              placeholder="Type a message..."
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
        <div className="chat-area" style={{ alignItems: 'center', justifyContent: 'center', color: 'var(--gray-500)', padding: 24 }}>
          Select a conversation or message someone from Explore.
        </div>
      )}

      {/* Exchange Details Panel */}
      {activeConv?.exchange && (
        <>
          {detailsOpen && (
            <div
              className="panel-backdrop"
              onClick={() => setDetailsOpen(false)}
              aria-hidden="true"
            />
          )}
          <div className={`exchange-panel ${detailsOpen ? 'open' : ''}`}>
            <div className="panel-header-mobile">
              <h3 className="exchange-panel-title" style={{ marginBottom: 0 }}>Exchange Details</h3>
              <button
                className="panel-close-btn"
                onClick={() => setDetailsOpen(false)}
                aria-label="Close exchange details"
              >
                <FiX />
              </button>
            </div>
            <h3 className="exchange-panel-title desktop-only-title">Exchange Details</h3>

            <div className="exchange-panel-section">
              <div className="exchange-panel-section-title">Current Agreement</div>
              <div className="agreement-card">
                <p>
                  <span className="offer-name">{activeConv.exchange.offering_user_name} offers:</span>{' '}
                  {activeConv.exchange.offering_skill}
                </p>
                <p>
                  <span className="your-offer">Your offer:</span> {activeConv.exchange.receiving_skill}
                </p>
                <div className="agreement-value">
                  <FiClock size={13} />
                  <span>Estimated value: {activeConv.exchange.estimated_value}</span>
                </div>
              </div>
            </div>

            {activeConv.exchange.appointments?.length > 0 && (
              <div className="exchange-panel-section">
                <div className="exchange-panel-section-title">Scheduled Appointments</div>
                {activeConv.exchange.appointments.map((apt, i) => (
                  <div key={i} className="appointment-card">
                    <div className="appointment-date">{apt.date}</div>
                    <div className="appointment-time">
                      <FiClock size={12} />
                      {apt.time}
                    </div>
                    <div className="appointment-type">
                      <FiMonitor size={12} style={{ marginRight: 4 }} />
                      {apt.description}
                    </div>
                    <div className="appointment-actions">
                      <button className="btn btn-outline btn-sm" onClick={() => navigate('/exchanges')}>
                        Manage in Exchanges
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}

            {activeConv.exchange.shared_files?.length > 0 && (
              <div className="exchange-panel-section">
                <div className="exchange-panel-section-title">Shared Files</div>
                {activeConv.exchange.shared_files.map((file, i) => (
                  <div key={i} className="shared-file">
                    <div className={`file-icon ${file.type}`}>
                      {file.type?.toUpperCase()}
                    </div>
                    <span className="shared-file-name">{file.name}</span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </>
      )}

      <ConfirmModal
        isOpen={Boolean(deleteTargetId)}
        title="Delete Message"
        message="Are you sure you want to delete this message?"
        confirmLabel="Delete"
        onConfirm={handleDeleteMessage}
        onCancel={() => setDeleteTargetId(null)}
      />
    </div>
  );
}
