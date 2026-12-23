import { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Eye, Pencil, Plus, RefreshCw, Trash2 } from 'lucide-react';
import { useApp } from '../context/useApp';
import {
  companyCustomerApi,
  companyEmployeeApi,
  companyProjectApi,
  companyQuotationApi,
  mapProject,
  mapQuotation,
} from '../utils/apiClient';
import { PageHeader } from '../components/PageHeader';
import { PrimaryButton, SecondaryButton } from '../components/Button';
import { SearchBar } from '../components/SearchBar';
import { DataTable } from '../components/DataTable';
import { StatusBadge } from '../components/StatusBadge';
import { Modal } from '../components/Modal';
import { FormInput } from '../components/FormInput';
import { SelectInput } from '../components/SelectInput';
import { ConfirmDialog } from '../components/ConfirmDialog';
import { formatDate, getTodayISO } from '../utils/formatters';

const STATUS_FILTERS = ['All', 'Pending', 'In Progress', 'Completed'];

const EMPTY_FORM = {
  id: '',
  customerId: '',
  quotationId: '',
  assignedEmployeeId: '',
  name: '',
  systemCapacity: '',
  startDate: '',
  expectedCompletion: '',
  description: '',
  status: 'Pending',
};

export function Projects() {
  const { activeCompany, companyToken, saveProject, deleteProject, addToast } = useApp();
  const navigate = useNavigate();

  const [backendProjects, setBackendProjects] = useState([]);
  const [backendCustomers, setBackendCustomers] = useState([]);
  const [backendQuotations, setBackendQuotations] = useState([]);
  const [backendEmployees, setBackendEmployees] = useState([]);
  const [loading, setLoading] = useState(Boolean(companyToken));
  const [loadError, setLoadError] = useState('');

  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('All');
  const [modalOpen, setModalOpen] = useState(false);
  const [form, setForm] = useState(EMPTY_FORM);
  const [errors, setErrors] = useState({});
  const [submitError, setSubmitError] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState(null);

  const reloadBackendData = useCallback(async () => {
    if (!companyToken) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setLoadError('');
    try {
      const [projRows, custRows, quoteRows, empRows] = await Promise.all([
        companyProjectApi.listProjects(companyToken),
        companyCustomerApi.listCustomers(companyToken),
        companyQuotationApi.listQuotations(companyToken, { status: 'Accepted' }),
        companyEmployeeApi.listEmployees(companyToken, { status: 'Active' }),
      ]);
      setBackendProjects(Array.isArray(projRows) ? projRows.map(mapProject) : []);
      setBackendCustomers(Array.isArray(custRows) ? custRows : []);
      setBackendQuotations(Array.isArray(quoteRows) ? quoteRows.map(mapQuotation) : []);
      setBackendEmployees(Array.isArray(empRows) ? empRows : []);
    } catch (err) {
      setLoadError(err?.message || 'Unable to load projects.');
    } finally {
      setLoading(false);
    }
  }, [companyToken]);

  useEffect(() => {
    if (!companyToken) return;
    let active = true;
    Promise.all([
      companyProjectApi.listProjects(companyToken),
      companyCustomerApi.listCustomers(companyToken),
      companyQuotationApi.listQuotations(companyToken, { status: 'Accepted' }),
      companyEmployeeApi.listEmployees(companyToken, { status: 'Active' }),
    ])
      .then(([projRows, custRows, quoteRows, empRows]) => {
        if (!active) return;
        setBackendProjects(Array.isArray(projRows) ? projRows.map(mapProject) : []);
        setBackendCustomers(Array.isArray(custRows) ? custRows : []);
        setBackendQuotations(Array.isArray(quoteRows) ? quoteRows.map(mapQuotation) : []);
        setBackendEmployees(Array.isArray(empRows) ? empRows : []);
        setLoadError('');
      })
      .catch((err) => {
        if (!active) return;
        setLoadError(err?.message || 'Unable to load projects.');
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [companyToken]);

  const sourceCustomers = companyToken ? backendCustomers : activeCompany.customers;
  const sourceQuotations = companyToken ? backendQuotations : activeCompany.quotations;
  const sourceProjects = companyToken ? backendProjects : activeCompany.projects;

  const customerMap = useMemo(() => {
    const map = {};
    sourceCustomers.forEach((c) => {
      map[c.id] = c;
    });
    return map;
  }, [sourceCustomers]);

  const acceptedQuotations = useMemo(() => {
    return sourceQuotations.filter((q) => {
      if (q.status !== 'Accepted') return false;
      if (form.customerId && q.customerId !== form.customerId) return false;
      return true;
    });
  }, [sourceQuotations, form.customerId]);

  const employeeOptions = useMemo(() => {
    const list = companyToken
      ? backendEmployees
      : (activeCompany.employees || []).filter((e) => e.status === 'Active');
    return list.map((emp) => ({
      value: emp.id,
      label: `${emp.name} (${emp.role})`,
    }));
  }, [companyToken, backendEmployees, activeCompany.employees]);

  const filteredProjects = useMemo(() => {
    const q = search.trim().toLowerCase();
    return sourceProjects.filter((prj) => {
      if (statusFilter !== 'All' && prj.status !== statusFilter) return false;
      if (!q) return true;
      const custName = prj.customerName || customerMap[prj.customerId]?.name || '';
      const engName = prj.assignedEmployeeName || '';
      return (
        prj.id.toLowerCase().includes(q) ||
        prj.name.toLowerCase().includes(q) ||
        custName.toLowerCase().includes(q) ||
        engName.toLowerCase().includes(q)
      );
    });
  }, [sourceProjects, customerMap, search, statusFilter]);

  const openAddModal = () => {
    setForm({ ...EMPTY_FORM, startDate: getTodayISO() });
    setErrors({});
    setSubmitError('');
    setModalOpen(true);
  };

  const openEditModal = (project) => {
    setForm({
      ...EMPTY_FORM,
      ...project,
      assignedEmployeeId: project.assignedEmployeeId || '',
      originalPrimaryEngineerId: project.assignedEmployeeId || '',
      assignedEmployeeIds: Array.isArray(project.assignedEmployeeIds)
        ? project.assignedEmployeeIds
        : [],
    });
    setErrors({});
    setSubmitError('');
    setModalOpen(true);
  };

  const handleChange = (e) => {
    const { name, value } = e.target;
    setErrors((prev) => ({ ...prev, [name]: '' }));
    setSubmitError('');
    setForm((prev) => {
      const updated = { ...prev, [name]: value };
      if (name === 'quotationId' && value) {
        const qt = sourceQuotations.find((q) => q.id === value);
        if (qt) {
          updated.customerId = qt.customerId;
          updated.systemCapacity = qt.systemCapacity;
          if (!updated.name) {
            const custName =
              qt.customerName || customerMap[qt.customerId]?.name || 'Solar';
            updated.name = `${custName} ${qt.systemCapacity} kW Installation`;
          }
        }
      }
      return updated;
    });
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    const nextErrors = {};
    if (!form.customerId && !form.quotationId) {
      nextErrors.customerId = 'Please select a customer.';
    }
    if (!form.name.trim()) nextErrors.name = 'Project name is required.';
    if (!form.systemCapacity || Number(form.systemCapacity) <= 0) {
      nextErrors.systemCapacity = 'Enter valid system capacity.';
    }
    if (!form.startDate) nextErrors.startDate = 'Start date is required.';
    if (!form.expectedCompletion) {
      nextErrors.expectedCompletion = 'Expected completion date is required.';
    }

    if (Object.keys(nextErrors).length > 0) {
      setErrors(nextErrors);
      return;
    }

    if (!companyToken) {
      saveProject({
        ...form,
        name: form.name.trim(),
        systemCapacity: Number(form.systemCapacity),
        description: form.description.trim(),
      });
      setModalOpen(false);
      return;
    }

    setSubmitting(true);
    setSubmitError('');
    try {
      if (form.id) {
        const extraSecondaryIds = (form.assignedEmployeeIds || []).filter(
          (eid) =>
            eid &&
            eid !== form.originalPrimaryEngineerId &&
            eid !== form.assignedEmployeeId
        );
        const nextIds = form.assignedEmployeeId
          ? [form.assignedEmployeeId, ...extraSecondaryIds]
          : extraSecondaryIds;
        const payload = {
          name: form.name.trim(),
          system_capacity: Number(form.systemCapacity),
          start_date: form.startDate,
          expected_completion: form.expectedCompletion,
          description: form.description.trim(),
          status: form.status,
          assigned_employee_id: nextIds[0] || '',
          assigned_employee_ids: nextIds,
        };
        const updated = await companyProjectApi.updateProject(
          companyToken,
          form.id,
          payload
        );
        const mapped = mapProject(updated);
        setBackendProjects((prev) =>
          prev.map((p) => (p.id === mapped.id ? mapped : p))
        );
        addToast(`Project ${mapped.name} updated`);
      } else {
        const payload = {
          customer_id: form.customerId || null,
          quotation_id: form.quotationId || null,
          name: form.name.trim(),
          system_capacity: Number(form.systemCapacity),
          start_date: form.startDate,
          expected_completion: form.expectedCompletion,
          description: form.description.trim(),
          status: form.status,
          assigned_employee_id: form.assignedEmployeeId || null,
          assigned_employee_ids: form.assignedEmployeeId
            ? [form.assignedEmployeeId]
            : [],
        };
        const created = await companyProjectApi.createProject(companyToken, payload);
        const mapped = mapProject(created);
        setBackendProjects((prev) => [mapped, ...prev.filter((p) => p.id !== mapped.id)]);
        addToast(`Project ${mapped.name} created`);
      }
      setModalOpen(false);
    } catch (err) {
      const msg = err?.message || 'Failed to save project.';
      setSubmitError(msg);
      addToast(msg, 'error');
    } finally {
      setSubmitting(false);
    }
  };

  const columns = [
    {
      key: 'id',
      label: 'Project ID',
      render: (row) => <span className="font-semibold">{row.id}</span>,
    },
    {
      key: 'customerName',
      label: 'Customer Name',
      render: (row) =>
        row.customerName || customerMap[row.customerId]?.name || 'Unknown Customer',
    },
    {
      key: 'name',
      label: 'Project Name',
      render: (row) => <span className="font-medium">{row.name}</span>,
    },
    {
      key: 'systemCapacity',
      label: 'System Capacity',
      render: (row) => `${row.systemCapacity} kW`,
    },
    {
      key: 'assignedEmployeeName',
      label: 'Project Engineer',
      render: (row) =>
        row.assignedEmployeeName || <span className="text-muted">Unassigned</span>,
    },
    {
      key: 'startDate',
      label: 'Start Date',
      render: (row) => formatDate(row.startDate),
    },
    {
      key: 'expectedCompletion',
      label: 'Expected Completion',
      render: (row) => formatDate(row.expectedCompletion),
    },
    {
      key: 'status',
      label: 'Status',
      render: (row) => <StatusBadge status={row.status} />,
    },
    {
      key: 'actions',
      label: 'Actions',
      render: (row) => (
        <div className="table-actions">
          <button
            type="button"
            className="icon-btn"
            title="View Project"
            onClick={() => navigate(`/portal/projects/${row.id}`)}
          >
            <Eye size={15} />
          </button>
          <button
            type="button"
            className="icon-btn"
            title="Edit / Reassign Engineer"
            onClick={() => openEditModal(row)}
          >
            <Pencil size={15} />
          </button>
          {!companyToken && (
            <button
              type="button"
              className="icon-btn danger"
              title="Delete Project"
              onClick={() => setDeleteTarget(row)}
            >
              <Trash2 size={15} />
            </button>
          )}
        </div>
      ),
    },
  ];

  return (
    <div>
      <PageHeader
        title="Projects"
        description="Track ongoing solar installation schedules, engineers, and completion milestones."
        actions={
          <>
            {companyToken && (
              <SecondaryButton onClick={reloadBackendData} disabled={loading}>
                <RefreshCw size={15} />
                Refresh
              </SecondaryButton>
            )}
            <PrimaryButton onClick={openAddModal}>
              <Plus size={16} />
              Add Project
            </PrimaryButton>
          </>
        }
      />

      <div className="toolbar">
        <SearchBar
          value={search}
          onChange={setSearch}
          placeholder="Search project ID, project name, customer, or engineer..."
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
          Loading projects...
        </div>
      ) : loadError ? (
        <div className="card" style={{ padding: 28, textAlign: 'center' }}>
          <p className="form-error" style={{ marginBottom: 14 }}>
            {loadError}
          </p>
          <SecondaryButton onClick={reloadBackendData}>
            <RefreshCw size={15} />
            Retry
          </SecondaryButton>
        </div>
      ) : (
        <DataTable
          columns={columns}
          data={filteredProjects}
          emptyTitle="No projects found"
          emptyDescription="Add a solar installation project or adjust your status filter."
          emptyAction={
            <PrimaryButton onClick={openAddModal}>
              <Plus size={16} />
              Add Project
            </PrimaryButton>
          }
        />
      )}

      <Modal
        isOpen={modalOpen}
        onClose={() => setModalOpen(false)}
        title={form.id ? `Edit Project (${form.id})` : 'Add Project'}
      >
        <form onSubmit={handleSubmit} noValidate>
          <div className="form-grid">
            <SelectInput
              label="Select Customer"
              name="customerId"
              value={form.customerId}
              onChange={handleChange}
              placeholder="Choose customer"
              required={!form.quotationId}
              error={errors.customerId}
              options={sourceCustomers.map((c) => ({
                value: c.id,
                label: c.name,
              }))}
            />
            <SelectInput
              label="Accepted Quotation"
              name="quotationId"
              value={form.quotationId}
              onChange={handleChange}
              placeholder="Optional — link accepted quotation"
              options={acceptedQuotations.map((q) => ({
                value: q.id,
                label: `${q.quotationNumber || q.id} — ${
                  q.customerName || customerMap[q.customerId]?.name || ''
                } (${q.systemCapacity} kW)`,
              }))}
            />
            <FormInput
              label="Project Name"
              name="name"
              value={form.name}
              onChange={handleChange}
              placeholder="e.g. Sharma 5 kW Rooftop Solar"
              required
              error={errors.name}
            />
            <FormInput
              label="System Capacity (kW)"
              name="systemCapacity"
              type="number"
              min="1"
              step="0.5"
              value={form.systemCapacity}
              onChange={handleChange}
              placeholder="e.g. 5"
              required
              error={errors.systemCapacity}
            />
            <FormInput
              label="Start Date"
              name="startDate"
              type="date"
              value={form.startDate}
              onChange={handleChange}
              required
              error={errors.startDate}
            />
            <FormInput
              label="Expected Completion"
              name="expectedCompletion"
              type="date"
              value={form.expectedCompletion}
              onChange={handleChange}
              required
              error={errors.expectedCompletion}
            />
            <SelectInput
              label="Assign Engineer"
              name="assignedEmployeeId"
              value={form.assignedEmployeeId}
              onChange={handleChange}
              placeholder="Unassigned (Optional)"
              options={employeeOptions}
              hint={
                employeeOptions.length === 0
                  ? 'No active employees yet — add team members in Employees to assign one.'
                  : 'Independent from any site visit engineer assignment.'
              }
            />
            <SelectInput
              label="Project Status"
              name="status"
              value={form.status}
              onChange={handleChange}
              placeholder={null}
              options={['Pending', 'In Progress', 'Completed']}
            />
            <FormInput
              label="Project Description"
              name="description"
              value={form.description}
              onChange={handleChange}
              placeholder="Scope of work, net metering utility, site notes..."
              multiline
              className="form-full"
            />
          </div>
          {submitError && (
            <div className="form-error" style={{ marginTop: 10 }}>
              {submitError}
            </div>
          )}
          <div className="form-actions">
            <SecondaryButton
              type="button"
              onClick={() => setModalOpen(false)}
              disabled={submitting}
            >
              Cancel
            </SecondaryButton>
            <PrimaryButton type="submit" disabled={submitting}>
              {submitting ? 'Saving...' : 'Save Project'}
            </PrimaryButton>
          </div>
        </form>
      </Modal>

      <ConfirmDialog
        isOpen={Boolean(deleteTarget)}
        onClose={() => setDeleteTarget(null)}
        onConfirm={() => deleteProject(deleteTarget.id)}
        title="Delete Project"
        message={
          deleteTarget
            ? `Are you sure you want to delete project ${deleteTarget.name}?`
            : ''
        }
      />
    </div>
  );
}
