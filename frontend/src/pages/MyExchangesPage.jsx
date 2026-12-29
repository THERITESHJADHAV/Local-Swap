import { useState, useEffect, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  FiSearch, FiPaperclip, FiSend, FiVideo, FiPhone, FiMoreHorizontal,
  FiClock, FiMapPin, FiArrowRight, FiArrowLeft, FiInfo, FiX
} from 'react-icons/fi';
import { getExchanges, getMessages, sendMessage } from '../services/api';
import './MyExchangesPage.css';

const STATUS_TABS = ['All', 'In progress', 'Scheduled', 'Completed'];

export default function MyExchangesPage() {
  const navigate = useNavigate();
  const [exchanges, setExchanges] = useState([]);
  const [activeTab, setActiveTab] = useState('In progress');
  const [activeExchange, setActiveExchange] = useState(null);
  const [messages, setMessages] = useState([]);
  const [newMsg, setNewMsg] = useState('');
  const [chatOpen, setChatOpen] = useState(false);
  const [detailsOpen, setDetailsOpen] = useState(false);
  const messagesEndRef = useRef(null);

  useEffect(() => {
    loadExchanges();
  }, [activeTab]);

  useEffect(() => {
    if (activeExchange?.conversation_id) {
      loadMessages(activeExchange.conversation_id);
    }
  }, [activeExchange]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'auto' });
  }, [messages]);

  async function loadExchanges() {
    try {
      const params = activeTab !== 'All' ? { status: activeTab.toLowerCase().replace(' ', '_') } : {};
      const res = await getExchanges(params);
      setExchanges(res.data);
      if (res.data.length > 0 && !activeExchange) {
        setActiveExchange(res.data[0]);
      }
    } catch (err) {
      console.error('Failed to load exchanges:', err);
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
    if (!newMsg.trim() || !activeExchange?.conversation_id) return;
    try {
      await sendMessage(activeExchange.conversation_id, { content: newMsg });
      setNewMsg('');
      loadMessages(activeExchange.conversation_id);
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
  const activeCount = exchanges.filter(e => e.status === 'in_progress').length || exchanges.length;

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
          {exchanges.map((ex) => (
            <div
              key={ex._id}
              className={`exchange-item ${activeExchange?._id === ex._id ? 'active' : ''}`}
              onClick={() => { setActiveExchange(ex); setChatOpen(true); }}
            >
              <div className="exchange-item-top">
                <img
                  src={ex.other_user?.avatar_url || '/default-avatar.png'}
                  alt={ex.other_user?.display_name}
                  className="exchange-item-avatar"
                  style={{cursor: 'pointer'}}
                  onClick={(e) => { e.stopPropagation(); if(ex.other_user?._id) navigate(`/user/${ex.other_user._id}`); }}
                />
                <span 
                  className="exchange-item-name"
                  style={{cursor: 'pointer'}}
                  onClick={(e) => { e.stopPropagation(); if(ex.other_user?._id) navigate(`/user/${ex.other_user._id}`); }}
                >
                  {ex.other_user?.display_name}
                </span>
                <span className="exchange-item-time">{ex.time_display}</span>
              </div>
              <div className="exchange-item-skills">
                {ex.offering_skill}
                <span className="skill-arrow">⇄</span>
                {ex.receiving_skill}
              </div>
              {ex.status_label && (
                <div className={`exchange-item-status ${ex.status_class}`}>
                  {ex.status_label}
                </div>
              )}
            </div>
          ))}
        </div>
      </div>

      {/* Center - Chat */}
      {activeExchange && (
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
              style={{cursor: 'pointer'}}
              onClick={() => { if(activeExchange.other_user?._id) navigate(`/user/${activeExchange.other_user._id}`); }}
            />
            <div className="exchange-chat-header-info">
              <div 
                className="exchange-chat-header-name"
                style={{cursor: 'pointer'}}
                onClick={() => { if(activeExchange.other_user?._id) navigate(`/user/${activeExchange.other_user._id}`); }}
              >
                {activeExchange.other_user?.display_name}
              </div>
              <div className="exchange-chat-header-sub">
                Trading {activeExchange.offering_skill} for {activeExchange.receiving_skill}
              </div>
            </div>
            <div className="exchange-chat-header-actions">
              <button aria-label="Video call"><FiVideo /></button>
              <button aria-label="Voice call"><FiPhone /></button>
              <button
                className="chat-details-btn"
                onClick={() => setDetailsOpen(true)}
                aria-label="Agreement details"
              >
                <FiInfo />
              </button>
              <button aria-label="More options"><FiMoreHorizontal /></button>
            </div>
          </div>

          <div className="chat-messages">
            {grouped.map((item, i) =>
              item.type === 'date' ? (
                <div key={`date-${i}`} className="chat-date-divider">
                  Today · {item.label}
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
                      hour: 'numeric', minute: '2-digit', hour12: true,
                    })}
                  </span>
                </div>
              )
            )}
            <div ref={messagesEndRef} />
          </div>

          <div className="chat-input-area">
            <button className="chat-input-attach"><FiPaperclip /></button>
            <input
              type="text"
              placeholder="Type a message to coordinate your exchange..."
              value={newMsg}
              onChange={(e) => setNewMsg(e.target.value)}
              onKeyPress={handleKeyPress}
            />
            <button className="chat-send-btn" onClick={handleSend}><FiSend /></button>
          </div>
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
            <p>{activeExchange.offering_user_name} offers: {activeExchange.offering_skill} ({activeExchange.offering_detail})</p>
            <p>In exchange for: {activeExchange.exchange_count} {activeExchange.receiving_skill} sessions</p>
            <div className="agreement-value-row">
              Estimated value:
              <span className="value-box green">🟢 {activeExchange.estimated_value}</span>
              <span className="value-box red">🔴 {activeExchange.estimated_value}</span>
            </div>
            <p>Skill level: {activeExchange.skill_level}</p>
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
                    <button className="btn btn-outline btn-sm">Reschedule</button>
                    <button className="btn btn-primary btn-sm btn-confirm">Confirm Attendance</button>
                  </div>
                </div>
              ))}
            </div>
          )}

          {/* Shared Files */}
          {activeExchange.shared_files?.length > 0 && (
            <div className="exchange-panel-section" style={{ marginTop: 20 }}>
              <div className="agreement-panel-title">Shared Files</div>
              {activeExchange.shared_files.map((file, i) => (
                <div key={i} className="shared-file">
                  <span className="shared-file-name">{file.name}</span>
                  <span style={{ marginLeft: 'auto', fontSize: '0.72rem', color: 'var(--gray-400)', textTransform: 'uppercase' }}>{file.type}</span>
                </div>
              ))}
            </div>
          )}

          {/* Show Location */}
          <div className="show-location">
            <div className="show-location-title">Show Location</div>
            <button className="btn btn-map">
              <FiMapPin size={13} style={{ marginRight: 4 }} />
              View on maps
            </button>
          </div>
          </div>
        </>
      )}
    </div>
  );
}
