import { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import {
  ArrowLeft,
  CalendarClock,
  CheckCircle2,
  ExternalLink,
  FilePlus2,
  UserPlus,
  XCircle,
} from 'lucide-react';
import { useApp } from '../context/useApp';
import {
  companyCustomerApi,
  companyEmployeeApi,
  companyEnquiryApi,
  companySiteVisitApi,
  mapCompanyEnquiry,
  mapSiteVisit,
} from '../utils/apiClient';
import { ProtectedImage } from '../components/ProtectedImage';
import { PageHeader } from '../components/PageHeader';
import { Button, PrimaryButton, SecondaryButton } from '../components/Button';
import { StatusBadge } from '../components/StatusBadge';
import { EmptyState } from '../components/EmptyState';
import { FormInput } from '../components/FormInput';
import { SelectInput } from '../components/SelectInput';
import { Modal } from '../components/Modal';
import { formatDate, formatINR, getTodayISO } from '../utils/formatters';

const ENQUIRY_STATUSES = ['New', 'Contacted', 'Converted', 'Rejected'];

function SiteVisitForm({
  enquiry,
  activeVisit,
  employees = [],
  isBackendMode,
  onSave,
  onComplete,
  onCancelVisit,
}) {
  const isReschedulable =
    activeVisit &&
    activeVisit.status !== 'Completed' &&
    activeVisit.status !== 'Cancelled';

  const [visit, setVisit] = useState({
    visitDate: activeVisit?.visitDate || enquiry.siteVisit?.visitDate || getTodayISO(),
    visitTime: activeVisit?.visitTime || enquiry.siteVisit?.visitTime || '11:00 AM',
    assignedEmployeeId:
      activeVisit?.assignedEmployeeId ||
      enquiry.siteVisit?.assigned_employee_id ||
      '',
    engineer:
      activeVisit?.assignedEmployeeName || enquiry.siteVisit?.engineer || '',
    location: activeVisit?.location || enquiry.siteVisit?.location || enquiry.siteLocation || '',
    address: activeVisit?.address || enquiry.siteVisit?.address || enquiry.siteAddress || '',
    notes: activeVisit?.notes || enquiry.siteVisit?.notes || '',
  });
  const [error, setError] = useState('');
  const [saving, setSaving] = useState(false);

  const employeeOptions = employees.map((emp) => ({
    value: emp.id,
    label: `${emp.name} (${emp.role})`,
  }));

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!visit.visitDate || !visit.visitTime.trim()) {
      setError('Visit date and time are required.');
      return;
    }
    if (isBackendMode && !visit.location.trim()) {
      setError('Site location is required.');
      return;
    }
    setError('');
    setSaving(true);
    try {
      await onSave(visit);
    } catch (err) {
      setError(err?.message || 'Failed to save site visit.');
    } finally {
      setSaving(false);
    }
  };

  const displayStatus = activeVisit?.status || (enquiry.siteVisit ? enquiry.siteVisit.status || 'Scheduled' : '');

  return (
    <form onSubmit={handleSubmit} className="card" style={{ marginBottom: 24 }} noValidate>
      <div className="card-header">
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <CalendarClock size={18} color="var(--primary-navy)" />
          <h2 className="card-title">
            {isReschedulable ? `Site Visit (${activeVisit.id})` : 'Schedule Site Visit'}
          </h2>
        </div>
        {displayStatus && <StatusBadge status={displayStatus} />}
      </div>
      <div className="card-body">
        <div className="form-grid-3">
          <FormInput
            label="Visit Date"
            name="visitDate"
            type="date"
            value={visit.visitDate}
            onChange={(e) => setVisit((p) => ({ ...p, visitDate: e.target.value }))}
            required
          />
          <FormInput
            label="Visit Time"
            name="visitTime"
            value={visit.visitTime}
            onChange={(e) => setVisit((p) => ({ ...p, visitTime: e.target.value }))}
            placeholder="e.g. 11:00 AM"
            required
          />
          {isBackendMode ? (
            <SelectInput
              label="Assigned Engineer (Optional)"
              name="assignedEmployeeId"
              value={visit.assignedEmployeeId}
              onChange={(e) =>
                setVisit((p) => ({ ...p, assignedEmployeeId: e.target.value }))
              }
              options={employeeOptions}
              placeholder="Unassigned (Optional)"
              hint={
                employeeOptions.length === 0
                  ? 'Add engineers in Employees to assign them.'
                  : undefined
              }
            />
          ) : (
            <FormInput
              label="Assigned Engineer"
              name="engineer"
              value={visit.engineer}
              onChange={(e) => setVisit((p) => ({ ...p, engineer: e.target.value }))}
              placeholder="e.g. Vikram Shinde"
            />
          )}
          {isBackendMode && (
            <>
              <FormInput
                label="Site Location / City"
                name="location"
                value={visit.location}
                onChange={(e) =>
                  setVisit((p) => ({ ...p, location: e.target.value }))
                }
                placeholder="e.g. Pune"
                required
              />
              <FormInput
                label="Installation Address"
                name="address"
                value={visit.address}
                onChange={(e) =>
                  setVisit((p) => ({ ...p, address: e.target.value }))
                }
                placeholder="Full rooftop inspection address"
                className="form-full"
              />
            </>
          )}
          <FormInput
            label="Visit Notes"
            name="notes"
            value={visit.notes}
            onChange={(e) => setVisit((p) => ({ ...p, notes: e.target.value }))}
            placeholder="Roof access, shading check, net meter inspection..."
            className="form-full"
          />
        </div>
        {error && (
          <div className="form-error" style={{ marginTop: 10 }}>
            {error}
          </div>
        )}
        <div className="form-actions">
          {isBackendMode && isReschedulable && (
            <>
              <SecondaryButton
                type="button"
                onClick={onComplete}
                disabled={saving}
              >
                <CheckCircle2 size={15} color="var(--success)" />
                Mark Completed
              </SecondaryButton>
              <Button
                type="button"
                variant="danger"
                onClick={onCancelVisit}
                disabled={saving}
              >
                <XCircle size={15} />
                Cancel Visit
              </Button>
            </>
          )}
          <PrimaryButton type="submit" disabled={saving}>
            {saving
              ? 'Saving...'
              : isReschedulable
                ? 'Reschedule & Notify Customer'
                : enquiry.siteVisit && !isBackendMode
                  ? 'Update Site Visit & Notify Customer'
                  : 'Schedule Site Visit'}
          </PrimaryButton>
        </div>
      </div>
    </form>
  );
}

