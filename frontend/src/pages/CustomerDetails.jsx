import { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, Copy, Eye, Megaphone, RefreshCw } from 'lucide-react';
import { useApp } from '../context/useApp';
import {
  companyCustomerApi,
  companyNotificationApi,
  companyProjectApi,
  companyQuotationApi,
  mapCustomer,
  mapNotification,
  mapProject,
  mapQuotation,
} from '../utils/apiClient';
import { PageHeader } from '../components/PageHeader';
import { PrimaryButton, SecondaryButton } from '../components/Button';
import { StatusBadge } from '../components/StatusBadge';
import { EmptyState } from '../components/EmptyState';
import { FormInput } from '../components/FormInput';
import { SelectInput } from '../components/SelectInput';
import { formatDate, formatDateTime, formatINR } from '../utils/formatters';

export function CustomerDetails() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { activeCompany, companyToken, addToast, publishCustomerAnnouncement } =
    useApp();

  const [customerData, setCustomerData] = useState(null);
  const [quotations, setQuotations] = useState([]);
  const [projects, setProjects] = useState([]);
  const [notifications, setNotifications] = useState([]);
  const [loading, setLoading] = useState(Boolean(companyToken));
  const [loadError, setLoadError] = useState('');

  const [announcement, setAnnouncement] = useState({
    category: 'Announcement',
    title: '',
    message: '',
  });
  const [announceError, setAnnounceError] = useState('');
  const [publishing, setPublishing] = useState(false);

  const fetchCustomerBundle = useCallback(async () => {
    if (!companyToken) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setLoadError('');
    try {
      const [custRes, quoteRes, projRes, notifRes] = await Promise.all([
        companyCustomerApi.getCustomer(companyToken, id),
        companyQuotationApi.listQuotations(companyToken, { customerId: id }).catch(() => []),
        companyProjectApi.listProjects(companyToken, { customerId: id }).catch(() => []),
        companyNotificationApi.listNotifications(companyToken, { customerId: id }).catch(() => []),
      ]);
      setCustomerData(mapCustomer(custRes));
      setQuotations(Array.isArray(quoteRes) ? quoteRes.map(mapQuotation) : []);
      setProjects(Array.isArray(projRes) ? projRes.map(mapProject) : []);
      setNotifications(Array.isArray(notifRes) ? notifRes.map(mapNotification) : []);
    } catch (err) {
      setCustomerData(null);
      setLoadError(err?.message || 'Customer record was not found.');
    } finally {
      setLoading(false);
    }
  }, [companyToken, id]);

  useEffect(() => {
    if (!companyToken) return undefined;
    let active = true;
    Promise.all([
      companyCustomerApi.getCustomer(companyToken, id),
      companyQuotationApi.listQuotations(companyToken, { customerId: id }).catch(() => []),
      companyProjectApi.listProjects(companyToken, { customerId: id }).catch(() => []),
      companyNotificationApi.listNotifications(companyToken, { customerId: id }).catch(() => []),
    ])
      .then(([custRes, quoteRes, projRes, notifRes]) => {
        if (!active) return;
        setCustomerData(mapCustomer(custRes));
        setQuotations(Array.isArray(quoteRes) ? quoteRes.map(mapQuotation) : []);
        setProjects(Array.isArray(projRes) ? projRes.map(mapProject) : []);
        setNotifications(Array.isArray(notifRes) ? notifRes.map(mapNotification) : []);
        setLoadError('');
      })
      .catch((err) => {
        if (!active) return;
        setCustomerData(null);
        setLoadError(err?.message || 'Customer record was not found.');
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [companyToken, id]);

  const customer = companyToken
    ? customerData
    : activeCompany.customers.find((c) => c.id === id);

  const relatedEnquiries = useMemo(
    () =>
      companyToken
        ? customerData?.enquiries || []
        : activeCompany.enquiries.filter((e) => e.customerId === id),
    [companyToken, customerData?.enquiries, activeCompany.enquiries, id]
  );

  const relatedQuotations = useMemo(
    () =>
      companyToken
        ? quotations
        : activeCompany.quotations.filter((q) => q.customerId === id),
    [companyToken, quotations, activeCompany.quotations, id]
  );

  const relatedProjects = useMemo(
    () =>
      companyToken
        ? projects
        : activeCompany.projects.filter((p) => p.customerId === id),
    [companyToken, projects, activeCompany.projects, id]
  );

  const customerUpdates = useMemo(
    () =>
      companyToken
        ? notifications
        : (activeCompany.customerUpdates || []).filter((u) => u.customerId === id),
    [companyToken, notifications, activeCompany.customerUpdates, id]
  );

  if (loading) {
    return (
      <div
        className="card"
        style={{ padding: 36, textAlign: 'center', color: 'var(--secondary-text)' }}
      >
        Loading customer details...
      </div>
    );
  }

  if (!customer) {
    return (
      <div className="card">
        <EmptyState
          title="Customer not found"
          description={
            loadError || 'This customer record does not exist in the active company workspace.'
          }
          action={
            <SecondaryButton onClick={() => navigate('/portal/customers')}>
              <ArrowLeft size={16} />
              Back to Customers
            </SecondaryButton>
          }
        />
      </div>
    );
  }

  const portalLink = customer.accessToken
    ? `${window.location.origin}/customer-access/${customer.accessToken}`
    : '';

  const handleCopyLink = () => {
    if (!portalLink) return;
    navigator.clipboard?.writeText(portalLink);
    addToast('Customer portal access link copied');
  };

  const handlePublishUpdate = async (e) => {
    e.preventDefault();
    if (!announcement.title.trim() || !announcement.message.trim()) {
      setAnnounceError('Please enter both a title and a message.');
      return;
    }
    setAnnounceError('');

    if (!companyToken) {
      publishCustomerAnnouncement(customer.id, announcement);
      setAnnouncement({ category: 'Announcement', title: '', message: '' });
      return;
    }

    setPublishing(true);
    try {
      const created = await companyNotificationApi.announceToCustomer(companyToken, {
        customer_id: customer.id,
        category: announcement.category,
        title: announcement.title.trim(),
        message: announcement.message.trim(),
      });
      setNotifications((prev) => [mapNotification(created), ...prev]);
      setAnnouncement({ category: 'Announcement', title: '', message: '' });
      addToast('Customer update published & notified in Customer Portal');
    } catch (err) {
      const msg = err?.message || 'Unable to publish update.';
      setAnnounceError(msg);
      addToast(msg, 'error');
    } finally {
      setPublishing(false);
    }
  };

  return (
    <div>
      <PageHeader
        title={customer.name}
        description={`Customer ID: ${customer.id}${
          customer.isActive === false ? ' • Inactive' : ''
        }`}
        actions={
          <>
            {companyToken && (
              <SecondaryButton onClick={fetchCustomerBundle}>
                <RefreshCw size={15} />
                Refresh
              </SecondaryButton>
            )}
            <SecondaryButton onClick={() => navigate('/portal/customers')}>
              <ArrowLeft size={16} />
              Back to Customers
            </SecondaryButton>
          </>
        }
      />

      <div className="detail-grid">
        <div className="card">
          <div className="card-header">
            <h2 className="card-title">Customer Information</h2>
            {companyToken && (
              <StatusBadge status={customer.isActive !== false ? 'Active' : 'Inactive'} />
            )}
          </div>
          <div className="card-body">
            <div className="info-list">
              <div>
                <div className="info-item-label">Customer Name</div>
                <div className="info-item-value">{customer.name}</div>
              </div>
              <div>
                <div className="info-item-label">Created Date</div>
                <div className="info-item-value">
                  {formatDate(customer.createdDate)}
                </div>
              </div>
              <div>
                <div className="info-item-label">Installation Location</div>
                <div className="info-item-value">{customer.location}</div>
              </div>
              <div>
                <div className="info-item-label">Address</div>
                <div className="info-item-value">{customer.address}</div>
              </div>
            </div>
          </div>
        </div>

        <div className="card">
          <div className="card-header">
            <h2 className="card-title">Contact & Portal Access</h2>
          </div>
          <div className="card-body">
            <div className="info-list" style={{ marginBottom: 16 }}>
              <div>
                <div className="info-item-label">Phone Number</div>
                <div className="info-item-value">{customer.contact}</div>
              </div>
              <div>
                <div className="info-item-label">Email Address</div>
                <div className="info-item-value">{customer.email}</div>
              </div>
            </div>
            {portalLink ? (
              <div
                style={{
                  paddingTop: 14,
                  borderTop: '1px solid var(--border)',
                }}
              >
                <div className="info-item-label" style={{ marginBottom: 6 }}>
                  Unique Customer Portal Link
                </div>
                <div style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}>
                  <code
                    style={{
                      flex: 1,
                      fontSize: 12,
                      padding: '6px 8px',
                      backgroundColor: 'var(--page-bg)',
                      border: '1px solid var(--border)',
                      borderRadius: 'var(--radius-sm)',
                      wordBreak: 'break-all',
                    }}
                  >
                    {portalLink}
                  </code>
                  <SecondaryButton size="sm" onClick={handleCopyLink}>
                    <Copy size={13} />
                    Copy
                  </SecondaryButton>
                </div>
              </div>
            ) : companyToken ? (
              <div
                style={{
                  paddingTop: 12,
                  borderTop: '1px solid var(--border)',
                  fontSize: 12,
                  color: 'var(--secondary-text)',
                }}
              >
                For security, raw customer access tokens are provided directly to the customer upon enquiry submission and never re-exposed in admin APIs.
              </div>
            ) : null}
          </div>
        </div>
      </div>

      <div className="detail-grid">
        <form onSubmit={handlePublishUpdate} className="card" noValidate>
          <div className="card-header">
            <h2 className="card-title">Publish Customer Update / Announcement</h2>
          </div>
          <div className="card-body">
            <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
              <SelectInput
                label="Update Type"
                name="category"
                value={announcement.category}
                onChange={(e) =>
                  setAnnouncement((p) => ({ ...p, category: e.target.value }))
                }
                placeholder={null}
                options={['Announcement', 'Enquiry Update', 'Project Update', 'Subsidy & Net Metering']}
              />
              <FormInput
                label="Title"
                name="title"
                value={announcement.title}
                onChange={(e) =>
                  setAnnouncement((p) => ({ ...p, title: e.target.value }))
                }
                placeholder="e.g. Site visit confirmed / Subsidy paperwork filed"
                required
              />
              <FormInput
                label="Message"
                name="message"
                value={announcement.message}
                onChange={(e) =>
                  setAnnouncement((p) => ({ ...p, message: e.target.value }))
                }
                placeholder="Write an update visible in the customer's portal..."
                multiline
                rows={3}
                required
              />
              {announceError && (
                <span className="form-error">{announceError}</span>
              )}
            </div>
            <div className="form-actions">
              <PrimaryButton type="submit" disabled={publishing}>
                <Megaphone size={15} />
                {publishing ? 'Publishing...' : 'Publish to Customer Portal'}
              </PrimaryButton>
            </div>
          </div>
        </form>

        <div className="card">
          <div className="card-header">
            <h2 className="card-title">
              Customer Portal Feed ({customerUpdates.length})
            </h2>
          </div>
          <div className="card-body">
            {customerUpdates.length === 0 ? (
              <p className="text-muted">
                No updates posted for this customer yet.
              </p>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
                {customerUpdates.slice(0, 6).map((u) => (
                  <div
                    key={u.id}
                    style={{
                      paddingBottom: 10,
                      borderBottom: '1px solid var(--border)',
                    }}
                  >
                    <div
                      style={{
                        display: 'flex',
                        justifyContent: 'space-between',
                        gap: 8,
                        marginBottom: 4,
                      }}
                    >
                      <span className="font-semibold" style={{ fontSize: 13 }}>
                        {u.title}
                      </span>
                      <span style={{ fontSize: 11, color: 'var(--secondary-text)' }}>
                        {formatDateTime(u.createdAt)}
                      </span>
                    </div>
                    <p style={{ fontSize: 13, color: 'var(--secondary-text)' }}>
                      {u.message}
                    </p>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>

      <div className="card" style={{ marginBottom: 24 }}>
        <div className="card-header">
          <h2 className="card-title">
            Related Enquiries ({relatedEnquiries.length})
          </h2>
        </div>
        <div className="table-wrapper">
          {relatedEnquiries.length === 0 ? (
            <div style={{ padding: 20 }} className="text-muted">
              No enquiries recorded for this customer yet.
            </div>
          ) : (
            <table className="data-table">
              <thead>
                <tr>
                  <th>Enquiry ID</th>
                  <th>Requirement</th>
                  <th>Capacity</th>
                  <th>Site Location</th>
                  <th>Date</th>
                  <th>Status</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {relatedEnquiries.map((enq) => (
                  <tr key={enq.id}>
                    <td className="font-semibold">{enq.id}</td>
                    <td>{enq.solarRequirement}</td>
                    <td>{enq.systemCapacity} kW</td>
                    <td>{enq.siteLocation}</td>
                    <td>{formatDate(enq.enquiryDate)}</td>
                    <td>
                      <StatusBadge status={enq.status} />
                    </td>
                    <td>
                      <button
                        type="button"
                        className="icon-btn"
                        title="View Enquiry"
                        onClick={() => navigate(`/portal/enquiries/${enq.id}`)}
                      >
                        <Eye size={15} />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </div>

      <div className="detail-grid">
        <div className="card">
          <div className="card-header">
            <h2 className="card-title">
              Related Quotations ({relatedQuotations.length})
            </h2>
          </div>
          <div className="table-wrapper">
            {relatedQuotations.length === 0 ? (
              <div style={{ padding: 20 }} className="text-muted">
                No quotations created for this customer yet.
              </div>
            ) : (
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Quotation ID</th>
                    <th>System Capacity</th>
                    <th>Total Cost</th>
                    <th>Date</th>
                    <th>Status</th>
                    <th>Action</th>
                  </tr>
                </thead>
                <tbody>
                  {relatedQuotations.map((qt) => (
                    <tr key={qt.id}>
                      <td className="font-semibold">
                        {qt.quotationNumber || qt.id}
                      </td>
                      <td>{qt.systemCapacity} kW</td>
                      <td className="font-semibold">{formatINR(qt.totalCost)}</td>
                      <td>{formatDate(qt.quotationDate)}</td>
                      <td>
                        <StatusBadge status={qt.status} />
                      </td>
                      <td>
                        <button
                          type="button"
                          className="icon-btn"
                          title="Preview Quotation"
                          onClick={() => navigate(`/portal/quotations/${qt.id}`)}
                        >
                          <Eye size={15} />
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </div>

        <div className="card">
          <div className="card-header">
            <h2 className="card-title">
              Related Projects ({relatedProjects.length})
            </h2>
          </div>
          <div className="table-wrapper">
            {relatedProjects.length === 0 ? (
              <div style={{ padding: 20 }} className="text-muted">
                No installation projects for this customer yet.
              </div>
            ) : (
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Project ID</th>
                    <th>Project Name</th>
                    <th>Capacity</th>
                    <th>Expected Completion</th>
                    <th>Status</th>
                    <th>Action</th>
                  </tr>
                </thead>
                <tbody>
                  {relatedProjects.map((prj) => (
                    <tr key={prj.id}>
                      <td className="font-semibold">{prj.id}</td>
                      <td>{prj.name}</td>
                      <td>{prj.systemCapacity} kW</td>
                      <td>{formatDate(prj.expectedCompletion)}</td>
                      <td>
                        <StatusBadge status={prj.status} />
                      </td>
                      <td>
                        <button
                          type="button"
                          className="icon-btn"
                          title="View Project"
                          onClick={() => navigate(`/portal/projects/${prj.id}`)}
                        >
                          <Eye size={15} />
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
