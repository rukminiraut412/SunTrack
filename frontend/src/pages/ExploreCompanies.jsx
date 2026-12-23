import { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { MapPin, Building2, RefreshCw } from 'lucide-react';
import { SERVICE_TYPES } from '../data/sampleData';
import { mapPublicCompany, publicApi } from '../utils/apiClient';
import { PageHeader } from '../components/PageHeader';
import { SearchBar } from '../components/SearchBar';
import { PrimaryButton, SecondaryButton } from '../components/Button';
import { EmptyState } from '../components/EmptyState';
import { getInitials } from '../utils/formatters';

export function ExploreCompanies() {
  const navigate = useNavigate();

  const [companies, setCompanies] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [search, setSearch] = useState('');
  const [locationFilter, setLocationFilter] = useState('All');
  const [serviceFilter, setServiceFilter] = useState('All');

  const fetchCompanies = useCallback(() => {
    setLoading(true);
    setError('');
    publicApi
      .getCompanies()
      .then((rows) => {
        setCompanies(Array.isArray(rows) ? rows.map(mapPublicCompany) : []);
      })
      .catch((err) => {
        setError(err?.message || 'Failed to load solar companies.');
      })
      .finally(() => {
        setLoading(false);
      });
  }, []);

  useEffect(() => {
    let active = true;
    publicApi
      .getCompanies()
      .then((rows) => {
        if (!active) return;
        setCompanies(Array.isArray(rows) ? rows.map(mapPublicCompany) : []);
        setError('');
      })
      .catch((err) => {
        if (!active) return;
        setError(err?.message || 'Failed to load solar companies.');
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const locations = useMemo(() => {
    const set = new Set(
      companies.map((c) => c.profile.location).filter(Boolean)
    );
    return ['All', ...Array.from(set).sort()];
  }, [companies]);

  const serviceOptions = useMemo(() => {
    const set = new Set(SERVICE_TYPES);
    companies.forEach((c) => {
      (c.profile.services || []).forEach((s) => set.add(s));
    });
    return ['All', ...Array.from(set)];
  }, [companies]);

  const filteredCompanies = useMemo(() => {
    const q = search.trim().toLowerCase();
    return companies.filter((c) => {
      if (locationFilter !== 'All' && c.profile.location !== locationFilter) {
        return false;
      }
      if (
        serviceFilter !== 'All' &&
        !(c.profile.services || []).includes(serviceFilter)
      ) {
        return false;
      }
      if (!q) return true;
      return (
        c.profile.name.toLowerCase().includes(q) ||
        c.profile.location.toLowerCase().includes(q) ||
        (c.profile.shortDescription || '').toLowerCase().includes(q)
      );
    });
  }, [companies, search, locationFilter, serviceFilter]);

  return (
    <div className="public-container">
      <PageHeader
        title="Explore Solar Companies"
        description="Compare verified solar installers by location and services, then send an enquiry directly."
      />

      <div className="public-filters-bar">
        <SearchBar
          value={search}
          onChange={setSearch}
          placeholder="Search by company name..."
        />
        <select
          aria-label="Filter by location"
          className="form-control"
          value={locationFilter}
          onChange={(e) => setLocationFilter(e.target.value)}
        >
          {locations.map((loc) => (
            <option key={loc} value={loc}>
              {loc === 'All' ? 'All Locations' : loc}
            </option>
          ))}
        </select>
        <select
          aria-label="Filter by service type"
          className="form-control"
          value={serviceFilter}
          onChange={(e) => setServiceFilter(e.target.value)}
        >
          {serviceOptions.map((svc) => (
            <option key={svc} value={svc}>
              {svc === 'All' ? 'All Service Types' : svc}
            </option>
          ))}
        </select>
      </div>

      {loading ? (
        <div className="card" style={{ padding: 36, textAlign: 'center', color: 'var(--secondary-text)' }}>
          Loading solar companies...
        </div>
      ) : error ? (
        <div className="card">
          <EmptyState
            icon={Building2}
            title="Unable to load solar companies"
            description={error}
            action={
              <SecondaryButton onClick={fetchCompanies}>
                <RefreshCw size={15} />
                Retry
              </SecondaryButton>
            }
          />
        </div>
      ) : filteredCompanies.length === 0 ? (
        <div className="card">
          <EmptyState
            icon={Building2}
            title="No solar companies match your filters"
            description="Try clearing your search or selecting another city or service type."
            action={
              <SecondaryButton
                onClick={() => {
                  setSearch('');
                  setLocationFilter('All');
                  setServiceFilter('All');
                }}
              >
                Clear Filters
              </SecondaryButton>
            }
          />
        </div>
      ) : (
        <div className="company-grid">
          {filteredCompanies.map((company) => (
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
                  <h2 style={{ fontSize: 16, fontWeight: 600 }}>
                    {company.profile.name}
                  </h2>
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
  );
}
