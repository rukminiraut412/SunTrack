import { useEffect, useState } from 'react';
import { CalendarClock, MessageSquare, RefreshCw } from 'lucide-react';
import { useApp } from '../../context/useApp';
import {
  customerPortalApi,
  mapSiteVisit,
  resolveApiAssetUrl,
} from '../../utils/apiClient';
import { ProtectedImage } from '../../components/ProtectedImage';
import { PageHeader } from '../../components/PageHeader';
import { SecondaryButton } from '../../components/Button';
import { StatusBadge } from '../../components/StatusBadge';
import { EmptyState } from '../../components/EmptyState';
import { formatDate, formatINR } from '../../utils/formatters';

function mapCustomerEnquiry(apiEnq) {
  return {
    id: apiEnq.id,
    customerId: apiEnq.customer_id,
    solarRequirement: apiEnq.solar_requirement,
    systemCapacity: apiEnq.system_capacity,
    siteLocation: apiEnq.site_location,
    siteAddress: apiEnq.site_address,
    monthlyBill: apiEnq.monthly_bill ?? null,
    enquiryDate: apiEnq.enquiry_date,
    status: apiEnq.status,
    notes: apiEnq.notes || '',
    photos: Array.isArray(apiEnq.photos)
      ? apiEnq.photos.map((src) => resolveApiAssetUrl(src))
      : [],
    siteVisit: apiEnq.site_visit || null,
  };
}

