import { useCallback, useEffect, useMemo, useState } from 'react';
import { CalendarClock, MapPin, RefreshCw, UserCheck } from 'lucide-react';
import { useApp } from '../../context/useApp';
import { customerPortalApi, mapSiteVisit } from '../../utils/apiClient';
import { PageHeader } from '../../components/PageHeader';
import { SecondaryButton } from '../../components/Button';
import { StatusBadge } from '../../components/StatusBadge';
import { EmptyState } from '../../components/EmptyState';
import { formatDate } from '../../utils/formatters';

const STATUS_FILTERS = ['All', 'Scheduled', 'Rescheduled', 'Completed', 'Cancelled'];

export function CustomerSiteVisits() {
  const { customerAccount, customerToken } = useApp();

  const [visits, setVisits] = useState([]);
  const [loading, setLoading] = useState(Boolean(customerToken));
  const [loadError, setLoadError] = useState('');
  const [statusFilter, setStatusFilter] = useState('All');

  const fetchVisits = useCallback(async () => {
    if (!customerToken) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setLoadError('');
    try {
      const rows = await customerPortalApi.listSiteVisits(customerToken);
      setVisits(Array.isArray(rows) ? rows.map(mapSiteVisit) : []);
    } catch (err) {
      setLoadError(err?.message || 'Unable to load your scheduled site visits.');
    } finally {
      setLoading(false);
    }
  }, [customerToken]);

  useEffect(() => {
    if (!customerToken) return;
    let active = true;
    customerPortalApi
      .listSiteVisits(customerToken)
      .then((rows) => {
        if (!active) return;
        setVisits(Array.isArray(rows) ? rows.map(mapSiteVisit) : []);
        setLoadError('');
      })
      .catch((err) => {
        if (!active) return;
        setLoadError(err?.message || 'Unable to load your scheduled site visits.');
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [customerToken]);

  const filteredVisits = useMemo(() => {
    if (statusFilter === 'All') return visits;
    return visits.filter((v) => v.status === statusFilter);
  }, [visits, statusFilter]);

  if (!customerAccount) return null;
  const { company } = customerAccount;

  return (
    <div>
      <PageHeader
        title="Site Visits"
        description={`Track your rooftop solar site inspections scheduled by ${company.profile.name}.`}
        actions={
          <SecondaryButton onClick={fetchVisits} disabled={loading}>
            <RefreshCw size={15} />
            Refresh
          </SecondaryButton>
        }
      />

      <div className="toolbar" style={{ justifyContent: 'flex-end' }}>
        <div className="filter-pills">
          {STATUS_FILTERS.map((status) => (
            <button
              key={status}
              type="button"
              className={`filter-pill ${statusFilter === status ? 'active' : ''}`}
              onClick={() => setStatusFilter(status)}
            >
              {status}
            </button>
          ))}
        </div>
      </div>

      {loading ? (
        <div
          className="card"
          style={{ padding: 36, textAlign: 'center', color: 'var(--secondary-text)' }}
        >
          Loading site visits...
        </div>
      ) : loadError ? (
        <div className="card" style={{ padding: 28, textAlign: 'center' }}>
          <p className="form-error" style={{ marginBottom: 14 }}>
            {loadError}
          </p>
          <SecondaryButton onClick={fetchVisits}>
            <RefreshCw size={15} />
            Retry
          </SecondaryButton>
        </div>
      ) : filteredVisits.length === 0 ? (
        <div className="card">
          <EmptyState
            icon={CalendarClock}
            title="No site visits found"
            description={
              statusFilter === 'All'
                ? 'When your solar company schedules a site inspection, the date, time, engineer, and status will appear here.'
                : `No site visits with status "${statusFilter}".`
            }
          />
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
          {filteredVisits.map((visit) => (
            <div key={visit.id} className="card">
              <div className="card-header">
                <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                  <CalendarClock size={18} color="var(--primary-navy)" />
                  <div>
                    <h2 className="card-title">
                      Site Visit {visit.id}
                    </h2>
                    <span style={{ fontSize: 12, color: 'var(--secondary-text)' }}>
                      {visit.companyName || company.profile.name}
                      {visit.enquiryId ? ` • Enquiry ${visit.enquiryId}` : ''}
                    </span>
                  </div>
                </div>
                <StatusBadge status={visit.status} />
              </div>

              <div className="card-body">
                <div className="info-list" style={{ marginBottom: 14 }}>
                  <div>
                    <div className="info-item-label">Site Visit Date</div>
                    <div className="info-item-value">{formatDate(visit.visitDate)}</div>
                  </div>
                  <div>
                    <div className="info-item-label">Site Visit Time</div>
                    <div className="info-item-value">{visit.visitTime}</div>
                  </div>
                  <div>
                    <div className="info-item-label">Solar Company</div>
                    <div className="info-item-value">
                      {visit.companyName || company.profile.name}
                    </div>
                  </div>
                  <div>
                    <div className="info-item-label">Assigned Engineer</div>
                    <div
                      className="info-item-value"
                      style={{ display: 'flex', alignItems: 'center', gap: 6 }}
                    >
                      <UserCheck size={14} color="var(--primary-navy)" />
                      <span>{visit.assignedEmployeeName || 'To be assigned'}</span>
                    </div>
                  </div>
                  <div>
                    <div className="info-item-label">Location</div>
                    <div
                      className="info-item-value"
                      style={{ display: 'flex', alignItems: 'center', gap: 6 }}
                    >
                      <MapPin size={14} color="var(--primary-navy)" />
                      <span>{visit.location}</span>
                    </div>
                  </div>
                  <div>
                    <div className="info-item-label">Visit Status</div>
                    <div className="info-item-value">
                      <StatusBadge status={visit.status} />
                    </div>
                  </div>
                  <div style={{ gridColumn: '1 / -1' }}>
                    <div className="info-item-label">Site Address</div>
                    <div className="info-item-value">{visit.address}</div>
                  </div>
                </div>

                {visit.notes && (
                  <div style={{ marginBottom: 10 }}>
                    <div className="info-item-label">Visit Notes</div>
                    <div className="info-item-value">{visit.notes}</div>
                  </div>
                )}

                {visit.outcomeNotes && (
                  <div
                    style={{
                      padding: '10px 14px',
                      borderRadius: 'var(--radius-md)',
                      backgroundColor: '#F0FDF4',
                      border: '1px solid #BBF7D0',
                      fontSize: 13,
                      marginTop: 8,
                    }}
                  >
                    <strong>Inspection Outcome:</strong> {visit.outcomeNotes}
                  </div>
                )}

                {visit.cancellationReason && (
                  <div
                    style={{
                      padding: '10px 14px',
                      borderRadius: 'var(--radius-md)',
                      backgroundColor: '#FEF2F2',
                      border: '1px solid #FECACA',
                      fontSize: 13,
                      marginTop: 8,
                    }}
                  >
                    <strong>Cancellation Reason:</strong> {visit.cancellationReason}
                  </div>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
