import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  ArrowRight,
  Building2,
  CheckCircle2,
  MapPin,
  Search,
  Send,
  ShieldCheck,
} from 'lucide-react';
import { mapPublicCompany, publicApi } from '../utils/apiClient';
import { Button, PrimaryButton, SecondaryButton } from '../components/Button';
import { getInitials } from '../utils/formatters';

export function PublicHome() {
  const navigate = useNavigate();
  const [companies, setCompanies] = useState([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState('');

  useEffect(() => {
    let active = true;
    publicApi
      .getCompanies()
      .then((rows) => {
        if (!active) return;
        setCompanies(Array.isArray(rows) ? rows.map(mapPublicCompany) : []);
        setLoadError('');
      })
      .catch((err) => {
        if (!active) return;
        setLoadError(err?.message || 'Unable to load solar companies right now.');
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <div>
      <section className="public-hero">
        <div className="public-hero-inner">
          <div>
            <div className="public-hero-badge">
              Solar Marketplace & Business Platform
            </div>
            <h1 className="public-hero-title">
              Find the Right Solar Company for Your Needs
            </h1>
            <p className="public-hero-desc">
              SunTrack helps homeowners, housing societies, and businesses discover
              trusted solar installation companies in their city, review services,
              and submit rooftop solar enquiries directly—no customer account
              required.
            </p>
            <div className="public-hero-actions">
              <PrimaryButton onClick={() => navigate('/companies')}>
                <Search size={16} />
                Explore Solar Companies
              </PrimaryButton>
              <Button
                variant="secondary"
                onClick={() => navigate('/enquiry')}
              >
                Request Solar Installation
                <ArrowRight size={16} />
              </Button>
            </div>
          </div>

          <div className="public-hero-panel">
            <div className="public-hero-stat">
              <div className="public-hero-stat-icon">
                <Building2 size={18} />
              </div>
              <div>
                <div style={{ fontWeight: 600, fontSize: 15 }}>
                  {loading
                    ? 'Verified Solar Partners'
                    : `${companies.length} Registered Solar Companies`}
                </div>
                <div style={{ fontSize: 13, color: 'rgba(255,255,255,0.72)' }}>
                  Verified installers serving residential, commercial, and
                  industrial rooftops.
                </div>
              </div>
            </div>
            <div className="public-hero-stat">
              <div className="public-hero-stat-icon">
                <Send size={18} />
              </div>
              <div>
                <div style={{ fontWeight: 600, fontSize: 15 }}>
                  Direct Enquiry Without Login
                </div>
                <div style={{ fontSize: 13, color: 'rgba(255,255,255,0.72)' }}>
                  Send your site details and photos directly to your chosen solar
                  partner.
                </div>
              </div>
            </div>
            <div className="public-hero-stat">
              <div className="public-hero-stat-icon">
                <ShieldCheck size={18} />
              </div>
              <div>
                <div style={{ fontWeight: 600, fontSize: 15 }}>
                  Dedicated Company Portal
                </div>
                <div style={{ fontSize: 13, color: 'rgba(255,255,255,0.72)' }}>
                  Solar companies manage enquiries, quotations, and projects in
                  their private workspace.
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      <section className="public-section">
        <div className="public-section-inner">
          <div className="public-section-head">
            <h2 className="public-section-title">How SunTrack Works</h2>
            <p className="public-section-sub">
              Three simple steps to go solar with confidence.
            </p>
          </div>

          <div className="steps-grid">
            <div className="step-card">
              <div className="step-number">1</div>
              <h3 style={{ fontSize: 17, fontWeight: 600, marginBottom: 8 }}>
                Explore Solar Companies
              </h3>
              <p style={{ color: 'var(--secondary-text)' }}>
                Browse registered solar installers by city and service type—from
                home rooftops to industrial plants.
              </p>
            </div>
            <div className="step-card">
              <div className="step-number">2</div>
              <h3 style={{ fontSize: 17, fontWeight: 600, marginBottom: 8 }}>
                Submit Your Enquiry
              </h3>
              <p style={{ color: 'var(--secondary-text)' }}>
                Share your address, required kW capacity, electricity bill, and
                optional site photos—no login needed.
              </p>
            </div>
            <div className="step-card">
              <div className="step-number">3</div>
              <h3 style={{ fontSize: 17, fontWeight: 600, marginBottom: 8 }}>
                Get Contacted & Receive Quotes
              </h3>
              <p style={{ color: 'var(--secondary-text)' }}>
                Your selected solar company reviews your request in their SunTrack
                portal and prepares a customized quotation.
              </p>
            </div>
          </div>
        </div>
      </section>

      <section id="about" className="public-section public-section-white">
        <div className="public-section-inner">
          <div
            style={{
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'flex-end',
              gap: 16,
              marginBottom: 24,
              flexWrap: 'wrap',
            }}
          >
            <div>
              <h2 className="public-section-title">About SunTrack</h2>
              <p className="public-section-sub" style={{ maxWidth: 680 }}>
                SunTrack brings transparency to solar adoption. Customers discover
                qualified local EPC companies effortlessly, while solar companies
                use SunTrack&apos;s private management portal to handle enquiries,
                quotations, installations, and teams.
              </p>
            </div>
            <SecondaryButton onClick={() => navigate('/companies')}>
              View All Companies
              <ArrowRight size={15} />
            </SecondaryButton>
          </div>

          {loading ? (
            <div className="card" style={{ padding: 28, textAlign: 'center', color: 'var(--secondary-text)' }}>
              Loading registered solar companies...
            </div>
          ) : loadError ? (
            <div className="card" style={{ padding: 24, textAlign: 'center' }}>
              <p className="text-muted" style={{ marginBottom: 12 }}>
                {loadError}
              </p>
              <SecondaryButton onClick={() => navigate('/companies')}>
                Try Exploring Companies
              </SecondaryButton>
            </div>
          ) : companies.length === 0 ? (
            <div className="card" style={{ padding: 28, textAlign: 'center', color: 'var(--secondary-text)' }}>
              No active solar companies are listed yet. Register your solar company to get started.
            </div>
          ) : (
            <div className="company-grid">
              {companies.slice(0, 3).map((company) => (
              <div key={company.id} className="company-card">
                <div className="company-card-header">
                  <div className="company-logo-avatar">
                    {company.profile.logo ? (
                      <img
                        src={company.profile.logo}
                        alt={company.profile.name}
                      />
                    ) : (
                      getInitials(company.profile.name)
                    )}
                  </div>
                  <div>
                    <div style={{ fontWeight: 600, fontSize: 16 }}>
                      {company.profile.name}
                    </div>
                    <div
                      style={{
                        display: 'flex',
                        alignItems: 'center',
                        gap: 4,
                        fontSize: 13,
                        color: 'var(--secondary-text)',
                      }}
                    >
                      <MapPin size={13} />
                      {company.profile.location}
                    </div>
                  </div>
                </div>

                <p style={{ color: 'var(--secondary-text)', fontSize: 13 }}>
                  {company.profile.shortDescription}
                </p>

                <div className="service-tags">
                  {(company.profile.services || []).map((svc) => (
                    <span key={svc} className="service-tag">
                      <CheckCircle2
                        size={11}
                        style={{ marginRight: 4, verticalAlign: '-1px' }}
                      />
                      {svc}
                    </span>
                  ))}
                </div>

                <div className="company-card-actions">
                  <SecondaryButton
                    size="sm"
                    style={{ flex: 1 }}
                    onClick={() => navigate(`/companies/${company.id}`)}
                  >
                    View Details
                  </SecondaryButton>
                  <PrimaryButton
                    size="sm"
                    style={{ flex: 1 }}
                    onClick={() => navigate(`/enquiry/${company.id}`)}
                  >
                    Submit Enquiry
                  </PrimaryButton>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </section>
    </div>
  );
}
