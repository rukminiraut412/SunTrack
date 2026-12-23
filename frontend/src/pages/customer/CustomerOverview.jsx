import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  MessageSquare,
  CalendarClock,
  FileText,
  FolderKanban,
  MapPin,
  Phone,
  Mail,
  ArrowRight,
} from 'lucide-react';
import { useApp } from '../../context/useApp';
import {
  customerPortalApi,
  mapNotification,
  mapSiteVisit,
} from '../../utils/apiClient';
import { SummaryCard } from '../../components/SummaryCard';
import { StatusBadge } from '../../components/StatusBadge';
import { SecondaryButton } from '../../components/Button';
import { formatDate, formatDateTime, getInitials } from '../../utils/formatters';

export function CustomerOverview() {
  const { customerAccount, customerToken, refreshCustomerUnreadCount } = useApp();
  const navigate = useNavigate();

  const [overview, setOverview] = useState(null);
  const [siteVisits, setSiteVisits] = useState([]);
  const [loading, setLoading] = useState(Boolean(customerToken));

  useEffect(() => {
    if (!customerToken) return;
    let active = true;
    Promise.all([
      customerPortalApi.getOverview(customerToken),
      customerPortalApi.listSiteVisits(customerToken),
    ])
      .then(([ovData, visitRows]) => {
        if (!active) return;
        setOverview(ovData);
        setSiteVisits(Array.isArray(visitRows) ? visitRows.map(mapSiteVisit) : []);
      })
      .catch(() => {})
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [customerToken]);

  if (!customerAccount) return null;
  const { company, customer } = customerAccount;

  const fallbackEnquiries = company.enquiries.filter((e) => e.customerId === customer.id);
  const fallbackQuotations = company.quotations.filter((q) => q.customerId === customer.id);
  const fallbackProjects = company.projects.filter((p) => p.customerId === customer.id);
  const fallbackUpdates = (company.customerUpdates || []).filter(
    (u) => u.customerId === customer.id
  );

  const enquiryStatus = customerToken
    ? overview?.latest_enquiry_status || 'No Enquiry'
    : fallbackEnquiries[0]?.status || 'No Enquiry';
  const siteVisitStatus = customerToken
    ? overview?.latest_site_visit_status || 'Not Scheduled'
    : 'Not Scheduled';
  const quotationStatus = customerToken
    ? overview?.latest_quotation_status || 'Pending'
    : fallbackQuotations[0]?.status || 'Pending';
  const projectStatus = customerToken
    ? overview?.latest_project_status || 'Not Started'
    : fallbackProjects[0]?.status || 'Not Started';

  const recentUpdates = customerToken
    ? (overview?.recent_updates || []).map(mapNotification)
    : fallbackUpdates;
  const latestVisit = siteVisits[0] || null;

  const handleUpdateClick = async (upd) => {
    if (customerToken && !upd.read) {
      try {
        await customerPortalApi.markNotificationRead(customerToken, upd.id);
        await refreshCustomerUnreadCount(customerToken);
      } catch {
        // Ignore read error during quick navigation
      }
    }
    const entity = (upd.entityType || '').toLowerCase();
    const cat = (upd.category || '').toLowerCase();
    if (entity === 'site_visit' || cat.includes('site visit')) {
      navigate('/customer/site-visits');
    } else if (entity === 'project' || cat === 'project') {
      navigate('/customer/project');
    } else if (entity === 'quotation' || cat.includes('quotation')) {
      navigate('/customer/quotations');
    } else if (entity === 'payment' || cat === 'payment') {
      navigate('/customer/payments');
    } else {
      navigate('/customer/updates');
    }
  };

  return (
    <div>
      <div
        className="card"
        style={{
          marginBottom: 24,
          padding: '24px 26px',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: 18,
          flexWrap: 'wrap',
        }}
      >
        <div>
          <div
            style={{
              fontSize: 12,
              fontWeight: 600,
              textTransform: 'uppercase',
              letterSpacing: '0.05em',
              color: 'var(--secondary-orange)',
              marginBottom: 6,
            }}
          >
            Customer Portal • {customer.id}
          </div>
          <h1 style={{ fontSize: 24, fontWeight: 700, color: 'var(--primary-navy)' }}>
            Welcome, {customer.name}
          </h1>
          <p style={{ color: 'var(--secondary-text)', marginTop: 4 }}>
            Track your solar enquiry, site visits, quotations, installation milestones,
            and updates from {company.profile.name}.
          </p>
        </div>
      </div>

      <div className="summary-grid">
        <SummaryCard
          label="Enquiry Status"
          value={loading ? '...' : enquiryStatus}
          icon={MessageSquare}
          tone="orange"
        />
        <SummaryCard
          label="Site Visit Status"
          value={loading ? '...' : siteVisitStatus}
          icon={CalendarClock}
          tone="blue"
        />
        <SummaryCard
          label="Quotation Status"
          value={loading ? '...' : quotationStatus}
          icon={FileText}
          tone="blue"
        />
        <SummaryCard
          label="Project Status"
          value={loading ? '...' : projectStatus}
          icon={FolderKanban}
          tone="green"
        />
      </div>

      {latestVisit && (
        <div
          className="card"
          style={{
            marginBottom: 22,
            borderLeft: '4px solid var(--primary-navy)',
          }}
        >
          <div className="card-header">
            <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
              <CalendarClock size={18} color="var(--primary-navy)" />
              <h2 className="card-title">Latest Site Visit ({latestVisit.id})</h2>
            </div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
              <StatusBadge status={latestVisit.status} />
              <SecondaryButton
                size="sm"
                onClick={() => navigate('/customer/site-visits')}
              >
                View Site Visits
              </SecondaryButton>
            </div>
          </div>
          <div className="card-body">
            <div className="info-list">
              <div>
                <div className="info-item-label">Date & Time</div>
                <div className="info-item-value">
                  {formatDate(latestVisit.visitDate)} at {latestVisit.visitTime}
                </div>
              </div>
              <div>
                <div className="info-item-label">Assigned Engineer</div>
                <div className="info-item-value">
                  {latestVisit.assignedEmployeeName || 'To be assigned'}
                </div>
              </div>
              <div>
                <div className="info-item-label">Location</div>
                <div className="info-item-value">{latestVisit.location}</div>
              </div>
            </div>
          </div>
        </div>
      )}

      <div className="detail-grid">
        <div className="card">
          <div className="card-header">
            <h2 className="card-title">Selected Solar Company</h2>
            <SecondaryButton
              size="sm"
              onClick={() => navigate('/customer/contact')}
            >
              Contact
            </SecondaryButton>
          </div>
          <div className="card-body">
            <div style={{ display: 'flex', alignItems: 'center', gap: 14, marginBottom: 16 }}>
              <div className="company-logo-avatar">
                {company.profile.logo ? (
                  <img src={company.profile.logo} alt={company.profile.name} />
                ) : (
                  getInitials(company.profile.name)
                )}
              </div>
              <div>
                <div style={{ fontWeight: 700, fontSize: 16, color: 'var(--primary-navy)' }}>
                  {company.profile.name}
                </div>
                <div style={{ fontSize: 13, color: 'var(--secondary-text)', display: 'flex', alignItems: 'center', gap: 4 }}>
                  <MapPin size={13} />
                  {company.profile.location}
                </div>
              </div>
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 8, fontSize: 13 }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                <Phone size={14} color="var(--primary-navy)" />
                <span>{company.profile.contact}</span>
              </div>
              <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                <Mail size={14} color="var(--primary-navy)" />
                <span>{company.profile.email}</span>
              </div>
            </div>
          </div>
        </div>

        <div className="card">
          <div className="card-header">
            <h2 className="card-title">Recent Company Updates</h2>
            <SecondaryButton
              size="sm"
              onClick={() => navigate('/customer/updates')}
            >
              View All
              <ArrowRight size={14} />
            </SecondaryButton>
          </div>
          <div className="card-body">
            {recentUpdates.length === 0 ? (
              <p className="text-muted">No updates posted yet.</p>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
                {recentUpdates.slice(0, 4).map((upd) => (
                  <div
                    key={upd.id}
                    role="button"
                    tabIndex={0}
                    onClick={() => handleUpdateClick(upd)}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter' || e.key === ' ') {
                        e.preventDefault();
                        handleUpdateClick(upd);
                      }
                    }}
                    style={{
                      paddingBottom: 10,
                      borderBottom: '1px solid var(--border)',
                      cursor: 'pointer',
                    }}
                  >
                    <div
                      style={{
                        display: 'flex',
                        justifyContent: 'space-between',
                        gap: 8,
                        marginBottom: 3,
                      }}
                    >
                      <span className="font-semibold" style={{ fontSize: 13 }}>
                        {upd.title}
                      </span>
                      <StatusBadge status={upd.read ? 'Completed' : 'New'} />
                    </div>
                    <p style={{ fontSize: 13, color: 'var(--secondary-text)', marginBottom: 3 }}>
                      {upd.message}
                    </p>
                    <span style={{ fontSize: 11, color: 'var(--secondary-text)' }}>
                      {formatDateTime(upd.createdAt)}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
