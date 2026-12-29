import { useState, useEffect, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  FiSearch, FiPaperclip, FiSend, FiVideo, FiPhone, FiMoreVertical, FiClock, FiMonitor,
  FiArrowLeft, FiInfo, FiX
} from 'react-icons/fi';
import { getConversations, getMessages, sendMessage } from '../services/api';
import './MessagesPage.css';

export default function MessagesPage() {
  const navigate = useNavigate();
  const [conversations, setConversations] = useState([]);
  const [activeConv, setActiveConv] = useState(null);
  const [messages, setMessages] = useState([]);
  const [newMsg, setNewMsg] = useState('');
  const [searchTerm, setSearchTerm] = useState('');
  const [chatOpen, setChatOpen] = useState(false);
  const [detailsOpen, setDetailsOpen] = useState(false);
  const messagesEndRef = useRef(null);

  useEffect(() => {
    loadConversations();
  }, []);

  useEffect(() => {
    if (activeConv) {
      loadMessages(activeConv._id);
    }
  }, [activeConv]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'auto' });
  }, [messages]);

  async function loadConversations() {
    try {
      const res = await getConversations();
      setConversations(res.data);
      if (res.data.length > 0) {
        setActiveConv(res.data[0]);
      }
    } catch (err) {
      console.error('Failed to load conversations:', err);
    }
  }

  async function loadMessages(convId) {
    try {
      const res = await getMessages(convId);
      setMessages(res.data);
    } catch (err) {
      console.error('Failed to load messages:', err);
    }
  }

  async function handleSend() {
    if (!newMsg.trim() || !activeConv) return;
    try {
      await sendMessage(activeConv._id, { content: newMsg });
      setNewMsg('');
      loadMessages(activeConv._id);
    } catch (err) {
      console.error('Failed to send message:', err);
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

  // Filter conversations
  const filteredConvs = conversations.filter((c) =>
    c.other_user?.display_name?.toLowerCase().includes(searchTerm.toLowerCase())
  );

  // Group messages by date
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
          {filteredConvs.map((conv) => (
            <div
              key={conv._id}
              className={`conv-item ${activeConv?._id === conv._id ? 'active' : ''}`}
              onClick={() => selectConversation(conv)}
            >
              <img
                src={conv.other_user?.avatar_url || '/default-avatar.png'}
                alt={conv.other_user?.display_name}
                className="conv-item-avatar"
                style={{cursor: 'pointer'}}
                onClick={(e) => { e.stopPropagation(); if(conv.other_user?._id) navigate(`/user/${conv.other_user._id}`); }}
              />
              <div className="conv-item-content">
                <div className="conv-item-top">
                  <span 
                    className="conv-item-name"
                    style={{cursor: 'pointer'}}
                    onClick={(e) => { e.stopPropagation(); if(conv.other_user?._id) navigate(`/user/${conv.other_user._id}`); }}
                  >
                    {conv.other_user?.display_name}
                  </span>
                  <span className="conv-item-time">{conv.last_message_time_display}</span>
                </div>
                <div className="conv-item-preview">{conv.last_message}</div>
              </div>
              {conv.unread_count > 0 && <div className="conv-item-unread" />}
            </div>
          ))}
        </div>
      </div>

      {/* Chat Area */}
      {activeConv && (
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
              style={{cursor: 'pointer'}}
              onClick={() => { if(activeConv.other_user?._id) navigate(`/user/${activeConv.other_user._id}`); }}
            />
            <div className="chat-header-info">
              <div 
                className="chat-header-name"
                style={{cursor: 'pointer'}}
                onClick={() => { if(activeConv.other_user?._id) navigate(`/user/${activeConv.other_user._id}`); }}
              >
                {activeConv.other_user?.display_name}
              </div>
              <div className="chat-header-sub">{activeConv.exchange_summary || ''}</div>
            </div>
            <div className="chat-header-actions">
              <button aria-label="Video call"><FiVideo /></button>
              <button aria-label="Voice call"><FiPhone /></button>
              {activeConv?.exchange && (
                <button
                  className="chat-details-btn"
                  onClick={() => setDetailsOpen(true)}
                  aria-label="Exchange details"
                >
                  <FiInfo />
                </button>
              )}
              <button aria-label="More options"><FiMoreVertical /></button>
            </div>
          </div>

          <div className="chat-messages">
            {grouped.map((item, i) =>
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
            )}
            <div ref={messagesEndRef} />
          </div>

          <div className="chat-input-area">
            <button className="chat-input-attach">
              <FiPaperclip />
            </button>
            <input
              type="text"
              placeholder="Type a message..."
              value={newMsg}
              onChange={(e) => setNewMsg(e.target.value)}
              onKeyPress={handleKeyPress}
            />
            <button className="chat-send-btn" onClick={handleSend}>
              <FiSend />
            </button>
          </div>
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

          {/* Current Agreement */}
          <div className="exchange-panel-section">
            <div className="exchange-panel-section-title">Current Agreement</div>
            <div className="agreement-card">
              <p>
                <span className="offer-name">{activeConv.exchange.offering_user_name} offers: {activeConv.exchange.offering_skill}</span>
              </p>
              <p style={{ fontSize: '0.78rem', color: '#6b7280' }}>↕ In exchange for</p>
              <p>
                <span className="your-offer">You offer: {activeConv.exchange.receiving_skill}</span>
              </p>
              <div className="agreement-value">
                <FiClock size={13} />
                Swap Value Estimate: ~{activeConv.exchange.estimated_value}
              </div>
            </div>
          </div>

          {/* Appointments */}
          {activeConv.exchange.appointments?.length > 0 && (
            <div className="exchange-panel-section">
              <div className="exchange-panel-section-title">
                Scheduled Appointments
                <button style={{ color: 'var(--primary)', fontSize: '1.2rem' }}>+</button>
              </div>
              {activeConv.exchange.appointments.map((apt, i) => (
                <div key={i} className="appointment-card" style={{ marginBottom: 8 }}>
                  <div className="appointment-date">{apt.date}</div>
                  <div className="appointment-time">
                    <FiClock size={12} />
                    {apt.time}
                  </div>
                  <div className="appointment-type">
                    <FiMonitor size={12} style={{ marginRight: 4 }} />
                    {apt.type}
                  </div>
                  <div className="appointment-actions">
                    <button className="btn btn-outline btn-sm">Reschedule</button>
                    <button className="btn btn-primary btn-sm">Join Call</button>
                  </div>
                </div>
              ))}
            </div>
          )}

          {/* Shared Files */}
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
    </div>
  );
}
