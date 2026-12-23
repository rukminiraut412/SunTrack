import { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Eye, Pencil, Plus, RefreshCw, Send, Trash2 } from 'lucide-react';
import { useApp } from '../context/useApp';
import { companyQuotationApi, mapQuotation } from '../utils/apiClient';
import { PageHeader } from '../components/PageHeader';
import { PrimaryButton, SecondaryButton } from '../components/Button';
import { SearchBar } from '../components/SearchBar';
import { DataTable } from '../components/DataTable';
import { StatusBadge } from '../components/StatusBadge';
import { ConfirmDialog } from '../components/ConfirmDialog';
import { formatDate, formatINR } from '../utils/formatters';

const STATUS_FILTERS = ['All', 'Draft', 'Sent', 'Accepted', 'Rejected'];

export function Quotations() {
  const { activeCompany, companyToken, addToast, sendQuotationToCustomer, deleteQuotation } =
    useApp();
  const navigate = useNavigate();

  const [quotations, setQuotations] = useState([]);
  const [loading, setLoading] = useState(Boolean(companyToken));
  const [loadError, setLoadError] = useState('');
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('All');
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [sendingId, setSendingId] = useState('');

  const fetchQuotations = useCallback(async () => {
    if (!companyToken) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setLoadError('');
    try {
      const rows = await companyQuotationApi.listQuotations(companyToken);
      setQuotations(Array.isArray(rows) ? rows.map(mapQuotation) : []);
    } catch (err) {
      setLoadError(err?.message || 'Unable to load quotations.');
    } finally {
      setLoading(false);
    }
  }, [companyToken]);

  useEffect(() => {
    if (!companyToken) return undefined;
    let active = true;
    companyQuotationApi
      .listQuotations(companyToken)
      .then((rows) => {
        if (!active) return;
        setQuotations(Array.isArray(rows) ? rows.map(mapQuotation) : []);
        setLoadError('');
      })
      .catch((err) => {
        if (!active) return;
        setLoadError(err?.message || 'Unable to load quotations.');
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [companyToken]);

  const customerMap = useMemo(() => {
    const map = {};
    activeCompany.customers.forEach((c) => {
      map[c.id] = c;
    });
    return map;
  }, [activeCompany.customers]);

  const sourceQuotations = companyToken ? quotations : activeCompany.quotations;

  const filteredQuotations = useMemo(() => {
    const q = search.trim().toLowerCase();
    return sourceQuotations.filter((qt) => {
      if (statusFilter !== 'All' && qt.status !== statusFilter) return false;
      if (!q) return true;
      const custName = qt.customerName || customerMap[qt.customerId]?.name || '';
      return (
        qt.id.toLowerCase().includes(q) ||
        (qt.quotationNumber || '').toLowerCase().includes(q) ||
        (qt.panelBrand || '').toLowerCase().includes(q) ||
        custName.toLowerCase().includes(q)
      );
    });
  }, [sourceQuotations, customerMap, search, statusFilter]);

  const handleSend = async (qt) => {
    if (!companyToken) {
      sendQuotationToCustomer(qt.id);
      return;
    }
    setSendingId(qt.id);
    try {
      const updated = await companyQuotationApi.sendQuotation(companyToken, qt.id);
      const mapped = mapQuotation(updated);
      setQuotations((prev) => prev.map((item) => (item.id === mapped.id ? mapped : item)));
      addToast(`Quotation ${mapped.quotationNumber || mapped.id} sent to customer`);
    } catch (err) {
      addToast(err?.message || 'Unable to send quotation.', 'error');
    } finally {
      setSendingId('');
    }
  };

  const columns = [
    {
      key: 'id',
      label: 'Quotation ID',
      render: (row) => (
        <div>
          <span className="font-semibold">{row.quotationNumber || row.id}</span>
          {row.version > 1 && (
            <div className="text-muted" style={{ fontSize: 11 }}>
              Rev v{row.version}
            </div>
          )}
        </div>
      ),
    },
    {
      key: 'customerName',
      label: 'Customer Name',
      render: (row) =>
        row.customerName || customerMap[row.customerId]?.name || 'Unknown Customer',
    },
    {
      key: 'systemCapacity',
      label: 'System Capacity',
      render: (row) => `${row.systemCapacity} kW`,
    },
    {
      key: 'totalCost',
      label: 'Total Cost',
      render: (row) => (
        <span className="font-semibold">{formatINR(row.totalCost)}</span>
      ),
    },
    {
      key: 'quotationDate',
      label: 'Quotation Date',
      render: (row) => formatDate(row.quotationDate),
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
          {row.status === 'Draft' && (
            <button
              type="button"
              className="icon-btn"
              title="Send Quotation to Customer"
              disabled={sendingId === row.id}
              onClick={() => handleSend(row)}
            >
              <Send size={15} />
            </button>
          )}
          <button
            type="button"
            className="icon-btn"
            title="Preview Quotation"
            onClick={() => navigate(`/portal/quotations/${row.id}`)}
          >
            <Eye size={15} />
          </button>
          {row.status !== 'Accepted' && (
            <button
              type="button"
              className="icon-btn"
              title="Edit Quotation"
              onClick={() => navigate(`/portal/quotations/${row.id}/edit`)}
            >
              <Pencil size={15} />
            </button>
          )}
          {!companyToken && (
            <button
              type="button"
              className="icon-btn danger"
              title="Delete Quotation"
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
        title="Quotations"
        description="Prepare itemized solar system quotations and printable proposals."
        actions={
          <>
            {companyToken && (
              <SecondaryButton onClick={fetchQuotations} disabled={loading}>
                <RefreshCw size={15} />
                Refresh
              </SecondaryButton>
            )}
            <PrimaryButton onClick={() => navigate('/portal/quotations/new')}>
              <Plus size={16} />
              Create Quotation
            </PrimaryButton>
          </>
        }
      />

      <div className="toolbar">
        <SearchBar
          value={search}
          onChange={setSearch}
          placeholder="Search quotation ID, customer, or panel brand..."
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
          Loading quotations...
        </div>
      ) : loadError ? (
        <div className="card" style={{ padding: 28, textAlign: 'center' }}>
          <p className="form-error" style={{ marginBottom: 14 }}>
            {loadError}
          </p>
          <SecondaryButton onClick={fetchQuotations}>
            <RefreshCw size={15} />
            Retry
          </SecondaryButton>
        </div>
      ) : (
        <DataTable
          columns={columns}
          data={filteredQuotations}
          emptyTitle="No quotations found"
          emptyDescription="Create a quotation to send an itemized solar estimate to a customer."
          emptyAction={
            <PrimaryButton onClick={() => navigate('/portal/quotations/new')}>
              <Plus size={16} />
              Create Quotation
            </PrimaryButton>
          }
        />
      )}

      <ConfirmDialog
        isOpen={Boolean(deleteTarget)}
        onClose={() => setDeleteTarget(null)}
        onConfirm={() => deleteQuotation(deleteTarget.id)}
        title="Delete Quotation"
        message={
          deleteTarget
            ? `Are you sure you want to delete quotation ${deleteTarget.id}?`
            : ''
        }
      />
    </div>
  );
}
