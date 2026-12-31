import { useState, useEffect, useRef, useCallback } from 'react';
import { getCurrentUser, updateCurrentUser, uploadCommunityImage } from '../services/api';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import Cropper from 'react-easy-crop';
import getCroppedImg from '../utils/cropImage';
import './ProfilePage.css';

const PREDEFINED_AVATARS = Array.from({ length: 60 }, (_, i) => `/avatars/avatar_${i + 1}.png`);

export default function ProfilePage() {
  const { refreshUser } = useAuth();
  const toast = useToast();

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [showPhotoModal, setShowPhotoModal] = useState(false);
  const [validationError, setValidationError] = useState('');

  const [newOfferedSkill, setNewOfferedSkill] = useState('');
  const [isAddingOffered, setIsAddingOffered] = useState(false);
  const [newSeekingSkill, setNewSeekingSkill] = useState('');
  const [isAddingSeeking, setIsAddingSeeking] = useState(false);

  // Cropper state
  const [imageSrc, setImageSrc] = useState(null);
  const [crop, setCrop] = useState({ x: 0, y: 0 });
  const [zoom, setZoom] = useState(1);
  const [croppedAreaPixels, setCroppedAreaPixels] = useState(null);
  const [isCropping, setIsCropping] = useState(false);

  const fileInputRef = useRef(null);
  const [stats, setStats] = useState({
    total_exchanges: 0,
    active_exchanges: 0,
    completed_exchanges: 0,
    rating: 0,
  });
  const [user, setUser] = useState({
    first_name: '',
    last_name: '',
    headline: '',
    bio: '',
    location_name: '',
    barter_radius: '',
    preferred_times: '',
    portfolio_link: '',
    skills_offering: [],
    skills_seeking: [],
    show_exact_location: true,
    email_notifications: true,
    automatic_rating_reminders: true,
    avatar_url: '',
  });

  const loadUser = useCallback(async () => {
    try {
      const res = await getCurrentUser();
      const data = res.data;

      let first = '';
      let last = '';
      if (data.display_name) {
        const parts = data.display_name.split(' ');
        first = parts[0] || '';
        last = parts.slice(1).join(' ') || '';
      }

      setUser({
        first_name: data.first_name || first,
        last_name: data.last_name || last,
        headline: data.headline || data.level || '',
        bio: data.bio || '',
        location_name: data.location_name || '',
        barter_radius: data.barter_radius || '10 km',
        preferred_times: data.preferred_times || 'Weeknights after 6pm - Weekends',
        portfolio_link: data.portfolio_link || '',
        skills_offering: data.skills_offering || [],
        skills_seeking: data.skills_seeking || [],
        show_exact_location: data.show_exact_location !== false,
        email_notifications: data.email_notifications !== false,
        automatic_rating_reminders: data.automatic_rating_reminders !== false,
        avatar_url: data.avatar_url || '',
      });
      setStats({
        total_exchanges: data.total_exchanges || 0,
        active_exchanges: data.active_exchanges || 0,
        completed_exchanges: data.completed_exchanges || 0,
        rating: data.rating || 0,
      });
      setValidationError('');
    } catch (err) {
      console.error('Failed to load profile', err);
      toast.error('Failed to load profile.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadUser();
  }, [loadUser]);

  const handleChange = (e) => {
    const { name, value, type, checked } = e.target;
    setUser((prev) => ({
      ...prev,
      [name]: type === 'checkbox' ? checked : value,
    }));
  };

  const handleAvatarSelect = (url) => {
    setUser((prev) => ({ ...prev, avatar_url: url }));
    setShowPhotoModal(false);
    resetCropState();
  };

  const handleFileUpload = (e) => {
    if (e.target.files && e.target.files.length > 0) {
      const file = e.target.files[0];
      const reader = new FileReader();
      reader.addEventListener('load', () => {
        setImageSrc(reader.result);
        setIsCropping(true);
      });
      reader.readAsDataURL(file);
      e.target.value = '';
    }
  };

  const onCropComplete = useCallback((croppedArea, croppedAreaPixels) => {
    setCroppedAreaPixels(croppedAreaPixels);
  }, []);

  const resetCropState = () => {
    setImageSrc(null);
    setIsCropping(false);
    setCrop({ x: 0, y: 0 });
    setZoom(1);
  };

  const showCroppedImage = async () => {
    try {
      setSaving(true);
      const croppedImageBlob = await getCroppedImg(imageSrc, croppedAreaPixels);
      const file = new File([croppedImageBlob], 'avatar.png', { type: 'image/png' });
      const res = await uploadCommunityImage(file);
      setUser((prev) => ({ ...prev, avatar_url: res.data.image_url }));
      setShowPhotoModal(false);
      resetCropState();
      toast.success('Photo cropped! Click Save profile to apply.');
    } catch (e) {
      console.error(e);
      toast.error('Failed to crop and upload image.');
    } finally {
      setSaving(false);
    }
  };

  const handleRemoveOfferedSkill = (index) => {
    setUser((prev) => ({
      ...prev,
      skills_offering: prev.skills_offering.filter((_, i) => i !== index),
    }));
  };

  const handleRemoveSeekingSkill = (index) => {
    setUser((prev) => ({
      ...prev,
      skills_seeking: prev.skills_seeking.filter((_, i) => i !== index),
    }));
  };

  const handleAddOfferedSkill = () => {
    if (newOfferedSkill.trim()) {
      setUser((prev) => ({
        ...prev,
        skills_offering: [...prev.skills_offering, newOfferedSkill.trim()],
      }));
      setNewOfferedSkill('');
      setIsAddingOffered(false);
    }
  };

  const handleAddSeekingSkill = () => {
    if (newSeekingSkill.trim()) {
      setUser((prev) => ({
        ...prev,
        skills_seeking: [...prev.skills_seeking, newSeekingSkill.trim()],
      }));
      setNewSeekingSkill('');
      setIsAddingSeeking(false);
    }
  };

  const handleDiscard = async () => {
    await loadUser();
    toast.info('Changes discarded');
  };

  const handleSave = async () => {
    setValidationError('');
    if (!user.first_name.trim()) {
      setValidationError('First name is required.');
      toast.error('First name is required.');
      return;
    }

    setSaving(true);
    try {
      const display_name = `${user.first_name.trim()} ${user.last_name.trim()}`.trim();
      await updateCurrentUser({
        ...user,
        first_name: user.first_name.trim(),
        last_name: user.last_name.trim(),
        display_name,
      });
      await refreshUser();
      toast.success('Profile updated successfully!');
    } catch (err) {
      const msg = err.response?.data?.error || 'Failed to update profile.';
      setValidationError(msg);
      toast.error(msg);
    } finally {
      setSaving(false);
    }
  };

  if (loading) return <div style={{ padding: '2rem', color: 'var(--gray-500)' }}>Loading profile...</div>;

  return (
    <div className="profile-page">
      <div className="profile-header-main">
        <div>
          <h1>Edit Profile</h1>
          <p className="subtitle">
            Update your public details, preferred barter radius, skills and preferences in one compact view.
          </p>
        </div>
        <div className="rating-badge">
          ★ {stats.rating} · {stats.completed_exchanges} completed · {stats.active_exchanges} active
        </div>
      </div>

      {validationError && (
        <div style={{ background: 'var(--red-light)', color: 'var(--red)', padding: '10px 14px', borderRadius: 8, marginBottom: 16, fontSize: '0.9rem' }}>
          {validationError}
        </div>
      )}

      <div className="profile-content">
        <div className="profile-left">
          {/* Public Profile */}
          <section className="profile-card">
            <div className="card-header">
              <div>
                <h2>Public profile</h2>
                <p>What neighbours see when they view your barter profile.</p>
              </div>
              <span className="visibility-badge">Profile visible</span>
            </div>

            <div className="public-profile-body">
              <div className="avatar-section">
                <img src={user.avatar_url || '/default-avatar.png'} alt="Profile" />
                <button className="change-photo-btn" onClick={() => setShowPhotoModal(true)}>
                  Change photo
                </button>
              </div>

              <div className="form-fields">
                <div className="form-row">
                  <div className="form-group">
                    <label>First name *</label>
                    <input
                      type="text"
                      name="first_name"
                      value={user.first_name}
                      onChange={handleChange}
                    />
                  </div>
                  <div className="form-group">
                    <label>Last name</label>
                    <input
                      type="text"
                      name="last_name"
                      value={user.last_name}
                      onChange={handleChange}
                    />
                  </div>
                </div>

                <div className="form-group">
                  <label>Profile headline</label>
                  <input
                    type="text"
                    name="headline"
                    value={user.headline}
                    onChange={handleChange}
                  />
                </div>

                <div className="form-group">
                  <label>Portfolio / website link</label>
                  <input
                    type="text"
                    name="portfolio_link"
                    placeholder="https://yourportfolio.com"
                    value={user.portfolio_link}
                    onChange={handleChange}
                  />
                </div>

                <div className="form-group">
                  <label>Short bio</label>
                  <textarea
                    name="bio"
                    value={user.bio}
                    onChange={handleChange}
                    rows="3"
                  />
                </div>
              </div>
            </div>
          </section>

          {/* Location & Availability */}
          <section className="profile-card">
            <div className="card-header">
              <div>
                <h2>Location & availability</h2>
                <p>Helps match you with neighbours close enough to barter.</p>
              </div>
              <span className="visibility-badge local-only">Local only</span>
            </div>

            <div className="form-fields">
              <div className="form-row">
                <div className="form-group flex-2">
                  <label>City / neighbourhood</label>
                  <div className="input-with-icon">
                    <span className="icon">📍</span>
                    <input
                      type="text"
                      name="location_name"
                      value={user.location_name}
                      onChange={handleChange}
                    />
                  </div>
                </div>
                <div className="form-group flex-1">
                  <label>Barter radius (km)</label>
                  <input
                    type="text"
                    name="barter_radius"
                    value={user.barter_radius}
                    onChange={handleChange}
                  />
                </div>
              </div>

              <div className="form-group">
                <label>Preferred barter times</label>
                <input
                  type="text"
                  name="preferred_times"
                  value={user.preferred_times}
                  onChange={handleChange}
                />
              </div>
            </div>
          </section>
        </div>

        <div className="profile-right">
          {/* Skills & proficiency */}
          <section className="profile-card">
            <div className="card-header">
              <div>
                <h2>Skills & proficiency</h2>
                <p>List what you offer and what you hope to learn or receive in return.</p>
              </div>
            </div>

            <div className="skills-row">
              <div className="skills-col">
                <label>Skills I offer</label>
                <div className="skills-list">
                  {user.skills_offering.map((skill, idx) => (
                    <div key={idx} className="skill-item">
                      <span>{typeof skill === 'string' ? skill : skill.name}</span>
                      <div className="skill-right">
                        {typeof skill === 'object' && skill.level && (
                          <span className="skill-level">{skill.level}</span>
                        )}
                        <button className="remove-skill" onClick={() => handleRemoveOfferedSkill(idx)}>✕</button>
                      </div>
                    </div>
                  ))}
                </div>
                {isAddingOffered ? (
                  <div className="add-skill-inline">
                    <input
                      type="text"
                      value={newOfferedSkill}
                      onChange={(e) => setNewOfferedSkill(e.target.value)}
                      placeholder="e.g. Web Design"
                      autoFocus
                      onKeyDown={(e) => {
                        if (e.key === 'Enter') handleAddOfferedSkill();
                        if (e.key === 'Escape') setIsAddingOffered(false);
                      }}
                    />
                    <button className="btn-save btn-sm" onClick={handleAddOfferedSkill}>Add</button>
                    <button className="btn-discard btn-sm" onClick={() => setIsAddingOffered(false)}>Cancel</button>
                  </div>
                ) : (
                  <button className="add-skill-btn" onClick={() => setIsAddingOffered(true)}>
                    ⊕ Add another offered skill
                  </button>
                )}
              </div>

              <div className="skills-col">
                <label>Skills I seek</label>
                <div className="skills-list">
                  {user.skills_seeking.map((skill, idx) => (
                    <div key={idx} className="skill-item">
                      <span>{typeof skill === 'string' ? skill : skill.name}</span>
                      <button className="remove-skill" onClick={() => handleRemoveSeekingSkill(idx)}>✕</button>
                    </div>
                  ))}
                </div>
                {isAddingSeeking ? (
                  <div className="add-skill-inline">
                    <input
                      type="text"
                      value={newSeekingSkill}
                      onChange={(e) => setNewSeekingSkill(e.target.value)}
                      placeholder="e.g. Photography"
                      autoFocus
                      onKeyDown={(e) => {
                        if (e.key === 'Enter') handleAddSeekingSkill();
                        if (e.key === 'Escape') setIsAddingSeeking(false);
                      }}
                    />
                    <button className="btn-save btn-sm" onClick={handleAddSeekingSkill}>Add</button>
                    <button className="btn-discard btn-sm" onClick={() => setIsAddingSeeking(false)}>Cancel</button>
                  </div>
                ) : (
                  <button className="add-skill-btn" onClick={() => setIsAddingSeeking(true)}>
                    ⊕ Add desired skill
                  </button>
                )}
              </div>
            </div>
          </section>

          {/* Privacy & notifications */}
          <section className="profile-card">
            <div className="card-header">
              <div>
                <h2>Privacy & notifications</h2>
                <p>Control what other members see and how you are notified.</p>
              </div>
            </div>

            <div className="toggles-list">
              <div className="toggle-item">
                <div className="toggle-info">
                  <h3>Show exact location</h3>
                  <p>When off, others only see your rough area.</p>
                </div>
                <label className="switch">
                  <input
                    type="checkbox"
                    name="show_exact_location"
                    checked={user.show_exact_location}
                    onChange={handleChange}
                  />
                  <span className="slider round"></span>
                </label>
              </div>

              <div className="toggle-item">
                <div className="toggle-info">
                  <h3>Email notifications</h3>
                  <p>New barter requests, messages and reviews.</p>
                </div>
                <label className="switch">
                  <input
                    type="checkbox"
                    name="email_notifications"
                    checked={user.email_notifications}
                    onChange={handleChange}
                  />
                  <span className="slider round"></span>
                </label>
              </div>

              <div className="toggle-item">
                <div className="toggle-info">
                  <h3>Automatic rating reminders</h3>
                  <p>Remind both sides to leave a rating after an exchange.</p>
                </div>
                <label className="switch">
                  <input
                    type="checkbox"
                    name="automatic_rating_reminders"
                    checked={user.automatic_rating_reminders}
                    onChange={handleChange}
                  />
                  <span className="slider round"></span>
                </label>
              </div>
            </div>
          </section>
        </div>
      </div>

      <div className="profile-actions">
        <button className="btn-discard" onClick={handleDiscard} disabled={saving}>
          Discard
        </button>
        <button className="btn-save" onClick={handleSave} disabled={saving}>
          {saving ? 'Saving...' : 'Save profile'}
        </button>
      </div>

      {showPhotoModal && (
        <div className="modal-overlay" onClick={() => { setShowPhotoModal(false); resetCropState(); }}>
          <div className="photo-modal" onClick={(e) => e.stopPropagation()}>
            <h3>Change Profile Photo</h3>

            {isCropping && imageSrc ? (
              <>
                <p className="modal-subtitle">Drag to adjust and zoom the image to crop.</p>
                <div className="crop-container">
                  <Cropper
                    image={imageSrc}
                    crop={crop}
                    zoom={zoom}
                    aspect={1}
                    cropShape="round"
                    showGrid={false}
                    onCropChange={setCrop}
                    onCropComplete={onCropComplete}
                    onZoomChange={setZoom}
                  />
                </div>
                <div className="zoom-controls">
                  <label>Zoom</label>
                  <input
                    type="range"
                    value={zoom}
                    min={1}
                    max={3}
                    step={0.1}
                    onChange={(e) => setZoom(e.target.value)}
                  />
                </div>
                <div className="modal-actions mt-4">
                  <button className="btn-discard" onClick={resetCropState}>Back</button>
                  <button className="btn-save" onClick={showCroppedImage} style={{ marginLeft: '0.5rem' }} disabled={saving}>
                    {saving ? 'Uploading...' : 'Apply Crop'}
                  </button>
                </div>
              </>
            ) : (
              <>
                <p className="modal-subtitle">Choose an avatar or upload your own photo.</p>
                <div className="avatar-grid">
                  {PREDEFINED_AVATARS.map((url) => (
                    <img
                      key={url}
                      src={url}
                      alt="avatar"
                      className={user.avatar_url === url ? 'avatar-option selected' : 'avatar-option'}
                      onClick={() => handleAvatarSelect(url)}
                    />
                  ))}
                </div>

                <div className="upload-section">
                  <span>Or upload your own:</span>
                  <button onClick={() => fileInputRef.current.click()} className="btn-upload">Upload Photo</button>
                  <input type="file" ref={fileInputRef} onChange={handleFileUpload} accept="image/*" style={{ display: 'none' }} />
                </div>

                <div className="modal-actions">
                  <button className="btn-discard" onClick={() => setShowPhotoModal(false)}>Cancel</button>
                </div>
              </>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
