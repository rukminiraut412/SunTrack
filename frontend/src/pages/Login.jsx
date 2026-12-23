import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Sun, ArrowLeft } from 'lucide-react';
import { useApp } from '../context/useApp';
import { FormInput } from '../components/FormInput';
import { Button } from '../components/Button';
import { Modal } from '../components/Modal';

export function Login() {
  const { login, addToast } = useApp();
  const navigate = useNavigate();

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [rememberMe, setRememberMe] = useState(true);
  const [errors, setErrors] = useState({});
  const [submitError, setSubmitError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const [forgotOpen, setForgotOpen] = useState(false);
  const [resetEmail, setResetEmail] = useState('');
  const [resetError, setResetError] = useState('');

  const handleSubmit = async (e) => {
    e.preventDefault();
    const nextErrors = {};
    if (!email.trim() || !/^\S+@\S+\.\S+$/.test(email)) {
      nextErrors.email = 'Please enter a valid email address.';
    }
    if (!password || password.length < 4) {
      nextErrors.password = 'Password must be at least 4 characters.';
    }
    if (Object.keys(nextErrors).length > 0) {
      setErrors(nextErrors);
      return;
    }

    setErrors({});
    setSubmitError('');
    setSubmitting(true);
    try {
      await login(email.trim(), password);
      navigate('/portal');
    } catch (err) {
      setSubmitError(err?.message || 'Unable to sign in. Please check your credentials.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleForgotSubmit = (e) => {
    e.preventDefault();
    if (!resetEmail.trim() || !/^\S+@\S+\.\S+$/.test(resetEmail)) {
      setResetError('Enter a valid email address.');
      return;
    }
    setResetError('');
    setForgotOpen(false);
    setResetEmail('');
    addToast(`Password reset instructions sent to ${resetEmail.trim()}`, 'info');
  };

  return (
    <div className="auth-page">
      <div className="auth-card">
        <div style={{ marginBottom: 18 }}>
          <Link
            to="/"
            className="auth-link"
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: 6,
              fontSize: 13,
            }}
          >
            <ArrowLeft size={14} />
            Back to SunTrack Public Website
          </Link>
        </div>

        <div className="auth-brand">
          <div className="sidebar-logo-mark">
            <Sun size={20} strokeWidth={2.4} />
          </div>
          <div>
            <div style={{ fontSize: 18, fontWeight: 700, color: 'var(--primary-navy)' }}>
              SunTrack
            </div>
            <div style={{ fontSize: 12, color: 'var(--secondary-text)' }}>
              Company Management Portal Login
            </div>
          </div>
        </div>

        <h1 className="auth-title">Company Admin Login</h1>
        <p className="auth-subtitle">
          Authorized solar company administrators sign in here to manage
          enquiries, customers, quotations, and projects.
        </p>

        <form onSubmit={handleSubmit} noValidate>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
            <FormInput
              label="Company Admin Email"
              name="email"
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="admin@solarcompany.in"
              required
              error={errors.email}
            />
            <FormInput
              label="Password"
              name="password"
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Enter your password"
              required
              error={errors.password}
            />
          </div>

          {submitError && (
            <div
              role="alert"
              style={{
                marginTop: 14,
                padding: '10px 12px',
                borderRadius: 'var(--radius-md)',
                backgroundColor: 'var(--danger-bg)',
                color: 'var(--danger)',
                fontSize: 13,
                fontWeight: 500,
              }}
            >
              {submitError}
            </div>
          )}

          <div className="auth-row">
            <label className="auth-checkbox">
              <input
                type="checkbox"
                checked={rememberMe}
                onChange={(e) => setRememberMe(e.target.checked)}
              />
              <span>Remember me</span>
            </label>
            <button
              type="button"
              className="auth-link"
              onClick={() => setForgotOpen(true)}
            >
              Forgot password?
            </button>
          </div>

          <Button
            type="submit"
            variant="primary"
            disabled={submitting}
            style={{ width: '100%' }}
          >
            {submitting ? 'Signing in...' : 'Login to Company Portal'}
          </Button>
        </form>

        <div className="auth-footer">
          New solar company?{' '}
          <Link to="/register" className="auth-link">
            Register your company
          </Link>
        </div>
      </div>

      <Modal
        isOpen={forgotOpen}
        onClose={() => setForgotOpen(false)}
        title="Reset Password"
        size="sm"
      >
        <form onSubmit={handleForgotSubmit} noValidate>
          <p style={{ color: 'var(--secondary-text)', marginBottom: 16 }}>
            Enter your registered company admin email and we will send password
            reset instructions.
          </p>
          <FormInput
            label="Registered Email"
            name="resetEmail"
            type="email"
            value={resetEmail}
            onChange={(e) => setResetEmail(e.target.value)}
            placeholder="name@solarcompany.in"
            required
            error={resetError}
          />
          <div className="form-actions">
            <Button variant="secondary" onClick={() => setForgotOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" variant="primary">
              Send Reset Link
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
