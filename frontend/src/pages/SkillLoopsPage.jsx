import { useState, useEffect, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  FiHelpCircle, FiCheckCircle, FiRefreshCw, FiPlus, FiTrash2, FiPause, FiPlay, FiClock, FiAlertCircle, FiSearch, FiArrowRight, FiCheck, FiX, FiFlag, FiActivity
} from 'react-icons/fi';
import {
  getSkillLoopProposals,
  discoverSkillLoops,
  acceptSkillLoopProposal,
  rejectSkillLoopProposal,
  getSkillLoopExchanges,
  startSkillLoopExchange,
  completeSkillLoopExchange,
  confirmSkillLoopExchange,
  disputeSkillLoopExchange,
  cancelSkillLoopExchange,
  getLoopStats,
  getSkillLoopProfile,
  initSkillLoopProfile,
  updateSkillLoopProfile,
  updateSkillLoopStatus,
} from '../services/api';
import ConfirmModal from '../components/ConfirmModal';
import { useToast } from '../context/ToastContext';
import './SkillLoopsPage.css';

const LEVELS = ['Beginner', 'Intermediate', 'Advanced'];
const URGENCIES = ['low', 'medium', 'high'];
const EXCHANGE_MODES = [
  { value: 'remote', label: 'Remote' },
  { value: 'in_person', label: 'In Person' },
  { value: 'hybrid', label: 'Hybrid' },
];
const DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];
const COMMON_TIMEZONES = [
  'UTC',
  'Asia/Kolkata',
  'America/New_York',
  'America/Chicago',
  'America/Los_Angeles',
  'Europe/London',
  'Europe/Berlin',
  'Asia/Singapore',
  'Australia/Sydney',
];

function normalizePreview(label) {
  return label.trim().replace(/\s+/g, ' ').toLowerCase();
}

const CYCLE_FILTER_OPTIONS = [
  { key: 'all', label: 'All (2–5)', lengths: [2, 3, 4, 5] },
  { key: '2', label: '2-Person', lengths: [2] },
  { key: '3', label: '3-Person', lengths: [3] },
  { key: '4', label: '4-Person', lengths: [4] },
  { key: '5', label: '5-Person', lengths: [5] },
];