export function EnquiryDetails() {
  const { id } = useParams();
  const navigate = useNavigate();
  const {
    activeCompany,
    companyToken,
    addToast,
    updateEnquiryStatus,
    updateEnquirySiteVisit,
    createCustomerFromEnquiry,
  } = useApp();

  const [backendEnquiry, setBackendEnquiry] = useState(null);
  const [enquiryVisits, setEnquiryVisits] = useState([]);
  const [activeEmployees, setActiveEmployees] = useState([]);
  const [loading, setLoading] = useState(Boolean(companyToken));
  const [loadError, setLoadError] = useState('');
  const [updatingStatus, setUpdatingStatus] = useState(false);

  const [completeOpen, setCompleteOpen] = useState(false);
  const [outcomeNotes, setOutcomeNotes] = useState('');
  const [completeError, setCompleteError] = useState('');
  const [submittingComplete, setSubmittingComplete] = useState(false);

  const [cancelOpen, setCancelOpen] = useState(false);
  const [cancelReason, setCancelReason] = useState('');
  const [cancelError, setCancelError] = useState('');
  const [submittingCancel, setSubmittingCancel] = useState(false);

  useEffect(() => {
    if (!companyToken) return;
    let active = true;
    Promise.all([
      companyEnquiryApi.getEnquiry(companyToken, id),
      companySiteVisitApi.listVisits(companyToken, { enquiryId: id }).catch(() => []),
      companyEmployeeApi.listEmployees(companyToken, { status: 'Active' }).catch(() => []),
    ])
      .then(([enqData, visitsData, empData]) => {
        if (!active) return;
        setBackendEnquiry(mapCompanyEnquiry(enqData));
        setEnquiryVisits(Array.isArray(visitsData) ? visitsData.map(mapSiteVisit) : []);
        setActiveEmployees(Array.isArray(empData) ? empData : []);
        setLoadError('');
      })
      .catch((err) => {
        if (!active) return;
        setBackendEnquiry(null);
        setLoadError(
          err?.message || 'This enquiry does not exist in your company workspace.'
        );
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [companyToken, id]);

  const enquiry = companyToken
    ? backendEnquiry
    : activeCompany.enquiries.find((e) => e.id === id);

  const customer = companyToken
    ? backendEnquiry?.customer || null
    : enquiry?.customerId
      ? activeCompany.customers.find((c) => c.id === enquiry.customerId)
      : null;

  if (loading) {
    return (
      <div className="card" style={{ padding: 36, textAlign: 'center', color: 'var(--secondary-text)' }}>
        Loading enquiry details...
      </div>
    );
  }

  if (!enquiry) {
    return (
      <div className="card">
        <EmptyState
          title="Enquiry not found"
          description={
            loadError || 'This enquiry does not exist in the active company workspace.'
          }
          action={
            <SecondaryButton onClick={() => navigate('/portal/enquiries')}>
              <ArrowLeft size={16} />
              Back to Enquiries
            </SecondaryButton>
          }
        />
      </div>
    );
  }

  const handleStatusChange = async (newStatus) => {
    if (companyToken) {
      setUpdatingStatus(true);
      try {
        const updated = await companyEnquiryApi.updateStatus(
          companyToken,
          enquiry.id,
          newStatus
        );
        setBackendEnquiry(mapCompanyEnquiry(updated));
        addToast(`Enquiry ${enquiry.id} updated to ${newStatus}`);
      } catch (err) {
        addToast(err?.message || 'Failed to update enquiry status.', 'error');
      } finally {
        setUpdatingStatus(false);
      }
      return;
    }
    updateEnquiryStatus(enquiry.id, newStatus);
  };

  const handleCreateCustomer = async () => {
    if (!companyToken) {
      createCustomerFromEnquiry(enquiry.id);
      return;
    }
    try {
      const created = await companyCustomerApi.createCustomer(companyToken, {
        name: enquiry.customerName || 'Solar Customer',
        contact: enquiry.customerContact || '0000000000',
        email: enquiry.customerEmail || '',
        address: enquiry.siteAddress || '',
        location: enquiry.siteLocation || '',
      });
      await refreshBackendEnquiryAndVisits();
      addToast(`Customer ${created.name} created`);
    } catch (err) {
      addToast(err?.message || 'Unable to create customer record.', 'error');
    }
  };

  const handleCreateQuotation = () => {
    const targetCustomerId =
      enquiry.customerId || createCustomerFromEnquiry(enquiry.id);
    navigate(
      `/portal/quotations/new?customerId=${targetCustomerId}&enquiryId=${enquiry.id}`
    );
  };

  const activeVisit = enquiryVisits[0] || null;

  const refreshBackendEnquiryAndVisits = async () => {
    if (!companyToken) return;
    const [enqData, visitsData] = await Promise.all([
      companyEnquiryApi.getEnquiry(companyToken, id),
      companySiteVisitApi.listVisits(companyToken, { enquiryId: id }),
    ]);
    setBackendEnquiry(mapCompanyEnquiry(enqData));
    setEnquiryVisits(Array.isArray(visitsData) ? visitsData.map(mapSiteVisit) : []);
  };

  const handleSaveSiteVisit = async (visit) => {
    if (!companyToken) {
      updateEnquirySiteVisit(enquiry.id, visit);
      return;
    }

    const canReschedule =
      activeVisit &&
      activeVisit.status !== 'Completed' &&
      activeVisit.status !== 'Cancelled';

    try {
      if (canReschedule) {
        const updated = await companySiteVisitApi.rescheduleVisit(
          companyToken,
          activeVisit.id,
          {
            visit_date: visit.visitDate,
            visit_time: visit.visitTime.trim(),
            assigned_employee_id: visit.assignedEmployeeId || '',
            location: visit.location.trim() || null,
            address: visit.address.trim() || null,
            notes: visit.notes.trim(),
          }
        );
        const mapped = mapSiteVisit(updated);
        addToast(`Site visit ${mapped.id} rescheduled & customer notified`);
      } else {
        const created = await companySiteVisitApi.scheduleVisit(companyToken, {
          customer_id: enquiry.customerId || null,
          enquiry_id: enquiry.id,
          assigned_employee_id: visit.assignedEmployeeId || null,
          visit_date: visit.visitDate,
          visit_time: visit.visitTime.trim(),
          location: visit.location.trim() || enquiry.siteLocation,
          address: visit.address.trim() || enquiry.siteAddress,
          notes: visit.notes.trim(),
        });
        const mapped = mapSiteVisit(created);
        addToast(`Site visit ${mapped.id} scheduled & customer notified`);
      }
      await refreshBackendEnquiryAndVisits();
    } catch (err) {
      addToast(err?.message || 'Failed to schedule site visit.', 'error');
      throw err;
    }
  };

  const handleCompleteActiveVisit = async (e) => {
    e.preventDefault();
    if (!companyToken || !activeVisit) return;
    setSubmittingComplete(true);
    setCompleteError('');
    try {
      await companySiteVisitApi.completeVisit(companyToken, activeVisit.id, {
        outcome_notes: outcomeNotes.trim(),
        mark_enquiry_contacted: true,
      });
      await refreshBackendEnquiryAndVisits();
      setCompleteOpen(false);
      setOutcomeNotes('');
      addToast(`Site visit ${activeVisit.id} marked Completed`);
    } catch (err) {
      const msg = err?.message || 'Failed to complete site visit.';
      setCompleteError(msg);
      addToast(msg, 'error');
    } finally {
      setSubmittingComplete(false);
    }
  };

  const handleCancelActiveVisit = async (e) => {
    e.preventDefault();
    if (!companyToken || !activeVisit) return;
    if (cancelReason.trim().length < 2) {
      setCancelError('Cancellation reason is required.');
      return;
    }
    setSubmittingCancel(true);
    setCancelError('');
    try {
      await companySiteVisitApi.cancelVisit(companyToken, activeVisit.id, {
        cancellation_reason: cancelReason.trim(),
      });
      await refreshBackendEnquiryAndVisits();
      setCancelOpen(false);
      setCancelReason('');
      addToast(`Site visit ${activeVisit.id} cancelled`, 'info');
    } catch (err) {
      const msg = err?.message || 'Failed to cancel site visit.';
      setCancelError(msg);
      addToast(msg, 'error');
    } finally {
      setSubmittingCancel(false);
    }
  };

  return (
    <div>
      <PageHeader
        title={`Enquiry ${enquiry.id}`}
        description={`Logged on ${formatDate(enquiry.enquiryDate)}${
          enquiry.source ? ` • Source: ${enquiry.source}` : ''
        }`}
        actions={
          <>
            <SecondaryButton onClick={() => navigate('/portal/enquiries')}>
              <ArrowLeft size={16} />
              Back to Enquiries
            </SecondaryButton>
            <SecondaryButton onClick={() => navigate('/portal/site-visits')}>
              <CalendarClock size={16} />
              All Site Visits
            </SecondaryButton>
            {!customer && (
              <Button variant="navy" onClick={handleCreateCustomer}>
                <UserPlus size={16} />
                Create Customer Record
              </Button>
            )}
            <PrimaryButton onClick={handleCreateQuotation}>
              <FilePlus2 size={16} />
              Create Quotation
            </PrimaryButton>
          </>
        }
      />

      <div className="detail-grid">
        <div className="card">
          <div className="card-header">
            <h2 className="card-title">Customer Details</h2>
            {customer ? (
              <SecondaryButton
                size="sm"
                onClick={() => navigate(`/portal/customers/${customer.id}`)}
              >
                {customer.id}
                <ExternalLink size={13} />
              </SecondaryButton>
            ) : (
              <StatusBadge status="New" />
            )}
          </div>
          <div className="card-body">
            <div className="info-list">
              <div>
                <div className="info-item-label">Customer Name</div>
                <div className="info-item-value">
                  {customer?.name || enquiry.customerName || '—'}
                </div>
              </div>
              <div>
                <div className="info-item-label">Contact Number</div>
                <div className="info-item-value">
                  {customer?.contact || enquiry.customerContact || '—'}
                </div>
              </div>
              <div>
                <div className="info-item-label">Email</div>
                <div className="info-item-value">
                  {customer?.email || enquiry.customerEmail || '—'}
                </div>
              </div>
              <div>
                <div className="info-item-label">Address</div>
                <div className="info-item-value">
                  {customer?.address || enquiry.siteAddress || '—'}
                </div>
              </div>
            </div>
          </div>
        </div>

        <div className="card">
          <div className="card-header">
            <h2 className="card-title">Enquiry Status</h2>
            <StatusBadge status={enquiry.status} />
          </div>
          <div className="card-body">
            <div className="form-group">
              <label htmlFor="enquiry-status-select" className="form-label">
                Update Current Status
              </label>
              <select
                id="enquiry-status-select"
                className="form-control"
                value={enquiry.status}
                disabled={updatingStatus}
                onChange={(e) => handleStatusChange(e.target.value)}
              >
                {ENQUIRY_STATUSES.map((status) => (
                  <option key={status} value={status}>
                    {status}
                  </option>
                ))}
              </select>
              <span className="form-hint">
                Updating status automatically notifies the customer in their Customer Portal.
              </span>
            </div>
          </div>
        </div>
      </div>

      <SiteVisitForm
        key={`${enquiry.id}-${activeVisit?.id || 'none'}-${activeVisit?.status || ''}-${enquiry.siteVisit?.visitDate || 'none'}`}
        enquiry={enquiry}
        activeVisit={activeVisit}
        employees={activeEmployees}
        isBackendMode={Boolean(companyToken)}
        onSave={handleSaveSiteVisit}
        onComplete={() => {
          setOutcomeNotes('');
          setCompleteError('');
          setCompleteOpen(true);
        }}
        onCancelVisit={() => {
          setCancelReason('');
          setCancelError('');
          setCancelOpen(true);
        }}
      />

      <Modal
        isOpen={completeOpen}
        onClose={() => setCompleteOpen(false)}
        title={`Complete Site Visit ${activeVisit?.id || ''}`}
        size="sm"
      >
        <form onSubmit={handleCompleteActiveVisit} noValidate>
          <FormInput
            label="Inspection Outcome Notes"
            name="outcomeNotes"
            type="textarea"
            rows={3}
            value={outcomeNotes}
            onChange={(e) => setOutcomeNotes(e.target.value)}
            placeholder="Shadow analysis, roof dimensions, wiring path..."
          />
          {completeError && (
            <div className="form-error" style={{ marginTop: 8 }}>
              {completeError}
            </div>
          )}
          <div className="form-actions">
            <SecondaryButton
              type="button"
              onClick={() => setCompleteOpen(false)}
              disabled={submittingComplete}
            >
              Cancel
            </SecondaryButton>
            <PrimaryButton type="submit" disabled={submittingComplete}>
              {submittingComplete ? 'Completing...' : 'Mark Completed'}
            </PrimaryButton>
          </div>
        </form>
      </Modal>

      <Modal
        isOpen={cancelOpen}
        onClose={() => setCancelOpen(false)}
        title={`Cancel Site Visit ${activeVisit?.id || ''}`}
        size="sm"
      >
        <form onSubmit={handleCancelActiveVisit} noValidate>
          <FormInput
            label="Cancellation Reason"
            name="cancelReason"
            type="textarea"
            rows={3}
            value={cancelReason}
            onChange={(e) => {
              setCancelReason(e.target.value);
              setCancelError('');
            }}
            placeholder="Reason for cancelling site visit..."
            required
          />
          {cancelError && (
            <div className="form-error" style={{ marginTop: 8 }}>
              {cancelError}
            </div>
          )}
          <div className="form-actions">
            <SecondaryButton
              type="button"
              onClick={() => setCancelOpen(false)}
              disabled={submittingCancel}
            >
              Keep Visit
            </SecondaryButton>
            <Button
              type="submit"
              variant="danger"
              disabled={submittingCancel}
            >
              {submittingCancel ? 'Cancelling...' : 'Confirm Cancellation'}
            </Button>
          </div>
        </form>
      </Modal>

      <div className="detail-grid">
        <div className="card">
          <div className="card-header">
            <h2 className="card-title">Solar Requirements & Site Location</h2>
          </div>
          <div className="card-body">
            <div className="info-list" style={{ marginBottom: 16 }}>
              <div>
                <div className="info-item-label">Solar Requirement</div>
                <div className="info-item-value">{enquiry.solarRequirement}</div>
              </div>
              <div>
                <div className="info-item-label">System Capacity</div>
                <div className="info-item-value">{enquiry.systemCapacity} kW</div>
              </div>
              <div>
                <div className="info-item-label">Site Location / City</div>
                <div className="info-item-value">{enquiry.siteLocation}</div>
              </div>
              <div>
                <div className="info-item-label">Enquiry Date</div>
                <div className="info-item-value">
                  {formatDate(enquiry.enquiryDate)}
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
            <div>
              <div className="info-item-label">Additional Notes</div>
              <div className="info-item-value">
                {enquiry.notes || 'No additional notes recorded.'}
              </div>
            </div>
          </div>
        </div>

        <div className="card">
          <div className="card-header">
            <h2 className="card-title">Uploaded Site Photos</h2>
          </div>
          <div className="card-body">
            {!enquiry.photos || enquiry.photos.length === 0 ? (
              <p className="text-muted">
                No site photos were uploaded for this enquiry.
              </p>
            ) : (
              <div className="photo-preview-grid" style={{ marginTop: 0 }}>
                {enquiry.photos.map((src, idx) => (
                  <div key={idx} className="photo-preview-item">
                    <ProtectedImage
                      src={src}
                      token={companyToken}
                      alt={`Site preview ${idx + 1}`}
                    />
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
