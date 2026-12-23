import { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { Eye, Pencil, RefreshCw, Trash2, Plus, X } from 'lucide-react';
import { useApp } from '../context/useApp';
import { companyEnquiryApi, mapCompanyEnquiry } from '../utils/apiClient';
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

const STATUS_FILTERS = ['All', 'New', 'Contacted', 'Converted', 'Rejected'];
const REQUIREMENT_OPTIONS = [
  'Residential On-Grid Rooftop',
  'Residential Hybrid System',
  'Commercial Industrial Rooftop',
  'Commercial On-Grid Plant',
  'Industrial Solar Plant',
  'Solar Water Pump',
];

const EMPTY_FORM = {
  id: '',
  customerId: '',
  solarRequirement: '',
  systemCapacity: '',
  siteLocation: '',
  siteAddress: '',
  notes: '',
  status: 'New',
  enquiryDate: '',
  photos: [],
};

export function Enquiries() {
  const {
    activeCompany,
    activeCompanyId,
    companyToken,
    saveEnquiry,
    deleteEnquiry,
    addToast,
  } = useApp();
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();

  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('All');
  const [backendEnquiries, setBackendEnquiries] = useState([]);
  const [loadingEnquiries, setLoadingEnquiries] = useState(Boolean(companyToken));
  const [loadError, setLoadError] = useState('');
  const [statusModalTarget, setStatusModalTarget] = useState(null);
  const [pendingStatus, setPendingStatus] = useState('New');
  const [updatingStatus, setUpdatingStatus] = useState(false);

  const [modalOpen, setModalOpen] = useState(
    () => !companyToken && searchParams.get('action') === 'add'
  );
  const [form, setForm] = useState(() => ({
    ...EMPTY_FORM,
    enquiryDate: getTodayISO(),
  }));
  const [errors, setErrors] = useState({});
  const [deleteTarget, setDeleteTarget] = useState(null);

  const fetchBackendEnquiries = useCallback(() => {
    if (!companyToken) return;
    setLoadingEnquiries(true);
    setLoadError('');
    companyEnquiryApi
      .listEnquiries(companyToken)
      .then((rows) => {
        setBackendEnquiries(
          Array.isArray(rows) ? rows.map(mapCompanyEnquiry) : []
        );
      })
      .catch((err) => {
        setLoadError(err?.message || 'Unable to load company enquiries.');
      })
      .finally(() => {
        setLoadingEnquiries(false);
      });
  }, [companyToken]);

  useEffect(() => {
    if (!companyToken) return;
    let active = true;
    companyEnquiryApi
      .listEnquiries(companyToken)
      .then((rows) => {
        if (!active) return;
        setBackendEnquiries(
          Array.isArray(rows) ? rows.map(mapCompanyEnquiry) : []
        );
        setLoadError('');
      })
      .catch((err) => {
        if (!active) return;
        setLoadError(err?.message || 'Unable to load company enquiries.');
      })
      .finally(() => {
        if (active) setLoadingEnquiries(false);
      });
    return () => {
      active = false;
    };
  }, [companyToken]);

  useEffect(() => {
    if (searchParams.get('action') === 'add') {
      if (companyToken && activeCompanyId) {
        navigate(`/enquiry/${activeCompanyId}`, { replace: true });
      } else {
        setSearchParams({}, { replace: true });
      }
    }
  }, [searchParams, setSearchParams, companyToken, activeCompanyId, navigate]);

  const customerMap = useMemo(() => {
    const map = {};
    activeCompany.customers.forEach((c) => {
      map[c.id] = c;
    });
    return map;
  }, [activeCompany.customers]);

  const sourceEnquiries = companyToken
    ? backendEnquiries
    : activeCompany.enquiries;

  const filteredEnquiries = useMemo(() => {
    const q = search.trim().toLowerCase();
    return sourceEnquiries.filter((enq) => {
      if (statusFilter !== 'All' && enq.status !== statusFilter) return false;
      if (!q) return true;
      const cust = customerMap[enq.customerId];
      const custName = cust?.name || enq.customerName || '';
      const custContact = cust?.contact || enq.customerContact || '';
      return (
        enq.id.toLowerCase().includes(q) ||
        enq.solarRequirement.toLowerCase().includes(q) ||
        enq.siteLocation.toLowerCase().includes(q) ||
        custName.toLowerCase().includes(q) ||
        custContact.toLowerCase().includes(q)
      );
    });
  }, [sourceEnquiries, customerMap, search, statusFilter]);

  const openAddModal = () => {
    if (companyToken) {
      navigate(`/enquiry/${activeCompanyId}`);
      return;
    }
    setForm({ ...EMPTY_FORM, enquiryDate: getTodayISO() });
    setErrors({});
    setModalOpen(true);
  };

  const openEditModal = (enquiry) => {
    if (enquiry.fromBackend || companyToken) {
      setStatusModalTarget(enquiry);
      setPendingStatus(enquiry.status || 'New');
      return;
    }
    setForm({
      ...enquiry,
      photos: enquiry.photos || [],
    });
    setErrors({});
    setModalOpen(true);
  };

  const handleSaveStatusModal = async (e) => {
    e.preventDefault();
    if (!statusModalTarget || !companyToken) return;
    setUpdatingStatus(true);
    try {
      const updated = await companyEnquiryApi.updateStatus(
        companyToken,
        statusModalTarget.id,
        pendingStatus
      );
      const mapped = mapCompanyEnquiry(updated);
      setBackendEnquiries((prev) =>
        prev.map((item) => (item.id === mapped.id ? mapped : item))
      );
      addToast(`Enquiry ${mapped.id} updated to ${mapped.status}`);
      setStatusModalTarget(null);
    } catch (err) {
      addToast(err?.message || 'Failed to update enquiry status.', 'error');
    } finally {
      setUpdatingStatus(false);
    }
  };

  const handleChange = (e) => {
    const { name, value } = e.target;
    setForm((prev) => {
      const updated = { ...prev, [name]: value };
      if (name === 'customerId' && value && !prev.id) {
        const cust = customerMap[value];
        if (cust) {
          updated.siteLocation = cust.location;
          updated.siteAddress = cust.address;
        }
      }
      return updated;
    });
  };

  const handlePhotoUpload = (e) => {
    const files = Array.from(e.target.files || []);
    files.forEach((file) => {
      const reader = new FileReader();
      reader.onload = () => {
        if (typeof reader.result === 'string') {
          setForm((prev) => ({
            ...prev,
            photos: [...prev.photos, reader.result],
          }));
        }
      };
      reader.readAsDataURL(file);
    });
    e.target.value = '';
  };

  const removePhoto = (index) => {
    setForm((prev) => ({
      ...prev,
      photos: prev.photos.filter((_, idx) => idx !== index),
    }));
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    const nextErrors = {};
    if (!form.customerId && !form.customerName) {
      nextErrors.customerId = 'Please select a customer.';
    }
    if (!form.solarRequirement) {
      nextErrors.solarRequirement = 'Solar requirement is required.';
    }
    if (!form.systemCapacity || Number(form.systemCapacity) <= 0) {
      nextErrors.systemCapacity = 'Enter valid capacity in kW.';
    }
    if (!form.siteLocation.trim()) {
      nextErrors.siteLocation = 'Site location is required.';
    }
    if (!form.siteAddress.trim()) {
      nextErrors.siteAddress = 'Site address is required.';
    }

    if (Object.keys(nextErrors).length > 0) {
      setErrors(nextErrors);
      return;
    }

    saveEnquiry({
      ...form,
      systemCapacity: Number(form.systemCapacity),
      siteLocation: form.siteLocation.trim(),
      siteAddress: form.siteAddress.trim(),
      notes: form.notes.trim(),
      enquiryDate: form.enquiryDate || getTodayISO(),
    });
    setModalOpen(false);
  };

  const columns = [
    {
      key: 'id',
      label: 'Enquiry ID',
      render: (row) => <span className="font-semibold">{row.id}</span>,
    },
    {
      key: 'customerName',
      label: 'Customer Name',
      render: (row) => {
        const name = customerMap[row.customerId]?.name || row.customerName || 'Unknown Customer';
        return (
          <div>
            <div className="font-medium">{name}</div>
            {!row.customerId && (
              <span className="text-muted" style={{ fontSize: 11 }}>
                Public Enquiry
              </span>
            )}
          </div>
        );
      },
    },
    {
      key: 'contact',
      label: 'Contact Number',
      render: (row) =>
        customerMap[row.customerId]?.contact || row.customerContact || '—',
    },
    {
      key: 'solarRequirement',
      label: 'Solar Requirement',
      render: (row) => (
        <div>
          <div className="font-medium">{row.solarRequirement}</div>
          <div className="text-muted" style={{ fontSize: 12 }}>
            {row.systemCapacity} kW
          </div>
        </div>
      ),
    },
    { key: 'siteLocation', label: 'Site Location' },
    {
      key: 'enquiryDate',
      label: 'Enquiry Date',
      render: (row) => formatDate(row.enquiryDate),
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
            title="View Enquiry"
            onClick={() => navigate(`/portal/enquiries/${row.id}`)}
          >
            <Eye size={15} />
          </button>
          <button
            type="button"
            className="icon-btn"
            title={row.fromBackend || companyToken ? 'Update Status' : 'Edit Enquiry'}
            onClick={() => openEditModal(row)}
          >
            <Pencil size={15} />
          </button>
          {!(row.fromBackend || companyToken) && (
            <button
              type="button"
              className="icon-btn danger"
              title="Delete Enquiry"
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
        title="Enquiries"
        description="Track incoming solar site enquiries and convert leads into quotations."
        actions={
          <PrimaryButton onClick={openAddModal}>
            <Plus size={16} />
            Add New Enquiry
          </PrimaryButton>
        }
      />

      <div className="toolbar">
        <SearchBar
          value={search}
          onChange={setSearch}
          placeholder="Search enquiry ID, customer, requirement, or location..."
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

      {loadingEnquiries ? (
        <div className="card" style={{ padding: 36, textAlign: 'center', color: 'var(--secondary-text)' }}>
          Loading company enquiries...
        </div>
      ) : loadError ? (
        <div className="card" style={{ padding: 28, textAlign: 'center' }}>
          <p className="form-error" style={{ marginBottom: 14 }}>
            {loadError}
          </p>
          <SecondaryButton onClick={fetchBackendEnquiries}>
            <RefreshCw size={15} />
            Retry
          </SecondaryButton>
        </div>
      ) : (
        <DataTable
          columns={columns}
          data={filteredEnquiries}
          emptyTitle="No enquiries found"
          emptyDescription="Enquiries submitted for your company will appear here."
          emptyAction={
            <PrimaryButton onClick={openAddModal}>
              <Plus size={16} />
              Add New Enquiry
            </PrimaryButton>
          }
        />
      )}

      <Modal
        isOpen={Boolean(statusModalTarget)}
        onClose={() => setStatusModalTarget(null)}
        title={`Update Status (${statusModalTarget?.id || ''})`}
      >
        <form onSubmit={handleSaveStatusModal} noValidate>
          <div className="form-group">
            <label htmlFor="modal-enquiry-status" className="form-label">
              Enquiry Status
            </label>
            <select
              id="modal-enquiry-status"
              className="form-control"
              value={pendingStatus}
              onChange={(e) => setPendingStatus(e.target.value)}
            >
              {STATUS_FILTERS.filter((s) => s !== 'All').map((st) => (
                <option key={st} value={st}>
                  {st}
                </option>
              ))}
            </select>
          </div>
          <div className="form-actions">
            <SecondaryButton
              type="button"
              disabled={updatingStatus}
              onClick={() => setStatusModalTarget(null)}
            >
              Cancel
            </SecondaryButton>
            <PrimaryButton type="submit" disabled={updatingStatus}>
              {updatingStatus ? 'Saving...' : 'Update Status'}
            </PrimaryButton>
          </div>
        </form>
      </Modal>

      <Modal
        isOpen={modalOpen}
        onClose={() => setModalOpen(false)}
        title={form.id ? `Edit Enquiry (${form.id})` : 'Add New Enquiry'}
      >
        <form onSubmit={handleSubmit} noValidate>
          <div className="form-grid">
            <SelectInput
              label="Select Customer"
              name="customerId"
              value={form.customerId}
              onChange={handleChange}
              placeholder="Choose existing customer"
              required
              error={errors.customerId}
              options={activeCompany.customers.map((c) => ({
                value: c.id,
                label: `${c.name} (${c.location})`,
              }))}
            />
            <SelectInput
              label="Solar Requirement"
              name="solarRequirement"
              value={form.solarRequirement}
              onChange={handleChange}
              placeholder="Select requirement type"
              required
              error={errors.solarRequirement}
              options={REQUIREMENT_OPTIONS}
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
              label="Site Location"
              name="siteLocation"
              value={form.siteLocation}
              onChange={handleChange}
              placeholder="e.g. Kothrud, Pune"
              required
              error={errors.siteLocation}
            />
            <FormInput
              label="Site Address"
              name="siteAddress"
              value={form.siteAddress}
              onChange={handleChange}
              placeholder="Complete rooftop/site address"
              required
              error={errors.siteAddress}
              className="form-full"
            />
            {form.id && (
              <SelectInput
                label="Status"
                name="status"
                value={form.status}
                onChange={handleChange}
                placeholder={null}
                options={['New', 'Contacted', 'Converted', 'Rejected']}
              />
            )}
            <div className="form-group form-full">
              <label htmlFor="site-photos-input" className="form-label">
                Site Photos
              </label>
              <input
                id="site-photos-input"
                type="file"
                accept="image/*"
                multiple
                className="form-control"
                onChange={handlePhotoUpload}
              />
              <span className="form-hint">
                Upload rooftop or electrical meter photos for site assessment.
              </span>
              {form.photos.length > 0 && (
                <div className="photo-preview-grid">
                  {form.photos.map((src, idx) => (
                    <div key={idx} className="photo-preview-item">
                      <img src={src} alt={`Site upload ${idx + 1}`} />
                      <button
                        type="button"
                        className="photo-remove-btn"
                        onClick={() => removePhoto(idx)}
                        aria-label="Remove photo"
                      >
                        <X size={13} />
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </div>
            <FormInput
              label="Additional Notes"
              name="notes"
              value={form.notes}
              onChange={handleChange}
              placeholder="Roof type, shadow notes, subsidy preference..."
              multiline
              className="form-full"
            />
          </div>
          <div className="form-actions">
            <SecondaryButton onClick={() => setModalOpen(false)}>
              Cancel
            </SecondaryButton>
            <PrimaryButton type="submit">Save Enquiry</PrimaryButton>
          </div>
        </form>
      </Modal>

      <ConfirmDialog
        isOpen={Boolean(deleteTarget)}
        onClose={() => setDeleteTarget(null)}
        onConfirm={() => deleteEnquiry(deleteTarget.id)}
        title="Delete Enquiry"
        message={
          deleteTarget
            ? `Are you sure you want to delete enquiry ${deleteTarget.id}?`
            : ''
        }
      />
    </div>
  );
}