export default function SkillLoopsPage() {
  const navigate = useNavigate();
  const toast = useToast();

  const [profile, setProfile] = useState(null);
  const [loops, setLoops] = useState([]);
  const [cycleFilter, setCycleFilter] = useState('all');
  const [truncated, setTruncated] = useState(false);
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [discovering, setDiscovering] = useState(false);
  const [discoverError, setDiscoverError] = useState('');
  const [respondingId, setRespondingId] = useState(null);
  const [confirmAction, setConfirmAction] = useState(null); // { type: 'accept'|'reject', proposal }
  const [activeExchanges, setActiveExchanges] = useState([]);
  const [historyExchanges, setHistoryExchanges] = useState([]);
  const [exchangeBusyId, setExchangeBusyId] = useState(null);
  const [exchangeError, setExchangeError] = useState('');
  const [disputeTarget, setDisputeTarget] = useState(null);
  const [disputeReason, setDisputeReason] = useState('Participant unresponsive');
  const [disputeDescription, setDisputeDescription] = useState('');
  const [cancelTarget, setCancelTarget] = useState(null);
  const [togglingStatus, setTogglingStatus] = useState(false);
  const [formError, setFormError] = useState('');

  // Editable local form state
  const [city, setCity] = useState('');
  const [locality, setLocality] = useState('');
  const [exchangeMode, setExchangeMode] = useState('hybrid');
  const [timezone, setTimezone] = useState('UTC');
  const [teachSkills, setTeachSkills] = useState([]);
  const [learnSkills, setLearnSkills] = useState([]);
  const [availabilitySlots, setAvailabilitySlots] = useState([]);

  // Add-item inputs
  const [newTeachLabel, setNewTeachLabel] = useState('');
  const [newTeachLevel, setNewTeachLevel] = useState('Intermediate');
  const [newLearnLabel, setNewLearnLabel] = useState('');
  const [newLearnLevel, setNewLearnLevel] = useState('Beginner');
  const [newLearnUrgency, setNewLearnUrgency] = useState('medium');
  const [newSlot, setNewSlot] = useState({
    day: 'Saturday',
    start_time: '10:00',
    end_time: '12:00',
  });

  const syncFormFromProfile = (p) => {
    setProfile(p);
    setCity(p.city || '');
    setLocality(p.locality || '');
    setExchangeMode(p.exchange_mode || 'hybrid');
    setTimezone(p.timezone || 'UTC');
    setTeachSkills(p.teach_skills || []);
    setLearnSkills(p.learn_skills || []);
    setAvailabilitySlots(p.availability_slots || []);
  };

  const loadData = useCallback(async () => {
    try {
      const [profileRes, loopsRes, activeExRes, historyExRes, statsRes] = await Promise.all([
        getSkillLoopProfile(),
        getSkillLoopProposals(),
        getSkillLoopExchanges({ scope: 'active' }),
        getSkillLoopExchanges({ scope: 'history' }),
        getLoopStats(),
      ]);
      syncFormFromProfile(profileRes.data);
      setLoops(loopsRes.data || []);
      setActiveExchanges(activeExRes.data || []);
      setHistoryExchanges(historyExRes.data || []);
      setStats(statsRes.data);
    } catch (err) {
      console.error('Failed to load skill loops:', err);
      toast.error('Failed to load Skill Loops profile.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleInitialize = async () => {
    setFormError('');
    setSaving(true);
    try {
      const res = await initSkillLoopProfile({
        city,
        locality,
        exchange_mode: exchangeMode,
        timezone,
        teach_skills: teachSkills,
        learn_skills: learnSkills,
        availability_slots: availabilitySlots,
      });
      syncFormFromProfile(res.data);
      toast.success('Skill Loop profile initialized!');
    } catch (err) {
      const msg = err.response?.data?.error || 'Could not initialize Skill Loop profile.';
      setFormError(msg);
      toast.error(msg);
    } finally {
      setSaving(false);
    }
  };

  const handleSaveProfile = async (e) => {
    e.preventDefault();
    setFormError('');
    setSaving(true);
    try {
      const res = await updateSkillLoopProfile({
        city,
        locality,
        exchange_mode: exchangeMode,
        timezone,
        teach_skills: teachSkills.map((s) => ({ label: s.label, level: s.level })),
        learn_skills: learnSkills.map((s) => ({
          label: s.label,
          level: s.level,
          urgency: s.urgency || 'medium',
        })),
        availability_slots: availabilitySlots.map((slot) => ({
          day: slot.day,
          start_time: slot.start_time,
          end_time: slot.end_time,
          timezone: slot.timezone || timezone,
        })),
      });
      syncFormFromProfile(res.data);
      toast.success('Skill Loop profile saved!');
    } catch (err) {
      const msg = err.response?.data?.error || 'Failed to save Skill Loop profile.';
      setFormError(msg);
      toast.error(msg);
    } finally {
      setSaving(false);
    }
  };

  const handleToggleStatus = async () => {
    if (!profile || togglingStatus) return;
    const nextStatus = profile.status === 'active' ? 'paused' : 'active';
    setTogglingStatus(true);
    try {
      const res = await updateSkillLoopStatus(nextStatus);
      syncFormFromProfile(res.data);
      toast.success(
        nextStatus === 'active'
          ? 'Skill Loop participation activated!'
          : 'Skill Loop participation paused.'
      );
    } catch (err) {
      toast.error(err.response?.data?.error || 'Failed to update participation status.');
    } finally {
      setTogglingStatus(false);
    }
  };

  const handleAddTeachSkill = () => {
    setFormError('');
    const trimmed = newTeachLabel.trim().replace(/\s+/g, ' ');
    if (!trimmed) {
      setFormError('Enter a teaching skill label.');
      return;
    }
    const tag = normalizePreview(trimmed);
    if (teachSkills.some((s) => (s.normalized_tag || normalizePreview(s.label)) === tag)) {
      setFormError(`"${trimmed}" is already in your teaching skills.`);
      return;
    }
    setTeachSkills((prev) => [
      ...prev,
      { label: trimmed, normalized_tag: tag, level: newTeachLevel },
    ]);
    setNewTeachLabel('');
  };

  const handleAddLearnSkill = () => {
    setFormError('');
    const trimmed = newLearnLabel.trim().replace(/\s+/g, ' ');
    if (!trimmed) {
      setFormError('Enter a learning skill label.');
      return;
    }
    const tag = normalizePreview(trimmed);
    if (learnSkills.some((s) => (s.normalized_tag || normalizePreview(s.label)) === tag)) {
      setFormError(`"${trimmed}" is already in your learning skills.`);
      return;
    }
    setLearnSkills((prev) => [
      ...prev,
      { label: trimmed, normalized_tag: tag, level: newLearnLevel, urgency: newLearnUrgency },
    ]);
    setNewLearnLabel('');
  };

  const handleAddSlot = () => {
    setFormError('');
    if (!newSlot.start_time || !newSlot.end_time || newSlot.start_time >= newSlot.end_time) {
      setFormError('Availability start time must be earlier than end time.');
      return;
    }
    setAvailabilitySlots((prev) => [...prev, { ...newSlot, timezone }]);
  };

  const handleDiscoverLoops = async () => {
    setDiscoverError('');
    setDiscovering(true);
    try {
      const selected = CYCLE_FILTER_OPTIONS.find((o) => o.key === cycleFilter);
      const lengths = selected ? selected.lengths : [2, 3, 4, 5];
      const res = await discoverSkillLoops(lengths);
      setTruncated(Boolean(res.data.truncated));
      const refreshed = await getSkillLoopProposals();
      setLoops(refreshed.data || []);
      const foundCount = (res.data.candidates || []).length;
      if (foundCount === 0) {
        toast.info('No matching Skill Loops found yet.');
      } else {
        toast.success(`Found ${foundCount} Skill Loop${foundCount > 1 ? 's' : ''}!`);
      }
    } catch (err) {
      const msg = err.response?.data?.error || 'Failed to discover Skill Loops.';
      setDiscoverError(msg);
      toast.error(msg);
    } finally {
      setDiscovering(false);
    }
  };

  const handleConfirmProposalAction = async () => {
    if (!confirmAction || respondingId) return;
    const { type, proposal } = confirmAction;
    const pid = proposal.proposal_id || proposal.loop_id;
    setRespondingId(pid);
    try {
      const res =
        type === 'accept'
          ? await acceptSkillLoopProposal(pid)
          : await rejectSkillLoopProposal(pid);
      const updated = res.data;
      if (updated.state === 'accepted') {
        toast.success('Loop Confirmed! All participants have accepted.');
      } else if (updated.state === 'rejected') {
        toast.info('Proposal rejected.');
      } else {
        toast.success('Acceptance recorded. Waiting for remaining participants.');
      }
      await loadData();
    } catch (err) {
      const msg = err.response?.data?.error || `Could not ${type} proposal.`;
      toast.error(msg);
      await loadData();
    } finally {
      setRespondingId(null);
      setConfirmAction(null);
    }
  };

  const handleExchangeAction = async (exchangeId, actionFn, successMsg) => {
    if (exchangeBusyId) return;
    setExchangeError('');
    setExchangeBusyId(exchangeId);
    try {
      await actionFn(exchangeId);
      toast.success(successMsg);
      await loadData();
    } catch (err) {
      const msg = err.response?.data?.error || 'Could not update exchange.';
      setExchangeError(msg);
      toast.error(msg);
      await loadData();
    } finally {
      setExchangeBusyId(null);
    }
  };

  const handleSubmitDispute = async (e) => {
    e.preventDefault();
    if (!disputeTarget || exchangeBusyId) return;
    const eid = disputeTarget.exchange_id;
    setExchangeError('');
    setExchangeBusyId(eid);
    try {
      await disputeSkillLoopExchange(eid, {
        reason: disputeReason,
        description: disputeDescription,
      });
      toast.info('Dispute reported. Exchange marked as DISPUTED.');
      setDisputeTarget(null);
      setDisputeDescription('');
      await loadData();
    } catch (err) {
      const msg = err.response?.data?.error || 'Could not submit dispute.';
      setExchangeError(msg);
      toast.error(msg);
    } finally {
      setExchangeBusyId(null);
    }
  };

  const handleConfirmCancelExchange = async () => {
    if (!cancelTarget || exchangeBusyId) return;
    const eid = cancelTarget.exchange_id;
    setExchangeError('');
    setExchangeBusyId(eid);
    try {
      await cancelSkillLoopExchange(eid);
      toast.info('Exchange cancelled.');
      setCancelTarget(null);
      await loadData();
    } catch (err) {
      const msg = err.response?.data?.error || 'Could not cancel exchange.';
      setExchangeError(msg);
      toast.error(msg);
    } finally {
      setExchangeBusyId(null);
    }
  };

  const openLoops = loops.filter(
    (l) => !['rejected', 'expired', 'invalidated', 'completed', 'cancelled'].includes(l.state)
  );
  const visibleLoops = cycleFilter === 'all'
    ? openLoops
    : openLoops.filter((l) => String(l.cycle_length || 2) === cycleFilter);

  if (loading) {
    return (
      <div className="skillloops-page">
        <p style={{ color: 'var(--gray-500)', padding: '2rem 0' }}>Loading Skill Loops profile...</p>
      </div>
    );
  }

  return (
    <div className="skillloops-page">
      {/* Main content */}
      <div className="skillloops-main">
        <div className="sl-header-row">
          <div>
            <h1>Skill Loops</h1>
            <p className="skillloops-desc" style={{ marginBottom: 0 }}>
              Prepare your Skill Loop profile so we can match you into circular multi-way exchanges.
            </p>
          </div>
          {profile && (
            <button
              type="button"
              className={`btn ${profile.status === 'active' ? 'btn-outline' : 'btn-primary'}`}
              onClick={handleToggleStatus}
              disabled={togglingStatus}
            >
              {profile.status === 'active' ? <><FiPause /> Pause Participation</> : <><FiPlay /> Activate Participation</>}
            </button>
          )}
        </div>

        {/* Profile Status & Eligibility Banner */}
        {profile && (
          <div className={`sl-eligibility-banner ${profile.eligible ? 'eligible' : 'incomplete'}`}>
            <div className="sl-banner-top">
              <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                {profile.eligible ? <FiCheckCircle /> : <FiAlertCircle />}
                <strong>
                  {profile.eligible
                    ? 'Eligible for Skill Loop Matching'
                    : 'Profile Not Yet Eligible for Matching'}
                </strong>
              </div>
              <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                <span className={`loop-status-badge ${profile.status === 'active' ? 'perfect' : 'potential'}`}>
                  <span className="dot" />
                  {profile.status === 'active' ? 'Active' : 'Paused'}
                </span>
                {!profile.initialized && (
                  <span className="sl-uninit-badge">Not Saved Yet</span>
                )}
              </div>
            </div>

            {!profile.eligible && profile.eligibility_reasons?.length > 0 && (
              <ul className="sl-reasons-list">
                {profile.eligibility_reasons.map((r, i) => (
                  <li key={i}>{r}</li>
                ))}
              </ul>
            )}

            {profile.eligible && (
              <div className="sl-meta-row">
                <span><FiClock size={13} /> Waiting: {profile.waiting_hours} hrs</span>
                <span>Reliability Score: {profile.reliability_score}</span>
              </div>
            )}
          </div>
        )}

        {/* Uninitialized prompt */}
        {profile && !profile.initialized && (
          <div className="loop-card" style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 16, flexWrap: 'wrap' }}>
            <div>
              <div style={{ fontWeight: 700, marginBottom: 4 }}>Initialize your Skill Loop Profile</div>
              <div style={{ fontSize: '0.88rem', color: 'var(--gray-500)' }}>
                We pre-filled your skills and location from your LocalSwap profile. Review below and initialize to persist.
              </div>
            </div>
            <button
              type="button"
              className="btn btn-primary"
              onClick={handleInitialize}
              disabled={saving}
            >
              {saving ? 'Initializing...' : 'Initialize Skill Loop Profile'}
            </button>
          </div>
        )}

        {/* Profile Form */}
        <form className="loop-card sl-profile-form" onSubmit={handleSaveProfile}>
          <div className="sl-section-head">
            <h2>Skill Loop Preferences</h2>
          </div>

          {formError && <div className="sl-error-banner">{formError}</div>}

          <div className="sl-grid-2">
            <div className="sl-field">
              <label>Exchange Mode</label>
              <select value={exchangeMode} onChange={(e) => setExchangeMode(e.target.value)}>
                {EXCHANGE_MODES.map((m) => (
                  <option key={m.value} value={m.value}>{m.label}</option>
                ))}
              </select>
            </div>
            <div className="sl-field">
              <label>Timezone</label>
              <select value={timezone} onChange={(e) => setTimezone(e.target.value)}>
                {COMMON_TIMEZONES.map((tz) => (
                  <option key={tz} value={tz}>{tz}</option>
                ))}
              </select>
            </div>
            <div className="sl-field">
              <label>City</label>
              <input
                type="text"
                placeholder="e.g., San Francisco"
                value={city}
                onChange={(e) => setCity(e.target.value)}
              />
            </div>
            <div className="sl-field">
              <label>Locality / Neighbourhood</label>
              <input
                type="text"
                placeholder="e.g., Mission District"
                value={locality}
                onChange={(e) => setLocality(e.target.value)}
              />
            </div>
          </div>

          {/* Teaching Skills */}
          <div className="sl-subsection">
            <h3>Teaching Skills (What you offer)</h3>
            <div className="sl-skill-list">
              {teachSkills.length === 0 ? (
                <div className="sl-empty-hint">No teaching skills added yet.</div>
              ) : (
                teachSkills.map((skill, idx) => (
                  <div key={skill.normalized_tag || idx} className="sl-skill-row">
                    <div>
                      <span className="sl-skill-label">{skill.label}</span>
                      <span className="sl-skill-tag">#{skill.normalized_tag || normalizePreview(skill.label)}</span>
                    </div>
                    <div className="sl-skill-controls">
                      <select
                        value={skill.level}
                        onChange={(e) => {
                          const val = e.target.value;
                          setTeachSkills((prev) =>
                            prev.map((s, i) => (i === idx ? { ...s, level: val } : s))
                          );
                        }}
                      >
                        {LEVELS.map((lv) => (
                          <option key={lv} value={lv}>{lv}</option>
                        ))}
                      </select>
                      <button
                        type="button"
                        className="sl-icon-del"
                        onClick={() => setTeachSkills((prev) => prev.filter((_, i) => i !== idx))}
                        aria-label={`Remove ${skill.label}`}
                      >
                        <FiTrash2 />
                      </button>
                    </div>
                  </div>
                ))
              )}
            </div>
            <div className="sl-add-row">
              <input
                type="text"
                placeholder="Add a skill you can teach (e.g. Python)"
                value={newTeachLabel}
                onChange={(e) => setNewTeachLabel(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter') {
                    e.preventDefault();
                    handleAddTeachSkill();
                  }
                }}
              />
              <select value={newTeachLevel} onChange={(e) => setNewTeachLevel(e.target.value)}>
                {LEVELS.map((lv) => (
                  <option key={lv} value={lv}>{lv}</option>
                ))}
              </select>
              <button type="button" className="btn btn-outline" onClick={handleAddTeachSkill}>
                <FiPlus /> Add
              </button>
            </div>
          </div>

          {/* Learning Skills */}
          <div className="sl-subsection">
            <h3>Learning Skills (What you want to learn)</h3>
            <div className="sl-skill-list">
              {learnSkills.length === 0 ? (
                <div className="sl-empty-hint">No learning skills added yet.</div>
              ) : (
                learnSkills.map((skill, idx) => (
                  <div key={skill.normalized_tag || idx} className="sl-skill-row">
                    <div>
                      <span className="sl-skill-label">{skill.label}</span>
                      <span className="sl-skill-tag">#{skill.normalized_tag || normalizePreview(skill.label)}</span>
                    </div>
                    <div className="sl-skill-controls">
                      <select
                        value={skill.level}
                        onChange={(e) => {
                          const val = e.target.value;
                          setLearnSkills((prev) =>
                            prev.map((s, i) => (i === idx ? { ...s, level: val } : s))
                          );
                        }}
                      >
                        {LEVELS.map((lv) => (
                          <option key={lv} value={lv}>{lv}</option>
                        ))}
                      </select>
                      <select
                        value={skill.urgency || 'medium'}
                        onChange={(e) => {
                          const val = e.target.value;
                          setLearnSkills((prev) =>
                            prev.map((s, i) => (i === idx ? { ...s, urgency: val } : s))
                          );
                        }}
                      >
                        {URGENCIES.map((u) => (
                          <option key={u} value={u}>Urgency: {u}</option>
                        ))}
                      </select>
                      <button
                        type="button"
                        className="sl-icon-del"
                        onClick={() => setLearnSkills((prev) => prev.filter((_, i) => i !== idx))}
                        aria-label={`Remove ${skill.label}`}
                      >
                        <FiTrash2 />
                      </button>
                    </div>
                  </div>
                ))
              )}
            </div>
            <div className="sl-add-row">
              <input
                type="text"
                placeholder="Add a skill you want to learn (e.g. Guitar)"
                value={newLearnLabel}
                onChange={(e) => setNewLearnLabel(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter') {
                    e.preventDefault();
                    handleAddLearnSkill();
                  }
                }}
              />
              <select value={newLearnLevel} onChange={(e) => setNewLearnLevel(e.target.value)}>
                {LEVELS.map((lv) => (
                  <option key={lv} value={lv}>{lv}</option>
                ))}
              </select>
              <select value={newLearnUrgency} onChange={(e) => setNewLearnUrgency(e.target.value)}>
                {URGENCIES.map((u) => (
                  <option key={u} value={u}>{u}</option>
                ))}
              </select>
              <button type="button" className="btn btn-outline" onClick={handleAddLearnSkill}>
                <FiPlus /> Add
              </button>
            </div>
          </div>

          {/* Availability Slots */}
          <div className="sl-subsection">
            <h3>Weekly Availability</h3>
            <div className="sl-skill-list">
              {availabilitySlots.length === 0 ? (
                <div className="sl-empty-hint">No availability windows added yet.</div>
              ) : (
                availabilitySlots.map((slot, idx) => (
                  <div key={idx} className="sl-skill-row">
                    <div>
                      <span className="sl-skill-label">{slot.day}</span>
                      <span className="sl-skill-tag">
                        {slot.start_time} – {slot.end_time} ({slot.timezone || timezone})
                      </span>
                    </div>
                    <button
                      type="button"
                      className="sl-icon-del"
                      onClick={() =>
                        setAvailabilitySlots((prev) => prev.filter((_, i) => i !== idx))
                      }
                      aria-label="Remove availability slot"
                    >
                      <FiTrash2 />
                    </button>
                  </div>
                ))
              )}
            </div>
            <div className="sl-add-row">
              <select
                value={newSlot.day}
                onChange={(e) => setNewSlot((p) => ({ ...p, day: e.target.value }))}
              >
                {DAYS.map((d) => (
                  <option key={d} value={d}>{d}</option>
                ))}
              </select>
              <input
                type="time"
                value={newSlot.start_time}
                onChange={(e) => setNewSlot((p) => ({ ...p, start_time: e.target.value }))}
              />
              <input
                type="time"
                value={newSlot.end_time}
                onChange={(e) => setNewSlot((p) => ({ ...p, end_time: e.target.value }))}
              />
              <button type="button" className="btn btn-outline" onClick={handleAddSlot}>
                <FiPlus /> Add Slot
              </button>
            </div>
          </div>

          <div className="sl-form-footer">
            <button type="submit" className="btn btn-primary" disabled={saving}>
              {saving ? 'Saving...' : 'Save Skill Loop Profile'}
            </button>
          </div>
        </form>

        {/* Discovered Skill Loop Candidates (2–5 Person) */}
        <div className="loop-card">
          <div className="sl-section-head" style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 12, flexWrap: 'wrap', marginBottom: 14 }}>
            <h2 style={{ marginBottom: 0 }}>Discovered Skill Loops</h2>
            <button
              type="button"
              className="btn btn-primary"
              onClick={handleDiscoverLoops}
              disabled={discovering || !profile?.eligible}
              title={!profile?.eligible ? 'Your Skill Loop profile must be initialized, active, and have at least 1 teach and 1 learn skill' : 'Discover matching 2–5 person loops'}
            >
              <FiSearch /> {discovering ? 'Discovering...' : 'Find Skill Loops'}
            </button>
          </div>

          <div className="sl-filter-pills" style={{ marginBottom: 16 }}>
            {CYCLE_FILTER_OPTIONS.map((opt) => (
              <button
                key={opt.key}
                type="button"
                className={`sl-filter-pill ${cycleFilter === opt.key ? 'active' : ''}`}
                onClick={() => setCycleFilter(opt.key)}
              >
                {opt.label}
              </button>
            ))}
          </div>

          {discoverError && <div className="sl-error-banner">{discoverError}</div>}

          {truncated && (
            <div className="sl-reasons-list" style={{ marginBottom: 12, color: 'var(--gray-600)', listStyle: 'none', paddingLeft: 0 }}>
              Showing top matches (search limit reached). Narrow the cycle length filter for focused results.
            </div>
          )}

          {visibleLoops.length === 0 ? (
            <div className="sl-empty-proposals">
              <p>No Skill Loop candidates found for this filter.</p>
              <span>
                Click <strong>Find Skill Loops</strong> above to discover 2–5 person skill exchanges with eligible members.
              </span>
            </div>
          ) : (
            <div className="sl-candidates-list">
              {visibleLoops.map((loop) => {
                const cycleLen = loop.cycle_length || 2;
                const sequence = loop.ordered_sequence || [];
                const pid = loop.proposal_id || loop.loop_id;
                const totalP = loop.total_participants || sequence.length || cycleLen;
                const acceptedCount = loop.accepted_count ?? sequence.filter((m) => m.status === 'accepted').length;
                const progressPct = loop.progress_percent ?? (totalP ? Math.round((acceptedCount / totalP) * 100) : 0);

                const stateLabels = {
                  proposed: 'Proposed',
                  pending: 'Waiting for Responses',
                  accepted: 'Loop Confirmed',
                  completed: 'Completed',
                  rejected: 'Rejected',
                  expired: 'Expired',
                  invalidated: 'No Longer Available',
                };
                const stateBadgeClass =
                  loop.state === 'accepted' || loop.state === 'proposed'
                    ? 'perfect'
                    : loop.state === 'pending'
                    ? 'potential'
                    : 'sl-state-closed';

                return (
                  <div key={pid || loop._id} className="sl-candidate-card">
                    <div className="sl-candidate-top">
                      <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
                        <span className="sl-uninit-badge">{cycleLen}-Person Loop</span>
                        {cycleLen === 2 && loop.partner && (
                          <div
                            className="sl-candidate-partner"
                            onClick={() => loop.partner?._id && navigate(`/user/${loop.partner._id}`)}
                            style={{ cursor: 'pointer' }}
                          >
                            <img
                              src={loop.partner?.avatar_url || '/default-avatar.png'}
                              alt={loop.partner?.display_name || 'Member'}
                              className="sl-candidate-avatar"
                            />
                            <div>
                              <div className="sl-candidate-name">{loop.partner?.display_name || 'Member'}</div>
                              <div className="sl-candidate-loc">
                                {loop.partner?.location_name || 'Local Community'}
                              </div>
                            </div>
                          </div>
                        )}
                      </div>

                      <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
                        <span className="sl-score-badge">
                          {Math.round((loop.composite_score || 0) * 100)}% Match
                        </span>
                        {loop.bottleneck_score != null && (
                          <span className="sl-uninit-badge">
                            Bottleneck: {Math.round(loop.bottleneck_score * 100)}%
                          </span>
                        )}
                        <span className={`loop-status-badge ${stateBadgeClass}`}>
                          <span className="dot" />
                          {stateLabels[loop.state] || loop.state || 'Proposed'}
                        </span>
                      </div>
                    </div>

                    {cycleLen === 2 ? (
                      <div className="sl-candidate-skills">
                        <div className="sl-candidate-dir">
                          <span className="sl-dir-label">You teach them</span>
                          <strong>{loop.you_teach}</strong>
                          <span className="sl-dir-score">
                            {Math.round((loop.your_outgoing_score || 0) * 100)}%
                          </span>
                        </div>
                        <div className="sl-candidate-dir">
                          <span className="sl-dir-label">They teach you</span>
                          <strong>{loop.you_receive}</strong>
                          <span className="sl-dir-score">
                            {Math.round((loop.partner_outgoing_score || 0) * 100)}%
                          </span>
                        </div>
                      </div>
                    ) : (
                      <div className="loop-chain" style={{ marginBottom: 4 }}>
                        {sequence.map((person, idx) => (
                          <div key={`${person.user_id}-${idx}`} style={{ display: 'flex', alignItems: 'center', flexWrap: 'wrap', justifyContent: 'center' }}>
                            <div className="loop-chain-person">
                              <div className="loop-chain-avatar-wrap">
                                <img
                                  src={person.avatar_url || '/default-avatar.png'}
                                  alt={person.display_name}
                                  className="loop-chain-avatar"
                                  style={{ cursor: 'pointer' }}
                                  onClick={() => person._id && navigate(`/user/${person._id}`)}
                                />
                                {person.is_you && <span className="loop-chain-you-badge">You</span>}
                              </div>
                              <div
                                className="loop-chain-name"
                                style={{ cursor: 'pointer' }}
                                onClick={() => person._id && navigate(`/user/${person._id}`)}
                              >
                                {person.display_name}
                              </div>
                              <div className="loop-chain-offers">
                                Teaches: <strong>{person.gives_skill}</strong>
                              </div>
                              <div className="loop-chain-receives">
                                Learns: <strong>{person.receives_skill}</strong>
                              </div>
                            </div>
                            <div className="loop-chain-arrow" title={`Teaches ${person.gives_skill} (${Math.round((person.edge_weight || 0) * 100)}%)`}>
                              <FiArrowRight />
                            </div>
                          </div>
                        ))}
                        {sequence.length > 0 && (
                          <div className="loop-chain-person" style={{ minWidth: 70 }}>
                            <div className="loop-chain-name" style={{ color: 'var(--primary)' }}>
                              ↻ {sequence[0].display_name}
                            </div>
                          </div>
                        )}
                      </div>
                    )}

                    {loop.match_explanation && (
                      <div className="sl-candidate-explanation">{loop.match_explanation}</div>
                    )}

                    {/* Proposal Progress & Individual Participant Responses */}
                    <div className="sl-progress-box">
                      <div className="sl-progress-header">
                        <span>Accepted: {acceptedCount}/{totalP} ({progressPct}%)</span>
                        {loop.expires_at && (
                          <span className="sl-expiry-text">
                            <FiClock size={12} /> Expires: {new Date(loop.expires_at).toLocaleString()}
                          </span>
                        )}
                      </div>
                      <div className="sl-progress-bar">
                        <div className="sl-progress-fill" style={{ width: `${progressPct}%` }} />
                      </div>
                      <div className="sl-responses-list">
                        {sequence.map((m) => (
                          <span key={m.user_id} className={`sl-resp-chip sl-resp-${m.status || 'pending'}`}>
                            {m.display_name}{m.is_you ? ' (You)' : ''}: {(m.status || 'pending').charAt(0).toUpperCase() + (m.status || 'pending').slice(1)}
                          </span>
                        ))}
                      </div>
                    </div>

                    {loop.state === 'invalidated' && loop.invalidation_reason && (
                      <div className="sl-error-banner" style={{ marginBottom: 0 }}>
                        {loop.invalidation_reason}
                      </div>
                    )}

                    {/* Action Buttons */}
                    <div className="sl-proposal-actions">
                      {loop.can_respond ? (
                        <>
                          <button
                            type="button"
                            className="btn btn-primary btn-sm"
                            disabled={respondingId === pid}
                            onClick={() => setConfirmAction({ type: 'accept', proposal: loop })}
                          >
                            <FiCheck /> Accept Proposal
                          </button>
                          <button
                            type="button"
                            className="btn btn-outline btn-sm"
                            style={{ color: 'var(--red)', borderColor: 'var(--red-light)' }}
                            disabled={respondingId === pid}
                            onClick={() => setConfirmAction({ type: 'reject', proposal: loop })}
                          >
                            <FiX /> Reject Proposal
                          </button>
                        </>
                      ) : loop.my_response === 'accepted' && loop.state === 'pending' ? (
                        <span className="sl-resp-chip sl-resp-accepted">
                          Accepted · Waiting for {loop.pending_count} participant{loop.pending_count === 1 ? '' : 's'}
                        </span>
                      ) : null}
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>

        {/* Active Skill Loop Exchanges Dashboard (Step 6) */}
        <div className="sl-card">
          <div className="sl-card-header">
            <div>
              <h2>Active Skill Loop Exchanges</h2>
              <p className="sl-card-sub">
                Track your contribution progress, confirm completion, or report an issue for confirmed loops.
              </p>
            </div>
          </div>

          {exchangeError && <div className="sl-error-banner">{exchangeError}</div>}

          {activeExchanges.length === 0 ? (
            <div className="sl-empty-state">
              <FiActivity size={24} style={{ color: 'var(--gray-400)', marginBottom: 8 }} />
              <p>No active Skill Loop exchanges right now. Accept a proposal above to start one.</p>
            </div>
          ) : (
            <div className="sl-candidates-list">
              {activeExchanges.map((ex) => {
                const statusClass =
                  ex.status === 'AWAITING_CONFIRMATION'
                    ? 'waiting'
                    : ex.status === 'IN_PROGRESS'
                    ? 'matched'
                    : 'matched';
                const statusLabel = ex.status.replace(/_/g, ' ');
                const isBusy = exchangeBusyId === ex.exchange_id;

                return (
                  <div key={ex.exchange_id} className="sl-candidate-card">
                    <div className="sl-candidate-top">
                      <div>
                        <div className="sl-exchange-id">Exchange #{ex.exchange_id}</div>
                        <div className="sl-candidate-meta">
                          {ex.cycle_length}-Person Loop · Created {new Date(ex.created_at).toLocaleString()}
                        </div>
                      </div>
                      <span className={`loop-status-badge ${statusClass}`}>
                        <span className="dot" />
                        {statusLabel}
                      </span>
                    </div>

                    <div className="sl-candidate-skills">
                      <div className="sl-candidate-dir">
                        <span className="sl-dir-label">Skill you provide</span>
                        <strong>{ex.my_gives_skill || '—'}</strong>
                      </div>
                      <div className="sl-candidate-dir">
                        <span className="sl-dir-label">Skill you receive</span>
                        <strong>{ex.my_receives_skill || '—'}</strong>
                      </div>
                    </div>

                    <div className="sl-progress-box">
                      <div className="sl-progress-header">
                        <span>Participant Progress & Confirmations</span>
                        <span>
                          Confirmed: {(ex.participants || []).filter((p) => p.confirmed).length}/{(ex.participants || []).length}
                        </span>
                      </div>
                      <div className="sl-exchange-participants">
                        {(ex.participants || []).map((p) => (
                          <div key={p.user_id} className="sl-exchange-participant-row">
                            <div className="sl-exchange-participant-info">
                              <strong>{p.display_name}{p.is_you ? ' (You)' : ''}</strong>
                              <span className="sl-candidate-meta">
                                Teaches {p.gives_skill} · Learns {p.receives_skill}
                              </span>
                            </div>
                            <div className="sl-exchange-badges">
                              <span className={`sl-contrib-chip sl-contrib-${(p.progress_status || 'NOT_STARTED').toLowerCase()}`}>
                                {(p.progress_status || 'NOT_STARTED').replace(/_/g, ' ')}
                              </span>
                              <span className={`sl-resp-chip ${p.confirmed ? 'sl-resp-accepted' : 'sl-resp-pending'}`}>
                                {p.confirmed ? 'Confirmed' : 'Unconfirmed'}
                              </span>
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>

                    <div className="sl-proposal-actions">
                      {ex.can_start && (
                        <button
                          type="button"
                          className="btn btn-primary btn-sm"
                          disabled={isBusy}
                          onClick={() =>
                            handleExchangeAction(ex.exchange_id, startSkillLoopExchange, 'Contribution marked as started!')
                          }
                        >
                          <FiPlay /> Mark Started
                        </button>
                      )}
                      {ex.can_complete && (
                        <button
                          type="button"
                          className="btn btn-primary btn-sm"
                          disabled={isBusy}
                          onClick={() =>
                            handleExchangeAction(ex.exchange_id, completeSkillLoopExchange, 'Contribution marked as completed!')
                          }
                        >
                          <FiCheck /> Mark Completed
                        </button>
                      )}
                      {ex.can_confirm && (
                        <button
                          type="button"
                          className="btn btn-primary btn-sm"
                          disabled={isBusy}
                          onClick={() =>
                            handleExchangeAction(ex.exchange_id, confirmSkillLoopExchange, 'Completion confirmed!')
                          }
                        >
                          <FiCheckCircle /> Confirm Completion
                        </button>
                      )}
                      {ex.my_confirmed && ex.status === 'AWAITING_CONFIRMATION' && (
                        <span className="sl-resp-chip sl-resp-accepted">
                          Confirmed · Waiting for other participants
                        </span>
                      )}
                      {ex.can_dispute && (
                        <button
                          type="button"
                          className="btn btn-outline btn-sm"
                          disabled={isBusy}
                          onClick={() => {
                            setDisputeReason('Participant unresponsive');
                            setDisputeDescription('');
                            setDisputeTarget(ex);
                          }}
                        >
                          <FiFlag /> Report Incomplete
                        </button>
                      )}
                      {ex.can_cancel && (
                        <button
                          type="button"
                          className="btn btn-outline btn-sm"
                          style={{ color: 'var(--red)', borderColor: 'var(--red-light)' }}
                          disabled={isBusy}
                          onClick={() => setCancelTarget(ex)}
                        >
                          <FiX /> Cancel Exchange
                        </button>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>

        {/* Exchange History (Step 6) */}
        <div className="sl-card">
          <div className="sl-card-header">
            <div>
              <h2>Exchange History</h2>
              <p className="sl-card-sub">
                Past completed, cancelled, and disputed Skill Loop exchanges.
              </p>
            </div>
          </div>

          {historyExchanges.length === 0 ? (
            <div className="sl-empty-state">
              <p>No past Skill Loop exchanges yet.</p>
            </div>
          ) : (
            <div className="sl-candidates-list">
              {historyExchanges.map((ex) => {
                const badgeClass =
                  ex.status === 'COMPLETED'
                    ? 'matched'
                    : ex.status === 'DISPUTED'
                    ? 'needs-person'
                    : 'sl-state-closed';
                return (
                  <div key={ex.exchange_id} className="sl-candidate-card">
                    <div className="sl-candidate-top">
                      <div>
                        <div className="sl-exchange-id">Exchange #{ex.exchange_id}</div>
                        <div className="sl-candidate-meta">
                          {ex.cycle_length}-Person Loop · Created {new Date(ex.created_at).toLocaleDateString()}
                          {ex.completed_at ? ` · Completed ${new Date(ex.completed_at).toLocaleDateString()}` : ''}
                        </div>
                      </div>
                      <span className={`loop-status-badge ${badgeClass}`}>
                        <span className="dot" />
                        {ex.status}
                      </span>
                    </div>

                    <div className="sl-responses-list">
                      {(ex.participants || []).map((p) => (
                        <span key={p.user_id} className="sl-resp-chip sl-history-chip">
                          {p.display_name}{p.is_you ? ' (You)' : ''}: {p.gives_skill} → {p.receives_skill}
                        </span>
                      ))}
                    </div>

                    {ex.disputes?.length > 0 && (
                      <div className="sl-error-banner" style={{ marginBottom: 0 }}>
                        Dispute: {ex.disputes[0].reason}
                        {ex.disputes[0].description ? ` — ${ex.disputes[0].description}` : ''}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </div>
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

      <ConfirmModal
        isOpen={Boolean(confirmAction)}
        title={confirmAction?.type === 'accept' ? 'Accept Skill Loop Proposal' : 'Reject Skill Loop Proposal'}
        message={
          confirmAction?.type === 'accept'
            ? 'Accepting confirms your willingness to participate in this Skill Loop if all other participants agree.'
            : 'Rejecting this proposal will close it for all participants in the loop.'
        }
        confirmLabel={confirmAction?.type === 'accept' ? 'Confirm Acceptance' : 'Confirm Rejection'}
        confirmVariant={confirmAction?.type === 'accept' ? 'primary' : 'danger'}
        loading={Boolean(respondingId)}
        onConfirm={handleConfirmProposalAction}
        onCancel={() => setConfirmAction(null)}
      />
      <ConfirmModal
        isOpen={Boolean(cancelTarget)}
        title="Cancel Skill Loop Exchange"
        message="Cancelling this exchange will end the active loop for all participants and release everyone back to matching."
        confirmLabel="Confirm Cancellation"
        confirmVariant="danger"
        loading={Boolean(exchangeBusyId)}
        onConfirm={handleConfirmCancelExchange}
        onCancel={() => setCancelTarget(null)}
      />

      {disputeTarget && (
        <div className="sl-modal-backdrop" onClick={() => setDisputeTarget(null)}>
          <div className="sl-modal-card" onClick={(e) => e.stopPropagation()}>
            <h3>Report Incomplete Exchange</h3>
            <p className="sl-card-sub" style={{ marginBottom: 14 }}>
              Exchange #{disputeTarget.exchange_id} will be marked as DISPUTED.
            </p>
            <form onSubmit={handleSubmitDispute} className="sl-dispute-form">
              <div className="sl-field">
                <label>Reason</label>
                <select value={disputeReason} onChange={(e) => setDisputeReason(e.target.value)} required>
                  <option value="Participant unresponsive">Participant unresponsive</option>
                  <option value="Skill session not delivered">Skill session not delivered</option>
                  <option value="Incomplete exchange">Incomplete exchange</option>
                  <option value="Other">Other</option>
                </select>
              </div>
              <div className="sl-field">
                <label>Details (optional)</label>
                <textarea
                  rows={3}
                  value={disputeDescription}
                  onChange={(e) => setDisputeDescription(e.target.value)}
                  placeholder="Describe what happened..."
                />
              </div>
              <div className="sl-proposal-actions" style={{ justifyContent: 'flex-end' }}>
                <button
                  type="button"
                  className="btn btn-outline btn-sm"
                  onClick={() => setDisputeTarget(null)}
                >
                  Close
                </button>
                <button
                  type="submit"
                  className="btn btn-primary btn-sm"
                  disabled={Boolean(exchangeBusyId)}
                >
                  Submit Dispute
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
