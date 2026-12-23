import { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { Eye, Pencil, Plus, RefreshCw, RotateCcw, Trash2, UserCheck, UserX } from 'lucide-react';
import { useApp } from '../context/useApp';
import { companyCustomerApi, mapCustomer } from '../utils/apiClient';
import { PageHeader } from '../components/PageHeader';
import { PrimaryButton, SecondaryButton } from '../components/Button';
import { SearchBar } from '../components/SearchBar';
import { DataTable } from '../components/DataTable';
import { Modal } from '../components/Modal';
import { FormInput } from '../components/FormInput';
import { StatusBadge } from '../components/StatusBadge';
import { ConfirmDialog } from '../components/ConfirmDialog';
import { formatDate, getTodayISO } from '../utils/formatters';

const EMPTY_FORM = {
  id: '',
  name: '',
  contact: '',
  email: '',
  address: '',
  location: '',
  createdDate: '',
};

export function Customers() {
  const { activeCompany, companyToken, addToast, saveCustomer, deleteCustomer } =
    useApp();
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();

  const [customers, setCustomers] = useState([]);
  const [loading, setLoading] = useState(Boolean(companyToken));
  const [loadError, setLoadError] = useState('');
  const [includeInactive, setIncludeInactive] = useState(false);

  const [search, setSearch] = useState('');
  const [modalOpen, setModalOpen] = useState(
    () => searchParams.get('action') === 'add'
  );
  const [form, setForm] = useState(() => ({
    ...EMPTY_FORM,
    createdDate: getTodayISO(),
  }));
  const [errors, setErrors] = useState({});
  const [submitError, setSubmitError] = useState('');
  const [saving, setSaving] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState(null);

  const fetchCustomers = useCallback(async () => {
    if (!companyToken) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setLoadError('');
    try {
      const rows = await companyCustomerApi.listCustomers(companyToken, {
        includeInactive,
      });
      setCustomers(Array.isArray(rows) ? rows.map(mapCustomer) : []);
    } catch (err) {
      setLoadError(err?.message || 'Unable to load customers.');
    } finally {
      setLoading(false);
    }
  }, [companyToken, includeInactive]);

  useEffect(() => {
    if (!companyToken) return undefined;
    let active = true;
    companyCustomerApi
      .listCustomers(companyToken, { includeInactive })
      .then((rows) => {
        if (!active) return;
        setCustomers(Array.isArray(rows) ? rows.map(mapCustomer) : []);
        setLoadError('');
      })
      .catch((err) => {
        if (!active) return;
        setLoadError(err?.message || 'Unable to load customers.');
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [companyToken, includeInactive]);

  useEffect(() => {
    if (searchParams.get('action') === 'add') {
      setSearchParams({}, { replace: true });
    }
  }, [searchParams, setSearchParams]);

  const sourceCustomers = companyToken ? customers : activeCompany.customers;

  const filteredCustomers = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return sourceCustomers;
    return sourceCustomers.filter(
      (c) =>
        c.name.toLowerCase().includes(q) ||
        c.contact.toLowerCase().includes(q) ||
        c.email.toLowerCase().includes(q) ||
        c.location.toLowerCase().includes(q)
    );
  }, [sourceCustomers, search]);

  const openAddModal = () => {
    setForm({ ...EMPTY_FORM, createdDate: getTodayISO() });
    setErrors({});
    setSubmitError('');
    setModalOpen(true);
  };

  const openEditModal = (customer) => {
    setForm({ ...customer });
    setErrors({});
    setSubmitError('');
    setModalOpen(true);
  };

  const handleChange = (e) => {
    const { name, value } = e.target;
    setForm((prev) => ({ ...prev, [name]: value }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    const nextErrors = {};
    if (!form.name.trim() || form.name.trim().length < 2) {
      nextErrors.name = 'Customer name is required (min 2 characters).';
    }
    if (!form.contact.trim() || form.contact.replace(/\D/g, '').length < 10) {
      nextErrors.contact = 'Enter a valid 10-digit contact number.';
    }
    if (!form.email.trim() || !/^\S+@\S+\.\S+$/.test(form.email)) {
      nextErrors.email = 'Enter a valid email address.';
    }
    if (!form.address.trim() || form.address.trim().length < 5) {
      nextErrors.address = 'Address is required (min 5 characters).';
    }
    if (!form.location.trim() || form.location.trim().length < 2) {
      nextErrors.location = 'Installation location is required.';
    }

    if (Object.keys(nextErrors).length > 0) {
      setErrors(nextErrors);
      return;
    }

    if (!companyToken) {
      saveCustomer({
        ...form,
        name: form.name.trim(),
        contact: form.contact.trim(),
        email: form.email.trim(),
        address: form.address.trim(),
        location: form.location.trim(),
        createdDate: form.createdDate || getTodayISO(),
      });
      setModalOpen(false);
      return;
    }

    setErrors({});
    setSubmitError('');
    setSaving(true);
    try {
      const payload = {
        name: form.name.trim(),
        contact: form.contact.trim(),
        email: form.email.trim(),
        address: form.address.trim(),
        location: form.location.trim(),
      };
      if (form.id) {
        const updated = await companyCustomerApi.updateCustomer(
          companyToken,
          form.id,
          payload
        );
        const mapped = mapCustomer(updated);
        setCustomers((prev) =>
          prev.map((c) => (c.id === mapped.id ? mapped : c))
        );
        addToast(`Customer ${mapped.name} updated`);
      } else {
        const created = await companyCustomerApi.createCustomer(companyToken, {
          ...payload,
          created_date: form.createdDate || getTodayISO(),
        });
        const mapped = mapCustomer(created);
        setCustomers((prev) => [mapped, ...prev]);
        addToast(`Customer ${mapped.name} added`);
      }
      setModalOpen(false);
    } catch (err) {
      const msg = err?.message || 'Unable to save customer.';
      setSubmitError(msg);
      addToast(msg, 'error');
    } finally {
      setSaving(false);
    }
  };

  const handleToggleStatus = async (customer) => {
    if (!companyToken) {
      deleteCustomer(customer.id);
      return;
    }
    try {
      if (customer.isActive !== false) {
        await companyCustomerApi.deactivateCustomer(companyToken, customer.id);
        addToast(
          `${customer.name} deactivated (historical records preserved)`,
          'info'
        );
      } else {
        await companyCustomerApi.activateCustomer(companyToken, customer.id);
        addToast(`${customer.name} reactivated`);
      }
      await fetchCustomers();
    } catch (err) {
      addToast(err?.message || 'Failed to update customer status.', 'error');
    }
  };

  const columns = [
    {
      key: 'name',
      label: 'Customer Name',
      render: (row) => (
        <div>
          <span className="font-semibold">{row.name}</span>
          {companyToken && row.isActive === false && (
            <div style={{ marginTop: 3 }}>
              <StatusBadge status="Inactive" />
            </div>
          )}
        </div>
      ),
    },
    { key: 'contact', label: 'Contact Number' },
    { key: 'email', label: 'Email' },
    {
      key: 'address',
      label: 'Address',
      cellStyle: { maxWidth: 230 },
      render: (row) => (
        <span className="text-muted" style={{ fontSize: 13 }}>
          {row.address}
        </span>
      ),
    },
    { key: 'location', label: 'Installation Location' },
    {
      key: 'createdDate',
      label: 'Created Date',
      render: (row) => formatDate(row.createdDate),
    },
    {
      key: 'actions',
      label: 'Actions',
      render: (row) => (
        <div className="table-actions">
          <button
            type="button"
            className="icon-btn"
            title="View Customer"
            onClick={() => navigate(`/portal/customers/${row.id}`)}
          >
            <Eye size={15} />
          </button>
          <button
            type="button"
            className="icon-btn"
            title="Edit Customer"
            onClick={() => openEditModal(row)}
          >
            <Pencil size={15} />
          </button>
          {companyToken ? (
            row.isActive !== false ? (
              <button
                type="button"
                className="icon-btn danger"
                title="Deactivate Customer"
                onClick={() => setDeleteTarget(row)}
              >
                <UserX size={15} />
              </button>
            ) : (
              <button
                type="button"
                className="icon-btn"
                title="Reactivate Customer"
                onClick={() => handleToggleStatus(row)}
              >
                <UserCheck size={15} />
              </button>
            )
          ) : (
            <button
              type="button"
              className="icon-btn danger"
              title="Delete Customer"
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
        title="Customers"
        description="Manage residential, commercial, and industrial solar customers."
        actions={
          <>
            {companyToken && (
              <SecondaryButton onClick={fetchCustomers} disabled={loading}>
                <RefreshCw size={15} />
                Refresh
              </SecondaryButton>
            )}
            <PrimaryButton onClick={openAddModal}>
              <Plus size={16} />
              Add Customer
            </PrimaryButton>
          </>
        }
      />

      <div className="toolbar">
        <SearchBar
          value={search}
          onChange={setSearch}
          placeholder="Search by name, phone, email, or location..."
        />
        {companyToken && (
          <div className="filter-pills">
            <button
              type="button"
              className={`filter-pill ${!includeInactive ? 'active' : ''}`}
              onClick={() => setIncludeInactive(false)}
            >
              Active Only
            </button>
            <button
              type="button"
              className={`filter-pill ${includeInactive ? 'active' : ''}`}
              onClick={() => setIncludeInactive(true)}
            >
              Include Inactive
            </button>
          </div>
        )}
      </div>

      {loading ? (
        <div
          className="card"
          style={{ padding: 36, textAlign: 'center', color: 'var(--secondary-text)' }}
        >
          Loading customers...
        </div>
      ) : loadError ? (
        <div className="card" style={{ padding: 28, textAlign: 'center' }}>
          <p className="form-error" style={{ marginBottom: 14 }}>
            {loadError}
          </p>
          <SecondaryButton onClick={fetchCustomers}>
            <RotateCcw size={15} />
            Retry
          </SecondaryButton>
        </div>
      ) : (
        <DataTable
          columns={columns}
          data={filteredCustomers}
          emptyTitle="No customers found"
          emptyDescription="Add a customer or clear your search filter to view records."
          emptyAction={
            <PrimaryButton onClick={openAddModal}>
              <Plus size={16} />
              Add Customer
            </PrimaryButton>
          }
        />
      )}

      <Modal
        isOpen={modalOpen}
        onClose={() => setModalOpen(false)}
        title={form.id ? 'Edit Customer' : 'Add Customer'}
      >
        <form onSubmit={handleSubmit} noValidate>
          <div className="form-grid">
            <FormInput
              label="Customer Name"
              name="name"
              value={form.name}
              onChange={handleChange}
              placeholder="e.g. Ramesh Kulkarni"
              required
              error={errors.name}
            />
            <FormInput
              label="Contact Number"
              name="contact"
              value={form.contact}
              onChange={handleChange}
              placeholder="+91 98230 12345"
              required
              error={errors.contact}
            />
            <FormInput
              label="Email"
              name="email"
              type="email"
              value={form.email}
              onChange={handleChange}
              placeholder="customer@email.com"
              required
              error={errors.email}
            />
            <FormInput
              label="Installation Location"
              name="location"
              value={form.location}
              onChange={handleChange}
              placeholder="e.g. Baner, Pune"
              required
              error={errors.location}
            />
            <FormInput
              label="Address"
              name="address"
              value={form.address}
              onChange={handleChange}
              placeholder="Full street address, city, state"
              multiline
              required
              error={errors.address}
              className="form-full"
            />
          </div>
          {submitError && (
            <div className="form-error" style={{ marginTop: 10 }}>
              {submitError}
            </div>
          )}
          <div className="form-actions">
            <SecondaryButton onClick={() => setModalOpen(false)} disabled={saving}>
              Cancel
            </SecondaryButton>
            <PrimaryButton type="submit" disabled={saving}>
              {saving ? 'Saving...' : 'Save Customer'}
            </PrimaryButton>
          </div>
        </form>
      </Modal>

      <ConfirmDialog
        isOpen={Boolean(deleteTarget)}
        onClose={() => setDeleteTarget(null)}
        onConfirm={() => handleToggleStatus(deleteTarget)}
        title={companyToken ? 'Deactivate Customer' : 'Delete Customer'}
        message={
          deleteTarget
            ? companyToken
              ? `Deactivate ${deleteTarget.name}? Enquiries, quotations, projects, and payment history will be safely preserved.`
              : `Are you sure you want to delete ${deleteTarget.name}?`
            : ''
        }
      />
    </div>
  );
}
