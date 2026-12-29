import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { FiEye, FiEyeOff } from 'react-icons/fi';
import { LuArrowLeftRight } from 'react-icons/lu';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import './AuthPages.css';

export default function RegisterPage() {
  const { register } = useAuth();
  const toast = useToast();
  const navigate = useNavigate();
  const [form, setForm] = useState({
    first_name: '',
    last_name: '',
    email: '',
    password: '',
    location_name: '',
    skills_offering: '',
    skills_seeking: '',
  });
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const handleChange = (e) => {
    setForm((prev) => ({ ...prev, [e.target.name]: e.target.value }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');

    if (!form.first_name.trim()) {
      setError('First name is required.');
      return;
    }
    if (!form.email.trim()) {
      setError('Email is required.');
      return;
    }
    if (form.password.length < 6) {
      setError('Password must be at least 6 characters.');
      return;
    }

    setSubmitting(true);
    try {
      await register({
        ...form,
        email: form.email.trim(),
      });
      toast.success('Account created! Welcome to LocalSwap.');
      navigate('/', { replace: true });
    } catch (err) {
      const msg = err.response?.data?.error || 'Registration failed. Please try again.';
      setError(msg);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="auth-page">
      <div className="auth-card" style={{ maxWidth: 480 }}>
        <div className="auth-logo">
          <div className="auth-logo-icon">
            <LuArrowLeftRight />
          </div>
          <span className="auth-logo-text">LocalSwap</span>
        </div>

        <h1 className="auth-title">Create your account</h1>
        <p className="auth-subtitle">Join your local skill-bartering community</p>

        <form className="auth-form" onSubmit={handleSubmit}>
          {error && <div className="auth-error">{error}</div>}

          <div className="auth-row">
            <div className="auth-field">
              <label htmlFor="reg-first">First name *</label>
              <input
                id="reg-first"
                name="first_name"
                type="text"
                placeholder="Alex"
                value={form.first_name}
                onChange={handleChange}
              />
            </div>
            <div className="auth-field">
              <label htmlFor="reg-last">Last name</label>
              <input
                id="reg-last"
                name="last_name"
                type="text"
                placeholder="Rivera"
                value={form.last_name}
                onChange={handleChange}
              />
            </div>
          </div>

          <div className="auth-field">
            <label htmlFor="reg-email">Email *</label>
            <input
              id="reg-email"
              name="email"
              type="email"
              placeholder="alex@example.com"
              value={form.email}
              onChange={handleChange}
              autoComplete="email"
            />
          </div>

          <div className="auth-field">
            <label htmlFor="reg-password">Password *</label>
            <div className="auth-input-wrap">
              <input
                id="reg-password"
                name="password"
                type={showPassword ? 'text' : 'password'}
                placeholder="Minimum 6 characters"
                value={form.password}
                onChange={handleChange}
                autoComplete="new-password"
              />
              <button
                type="button"
                className="auth-eye-btn"
                onClick={() => setShowPassword((prev) => !prev)}
                aria-label={showPassword ? 'Hide password' : 'Show password'}
              >
                {showPassword ? <FiEyeOff /> : <FiEye />}
              </button>
            </div>
          </div>

          <div className="auth-field">
            <label htmlFor="reg-location">City / Neighbourhood</label>
            <input
              id="reg-location"
              name="location_name"
              type="text"
              placeholder="e.g., Downtown, Mission District"
              value={form.location_name}
              onChange={handleChange}
            />
          </div>

          <div className="auth-row">
            <div className="auth-field">
              <label htmlFor="reg-offer">Skills you offer</label>
              <input
                id="reg-offer"
                name="skills_offering"
                type="text"
                placeholder="e.g., Guitar, Python"
                value={form.skills_offering}
                onChange={handleChange}
              />
            </div>
            <div className="auth-field">
              <label htmlFor="reg-seek">Skills you want</label>
              <input
                id="reg-seek"
                name="skills_seeking"
                type="text"
                placeholder="e.g., Spanish, Yoga"
                value={form.skills_seeking}
                onChange={handleChange}
              />
            </div>
          </div>

          <button type="submit" className="auth-submit" disabled={submitting}>
            {submitting ? 'Creating account...' : 'Create Account'}
          </button>
        </form>

        <div className="auth-footer">
          Already have an account? <Link to="/login">Sign in</Link>
        </div>
      </div>
    </div>
  );
}
