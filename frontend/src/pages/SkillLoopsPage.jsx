import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { FiArrowRight, FiHelpCircle, FiCheckCircle, FiRefreshCw } from 'react-icons/fi';
import { getSkillLoops, getLoopStats } from '../services/api';
import './SkillLoopsPage.css';

export default function SkillLoopsPage() {
  const navigate = useNavigate();
  const [loops, setLoops] = useState([]);
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    loadData();
  }, []);

  async function loadData() {
    try {
      const [loopsRes, statsRes] = await Promise.all([
        getSkillLoops(),
        getLoopStats(),
      ]);
      setLoops(loopsRes.data);
      setStats(statsRes.data);
    } catch (err) {
      console.error('Failed to load skill loops:', err);
    } finally {
      setLoading(false);
    }
  }

  if (loading) {
    return <div className="skillloops-page"><p>Loading...</p></div>;
  }

  return (
    <div className="skillloops-page">
      {/* Main content */}
      <div className="skillloops-main">
        <h1>Skill Loops</h1>
        <p className="skillloops-desc">
          We found circular exchange opportunities for you! Participate in multi-way barters where you
          contribute your skills to help the community loop.
        </p>

        {loops.map((loop) => (
          <LoopCard key={loop._id} loop={loop} navigate={navigate} />
        ))}
      </div>

      {/* Right sidebar */}
      <div className="skillloops-sidebar">
        <div className="how-loops-work">
          <div className="how-loops-title">
            <FiHelpCircle />
            How Loops Work
          </div>

          <div className="how-loops-card">
            <h4>
              <FiRefreshCw size={16} />
              Indirect Exchange
            </h4>
            <p>
              Loops allow you to receive a service from someone different than the person
              you are helping. This increases your chances of getting what you need!
            </p>
          </div>

          <div className="how-loops-card verified">
            <h4>
              <FiCheckCircle size={16} />
              Verified Fairness
            </h4>
            <p>
              Every step in the chain is verified. Credits are held in escrow until all
              services in the loop are completed.
            </p>
          </div>
        </div>

        {stats && (
          <div className="loop-stats">
            <div className="loop-stats-title">Your Loop Stats</div>
            <div className="loop-stat-row">
              <span className="loop-stat-label">Loops Completed</span>
              <span className="loop-stat-value">{stats.loops_completed}</span>
            </div>
            <div className="loop-stat-row">
              <span className="loop-stat-label">Hours Exchanged</span>
              <span className="loop-stat-value">{stats.hours_exchanged} hrs</span>
            </div>
            <div className="loop-stat-row">
              <span className="loop-stat-label">People Helped</span>
              <span className="loop-stat-value">{stats.people_helped}</span>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

function LoopCard({ loop, navigate }) {
  return (
    <div className="loop-card">
      {/* Header */}
      <div className="loop-card-header">
        <span className={`loop-status-badge ${loop.status}`}>
          <span className="dot" />
          {loop.status === 'perfect' ? '✨ Perfect Match Found' : '🔍 Potential Opportunity'}
        </span>
        {loop.waiting_text && (
          <span className={loop.needs_more ? 'loop-needs' : 'loop-waiting'}>
            <span className="dot" />
            {loop.waiting_text}
          </span>
        )}
      </div>

      {/* Title */}
      <div className="loop-card-title">{loop.title}</div>

      {/* Chain */}
      <div className="loop-chain">
        {loop.participants.map((person, i) => (
          <div key={i} style={{ display: 'flex', alignItems: 'center' }}>
            {person.is_placeholder ? (
              <div className="loop-chain-placeholder">
                <div className="loop-chain-placeholder-circle">Anyone</div>
                <div className="loop-chain-placeholder-name">{person.display_name || ''}</div>
              </div>
            ) : (
              <div className="loop-chain-person">
                <div className="loop-chain-avatar-wrap">
                  <img
                    src={person.avatar_url || '/default-avatar.png'}
                    alt={person.display_name}
                    className="loop-chain-avatar"
                    style={{cursor: 'pointer'}}
                    onClick={(e) => { e.stopPropagation(); if(person.user_id) navigate(`/user/${person.user_id}`); }}
                  />
                  {person.is_you && <span className="loop-chain-you-badge">You</span>}
                  {person.is_ready && <span className="loop-chain-ready-badge">Ready</span>}
                </div>
                <div 
                  className="loop-chain-name"
                  style={{cursor: 'pointer'}}
                  onClick={(e) => { e.stopPropagation(); if(person.user_id) navigate(`/user/${person.user_id}`); }}
                >
                  {person.display_name}
                </div>
                <div className="loop-chain-offers">
                  Offers: <strong>{person.offers}</strong>
                </div>
                <div className="loop-chain-receives">
                  Receives: <strong>{person.receives}</strong>
                </div>
              </div>
            )}

            {i < loop.participants.length - 1 && (
              <div className="loop-chain-arrow">
                <FiArrowRight />
              </div>
            )}
          </div>
        ))}
      </div>

      {/* Actions */}
      <div className="loop-card-actions">
        <button className="btn btn-outline">View Details</button>
        {loop.status === 'perfect' ? (
          <button className="btn btn-primary">Accept & Join Loop</button>
        ) : (
          <span className="text-sm text-gray">Waiting for Match</span>
        )}
      </div>
    </div>
  );
}
