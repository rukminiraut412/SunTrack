import { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, CheckCircle2, Mail, MapPin, Phone, Send } from 'lucide-react';
import { mapPublicCompany, publicApi } from '../utils/apiClient';
import { PrimaryButton, SecondaryButton } from '../components/Button';
import { EmptyState } from '../components/EmptyState';
import { getInitials } from '../utils/formatters';

export function CompanyProfile() {
  const { companyId } = useParams();
  const navigate = useNavigate();
  const [company, setCompany] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;
    publicApi
      .getCompany(companyId)
      .then((data) => {
        if (!active) return;
        setCompany(mapPublicCompany(data));
        setError('');
      })
      .catch((err) => {
        if (!active) return;
        setCompany(null);
        setError(err?.message || 'The selected company profile could not be found.');
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [companyId]);

  if (loading) {
    return (
      <div className="public-container">
        <div className="card" style={{ padding: 36, textAlign: 'center', color: 'var(--secondary-text)' }}>
          Loading company profile...
        </div>
      </div>
    );
  }

  if (!company) {
    return (
      <div className="public-container">
        <div className="card">
          <EmptyState
            title="Solar company not found"
            description={error || 'The selected company profile could not be found.'}
            action={
              <SecondaryButton onClick={() => navigate('/companies')}>
                <ArrowLeft size={16} />
                Back to Explore Companies
              </SecondaryButton>
            }
          />
        </div>
      </div>
    );
  }

  const { profile } = company;

  return (
    <div className="public-container">
      <div style={{ marginBottom: 18 }}>
        <SecondaryButton onClick={() => navigate('/companies')}>
          <ArrowLeft size={16} />
          Back to Explore Companies
        </SecondaryButton>
      </div>

      <div
        className="card"
        style={{
          padding: 26,
          marginBottom: 22,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: 20,
          flexWrap: 'wrap',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: 16 }}>
          <div
            className="company-logo-avatar"
            style={{ width: 64, height: 64, fontSize: 20 }}
          >
            {profile.logo ? (
              <img src={profile.logo} alt={profile.name} />
            ) : (
              getInitials(profile.name)
            )}
          </div>
          <div>
            <h1 style={{ fontSize: 24, fontWeight: 700, color: 'var(--primary-navy)' }}>
              {profile.name}
            </h1>
            <div
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: 6,
                color: 'var(--secondary-text)',
                marginTop: 4,
              }}
            >
              <MapPin size={15} />
              <span>{profile.location}</span>
            </div>
          </div>
        </div>

        <PrimaryButton onClick={() => navigate(`/enquiry/${company.id}`)}>
          <Send size={16} />
          Submit Enquiry
        </PrimaryButton>
      </div>

      <div className="detail-grid">
        <div className="card">
          <div className="card-header">
            <h2 className="card-title">About Company</h2>
          </div>
          <div className="card-body">
            <p style={{ color: 'var(--main-text)', lineHeight: 1.7 }}>
              {profile.about || profile.shortDescription}
            </p>
          </div>
        </div>

        <div className="card">
          <div className="card-header">
            <h2 className="card-title">Contact Information</h2>
          </div>
          <div className="card-body">
            <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                <Phone size={16} color="var(--primary-navy)" />
                <span>{profile.contact}</span>
              </div>
              <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                <Mail size={16} color="var(--primary-navy)" />
                <span>{profile.email}</span>
              </div>
              <div style={{ display: 'flex', alignItems: 'flex-start', gap: 10 }}>
                <MapPin
                  size={16}
                  color="var(--primary-navy)"
                  style={{ marginTop: 3, flexShrink: 0 }}
                />
                <span>{profile.address}</span>
              </div>
            </div>
          </div>
        </div>
      </div>

      <div className="detail-grid">
        <div className="card">
          <div className="card-header">
            <h2 className="card-title">Services Offered</h2>
          </div>
          <div className="card-body">
            <div className="service-tags">
              {(profile.services || []).map((svc) => (
                <span key={svc} className="service-tag" style={{ fontSize: 13, padding: '6px 14px' }}>
                  {svc}
                </span>
              ))}
            </div>
          </div>
        </div>

        <div className="card">
          <div className="card-header">
            <h2 className="card-title">Solar Installation Types</h2>
          </div>
          <div className="card-body">
            <ul
              style={{
                margin: 0,
                padding: 0,
                listStyle: 'none',
                display: 'flex',
                flexDirection: 'column',
                gap: 10,
              }}
            >
              {(profile.installationTypes || []).map((item) => (
                <li
                  key={item}
                  style={{ display: 'flex', alignItems: 'center', gap: 8 }}
                >
                  <CheckCircle2 size={16} color="var(--success)" />
                  <span>{item}</span>
                </li>
              ))}
            </ul>
          </div>
        </div>
      </div>
    </div>
  );
}