export function CustomerEnquiry() {
  const { customerAccount, customerToken } = useApp();

  const [enquiries, setEnquiries] = useState([]);
  const [visits, setVisits] = useState([]);
  const [loading, setLoading] = useState(Boolean(customerToken));
  const [loadError, setLoadError] = useState('');

  const reload = async () => {
    if (!customerToken) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setLoadError('');
    try {
      const [enqRows, visitRows] = await Promise.all([
        customerPortalApi.listEnquiries(customerToken),
        customerPortalApi.listSiteVisits(customerToken),
      ]);
      setEnquiries(Array.isArray(enqRows) ? enqRows.map(mapCustomerEnquiry) : []);
      setVisits(Array.isArray(visitRows) ? visitRows.map(mapSiteVisit) : []);
    } catch (err) {
      setLoadError(err?.message || 'Unable to load your enquiries.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (!customerToken) return;
    let active = true;
    Promise.all([
      customerPortalApi.listEnquiries(customerToken),
      customerPortalApi.listSiteVisits(customerToken),
    ])
      .then(([enqRows, visitRows]) => {
        if (!active) return;
        setEnquiries(Array.isArray(enqRows) ? enqRows.map(mapCustomerEnquiry) : []);
        setVisits(Array.isArray(visitRows) ? visitRows.map(mapSiteVisit) : []);
        setLoadError('');
      })
      .catch((err) => {
        if (!active) return;
        setLoadError(err?.message || 'Unable to load your enquiries.');
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [customerToken]);

  if (!customerAccount) return null;
  const { company, customer } = customerAccount;

  const myEnquiries = customerToken
    ? enquiries
    : company.enquiries.filter((e) => e.customerId === customer.id);

  return (
    <div>
      <PageHeader
        title="My Enquiry"
        description={`Review your solar installation enquiry and site visit schedule with ${company.profile.name}.`}
        actions={
          customerToken ? (
            <SecondaryButton onClick={reload} disabled={loading}>
              <RefreshCw size={15} />
              Refresh
            </SecondaryButton>
          ) : null
        }
      />

      {loading ? (
        <div
          className="card"
          style={{ padding: 36, textAlign: 'center', color: 'var(--secondary-text)' }}
        >
          Loading enquiries...
        </div>
      ) : loadError ? (
        <div className="card" style={{ padding: 28, textAlign: 'center' }}>
          <p className="form-error" style={{ marginBottom: 14 }}>
            {loadError}
          </p>
          <SecondaryButton onClick={reload}>
            <RefreshCw size={15} />
            Retry
          </SecondaryButton>
        </div>
      ) : myEnquiries.length === 0 ? (
        <div className="card">
          <EmptyState
            icon={MessageSquare}
            title="No enquiries found"
            description="Your solar enquiries submitted to this company will appear here."
          />
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
          {myEnquiries.map((enquiry) => {
            const linkedVisit = visits.find((v) => v.enquiryId === enquiry.id);
            const visitSummary = linkedVisit || enquiry.siteVisit;
            return (
              <div key={enquiry.id} className="card">
                <div className="card-header">
                  <div>
                    <h2 className="card-title">
                      Enquiry {enquiry.id} — {enquiry.solarRequirement}
                    </h2>
                    <span style={{ fontSize: 12, color: 'var(--secondary-text)' }}>
                      Submitted on {formatDate(enquiry.enquiryDate)}
                    </span>
                  </div>
                  <StatusBadge status={enquiry.status} />
                </div>

                <div className="card-body">
                  <div className="info-list" style={{ marginBottom: 18 }}>
                    <div>
                      <div className="info-item-label">Solar Requirement</div>
                      <div className="info-item-value">
                        {enquiry.solarRequirement}
                      </div>
                    </div>
                    <div>
                      <div className="info-item-label">Required System Capacity</div>
                      <div className="info-item-value">
                        {enquiry.systemCapacity} kW
                      </div>
                    </div>
                    <div>
                      <div className="info-item-label">Installation City</div>
                      <div className="info-item-value">{enquiry.siteLocation}</div>
                    </div>
                    <div>
                      <div className="info-item-label">Current Status</div>
                      <div className="info-item-value">
                        <StatusBadge status={enquiry.status} />
                      </div>
                    </div>
                    {enquiry.monthlyBill ? (
                      <div>
                        <div className="info-item-label">Monthly Electricity Bill</div>
                        <div className="info-item-value">
                          {formatINR(enquiry.monthlyBill)} / month
                        </div>
                      </div>
                    ) : null}
                    <div style={{ gridColumn: '1 / -1' }}>
                      <div className="info-item-label">Installation Address</div>
                      <div className="info-item-value">{enquiry.siteAddress}</div>
                    </div>
                  </div>

                  {enquiry.notes && (
                    <div style={{ marginBottom: 18 }}>
                      <div className="info-item-label">Your Message / Notes</div>
                      <div className="info-item-value">{enquiry.notes}</div>
                    </div>
                  )}

                  {visitSummary && (
                    <div
                      style={{
                        padding: '14px 16px',
                        borderRadius: 'var(--radius-md)',
                        backgroundColor: '#EFF6FF',
                        border: '1px solid #BFDBFE',
                        marginBottom: 18,
                      }}
                    >
                      <div
                        style={{
                          display: 'flex',
                          alignItems: 'center',
                          justifyContent: 'space-between',
                          gap: 8,
                          fontWeight: 600,
                          color: 'var(--primary-navy)',
                          marginBottom: 6,
                        }}
                      >
                        <span style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                          <CalendarClock size={16} />
                          Site Visit
                        </span>
                        {visitSummary.status && <StatusBadge status={visitSummary.status} />}
                      </div>
                      <div style={{ fontSize: 13 }}>
                        <strong>Date & Time:</strong> {formatDate(visitSummary.visitDate)} at{' '}
                        {visitSummary.visitTime}
                        {(linkedVisit?.assignedEmployeeName || visitSummary.engineer)
                          ? ` • Engineer: ${linkedVisit?.assignedEmployeeName || visitSummary.engineer}`
                          : ''}
                      </div>
                      {visitSummary.location && (
                        <div style={{ fontSize: 13, marginTop: 2 }}>
                          <strong>Location:</strong> {visitSummary.location}
                        </div>
                      )}
                      {visitSummary.notes && (
                        <div style={{ fontSize: 13, color: 'var(--secondary-text)', marginTop: 4 }}>
                          {visitSummary.notes}
                        </div>
                      )}
                    </div>
                  )}

                  {enquiry.photos && enquiry.photos.length > 0 && (
                    <div>
                      <div className="info-item-label" style={{ marginBottom: 8 }}>
                        Uploaded Site Photos
                      </div>
                      <div className="photo-preview-grid" style={{ marginTop: 0 }}>
                        {enquiry.photos.map((src, idx) => (
                          <div key={idx} className="photo-preview-item">
                            <ProtectedImage
                              src={src}
                              token={customerToken}
                              alt={`Site photo ${idx + 1}`}
                            />
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
