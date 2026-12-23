import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Check, Eye, FileText, RefreshCw, X } from 'lucide-react';
import { useApp } from '../../context/useApp';
import { customerPortalApi, mapQuotation } from '../../utils/apiClient';
import { PageHeader } from '../../components/PageHeader';
import { DataTable } from '../../components/DataTable';
import { StatusBadge } from '../../components/StatusBadge';
import { Button, SecondaryButton } from '../../components/Button';
import { formatDate, formatINR } from '../../utils/formatters';

export function CustomerQuotations() {
  const {
    customerAccount,
    customerToken,
    addToast,
    refreshCustomerUnreadCount,
    respondToQuotation,
  } = useApp();
  const navigate = useNavigate();

  const [quotations, setQuotations] = useState([]);
  const [loading, setLoading] = useState(Boolean(customerToken));
  const [loadError, setLoadError] = useState('');
  const [respondingId, setRespondingId] = useState('');

  const fetchQuotations = useCallback(async () => {
    if (!customerToken) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setLoadError('');
    try {
      const rows = await customerPortalApi.listQuotations(customerToken);
      setQuotations(Array.isArray(rows) ? rows.map(mapQuotation) : []);
    } catch (err) {
      setLoadError(err?.message || 'Unable to load your quotations.');
    } finally {
      setLoading(false);
    }
  }, [customerToken]);

  useEffect(() => {
    if (!customerToken) return undefined;
    let active = true;
    customerPortalApi
      .listQuotations(customerToken)
      .then((rows) => {
        if (!active) return;
        setQuotations(Array.isArray(rows) ? rows.map(mapQuotation) : []);
        setLoadError('');
      })
      .catch((err) => {
        if (!active) return;
        setLoadError(err?.message || 'Unable to load your quotations.');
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

  const myQuotations = customerToken
    ? quotations
    : company.quotations.filter((q) => q.customerId === customer.id);

  const handleRespond = async (row, decision) => {
    if (!customerToken) {
      respondToQuotation(row.id, decision === 'Accept' ? 'Accepted' : 'Rejected');
      return;
    }
    setRespondingId(row.id);
    try {
      const updated = await customerPortalApi.respondToQuotation(
        customerToken,
        row.id,
        { decision, note: '' }
      );
      const mapped = mapQuotation(updated);
      setQuotations((prev) => prev.map((q) => (q.id === mapped.id ? mapped : q)));
      await refreshCustomerUnreadCount();
      addToast(
        decision === 'Accept'
          ? `Quotation ${mapped.quotationNumber || mapped.id} accepted`
          : `Quotation ${mapped.quotationNumber || mapped.id} rejected`,
        decision === 'Accept' ? 'success' : 'info'
      );
    } catch (err) {
      addToast(err?.message || 'Unable to update quotation response.', 'error');
    } finally {
      setRespondingId('');
    }
  };

  const columns = [
    {
      key: 'id',
      label: 'Quotation ID',
      render: (row) => (
        <span className="font-semibold">{row.quotationNumber || row.id}</span>
      ),
    },
    {
      key: 'systemCapacity',
      label: 'System Size',
      render: (row) => `${row.systemCapacity} kW`,
    },
    {
      key: 'panelBrand',
      label: 'Equipment',
      render: (row) => (
        <div>
          <div className="font-medium">{row.panelBrand}</div>
          <div className="text-muted" style={{ fontSize: 12 }}>
            {row.inverterBrand} ({row.inverterCapacity} kW)
          </div>
        </div>
      ),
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
      label: 'Date',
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
      render: (row) => {
        const canRespond = customerToken
          ? row.status === 'Sent'
          : row.status === 'Sent' || row.status === 'Draft';
        return (
          <div className="table-actions">
            <Button
              variant="secondary"
              size="sm"
              onClick={() => navigate(`/customer/quotations/${row.id}`)}
            >
              <Eye size={14} />
              View
            </Button>
            {canRespond && (
              <>
                <Button
                  variant="primary"
                  size="sm"
                  disabled={respondingId === row.id}
                  onClick={() => handleRespond(row, 'Accept')}
                >
                  <Check size={14} />
                  Accept
                </Button>
                <Button
                  variant="danger"
                  size="sm"
                  disabled={respondingId === row.id}
                  onClick={() => handleRespond(row, 'Reject')}
                >
                  <X size={14} />
                  Reject
                </Button>
              </>
            )}
          </div>
        );
      },
    },
  ];

  return (
    <div>
      <PageHeader
        title="My Quotations"
        description={`View, download/print, and respond to quotations from ${company.profile.name}.`}
        actions={
          customerToken ? (
            <SecondaryButton onClick={fetchQuotations} disabled={loading}>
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
          data={myQuotations}
          emptyTitle="No quotations yet"
          emptyDescription="Once the solar company prepares and sends your quotation, it will appear here for review."
          emptyAction={
            <Button
              variant="secondary"
              onClick={() => navigate('/customer/enquiry')}
            >
              <FileText size={15} />
              View My Enquiry
            </Button>
          }
        />
      )}
    </div>
  );
}
