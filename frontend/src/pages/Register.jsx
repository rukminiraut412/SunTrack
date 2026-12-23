import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Sun, ArrowLeft } from 'lucide-react';
import { useApp } from '../context/useApp';
import { SERVICE_TYPES } from '../data/sampleData';
import { FormInput } from '../components/FormInput';
import { Button } from '../components/Button';

export function Register() {
  const { registerCompany } = useApp();
  const navigate = useNavigate();

  const [form, setForm] = useState({
    companyName: '',
    ownerName: '',
    email: '',
    contact: '',
    location: '',
    businessAddress: '',
    shortDescription: '',
    services: ['Residential', 'Commercial'],
    password: '',
    confirmPassword: '',
  });
  const [errors, setErrors] = useState({});
  const [submitError, setSubmitError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const handleChange = (e) => {
    const { name, value } = e.target;
    setForm((prev) => ({ ...prev, [name]: value }));
  };

  const toggleService = (service) => {
    setForm((prev) => {
      const exists = prev.services.includes(service);
      return {
        ...prev,
        services: exists
          ? prev.services.filter((s) => s !== service)
          : [...prev.services, service],
      };
    });
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    const nextErrors = {};
    if (!form.companyName.trim() || form.companyName.trim().length < 2) {
      nextErrors.companyName = 'Company name is required (min 2 characters).';
    }
    if (!form.ownerName.trim() || form.ownerName.trim().length < 2) {
      nextErrors.ownerName = 'Owner name is required (min 2 characters).';
    }
    if (!form.email.trim() || !/^\S+@\S+\.\S+$/.test(form.email)) {
      nextErrors.email = 'Please enter a valid email address.';
    }
    if (!form.contact.trim() || form.contact.replace(/\D/g, '').length < 10) {
      nextErrors.contact = 'Enter a valid 10-digit contact number.';
    }
    if (!form.location.trim()) {
      nextErrors.location = 'City / location is required.';
    }
    if (!form.businessAddress.trim() || form.businessAddress.trim().length < 5) {
      nextErrors.businessAddress = 'Business address is required (min 5 characters).';
    }
    if (!form.password || form.password.length < 6) {
      nextErrors.password = 'Password must be at least 6 characters.';
    }
    if (form.confirmPassword !== form.password) {
      nextErrors.confirmPassword = 'Passwords do not match.';
    }

    if (Object.keys(nextErrors).length > 0) {
      setErrors(nextErrors);
      return;
    }

    setErrors({});
    setSubmitError('');
    setSubmitting(true);
    try {
      await registerCompany(form);
      navigate('/portal');
    } catch (err) {
      setSubmitError(
        err?.message || 'Unable to register company. Please check your details.'
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="auth-page">
      <div className="auth-card wide">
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
              Multi-Company Solar Business Platform
            </div>
          </div>
        </div>

        <h1 className="auth-title">Register your solar company</h1>
        <p className="auth-subtitle">
          Create your company portal workspace and automatically list your company
          in SunTrack&apos;s public directory.
        </p>

        <form onSubmit={handleSubmit} noValidate>
          <div className="form-grid">
            <FormInput
              label="Company Name"
              name="companyName"
              value={form.companyName}
              onChange={handleChange}
              placeholder="e.g. Aditya Solar Energy Pvt Ltd"
              required
              error={errors.companyName}
            />
            <FormInput
              label="Owner Name"
              name="ownerName"
              value={form.ownerName}
              onChange={handleChange}
              placeholder="e.g. Suresh Verma"
              required
              error={errors.ownerName}
            />
            <FormInput
              label="Business Email"
              name="email"
              type="email"
              value={form.email}
              onChange={handleChange}
              placeholder="owner@company.in"
              required
              error={errors.email}
            />
            <FormInput
              label="Contact Number"
              name="contact"
              value={form.contact}
              onChange={handleChange}
              placeholder="+91 98200 12345"
              required
              error={errors.contact}
            />
            <FormInput
              label="City / Location"
              name="location"
              value={form.location}
              onChange={handleChange}
              placeholder="e.g. Pune"
              required
              error={errors.location}
            />
            <FormInput
              label="Business Address"
              name="businessAddress"
              value={form.businessAddress}
              onChange={handleChange}
              placeholder="Office number, street, city, state"
              required
              error={errors.businessAddress}
            />
            <FormInput
              label="Short Description"
              name="shortDescription"
              value={form.shortDescription}
              onChange={handleChange}
              placeholder="Brief overview shown in Explore Companies"
              className="form-full"
            />
            <div className="form-group form-full">
              <label className="form-label">Services Offered</label>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10 }}>
                {SERVICE_TYPES.map((svc) => (
                  <label
                    key={svc}
                    style={{
                      display: 'inline-flex',
                      alignItems: 'center',
                      gap: 6,
                      fontSize: 13,
                      cursor: 'pointer',
                    }}
                  >
                    <input
                      type="checkbox"
                      checked={form.services.includes(svc)}
                      onChange={() => toggleService(svc)}
                    />
                    <span>{svc}</span>
                  </label>
                ))}
              </div>
            </div>
            <FormInput
              label="Password"
              name="password"
              type="password"
              value={form.password}
              onChange={handleChange}
              placeholder="Minimum 6 characters"
              required
              error={errors.password}
            />
            <FormInput
              label="Confirm Password"
              name="confirmPassword"
              type="password"
              value={form.confirmPassword}
              onChange={handleChange}
              placeholder="Re-enter password"
              required
              error={errors.confirmPassword}
            />
          </div>

          {submitError && (
            <div
              role="alert"
              style={{
                marginTop: 16,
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

          <Button
            type="submit"
            variant="primary"
            disabled={submitting}
            style={{ width: '100%', marginTop: 22 }}
          >
            {submitting ? 'Registering Company...' : 'Register Company'}
          </Button>
        </form>

        <div className="auth-footer">
          Already have a SunTrack company account?{' '}
          <Link to="/login" className="auth-link">
            Company Login
          </Link>
        </div>
      </div>
    </div>
  );
}
