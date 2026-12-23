import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Users,
  MessageSquare,
  FileText,
  FolderKanban,
  UserPlus,
  PlusCircle,
  FilePlus2,
  ArrowRight,
  RefreshCw,
} from 'lucide-react';
import { useApp } from '../context/useApp';
import {
  companyCustomerApi,
  companyEnquiryApi,
  companyProjectApi,
  companyQuotationApi,
} from '../utils/apiClient';
import { SummaryCard } from '../components/SummaryCard';
import { SecondaryButton } from '../components/Button';

export function Home() {
  const { activeCompany, companyToken } = useApp();
  const navigate = useNavigate();

  const [metrics, setMetrics] = useState({
    totalCustomers: 0,
    newEnquiries: 0,
    pendingQuotations: 0,
    activeProjects: 0,
  });
  const [loading, setLoading] = useState(Boolean(companyToken));
  const [loadError, setLoadError] = useState('');

  const fetchMetrics = useCallback(async () => {
    if (!companyToken) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setLoadError('');
    try {
      const [customers, enquiries, quotations, projects] = await Promise.all([
        companyCustomerApi.listCustomers(companyToken),
        companyEnquiryApi.listEnquiries(companyToken),
        companyQuotationApi.listQuotations(companyToken),
        companyProjectApi.listProjects(companyToken),
      ]);
      setMetrics({
        totalCustomers: Array.isArray(customers) ? customers.length : 0,
        newEnquiries: Array.isArray(enquiries)
          ? enquiries.filter((e) => e.status === 'New').length
          : 0,
        pendingQuotations: Array.isArray(quotations)
          ? quotations.filter((q) => q.status === 'Draft' || q.status === 'Sent').length
          : 0,
        activeProjects: Array.isArray(projects)
          ? projects.filter((p) => p.status !== 'Completed').length
          : 0,
      });
    } catch (err) {
      setLoadError(err?.message || 'Unable to load company dashboard metrics.');
    } finally {
      setLoading(false);
    }
  }, [companyToken]);

  useEffect(() => {
    if (!companyToken) return undefined;
    let active = true;
    Promise.all([
      companyCustomerApi.listCustomers(companyToken),
      companyEnquiryApi.listEnquiries(companyToken),
      companyQuotationApi.listQuotations(companyToken),
      companyProjectApi.listProjects(companyToken),
    ])
      .then(([customers, enquiries, quotations, projects]) => {
        if (!active) return;
        setMetrics({
          totalCustomers: Array.isArray(customers) ? customers.length : 0,
          newEnquiries: Array.isArray(enquiries)
            ? enquiries.filter((e) => e.status === 'New').length
            : 0,
          pendingQuotations: Array.isArray(quotations)
            ? quotations.filter((q) => q.status === 'Draft' || q.status === 'Sent')
                .length
            : 0,
          activeProjects: Array.isArray(projects)
            ? projects.filter((p) => p.status !== 'Completed').length
            : 0,
        });
        setLoadError('');
      })
      .catch((err) => {
        if (!active) return;
        setLoadError(err?.message || 'Unable to load company dashboard metrics.');
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [companyToken]);

  const totalCustomers = companyToken
    ? metrics.totalCustomers
    : activeCompany.customers.length;
  const newEnquiries = companyToken
    ? metrics.newEnquiries
    : activeCompany.enquiries.filter((e) => e.status === 'New').length;
  const pendingQuotations = companyToken
    ? metrics.pendingQuotations
    : activeCompany.quotations.filter(
        (q) => q.status === 'Draft' || q.status === 'Sent'
      ).length;
  const activeProjects = companyToken
    ? metrics.activeProjects
    : activeCompany.projects.filter((p) => p.status !== 'Completed').length;

  const quickActions = [
    {
      label: 'Add Customer',
      hint: 'Create a new customer profile',
      icon: UserPlus,
      onClick: () => navigate('/portal/customers?action=add'),
    },
    {
      label: 'Create Enquiry',
      hint: 'Log a rooftop solar lead',
      icon: PlusCircle,
      onClick: () => navigate('/portal/enquiries?action=add'),
    },
    {
      label: 'Create Quotation',
      hint: 'Prepare a system cost estimate',
      icon: FilePlus2,
      onClick: () => navigate('/portal/quotations/new'),
    },
    {
      label: 'View Projects',
      hint: 'Check ongoing installations',
      icon: ArrowRight,
      onClick: () => navigate('/portal/projects'),
    },
  ];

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
          gap: 16,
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
            {activeCompany.profile.name}
          </div>
          <h1 style={{ fontSize: 24, fontWeight: 700, color: 'var(--primary-navy)' }}>
            Welcome back, {activeCompany.user.name}
          </h1>
          <p style={{ color: 'var(--secondary-text)', marginTop: 4 }}>
            Here is a quick overview of your solar business operations today.
          </p>
        </div>
        {companyToken && (
          <SecondaryButton size="sm" onClick={fetchMetrics} disabled={loading}>
            <RefreshCw size={14} />
            Refresh
          </SecondaryButton>
        )}
      </div>

      {loadError && (
        <div
          className="card"
          style={{
            marginBottom: 20,
            padding: '12px 16px',
            borderColor: 'var(--danger)',
            color: 'var(--danger)',
            fontSize: 13,
          }}
        >
          {loadError}
        </div>
      )}

      <div className="summary-grid">
        <SummaryCard
          label="Total Customers"
          value={loading ? '...' : totalCustomers}
          icon={Users}
          tone="navy"
        />
        <SummaryCard
          label="New Enquiries"
          value={loading ? '...' : newEnquiries}
          icon={MessageSquare}
          tone="orange"
        />
        <SummaryCard
          label="Pending Quotations"
          value={loading ? '...' : pendingQuotations}
          icon={FileText}
          tone="blue"
        />
        <SummaryCard
          label="Active Projects"
          value={loading ? '...' : activeProjects}
          icon={FolderKanban}
          tone="green"
        />
      </div>

      <div className="card">
        <div className="card-header">
          <h2 className="card-title">Quick Actions</h2>
        </div>
        <div className="card-body">
          <div className="quick-actions-grid">
            {quickActions.map((action) => {
              const Icon = action.icon;
              return (
                <button
                  key={action.label}
                  type="button"
                  className="quick-action-btn"
                  onClick={action.onClick}
                >
                  <div className="quick-action-icon">
                    <Icon size={18} />
                  </div>
                  <div>
                    <div style={{ fontWeight: 600, fontSize: 14 }}>
                      {action.label}
                    </div>
                    <div style={{ fontSize: 12, color: 'var(--secondary-text)' }}>
                      {action.hint}
                    </div>
                  </div>
                </button>
              );
            })}
          </div>
        </div>
      </div>
    </div>
  );
}
