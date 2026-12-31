import { useState, useEffect } from 'react';
import { FiX } from 'react-icons/fi';
import { createExchange, getUsers } from '../services/api';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import './Modal.css';

export default function ProposeSwapModal({
  isOpen,
  onClose,
  targetUser = null,
  onSuccess,
}) {
  const { currentUser } = useAuth();
  const toast = useToast();
  const [users, setUsers] = useState([]);
  const [recipientId, setRecipientId] = useState('');
  const [offeringSkill, setOfferingSkill] = useState('');
  const [receivingSkill, setReceivingSkill] = useState('');
  const [estimatedValue, setEstimatedValue] = useState('1 hour');
  const [skillLevel, setSkillLevel] = useState('Intermediate');
  const [notes, setNotes] = useState('');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (!isOpen) return;
    setError('');
    setNotes('');
    setEstimatedValue('1 hour');
    setSkillLevel('Intermediate');

    const myDefaultOffer = currentUser?.skills_offering?.[0];
    setOfferingSkill(typeof myDefaultOffer === 'string' ? myDefaultOffer : (myDefaultOffer?.name || ''));

    if (targetUser) {
      setRecipientId(targetUser._id);
      const theirOffer = targetUser.skills_offering?.[0];
      setReceivingSkill(typeof theirOffer === 'string' ? theirOffer : (theirOffer?.name || ''));
    } else {
      setRecipientId('');
      setReceivingSkill('');
      getUsers()
        .then((res) => {
          setUsers(res.data.filter((u) => u._id !== currentUser?._id));
        })
        .catch(() => {
          setError('Could not load community members.');
        });
    }
  }, [isOpen, targetUser, currentUser]);

  if (!isOpen) return null;

  const selectedRecipient = targetUser || users.find((u) => u._id === recipientId);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');

    if (!recipientId) {
      setError('Please select a member to swap with.');
      return;
    }
    if (!offeringSkill.trim() || !receivingSkill.trim()) {
      setError('Please specify both the skill you offer and the skill you want.');
      return;
    }

    setSubmitting(true);
    try {
      const res = await createExchange({
        receiving_user: recipientId,
        offering_skill: offeringSkill.trim(),
        receiving_skill: receivingSkill.trim(),
        estimated_value: estimatedValue.trim() || '1 hour',
        skill_level: skillLevel,
        notes: notes.trim(),
      });
      toast.success('Exchange request sent successfully!');
      if (onSuccess) onSuccess(res.data);
      onClose();
    } catch (err) {
      const msg = err.response?.data?.error || 'Failed to send exchange request.';
      setError(msg);
      toast.error(msg);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="ls-modal-overlay" onClick={onClose}>
      <div className="ls-modal" onClick={(e) => e.stopPropagation()}>
        <div className="ls-modal-header">
          <h3>Propose Skill Swap</h3>
          <button className="ls-modal-close" onClick={onClose} aria-label="Close">
            <FiX />
          </button>
        </div>

        <form onSubmit={handleSubmit}>
          <div className="ls-modal-body">
            {error && <div className="ls-error-text">{error}</div>}

            {!targetUser ? (
              <div className="ls-form-group">
                <label>Swap with</label>
                <select
                  value={recipientId}
                  onChange={(e) => {
                    const id = e.target.value;
                    setRecipientId(id);
                    const found = users.find((u) => u._id === id);
                    if (found?.skills_offering?.[0]) {
                      const s = found.skills_offering[0];
                      setReceivingSkill(typeof s === 'string' ? s : s.name || '');
                    }
                  }}
                >
                  <option value="">Select a community member...</option>
                  {users.map((u) => {
                    const skillNames = (u.skills_offering || [])
                      .map((s) => (typeof s === 'string' ? s : s?.name || ''))
                      .filter(Boolean);
                    return (
                      <option key={u._id} value={u._id}>
                        {u.display_name} ({skillNames.join(', ') || 'Member'})
                      </option>
                    );
                  })}
                </select>
              </div>
            ) : (
              <div style={{ display: 'flex', alignItems: 'center', gap: 10, padding: '8px 12px', background: 'var(--gray-50)', borderRadius: 'var(--radius-md)' }}>
                <img
                  src={targetUser.avatar_url || '/default-avatar.png'}
                  alt={targetUser.display_name}
                  style={{ width: 40, height: 40, borderRadius: '50%', objectFit: 'cover' }}
                />
                <div>
                  <div style={{ fontWeight: 600, color: 'var(--gray-900)' }}>{targetUser.display_name}</div>
                  <div style={{ fontSize: '0.8rem', color: 'var(--gray-500)' }}>{targetUser.location_name || 'Local member'}</div>
                </div>
              </div>
            )}

            <div className="ls-form-group">
              <label>Skill you offer</label>
              <input
                type="text"
                placeholder="e.g., Web Design, Gardening"
                value={offeringSkill}
                onChange={(e) => setOfferingSkill(e.target.value)}
              />
            </div>

            <div className="ls-form-group">
              <label>
                Skill you want from {selectedRecipient?.display_name || 'them'}
              </label>
              <input
                type="text"
                placeholder="e.g., Carpentry, Piano Lessons"
                value={receivingSkill}
                onChange={(e) => setReceivingSkill(e.target.value)}
              />
            </div>

            <div className="ls-form-row">
              <div className="ls-form-group">
                <label>Estimated duration</label>
                <input
                  type="text"
                  placeholder="e.g., 2 hours"
                  value={estimatedValue}
                  onChange={(e) => setEstimatedValue(e.target.value)}
                />
              </div>
              <div className="ls-form-group">
                <label>Skill level</label>
                <select value={skillLevel} onChange={(e) => setSkillLevel(e.target.value)}>
                  <option value="Beginner">Beginner</option>
                  <option value="Intermediate">Intermediate</option>
                  <option value="Advanced">Advanced</option>
                </select>
              </div>
            </div>

            <div className="ls-form-group">
              <label>Message / proposal note (optional)</label>
              <textarea
                rows={3}
                placeholder="Suggest a day, time, or details for the swap..."
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
              />
            </div>
          </div>

          <div className="ls-modal-footer">
            <button type="button" className="btn btn-outline" onClick={onClose} disabled={submitting}>
              Cancel
            </button>
            <button type="submit" className="btn btn-primary" disabled={submitting}>
              {submitting ? 'Sending...' : 'Send Request'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
