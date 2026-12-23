import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Sun, ArrowLeft } from 'lucide-react';
import { useApp } from '../context/useApp';
import { FormInput } from '../components/FormInput';
import { Button } from '../components/Button';

export function CustomerLogin() {
  const { loginCustomerByCredential } = useApp();
  const navigate = useNavigate();

  const [identifier, setIdentifier] = useState('');
  const [accessCode, setAccessCode] = useState('');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!identifier.trim()) {
      setError('Enter your registered email address or mobile number.');
      return;
    }
    if (!accessCode.trim() || accessCode.trim().length < 3) {
      setError('Enter your access token, customer ID, or enquiry reference ID.');
      return;
    }

    setError('');
    setSubmitting(true);
    try {
      await loginCustomerByCredential(identifier.trim(), accessCode.trim());
      navigate('/customer');
    } catch (err) {
      setError(
        err?.message ||
          'No matching customer record found. Check your email/mobile and access code.'
      );
    } finally {
      setSubmitting(false);
    }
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
              Customer Portal Access
            </div>
          </div>
        </div>

        <h1 className="auth-title">Track Your Solar Enquiry</h1>
        <p className="auth-subtitle">
          Sign in with the email or mobile number used in your enquiry, or open
          your unique customer access link.
        </p>

        <form onSubmit={handleSubmit} noValidate>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
            <FormInput
              label="Registered Email or Mobile Number"
              name="identifier"
              value={identifier}
              onChange={(e) => setIdentifier(e.target.value)}
              placeholder="e.g. amit.kulkarni@gmail.com"
              required
            />
            <FormInput
              label="Access Token or Reference ID"
              name="accessCode"
              value={accessCode}
              onChange={(e) => setAccessCode(e.target.value)}
              placeholder="e.g. ENQ-101, CUST-101, or st-..."
              hint="Verification code from your enquiry confirmation or access link"
              required
            />
            {error && <span className="form-error">{error}</span>}
          </div>

          <Button
            type="submit"
            variant="primary"
            disabled={submitting}
            style={{ width: '100%', marginTop: 18 }}
          >
            {submitting ? 'Verifying...' : 'Open Customer Portal'}
          </Button>
        </form>

        <div className="auth-footer">
          Haven&apos;t requested solar yet?{' '}
          <Link to="/companies" className="auth-link">
            Explore Solar Companies
          </Link>
        </div>
      </div>
    </div>
  );
}
