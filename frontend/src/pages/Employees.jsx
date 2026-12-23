import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  CheckCircle2,
  Eye,
  Pencil,
  Plus,
  RefreshCw,
  Trash2,
} from 'lucide-react';
import { useApp } from '../context/useApp';
import {
  companyEmployeeApi,
  companyProjectApi,
  mapEmployee,
  mapProject,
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

const ROLE_OPTIONS = [
  'Operations Manager',
  'Lead Site Engineer',
  'Project Engineer',
  'Solar Installation Technician',
  'Solar Sales Executive',
  'Net Metering Coordinator',
  'Site Supervisor',
];

const EMPTY_FORM = {
  id: '',
  name: '',
  email: '',
  contact: '',
  role: '',
  assignedProjects: [],
  status: 'Active',
};

export function Employees() {
  const { activeCompany, companyToken, saveEmployee, deleteEmployee, addToast } =
    useApp();

  const [backendEmployees, setBackendEmployees] = useState([]);
  const [backendProjects, setBackendProjects] = useState([]);
  const [loading, setLoading] = useState(Boolean(companyToken));
  const [loadError, setLoadError] = useState('');

  const [search, setSearch] = useState('');
  const [modalOpen, setModalOpen] = useState(false);
  const [viewTarget, setViewTarget] = useState(null);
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
      const [empRows, projRows] = await Promise.all([
        companyEmployeeApi.listEmployees(companyToken),
        companyProjectApi.listProjects(companyToken),
      ]);
      setBackendEmployees(Array.isArray(empRows) ? empRows.map(mapEmployee) : []);
      setBackendProjects(Array.isArray(projRows) ? projRows.map(mapProject) : []);
    } catch (err) {
      setLoadError(err?.message || 'Unable to load employees.');
    } finally {
      setLoading(false);
    }
  }, [companyToken]);

  useEffect(() => {
    if (!companyToken) return;
    let active = true;
    Promise.all([
      companyEmployeeApi.listEmployees(companyToken),
      companyProjectApi.listProjects(companyToken),
    ])
      .then(([empRows, projRows]) => {
        if (!active) return;
        setBackendEmployees(Array.isArray(empRows) ? empRows.map(mapEmployee) : []);
        setBackendProjects(Array.isArray(projRows) ? projRows.map(mapProject) : []);
        setLoadError('');
      })
      .catch((err) => {
        if (!active) return;
        setLoadError(err?.message || 'Unable to load employees.');
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [companyToken]);

  const sourceEmployees = companyToken ? backendEmployees : activeCompany.employees;
  const sourceProjects = companyToken ? backendProjects : activeCompany.projects;

  const projectMap = useMemo(() => {
    const map = {};
    sourceProjects.forEach((p) => {
      map[p.id] = p;
    });
    return map;
  }, [sourceProjects]);

  const filteredEmployees = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return sourceEmployees;
    return sourceEmployees.filter(
      (emp) =>
        emp.name.toLowerCase().includes(q) ||
        emp.email.toLowerCase().includes(q) ||
        emp.role.toLowerCase().includes(q)
    );
  }, [sourceEmployees, search]);

  const openAddModal = () => {
    setForm(EMPTY_FORM);
    setErrors({});
    setSubmitError('');
    setModalOpen(true);
  };

  const openEditModal = (employee) => {
    setForm({
      ...employee,
      assignedProjects: employee.assignedProjects || [],
    });
    setErrors({});
    setSubmitError('');
    setModalOpen(true);
  };

  const handleChange = (e) => {
    const { name, value } = e.target;
    setErrors((prev) => ({ ...prev, [name]: '' }));
    setSubmitError('');
    setForm((prev) => ({ ...prev, [name]: value }));
  };

  const toggleProjectAssignment = (projectId) => {
    setForm((prev) => {
      const exists = prev.assignedProjects.includes(projectId);
      return {
        ...prev,
        assignedProjects: exists
          ? prev.assignedProjects.filter((id) => id !== projectId)
          : [...prev.assignedProjects, projectId],
      };
    });
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    const nextErrors = {};
    if (!form.name.trim()) nextErrors.name = 'Employee name is required.';
    if (!form.email.trim() || !/^\S+@\S+\.\S+$/.test(form.email)) {
      nextErrors.email = 'Enter a valid email address.';
    }
    if (!form.contact.trim() || form.contact.replace(/\D/g, '').length < 10) {
      nextErrors.contact = 'Enter a valid 10-digit contact number.';
    }
    if (!form.role) nextErrors.role = 'Please select a role.';

    if (Object.keys(nextErrors).length > 0) {
      setErrors(nextErrors);
      return;
    }

    if (!companyToken) {
      saveEmployee({
        ...form,
        name: form.name.trim(),
        email: form.email.trim(),
        contact: form.contact.trim(),
      });
      setModalOpen(false);
      return;
    }

    setSubmitting(true);
    setSubmitError('');
    try {
      const payload = {
        name: form.name.trim(),
        email: form.email.trim(),
        contact: form.contact.trim(),
        role: form.role,
        assigned_projects: form.assignedProjects || [],
        status: form.status || 'Active',
      };
      if (form.id) {
        const updated = await companyEmployeeApi.updateEmployee(
          companyToken,
          form.id,
          payload
        );
        const mapped = mapEmployee(updated);
        setBackendEmployees((prev) =>
          prev.map((emp) => (emp.id === mapped.id ? mapped : emp))
        );
        addToast(`Employee ${mapped.name} updated`);
      } else {
        const created = await companyEmployeeApi.createEmployee(companyToken, payload);
        const mapped = mapEmployee(created);
        setBackendEmployees((prev) => [
          mapped,
          ...prev.filter((emp) => emp.id !== mapped.id),
        ]);
        addToast(`Employee ${mapped.name} added`);
      }
      setModalOpen(false);
    } catch (err) {
      const msg = err?.message || 'Failed to save employee.';
      setSubmitError(msg);
      addToast(msg, 'error');
    } finally {
      setSubmitting(false);
    }
  };

  const handleDeactivateOrActivate = async (employee) => {
    if (!companyToken) {
      deleteEmployee(employee.id);
      return;
    }
    try {
      const updated =
        employee.status === 'Inactive'
          ? await companyEmployeeApi.activateEmployee(companyToken, employee.id)
          : await companyEmployeeApi.deactivateEmployee(companyToken, employee.id);
      const mapped = mapEmployee(updated);
      setBackendEmployees((prev) =>
        prev.map((emp) => (emp.id === mapped.id ? mapped : emp))
      );
      addToast(
        mapped.status === 'Inactive'
          ? `Employee ${mapped.name} deactivated`
          : `Employee ${mapped.name} reactivated`,
        'info'
      );
    } catch (err) {
      addToast(err?.message || 'Failed to update employee status.', 'error');
    }
  };

  const formatAssignedProjects = (ids = []) => {
    if (!ids.length) return <span className="text-muted">None</span>;
    return ids.map((id) => projectMap[id]?.name || id).join(', ');
  };

  const columns = [
    {
      key: 'name',
      label: 'Employee Name',
      render: (row) => <span className="font-semibold">{row.name}</span>,
    },
    { key: 'email', label: 'Email' },
    { key: 'contact', label: 'Contact' },
    { key: 'role', label: 'Role' },
    {
      key: 'assignedProjects',
      label: 'Assigned Projects',
      render: (row) => formatAssignedProjects(row.assignedProjects),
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
            title="View Employee"
            onClick={() => setViewTarget(row)}
          >
            <Eye size={15} />
          </button>
          <button
            type="button"
            className="icon-btn"
            title="Edit Employee"
            onClick={() => openEditModal(row)}
          >
            <Pencil size={15} />
          </button>
          {companyToken && row.status === 'Inactive' ? (
            <button
              type="button"
              className="icon-btn"
              title="Reactivate Employee"
              onClick={() => handleDeactivateOrActivate(row)}
            >
              <CheckCircle2 size={15} color="var(--success)" />
            </button>
          ) : (
            <button
              type="button"
              className="icon-btn danger"
              title={companyToken ? 'Deactivate Employee' : 'Delete Employee'}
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
        title="Employees"
        description="Manage solar engineers, technicians, and sales staff in your company."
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
              Add Employee
            </PrimaryButton>
          </>
        }
      />

      <div className="toolbar">
        <SearchBar
          value={search}
          onChange={setSearch}
          placeholder="Search employee name, email, or role..."
        />
      </div>

      {loading ? (
        <div
          className="card"
          style={{ padding: 36, textAlign: 'center', color: 'var(--secondary-text)' }}
        >
          Loading company employees...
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
          data={filteredEmployees}
          emptyTitle="No employees found"
          emptyDescription="Add team members to assign them to site visits and solar installation projects."
          emptyAction={
            <PrimaryButton onClick={openAddModal}>
              <Plus size={16} />
              Add Employee
            </PrimaryButton>
          }
        />
      )}

      <Modal
        isOpen={modalOpen}
        onClose={() => setModalOpen(false)}
        title={form.id ? 'Edit Employee' : 'Add Employee'}
      >
        <form onSubmit={handleSubmit} noValidate>
          <div className="form-grid">
            <FormInput
              label="Employee Name"
              name="name"
              value={form.name}
              onChange={handleChange}
              placeholder="e.g. Vikram Shinde"
              required
              error={errors.name}
            />
            <FormInput
              label="Email"
              name="email"
              type="email"
              value={form.email}
              onChange={handleChange}
              placeholder="employee@company.in"
              required
              error={errors.email}
            />
            <FormInput
              label="Contact Number"
              name="contact"
              value={form.contact}
              onChange={handleChange}
              placeholder="+91 98220 11223"
              required
              error={errors.contact}
            />
            <SelectInput
              label="Role"
              name="role"
              value={form.role}
              onChange={handleChange}
              placeholder="Select role"
              required
              error={errors.role}
              options={ROLE_OPTIONS}
            />
            <SelectInput
              label="Status"
              name="status"
              value={form.status}
              onChange={handleChange}
              placeholder={null}
              options={['Active', 'On Leave', 'Inactive']}
            />

            <div className="form-group form-full">
              <label className="form-label">Assigned Projects</label>
              {sourceProjects.length === 0 ? (
                <p className="form-hint">
                  No projects available yet in this company workspace.
                </p>
              ) : (
                <div
                  style={{
                    display: 'grid',
                    gridTemplateColumns: 'repeat(2, minmax(0, 1fr))',
                    gap: 8,
                    padding: 12,
                    border: '1px solid var(--border)',
                    borderRadius: 'var(--radius-md)',
                    backgroundColor: 'var(--page-bg)',
                  }}
                >
                  {sourceProjects.map((prj) => (
                    <label
                      key={prj.id}
                      style={{
                        display: 'flex',
                        alignItems: 'center',
                        gap: 8,
                        fontSize: 13,
                        cursor: 'pointer',
                      }}
                    >
                      <input
                        type="checkbox"
                        checked={form.assignedProjects.includes(prj.id)}
                        onChange={() => toggleProjectAssignment(prj.id)}
                      />
                      <span>
                        {prj.id} — {prj.name}
                      </span>
                    </label>
                  ))}
                </div>
              )}
            </div>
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
              {submitting ? 'Saving...' : 'Save Employee'}
            </PrimaryButton>
          </div>
        </form>
      </Modal>

      <Modal
        isOpen={Boolean(viewTarget)}
        onClose={() => setViewTarget(null)}
        title={viewTarget ? `${viewTarget.name} (${viewTarget.id})` : ''}
      >
        {viewTarget && (
          <div>
            <div className="info-list" style={{ marginBottom: 18 }}>
              <div>
                <div className="info-item-label">Full Name</div>
                <div className="info-item-value">{viewTarget.name}</div>
              </div>
              <div>
                <div className="info-item-label">Role</div>
                <div className="info-item-value">{viewTarget.role}</div>
              </div>
              <div>
                <div className="info-item-label">Email</div>
                <div className="info-item-value">{viewTarget.email}</div>
              </div>
              <div>
                <div className="info-item-label">Contact</div>
                <div className="info-item-value">{viewTarget.contact}</div>
              </div>
              <div>
                <div className="info-item-label">Status</div>
                <div className="info-item-value">
                  <StatusBadge status={viewTarget.status} />
                </div>
              </div>
            </div>
            <div>
              <div className="info-item-label" style={{ marginBottom: 8 }}>
                Assigned Projects
              </div>
              {(!viewTarget.assignedProjects ||
                viewTarget.assignedProjects.length === 0) ? (
                <p className="text-muted">No projects currently assigned.</p>
              ) : (
                <ul style={{ margin: 0, paddingLeft: 18 }}>
                  {viewTarget.assignedProjects.map((pid) => (
                    <li key={pid} style={{ marginBottom: 4 }}>
                      {pid} — {projectMap[pid]?.name || 'Project'}
                    </li>
                  ))}
                </ul>
              )}
            </div>
            <div className="form-actions">
              <SecondaryButton onClick={() => setViewTarget(null)}>
                Close
              </SecondaryButton>
            </div>
          </div>
        )}
      </Modal>

      <ConfirmDialog
        isOpen={Boolean(deleteTarget)}
        onClose={() => setDeleteTarget(null)}
        onConfirm={() => handleDeactivateOrActivate(deleteTarget)}
        title={companyToken ? 'Deactivate Employee' : 'Remove Employee'}
        message={
          deleteTarget
            ? companyToken
              ? `Deactivate ${deleteTarget.name}? Historical assignments will be preserved and they will no longer appear for new assignments.`
              : `Are you sure you want to remove ${deleteTarget.name}?`
            : ''
        }
      />
    </div>
  );
}
