import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  CalendarClock,
  CheckCircle2,
  Eye,
  Plus,
  RefreshCw,
  UserCheck,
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
import { PageHeader } from '../components/PageHeader';
import { Button, PrimaryButton, SecondaryButton } from '../components/Button';
import { SearchBar } from '../components/SearchBar';
import { DataTable } from '../components/DataTable';
import { StatusBadge } from '../components/StatusBadge';
import { Modal } from '../components/Modal';
import { FormInput } from '../components/FormInput';
import { SelectInput } from '../components/SelectInput';
import { formatDate, formatDateTime, getTodayISO } from '../utils/formatters';

const STATUS_FILTERS = ['All', 'Scheduled', 'Rescheduled', 'Completed', 'Cancelled'];

const EMPTY_SCHEDULE_FORM = {
  customerId: '',
  enquiryId: '',
  assignedEmployeeId: '',
  visitDate: '',
  visitTime: '11:00 AM',
  location: '',
  address: '',
  notes: '',
};

export function SiteVisits() {
  const { companyToken, addToast } = useApp();

  const [visits, setVisits] = useState([]);
  const [customers, setCustomers] = useState([]);
  const [enquiries, setEnquiries] = useState([]);
  const [employees, setEmployees] = useState([]);
  const [loading, setLoading] = useState(Boolean(companyToken));
  const [loadError, setLoadError] = useState('');

  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('All');

  // Schedule Modal
  const [scheduleOpen, setScheduleOpen] = useState(false);
  const [scheduleForm, setScheduleForm] = useState({
    ...EMPTY_SCHEDULE_FORM,
    visitDate: getTodayISO(),
  });
  const [scheduleErrors, setScheduleErrors] = useState({});
  const [scheduleApiError, setScheduleApiError] = useState('');
  const [submittingSchedule, setSubmittingSchedule] = useState(false);

  // Reschedule Modal
  const [rescheduleTarget, setRescheduleTarget] = useState(null);
  const [rescheduleForm, setRescheduleForm] = useState({
    visitDate: '',
    visitTime: '',
    assignedEmployeeId: '',
    location: '',
    address: '',
    notes: '',
  });
  const [rescheduleError, setRescheduleError] = useState('');
  const [submittingReschedule, setSubmittingReschedule] = useState(false);

  // Complete Modal
  const [completeTarget, setCompleteTarget] = useState(null);
  const [outcomeNotes, setOutcomeNotes] = useState('');
  const [markEnquiryContacted, setMarkEnquiryContacted] = useState(true);
  const [completeError, setCompleteError] = useState('');
  const [submittingComplete, setSubmittingComplete] = useState(false);

  // Cancel Modal
  const [cancelTarget, setCancelTarget] = useState(null);
  const [cancelReason, setCancelReason] = useState('');
  const [cancelError, setCancelError] = useState('');
  const [submittingCancel, setSubmittingCancel] = useState(false);

  // View Details Modal
  const [viewTarget, setViewTarget] = useState(null);

  // Assign Engineer Modal (independent engineer reassignment)
  const [assignTarget, setAssignTarget] = useState(null);
  const [assignEmployeeId, setAssignEmployeeId] = useState('');
  const [assignError, setAssignError] = useState('');
  const [submittingAssign, setSubmittingAssign] = useState(false);

  const loadWorkspaceData = useCallback(async () => {
    if (!companyToken) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setLoadError('');
    try {
      const [visitRows, customerRows, enquiryRows, employeeRows] = await Promise.all([
        companySiteVisitApi.listVisits(companyToken),
        companyCustomerApi.listCustomers(companyToken),
        companyEnquiryApi.listEnquiries(companyToken),
        companyEmployeeApi.listEmployees(companyToken, { status: 'Active' }),
      ]);
      setVisits(Array.isArray(visitRows) ? visitRows.map(mapSiteVisit) : []);
      setCustomers(Array.isArray(customerRows) ? customerRows : []);
      setEnquiries(Array.isArray(enquiryRows) ? enquiryRows.map(mapCompanyEnquiry) : []);
      setEmployees(Array.isArray(employeeRows) ? employeeRows : []);
    } catch (err) {
      setLoadError(err?.message || 'Unable to load site visits.');
    } finally {
      setLoading(false);
    }
  }, [companyToken]);

  useEffect(() => {
    if (!companyToken) return;
    let active = true;
    Promise.all([
      companySiteVisitApi.listVisits(companyToken),
      companyCustomerApi.listCustomers(companyToken),
      companyEnquiryApi.listEnquiries(companyToken),
      companyEmployeeApi.listEmployees(companyToken, { status: 'Active' }),
    ])
      .then(([visitRows, customerRows, enquiryRows, employeeRows]) => {
        if (!active) return;
        setVisits(Array.isArray(visitRows) ? visitRows.map(mapSiteVisit) : []);
        setCustomers(Array.isArray(customerRows) ? customerRows : []);
        setEnquiries(Array.isArray(enquiryRows) ? enquiryRows.map(mapCompanyEnquiry) : []);
        setEmployees(Array.isArray(employeeRows) ? employeeRows : []);
        setLoadError('');
      })
      .catch((err) => {
        if (!active) return;
        setLoadError(err?.message || 'Unable to load site visits.');
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [companyToken]);

  const filteredVisits = useMemo(() => {
    const q = search.trim().toLowerCase();
    return visits.filter((v) => {
      if (statusFilter !== 'All' && v.status !== statusFilter) return false;
      if (!q) return true;
      return (
        v.id.toLowerCase().includes(q) ||
        v.customerName.toLowerCase().includes(q) ||
        v.location.toLowerCase().includes(q) ||
        v.address.toLowerCase().includes(q) ||
        (v.assignedEmployeeName || '').toLowerCase().includes(q) ||
        (v.enquiryId || '').toLowerCase().includes(q) ||
        v.visitDate.toLowerCase().includes(q)
      );
    });
  }, [visits, search, statusFilter]);

  const customerOptions = useMemo(
    () =>
      customers.map((c) => ({
        value: c.id,
        label: `${c.name} (${c.location || c.contact})`,
      })),
    [customers]
  );

  const enquiryOptions = useMemo(() => {
    const list = scheduleForm.customerId
      ? enquiries.filter((e) => !e.customerId || e.customerId === scheduleForm.customerId)
      : enquiries;
    return list.map((e) => ({
      value: e.id,
      label: `${e.id} — ${e.customerName} (${e.siteLocation})`,
    }));
  }, [enquiries, scheduleForm.customerId]);

  const employeeOptions = useMemo(
    () =>
      employees.map((emp) => ({
        value: emp.id,
        label: `${emp.name} (${emp.role})`,
      })),
    [employees]
  );

  const openScheduleModal = () => {
    setScheduleForm({
      ...EMPTY_SCHEDULE_FORM,
      visitDate: getTodayISO(),
    });
    setScheduleErrors({});
    setScheduleApiError('');
    setScheduleOpen(true);
  };

  const handleScheduleFieldChange = (e) => {
    const { name, value } = e.target;
    setScheduleErrors((prev) => ({ ...prev, [name]: '' }));
    setScheduleApiError('');

    if (name === 'enquiryId') {
      const enq = enquiries.find((item) => item.id === value);
      setScheduleForm((prev) => ({
        ...prev,
        enquiryId: value,
        customerId: enq?.customerId || prev.customerId,
        location: enq?.siteLocation || prev.location,
        address: enq?.siteAddress || prev.address,
      }));
      return;
    }

    if (name === 'customerId') {
      const cust = customers.find((item) => item.id === value);
      setScheduleForm((prev) => {
        const currentEnq = enquiries.find((item) => item.id === prev.enquiryId);
        const keepEnquiry =
          currentEnq && (!currentEnq.customerId || currentEnq.customerId === value);
        return {
          ...prev,
          customerId: value,
          enquiryId: keepEnquiry ? prev.enquiryId : '',
          location: cust?.location || prev.location,
          address: cust?.address || prev.address,
        };
      });
      return;
    }

    setScheduleForm((prev) => ({ ...prev, [name]: value }));
  };

  const handleScheduleSubmit = async (e) => {
    e.preventDefault();
    if (!companyToken) {
      setScheduleApiError('Please log in as a company admin to schedule a site visit.');
      return;
    }

    const nextErrors = {};
    if (!scheduleForm.customerId && !scheduleForm.enquiryId) {
      nextErrors.customerId = 'Please select a customer or linked enquiry.';
    }
    if (!scheduleForm.visitDate) {
      nextErrors.visitDate = 'Visit date is required.';
    }
    if (!scheduleForm.visitTime.trim()) {
      nextErrors.visitTime = 'Visit time is required.';
    }
    if (!scheduleForm.location.trim()) {
      nextErrors.location = 'Site location is required.';
    }

    if (Object.keys(nextErrors).length > 0) {
      setScheduleErrors(nextErrors);
      return;
    }

    setSubmittingSchedule(true);
    setScheduleApiError('');
    try {
      const payload = {
        customer_id: scheduleForm.customerId || null,
        enquiry_id: scheduleForm.enquiryId || null,
        assigned_employee_id: scheduleForm.assignedEmployeeId || null,
        visit_date: scheduleForm.visitDate,
        visit_time: scheduleForm.visitTime.trim(),
        location: scheduleForm.location.trim(),
        address: scheduleForm.address.trim() || null,
        notes: scheduleForm.notes.trim(),
      };
      const created = await companySiteVisitApi.scheduleVisit(companyToken, payload);
      const mapped = mapSiteVisit(created);
      setVisits((prev) => [mapped, ...prev.filter((v) => v.id !== mapped.id)]);
      setScheduleOpen(false);
      addToast(`Site visit ${mapped.id} scheduled for ${mapped.visitDate}`);
    } catch (err) {
      const msg = err?.message || 'Failed to schedule site visit.';
      setScheduleApiError(msg);
      addToast(msg, 'error');
    } finally {
      setSubmittingSchedule(false);
    }
  };

  const openRescheduleModal = (visit) => {
    setRescheduleTarget(visit);
    setRescheduleForm({
      visitDate: visit.visitDate || getTodayISO(),
      visitTime: visit.visitTime || '11:00 AM',
      assignedEmployeeId: visit.assignedEmployeeId || '',
      location: visit.location || '',
      address: visit.address || '',
      notes: visit.notes || '',
    });
    setRescheduleError('');
  };

  const handleRescheduleSubmit = async (e) => {
    e.preventDefault();
    if (!rescheduleTarget || !companyToken) return;
    if (!rescheduleForm.visitDate || !rescheduleForm.visitTime.trim()) {
      setRescheduleError('Visit date and time are required.');
      return;
    }
    setSubmittingReschedule(true);
    setRescheduleError('');
    try {
      const updated = await companySiteVisitApi.rescheduleVisit(
        companyToken,
        rescheduleTarget.id,
        {
          visit_date: rescheduleForm.visitDate,
          visit_time: rescheduleForm.visitTime.trim(),
          assigned_employee_id: rescheduleForm.assignedEmployeeId || '',
          location: rescheduleForm.location.trim() || null,
          address: rescheduleForm.address.trim() || null,
          notes: rescheduleForm.notes.trim(),
        }
      );
      const mapped = mapSiteVisit(updated);
      setVisits((prev) => prev.map((v) => (v.id === mapped.id ? mapped : v)));
      setRescheduleTarget(null);
      addToast(`Site visit ${mapped.id} rescheduled to ${mapped.visitDate}`);
    } catch (err) {
      const msg = err?.message || 'Failed to reschedule site visit.';
      setRescheduleError(msg);
      addToast(msg, 'error');
    } finally {
      setSubmittingReschedule(false);
    }
  };

  const openCompleteModal = (visit) => {
    setCompleteTarget(visit);
    setOutcomeNotes(visit.outcomeNotes || '');
    setMarkEnquiryContacted(true);
    setCompleteError('');
  };

  const handleCompleteSubmit = async (e) => {
    e.preventDefault();
    if (!completeTarget || !companyToken) return;
    setSubmittingComplete(true);
    setCompleteError('');
    try {
      const updated = await companySiteVisitApi.completeVisit(
        companyToken,
        completeTarget.id,
        {
          outcome_notes: outcomeNotes.trim(),
          mark_enquiry_contacted: markEnquiryContacted,
        }
      );
      const mapped = mapSiteVisit(updated);
      setVisits((prev) => prev.map((v) => (v.id === mapped.id ? mapped : v)));
      setCompleteTarget(null);
      addToast(`Site visit ${mapped.id} marked Completed`);
    } catch (err) {
      const msg = err?.message || 'Failed to complete site visit.';
      setCompleteError(msg);
      addToast(msg, 'error');
    } finally {
      setSubmittingComplete(false);
    }
  };

  const openCancelModal = (visit) => {
    setCancelTarget(visit);
    setCancelReason('');
    setCancelError('');
  };

  const handleCancelSubmit = async (e) => {
    e.preventDefault();
    if (!cancelTarget || !companyToken) return;
    if (cancelReason.trim().length < 2) {
      setCancelError('Cancellation reason is required (at least 2 characters).');
      return;
    }
    setSubmittingCancel(true);
    setCancelError('');
    try {
      const updated = await companySiteVisitApi.cancelVisit(
        companyToken,
        cancelTarget.id,
        {
          cancellation_reason: cancelReason.trim(),
        }
      );
      const mapped = mapSiteVisit(updated);
      setVisits((prev) => prev.map((v) => (v.id === mapped.id ? mapped : v)));
      setCancelTarget(null);
      addToast(`Site visit ${mapped.id} cancelled`, 'info');
    } catch (err) {
      const msg = err?.message || 'Failed to cancel site visit.';
      setCancelError(msg);
      addToast(msg, 'error');
    } finally {
      setSubmittingCancel(false);
    }
  };

  const openAssignModal = (visit) => {
    setAssignTarget(visit);
    setAssignEmployeeId(visit.assignedEmployeeId || '');
    setAssignError('');
  };

  const handleAssignSubmit = async (e) => {
    e.preventDefault();
    if (!assignTarget || !companyToken) return;
    setSubmittingAssign(true);
    setAssignError('');
    try {
      const updated = await companySiteVisitApi.assignEmployee(
        companyToken,
        assignTarget.id,
        assignEmployeeId || null
      );
      const mapped = mapSiteVisit(updated);
      setVisits((prev) => prev.map((v) => (v.id === mapped.id ? mapped : v)));
      setAssignTarget(null);
      addToast(
        mapped.assignedEmployeeName
          ? `Assigned ${mapped.assignedEmployeeName} to site visit ${mapped.id}`
          : `Unassigned engineer on site visit ${mapped.id}`
      );
    } catch (err) {
      const msg = err?.message || 'Failed to update site visit engineer.';
      setAssignError(msg);
      addToast(msg, 'error');
    } finally {
      setSubmittingAssign(false);
    }
  };

  const columns = [
    {
      key: 'id',
      label: 'Visit ID',
      render: (row) => <span className="font-semibold">{row.id}</span>,
    },
    {
      key: 'customerName',
      label: 'Customer',
      render: (row) => (
        <div>
          <div className="font-semibold">{row.customerName}</div>
          <div className="text-muted" style={{ fontSize: 12 }}>
            {row.customerContact || row.customerId}
          </div>
        </div>
      ),
    },
    {
      key: 'enquiryId',
      label: 'Enquiry',
      render: (row) => row.enquiryId || <span className="text-muted">—</span>,
    },
    {
      key: 'visitDate',
      label: 'Date & Time',
      render: (row) => (
        <div>
          <div>{formatDate(row.visitDate)}</div>
          <div className="text-muted" style={{ fontSize: 12 }}>
            {row.visitTime}
          </div>
        </div>
      ),
    },
    { key: 'location', label: 'Location' },
    {
      key: 'assignedEmployeeName',
      label: 'Assigned Engineer',
      render: (row) =>
        row.assignedEmployeeName || <span className="text-muted">Unassigned</span>,
    },
    {
      key: 'status',
      label: 'Status',
      render: (row) => <StatusBadge status={row.status} />,
    },
    {
      key: 'actions',
      label: 'Actions',
      render: (row) => {
        const isClosed = row.status === 'Completed' || row.status === 'Cancelled';
        return (
          <div className="table-actions">
            <button
              type="button"
              className="icon-btn"
              title="View Details & History"
              onClick={() => setViewTarget(row)}
            >
              <Eye size={15} />
            </button>
            {!isClosed && (
              <>
                <button
                  type="button"
                  className="icon-btn"
                  title="Assign / Change Site Visit Engineer"
                  onClick={() => openAssignModal(row)}
                >
                  <UserCheck size={15} />
                </button>
                <button
                  type="button"
                  className="icon-btn"
                  title="Reschedule Site Visit"
                  onClick={() => openRescheduleModal(row)}
                >
                  <CalendarClock size={15} />
                </button>
                <button
                  type="button"
                  className="icon-btn"
                  title="Mark Completed"
                  onClick={() => openCompleteModal(row)}
                >
                  <CheckCircle2 size={15} color="var(--success)" />
                </button>
                <button
                  type="button"
                  className="icon-btn danger"
                  title="Cancel Site Visit"
                  onClick={() => openCancelModal(row)}
                >
                  <XCircle size={15} />
                </button>
              </>
            )}
          </div>
        );
      },
    },
  ];

  if (!companyToken) {
    return (
      <div className="card" style={{ padding: 28, textAlign: 'center' }}>
        <h2 className="card-title" style={{ marginBottom: 8 }}>
          Authentication Required
        </h2>
        <p className="text-muted">
          Please sign in with your Company Admin account to schedule and manage site visits.
        </p>
      </div>
    );
  }

  return (
    <div>
      <PageHeader
        title="Site Visits"
        description="Schedule rooftop inspections, assign engineers, and track visit outcomes."
        actions={
          <>
            <SecondaryButton onClick={loadWorkspaceData} disabled={loading}>
              <RefreshCw size={15} />
              Refresh
            </SecondaryButton>
            <PrimaryButton onClick={openScheduleModal}>
              <Plus size={16} />
              Schedule Site Visit
            </PrimaryButton>
          </>
        }
      />

      <div className="toolbar">
        <SearchBar
          value={search}
          onChange={setSearch}
          placeholder="Search visit ID, customer, enquiry, engineer, or location..."
        />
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
          <SecondaryButton onClick={loadWorkspaceData}>
            <RefreshCw size={15} />
            Retry
          </SecondaryButton>
        </div>
      ) : (
        <DataTable
          columns={columns}
          data={filteredVisits}
          emptyTitle="No site visits scheduled"
          emptyDescription="Schedule a rooftop site inspection to coordinate surveys with your engineering team."
          emptyAction={
            <PrimaryButton onClick={openScheduleModal}>
              <Plus size={16} />
              Schedule Site Visit
            </PrimaryButton>
          }
        />
      )}

      {/* Schedule Site Visit Modal */}
      <Modal
        isOpen={scheduleOpen}
        onClose={() => setScheduleOpen(false)}
        title="Schedule Site Visit"
      >
        <form onSubmit={handleScheduleSubmit} noValidate>
          <div className="form-grid">
            <SelectInput
              label="Customer"
              name="customerId"
              value={scheduleForm.customerId}
              onChange={handleScheduleFieldChange}
              options={customerOptions}
              placeholder="Select customer"
              required={!scheduleForm.enquiryId}
              error={scheduleErrors.customerId}
            />
            <SelectInput
              label="Linked Enquiry (Optional)"
              name="enquiryId"
              value={scheduleForm.enquiryId}
              onChange={handleScheduleFieldChange}
              options={enquiryOptions}
              placeholder="None (Direct Customer Visit)"
            />
            <FormInput
              label="Visit Date"
              name="visitDate"
              type="date"
              value={scheduleForm.visitDate}
              onChange={handleScheduleFieldChange}
              required
              error={scheduleErrors.visitDate}
            />
            <FormInput
              label="Visit Time"
              name="visitTime"
              value={scheduleForm.visitTime}
              onChange={handleScheduleFieldChange}
              placeholder="e.g. 11:00 AM"
              required
              error={scheduleErrors.visitTime}
            />
            <SelectInput
              label="Assigned Engineer (Optional)"
              name="assignedEmployeeId"
              value={scheduleForm.assignedEmployeeId}
              onChange={handleScheduleFieldChange}
              options={employeeOptions}
              placeholder="Unassigned (Optional)"
              hint={
                employeeOptions.length === 0
                  ? 'No active employees found; you can schedule unassigned or add engineers in Employees.'
                  : undefined
              }
            />
            <FormInput
              label="Site Location / City"
              name="location"
              value={scheduleForm.location}
              onChange={handleScheduleFieldChange}
              placeholder="e.g. Pune"
              required
              error={scheduleErrors.location}
            />
            <FormInput
              label="Site Address"
              name="address"
              value={scheduleForm.address}
              onChange={handleScheduleFieldChange}
              placeholder="Full rooftop address (defaults to customer/enquiry address)"
              className="form-full"
            />
            <FormInput
              label="Visit Notes"
              name="notes"
              value={scheduleForm.notes}
              onChange={handleScheduleFieldChange}
              placeholder="Roof access instructions, equipment required..."
              className="form-full"
            />
          </div>

          {scheduleApiError && (
            <div className="form-error" style={{ marginTop: 12 }}>
              {scheduleApiError}
            </div>
          )}

          <div className="form-actions">
            <SecondaryButton
              type="button"
              onClick={() => setScheduleOpen(false)}
              disabled={submittingSchedule}
            >
              Cancel
            </SecondaryButton>
            <PrimaryButton type="submit" disabled={submittingSchedule}>
              {submittingSchedule ? 'Scheduling...' : 'Schedule Site Visit'}
            </PrimaryButton>
          </div>
        </form>
      </Modal>

      {/* Reschedule Modal */}
      <Modal
        isOpen={Boolean(rescheduleTarget)}
        onClose={() => setRescheduleTarget(null)}
        title={`Reschedule Visit ${rescheduleTarget?.id || ''}`}
      >
        <form onSubmit={handleRescheduleSubmit} noValidate>
          <div className="form-grid">
            <FormInput
              label="New Visit Date"
              name="visitDate"
              type="date"
              value={rescheduleForm.visitDate}
              onChange={(e) =>
                setRescheduleForm((p) => ({ ...p, visitDate: e.target.value }))
              }
              required
            />
            <FormInput
              label="New Visit Time"
              name="visitTime"
              value={rescheduleForm.visitTime}
              onChange={(e) =>
                setRescheduleForm((p) => ({ ...p, visitTime: e.target.value }))
              }
              required
            />
            <SelectInput
              label="Assigned Engineer"
              name="assignedEmployeeId"
              value={rescheduleForm.assignedEmployeeId}
              onChange={(e) =>
                setRescheduleForm((p) => ({
                  ...p,
                  assignedEmployeeId: e.target.value,
                }))
              }
              options={employeeOptions}
              placeholder="Unassigned"
            />
            <FormInput
              label="Site Location"
              name="location"
              value={rescheduleForm.location}
              onChange={(e) =>
                setRescheduleForm((p) => ({ ...p, location: e.target.value }))
              }
            />
            <FormInput
              label="Site Address"
              name="address"
              value={rescheduleForm.address}
              onChange={(e) =>
                setRescheduleForm((p) => ({ ...p, address: e.target.value }))
              }
              className="form-full"
            />
            <FormInput
              label="Notes"
              name="notes"
              value={rescheduleForm.notes}
              onChange={(e) =>
                setRescheduleForm((p) => ({ ...p, notes: e.target.value }))
              }
              className="form-full"
            />
          </div>
          {rescheduleError && (
            <div className="form-error" style={{ marginTop: 12 }}>
              {rescheduleError}
            </div>
          )}
          <div className="form-actions">
            <SecondaryButton
              type="button"
              onClick={() => setRescheduleTarget(null)}
              disabled={submittingReschedule}
            >
              Cancel
            </SecondaryButton>
            <PrimaryButton type="submit" disabled={submittingReschedule}>
              {submittingReschedule ? 'Saving...' : 'Save Reschedule'}
            </PrimaryButton>
          </div>
        </form>
      </Modal>

      {/* Complete Modal */}
      <Modal
        isOpen={Boolean(completeTarget)}
        onClose={() => setCompleteTarget(null)}
        title={`Complete Visit ${completeTarget?.id || ''}`}
        size="sm"
      >
        <form onSubmit={handleCompleteSubmit} noValidate>
          <FormInput
            label="Inspection Outcome Notes"
            name="outcomeNotes"
            type="textarea"
            rows={3}
            value={outcomeNotes}
            onChange={(e) => setOutcomeNotes(e.target.value)}
            placeholder="Shadow analysis, roof dimensions, earthing points..."
          />
          <label
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: 8,
              fontSize: 13,
              marginTop: 8,
              cursor: 'pointer',
            }}
          >
            <input
              type="checkbox"
              checked={markEnquiryContacted}
              onChange={(e) => setMarkEnquiryContacted(e.target.checked)}
            />
            Mark linked New enquiry as Contacted
          </label>
          {completeError && (
            <div className="form-error" style={{ marginTop: 10 }}>
              {completeError}
            </div>
          )}
          <div className="form-actions">
            <SecondaryButton
              type="button"
              onClick={() => setCompleteTarget(null)}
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

      {/* Cancel Modal */}
      <Modal
        isOpen={Boolean(cancelTarget)}
        onClose={() => setCancelTarget(null)}
        title={`Cancel Visit ${cancelTarget?.id || ''}`}
        size="sm"
      >
        <form onSubmit={handleCancelSubmit} noValidate>
          <FormInput
            label="Cancellation Reason"
            name="cancellationReason"
            type="textarea"
            rows={3}
            value={cancelReason}
            onChange={(e) => {
              setCancelReason(e.target.value);
              setCancelError('');
            }}
            placeholder="Reason for cancelling the scheduled visit..."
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
              onClick={() => setCancelTarget(null)}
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

      {/* Assign Engineer Modal */}
      <Modal
        isOpen={Boolean(assignTarget)}
        onClose={() => setAssignTarget(null)}
        title={`Assign Engineer — ${assignTarget?.id || ''}`}
        size="sm"
      >
        <form onSubmit={handleAssignSubmit} noValidate>
          <SelectInput
            label="Site Visit Engineer"
            name="assignEmployeeId"
            value={assignEmployeeId}
            onChange={(e) => {
              setAssignEmployeeId(e.target.value);
              setAssignError('');
            }}
            options={employeeOptions}
            placeholder="Unassigned (Optional)"
            hint="Updating the site visit engineer does not modify any project assignment."
          />
          {assignError && (
            <div className="form-error" style={{ marginTop: 8 }}>
              {assignError}
            </div>
          )}
          <div className="form-actions">
            <SecondaryButton
              type="button"
              onClick={() => setAssignTarget(null)}
              disabled={submittingAssign}
            >
              Cancel
            </SecondaryButton>
            <PrimaryButton type="submit" disabled={submittingAssign}>
              {submittingAssign ? 'Saving...' : 'Save Engineer'}
            </PrimaryButton>
          </div>
        </form>
      </Modal>

      {/* View Visit Details & History Modal */}
      <Modal
        isOpen={Boolean(viewTarget)}
        onClose={() => setViewTarget(null)}
        title={`Site Visit ${viewTarget?.id || ''}`}
      >
        {viewTarget && (
          <div>
            <div className="info-list" style={{ marginBottom: 18 }}>
              <div>
                <div className="info-item-label">Customer</div>
                <div className="info-item-value">{viewTarget.customerName}</div>
              </div>
              <div>
                <div className="info-item-label">Status</div>
                <div className="info-item-value">
                  <StatusBadge status={viewTarget.status} />
                </div>
              </div>
              <div>
                <div className="info-item-label">Visit Date & Time</div>
                <div className="info-item-value">
                  {formatDate(viewTarget.visitDate)} at {viewTarget.visitTime}
                </div>
              </div>
              <div>
                <div className="info-item-label">Assigned Engineer</div>
                <div className="info-item-value">
                  {viewTarget.assignedEmployeeName || 'Unassigned'}
                </div>
              </div>
              <div>
                <div className="info-item-label">Location</div>
                <div className="info-item-value">{viewTarget.location}</div>
              </div>
              <div>
                <div className="info-item-label">Linked Enquiry</div>
                <div className="info-item-value">{viewTarget.enquiryId || '—'}</div>
              </div>
              <div style={{ gridColumn: '1 / -1' }}>
                <div className="info-item-label">Address</div>
                <div className="info-item-value">{viewTarget.address}</div>
              </div>
              {viewTarget.notes && (
                <div style={{ gridColumn: '1 / -1' }}>
                  <div className="info-item-label">Notes</div>
                  <div className="info-item-value">{viewTarget.notes}</div>
                </div>
              )}
              {viewTarget.outcomeNotes && (
                <div style={{ gridColumn: '1 / -1' }}>
                  <div className="info-item-label">Outcome Notes</div>
                  <div className="info-item-value">{viewTarget.outcomeNotes}</div>
                </div>
              )}
              {viewTarget.cancellationReason && (
                <div style={{ gridColumn: '1 / -1' }}>
                  <div className="info-item-label">Cancellation Reason</div>
                  <div className="info-item-value">{viewTarget.cancellationReason}</div>
                </div>
              )}
            </div>

            <div>
              <div className="info-item-label" style={{ marginBottom: 8 }}>
                Visit History
              </div>
              {viewTarget.history.length === 0 ? (
                <p className="text-muted">No history recorded.</p>
              ) : (
                <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                  {viewTarget.history.map((entry, idx) => (
                    <div
                      key={idx}
                      style={{
                        padding: '10px 12px',
                        borderRadius: 'var(--radius-md)',
                        border: '1px solid var(--border)',
                        backgroundColor: 'var(--page-bg)',
                        fontSize: 13,
                      }}
                    >
                      <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8 }}>
                        <strong>{entry.action}</strong>
                        <span className="text-muted" style={{ fontSize: 12 }}>
                          {formatDateTime(entry.timestamp)}
                        </span>
                      </div>
                      <div style={{ marginTop: 2 }}>{entry.detail}</div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
