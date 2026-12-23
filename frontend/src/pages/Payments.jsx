import { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  AlertCircle,
  BellRing,
  CheckCircle2,
  Clock,
  CreditCard,
  Eye,
  IndianRupee,
  Plus,
  Receipt,
  RefreshCw,
  Settings as SettingsIcon,
  Wallet,
} from 'lucide-react';
import { useApp } from '../context/useApp';
import { DEFAULT_PAYMENT_SETTINGS } from '../data/sampleData';
import {
  companyCustomerApi,
  companyPaymentApi,
  companyProjectApi,
  companyQuotationApi,
  companySettingsApi,
  mapCustomer,
  mapPayment,
  mapPaymentSettings,
  mapProject,
  mapQuotation,
} from '../utils/apiClient';
import { PageHeader } from '../components/PageHeader';
import { SummaryCard } from '../components/SummaryCard';
import { Button, PrimaryButton, SecondaryButton } from '../components/Button';
import { SearchBar } from '../components/SearchBar';
import { DataTable } from '../components/DataTable';
import { StatusBadge } from '../components/StatusBadge';
import { Modal } from '../components/Modal';
import { FormInput } from '../components/FormInput';
import { SelectInput } from '../components/SelectInput';
import { ProtectedImage } from '../components/ProtectedImage';
import {
  formatDate,
  formatINR,
  getEffectivePaymentStatus,
  getTodayISO,
} from '../utils/formatters';

const STATUS_FILTERS = [
  'All',
  'Pending',
  'Verification Pending',
  'Partially Paid',
  'Paid',
  'Overdue',
  'Rejected',
];

const SORT_OPTIONS = [
  { value: 'newest', label: 'Sort: Newest First' },
  { value: 'dueAsc', label: 'Sort: Due Date (Earliest)' },
  { value: 'amountDesc', label: 'Sort: Amount (High to Low)' },
  { value: 'amountAsc', label: 'Sort: Amount (Low to High)' },
];

export function Payments() {
  const {
    activeCompany,
    companyToken,
    addToast,
    refreshCompanyUnreadCount,
    getCompanyPayments,
    getPaymentSummary,
    createPaymentRequest,
    verifyPayment,
    rejectPayment,
    updatePaymentDetails,
    sendPaymentDueReminder,
    updateCompanyPaymentSettings,
  } = useApp();
  const navigate = useNavigate();

  const [backendPayments, setBackendPayments] = useState([]);
  const [backendOverview, setBackendOverview] = useState(null);
  const [gatewayStatus, setGatewayStatus] = useState(null);
  const [backendCustomers, setBackendCustomers] = useState([]);
  const [backendProjects, setBackendProjects] = useState([]);
  const [backendQuotations, setBackendQuotations] = useState([]);
  const [backendPaySettings, setBackendPaySettings] = useState(null);
  const [loading, setLoading] = useState(Boolean(companyToken));
  const [loadError, setLoadError] = useState('');

  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('All');
  const [sortBy, setSortBy] = useState('newest');

  // Create Payment Request Modal
  const [createOpen, setCreateOpen] = useState(false);
  const [createForm, setCreateForm] = useState({
    customerId: '',
    projectId: '',
    quotationId: '',
    description: '',
    amount: '',
    paymentMode: 'Manual',
    installmentType: 'Booking',
    dueDate: getTodayISO(),
    instructions: '',
  });
  const [createErrors, setCreateErrors] = useState({});
  const [savingCreate, setSavingCreate] = useState(false);

  // Review / Verify Modal
  const [reviewPayment, setReviewPayment] = useState(null);
  const [approvedAmount, setApprovedAmount] = useState('');
  const [rejectReason, setRejectReason] = useState('');
  const [internalNotes, setInternalNotes] = useState('');
  const [manualStatus, setManualStatus] = useState('Pending');
  const [reviewError, setReviewError] = useState('');
  const [savingReview, setSavingReview] = useState(false);

  // Quick Payment Settings Modal
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [settingsForm, setSettingsForm] = useState(
    activeCompany.paymentSettings || DEFAULT_PAYMENT_SETTINGS
  );
  const [settingsErrors, setSettingsErrors] = useState({});
  const [savingSettings, setSavingSettings] = useState(false);

  const loadBackendPaymentsBundle = useCallback(async () => {
    if (!companyToken) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setLoadError('');
    try {
      const [payRows, ov, gw, custRows, projRows, qtRows, payCfg] =
        await Promise.all([
          companyPaymentApi.listPayments(companyToken),
          companyPaymentApi.getOverview(companyToken),
          companyPaymentApi.getGatewayStatus(companyToken).catch(() => null),
          companyCustomerApi.listCustomers(companyToken),
          companyProjectApi.listProjects(companyToken),
          companyQuotationApi.listQuotations(companyToken),
          companySettingsApi.getPaymentSettings(companyToken).catch(() => null),
        ]);
      setBackendPayments(Array.isArray(payRows) ? payRows.map(mapPayment) : []);
      setBackendOverview(ov || null);
      setGatewayStatus(gw || null);
      setBackendCustomers(
        Array.isArray(custRows) ? custRows.map(mapCustomer) : []
      );
      setBackendProjects(
        Array.isArray(projRows) ? projRows.map(mapProject) : []
      );
      setBackendQuotations(
        Array.isArray(qtRows) ? qtRows.map(mapQuotation) : []
      );
      setBackendPaySettings(payCfg ? mapPaymentSettings(payCfg) : null);
    } catch (err) {
      setLoadError(err?.message || 'Unable to load payment records.');
    } finally {
      setLoading(false);
    }
  }, [companyToken]);

  useEffect(() => {
    if (!companyToken) return undefined;
    let active = true;
    Promise.all([
      companyPaymentApi.listPayments(companyToken),
      companyPaymentApi.getOverview(companyToken),
      companyPaymentApi.getGatewayStatus(companyToken).catch(() => null),
      companyCustomerApi.listCustomers(companyToken),
      companyProjectApi.listProjects(companyToken),
      companyQuotationApi.listQuotations(companyToken),
      companySettingsApi.getPaymentSettings(companyToken).catch(() => null),
    ])
      .then(([payRows, ov, gw, custRows, projRows, qtRows, payCfg]) => {
        if (!active) return;
        setBackendPayments(Array.isArray(payRows) ? payRows.map(mapPayment) : []);
        setBackendOverview(ov || null);
        setGatewayStatus(gw || null);
        setBackendCustomers(
          Array.isArray(custRows) ? custRows.map(mapCustomer) : []
        );
        setBackendProjects(
          Array.isArray(projRows) ? projRows.map(mapProject) : []
        );
        setBackendQuotations(
          Array.isArray(qtRows) ? qtRows.map(mapQuotation) : []
        );
        setBackendPaySettings(payCfg ? mapPaymentSettings(payCfg) : null);
        setLoadError('');
      })
      .catch((err) => {
        if (!active) return;
        setLoadError(err?.message || 'Unable to load payment records.');
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [companyToken]);

  const customers = companyToken ? backendCustomers : activeCompany.customers;
  const projects = companyToken ? backendProjects : activeCompany.projects;
  const quotations = companyToken ? backendQuotations : activeCompany.quotations;
  const payments = companyToken
    ? backendPayments
    : getCompanyPayments(activeCompany.id);
  const currentPaymentSettings = companyToken
    ? backendPaySettings || DEFAULT_PAYMENT_SETTINGS
    : activeCompany.paymentSettings || DEFAULT_PAYMENT_SETTINGS;

  const summary = companyToken
    ? {
        totalProjectValue: Number(backendOverview?.total_project_value || 0),
        totalReceived: Number(backendOverview?.total_amount_received || 0),
        pendingAmount: Number(backendOverview?.pending_amount || 0),
        overdueAmount: Number(backendOverview?.overdue_amount || 0),
        totalTransactions: Number(backendOverview?.total_transactions || 0),
      }
    : getPaymentSummary({ companyId: activeCompany.id });

  const customerMap = useMemo(() => {
    const map = {};
    customers.forEach((c) => {
      map[c.id] = c;
    });
    return map;
  }, [customers]);

  const customerProjects = useMemo(() => {
    if (!createForm.customerId) return projects;
    return projects.filter((p) => p.customerId === createForm.customerId);
  }, [projects, createForm.customerId]);

  const customerQuotations = useMemo(() => {
    if (!createForm.customerId) return quotations;
    return quotations.filter((q) => q.customerId === createForm.customerId);
  }, [quotations, createForm.customerId]);

  const selectedQuotationRemaining = useMemo(() => {
    if (!createForm.quotationId) return null;
    const qt = quotations.find((q) => q.id === createForm.quotationId);
    if (!qt) return null;
    const scheduled = payments
      .filter((p) => p.quotationId === qt.id && p.status !== 'Rejected')
      .reduce((sum, p) => sum + (Number(p.amount) || 0), 0);
    return Math.max(0, (Number(qt.totalCost) || 0) - scheduled);
  }, [quotations, createForm.quotationId, payments]);

  const filteredPayments = useMemo(() => {
    const q = search.trim().toLowerCase();
    const list = payments
      .map((p) => ({
        ...p,
        effectiveStatus: p.effectiveStatus || getEffectivePaymentStatus(p),
      }))
      .filter((p) => {
        if (statusFilter !== 'All' && p.effectiveStatus !== statusFilter) {
          return false;
        }
        if (!q) return true;
        const custName = p.customerName || customerMap[p.customerId]?.name || '';
        return (
          p.id.toLowerCase().includes(q) ||
          custName.toLowerCase().includes(q) ||
          (p.projectId || '').toLowerCase().includes(q) ||
          (p.quotationId || '').toLowerCase().includes(q) ||
          (p.quotationNumber || '').toLowerCase().includes(q) ||
          (p.description || '').toLowerCase().includes(q)
        );
      });

    if (sortBy === 'dueAsc') {
      list.sort((a, b) =>
        String(a.dueDate || '').localeCompare(String(b.dueDate || ''))
      );
    } else if (sortBy === 'amountDesc') {
      list.sort((a, b) => (Number(b.amount) || 0) - (Number(a.amount) || 0));
    } else if (sortBy === 'amountAsc') {
      list.sort((a, b) => (Number(a.amount) || 0) - (Number(b.amount) || 0));
    }
    return list;
  }, [payments, statusFilter, search, sortBy, customerMap]);

  const openCreateModal = () => {
    setCreateForm({
      customerId: '',
      projectId: '',
      quotationId: '',
      description: '',
      amount: '',
      paymentMode: 'Manual',
      installmentType: 'Booking',
      dueDate: getTodayISO(),
      instructions: currentPaymentSettings?.instructions || '',
    });
    setCreateErrors({});
    setCreateOpen(true);
  };

  const handleCreateFieldChange = (e) => {
    const { name, value } = e.target;
    setCreateForm((prev) => {
      const updated = { ...prev, [name]: value };
      if (name === 'customerId') {
        const firstPrj = projects.find((p) => p.customerId === value);
        const firstQt = quotations.find(
          (q) => q.customerId === value && q.status !== 'Rejected'
        );
        updated.projectId = firstPrj ? firstPrj.id : '';
        updated.quotationId = firstQt ? firstQt.id : '';
      }
      if (name === 'projectId' && value) {
        const prj = projects.find((p) => p.id === value);
        if (prj) {
          updated.customerId = prj.customerId;
          if (prj.quotationId) updated.quotationId = prj.quotationId;
        }
      }
      if (name === 'quotationId' && value) {
        const qt = quotations.find((q) => q.id === value);
        if (qt) updated.customerId = qt.customerId;
      }
      return updated;
    });
  };

  const handleCreateSubmit = async (e) => {
    e.preventDefault();
    const errs = {};
    if (!createForm.customerId) errs.customerId = 'Please select a customer.';
    if (!createForm.description.trim()) {
      errs.description = 'Payment description is required.';
    }
    const amt = Number(createForm.amount);
    if (!amt || amt <= 0) {
      errs.amount = 'Enter a valid amount greater than 0.';
    } else if (
      selectedQuotationRemaining !== null &&
      amt > selectedQuotationRemaining
    ) {
      errs.amount = `Cannot exceed remaining quotation balance (${formatINR(selectedQuotationRemaining)}).`;
    }
    if (!createForm.dueDate) errs.dueDate = 'Due date is required.';

    if (Object.keys(errs).length > 0) {
      setCreateErrors(errs);
      return;
    }

    if (!companyToken) {
      const res = createPaymentRequest(createForm);
      if (!res.ok) {
        setCreateErrors({ amount: res.error });
        return;
      }
      setCreateOpen(false);
      return;
    }

    setSavingCreate(true);
    try {
      await companyPaymentApi.createPayment(companyToken, {
        customer_id: createForm.customerId,
        project_id: createForm.projectId || null,
        quotation_id: createForm.quotationId || null,
        description: createForm.description.trim(),
        installment_type: createForm.installmentType,
        amount: amt,
        payment_mode: createForm.paymentMode,
        due_date: createForm.dueDate,
        instructions: createForm.instructions.trim(),
      });
      await loadBackendPaymentsBundle();
      addToast('Payment request created & customer notified');
      setCreateOpen(false);
    } catch (err) {
      const msg = err?.message || 'Unable to create payment request.';
      setCreateErrors({ amount: msg });
      addToast(msg, 'error');
    } finally {
      setSavingCreate(false);
    }
  };

  const openReviewModal = (payment) => {
    const remaining = Math.max(
      0,
      (Number(payment.amount) || 0) - (Number(payment.paidAmount) || 0)
    );
    setReviewPayment(payment);
    setApprovedAmount(String(payment.submittedAmount || remaining || payment.amount));
    setRejectReason(payment.rejectionReason || '');
    setInternalNotes(payment.internalNotes || '');
    setManualStatus(payment.effectiveStatus || getEffectivePaymentStatus(payment));
    setReviewError('');
  };

  const handleApprove = async () => {
    const amt = Number(approvedAmount);
    if (!amt || amt <= 0) {
      setReviewError('Enter a valid approved amount.');
      return;
    }
    if (!companyToken) {
      verifyPayment(reviewPayment.id, {
        approvedAmount: amt,
        internalNotes,
      });
      setReviewPayment(null);
      return;
    }

    setSavingReview(true);
    setReviewError('');
    try {
      await companyPaymentApi.approvePayment(companyToken, reviewPayment.id, {
        approved_amount: amt,
        internal_notes: internalNotes.trim(),
      });
      await loadBackendPaymentsBundle();
      await refreshCompanyUnreadCount();
      addToast(`Payment ${reviewPayment.id} approved & receipt generated`);
      setReviewPayment(null);
    } catch (err) {
      setReviewError(err?.message || 'Unable to approve payment.');
    } finally {
      setSavingReview(false);
    }
  };

  const handleReject = async () => {
    if (!rejectReason.trim()) {
      setReviewError('Please enter a rejection reason visible to the customer.');
      return;
    }
    if (!companyToken) {
      rejectPayment(reviewPayment.id, {
        reason: rejectReason,
        internalNotes,
      });
      setReviewPayment(null);
      return;
    }

    setSavingReview(true);
    setReviewError('');
    try {
      await companyPaymentApi.rejectPayment(companyToken, reviewPayment.id, {
        rejection_reason: rejectReason.trim(),
        internal_notes: internalNotes.trim(),
      });
      await loadBackendPaymentsBundle();
      await refreshCompanyUnreadCount();
      addToast(`Payment ${reviewPayment.id} rejected & customer notified`, 'info');
      setReviewPayment(null);
    } catch (err) {
      setReviewError(err?.message || 'Unable to reject payment.');
    } finally {
      setSavingReview(false);
    }
  };

  const handleStatusSave = async () => {
    if (!companyToken) {
      updatePaymentDetails(reviewPayment.id, {
        status: manualStatus,
        internalNotes,
      });
      setReviewPayment(null);
      return;
    }

    setSavingReview(true);
    setReviewError('');
    try {
      await companyPaymentApi.updateStatus(companyToken, reviewPayment.id, {
        status: manualStatus,
        internal_notes: internalNotes.trim(),
      });
      await loadBackendPaymentsBundle();
      addToast(`Payment ${reviewPayment.id} updated`);
      setReviewPayment(null);
    } catch (err) {
      setReviewError(err?.message || 'Unable to update payment status.');
    } finally {
      setSavingReview(false);
    }
  };

  const handleSendReminder = async (paymentId) => {
    if (!companyToken) {
      sendPaymentDueReminder(paymentId);
      return;
    }
    try {
      await companyPaymentApi.sendReminder(companyToken, paymentId);
      addToast('Payment reminder sent to customer');
    } catch (err) {
      addToast(err?.message || 'Unable to send payment reminder.', 'error');
    }
  };

  const openSettingsModal = () => {
    setSettingsForm(currentPaymentSettings);
    setSettingsErrors({});
    setSettingsOpen(true);
  };

  const handleSettingsSave = async (e) => {
    e.preventDefault();
    const errs = {};
    if (!settingsForm.upiId?.trim()) errs.upiId = 'UPI ID is required.';
    if (!settingsForm.accountHolderName?.trim()) {
      errs.accountHolderName = 'Account holder name is required.';
    }
    if (!settingsForm.bankName?.trim()) errs.bankName = 'Bank name is required.';
    if (!settingsForm.accountNumber?.trim()) {
      errs.accountNumber = 'Account number is required.';
    }
    if (!settingsForm.ifscCode?.trim()) errs.ifscCode = 'IFSC code is required.';
    if (Object.keys(errs).length > 0) {
      setSettingsErrors(errs);
      return;
    }

    if (!companyToken) {
      updateCompanyPaymentSettings({
        upiId: settingsForm.upiId.trim(),
        accountHolderName: settingsForm.accountHolderName.trim(),
        bankName: settingsForm.bankName.trim(),
        accountNumber: settingsForm.accountNumber.trim(),
        ifscCode: settingsForm.ifscCode.trim().toUpperCase(),
        instructions: (settingsForm.instructions || '').trim(),
      });
      setSettingsOpen(false);
      return;
    }

    setSavingSettings(true);
    try {
      const updated = await companySettingsApi.updatePaymentSettings(companyToken, {
        upi_id: settingsForm.upiId.trim(),
        account_holder_name: settingsForm.accountHolderName.trim(),
        bank_name: settingsForm.bankName.trim(),
        account_number: settingsForm.accountNumber.trim(),
        ifsc_code: settingsForm.ifscCode.trim().toUpperCase(),
        instructions: (settingsForm.instructions || '').trim(),
      });
      setBackendPaySettings(mapPaymentSettings(updated));
      addToast('Bank & UPI payment settings updated');
      setSettingsOpen(false);
    } catch (err) {
      addToast(err?.message || 'Unable to save payment settings.', 'error');
    } finally {
      setSavingSettings(false);
    }
  };

  const columns = [
    {
      key: 'id',
      label: 'Payment ID',
      render: (row) => <span className="font-semibold">{row.id}</span>,
    },
    {
      key: 'customer',
      label: 'Customer Name',
      render: (row) =>
        row.customerName || customerMap[row.customerId]?.name || 'Unknown Customer',
    },
    {
      key: 'projectId',
      label: 'Project ID',
      render: (row) => row.projectId || <span className="text-muted">—</span>,
    },
    {
      key: 'quotationId',
      label: 'Quotation Ref',
      render: (row) =>
        row.quotationNumber || row.quotationId || <span className="text-muted">—</span>,
    },
    {
      key: 'description',
      label: 'Description',
      render: (row) => (
        <div>
          <div className="font-medium">{row.description}</div>
          <div className="text-muted" style={{ fontSize: 12 }}>
            {row.installmentType}
          </div>
        </div>
      ),
    },
    {
      key: 'amount',
      label: 'Amount',
      render: (row) => (
        <div>
          <div className="font-semibold">{formatINR(row.amount)}</div>
          {row.paidAmount > 0 && row.paidAmount < row.amount && (
            <div style={{ fontSize: 11, color: 'var(--success)' }}>
              Paid: {formatINR(row.paidAmount)}
            </div>
          )}
        </div>
      ),
    },
    {
      key: 'paymentMethod',
      label: 'Payment Method',
      render: (row) => (
        <span>
          {row.paymentMethod === 'Pending Selection'
            ? `${row.paymentMode} (Awaiting)`
            : row.paymentMethod}
        </span>
      ),
    },
    {
      key: 'dueDate',
      label: 'Due Date',
      render: (row) => formatDate(row.dueDate),
    },
    {
      key: 'status',
      label: 'Status',
      render: (row) => <StatusBadge status={row.effectiveStatus} />,
    },
    {
      key: 'actions',
      label: 'Actions',
      render: (row) => (
        <div className="table-actions">
          <button
            type="button"
            className="icon-btn"
            title="Review / Verify Payment"
            onClick={() => openReviewModal(row)}
          >
            <Eye size={15} />
          </button>
          {row.effectiveStatus !== 'Paid' && (
            <button
              type="button"
              className="icon-btn"
              title="Send Due Reminder"
              onClick={() => handleSendReminder(row.id)}
            >
              <BellRing size={15} />
            </button>
          )}
          {row.paidAmount > 0 && (
            <button
              type="button"
              className="icon-btn"
              title="View Receipt"
              onClick={() => navigate(`/portal/payments/${row.id}/receipt`)}
            >
              <Receipt size={15} />
            </button>
          )}
        </div>
      ),
    },
  ];

  return (
    <div>
      <PageHeader
        title="Payments"
        description="Manage customer payment schedules, verify manual transfers, and issue receipts."
        actions={
          <>
            {companyToken && (
              <SecondaryButton onClick={loadBackendPaymentsBundle} disabled={loading}>
                <RefreshCw size={15} />
                Refresh
              </SecondaryButton>
            )}
            <SecondaryButton onClick={openSettingsModal}>
              <SettingsIcon size={15} />
              Bank & UPI Settings
            </SecondaryButton>
            <PrimaryButton onClick={openCreateModal}>
              <Plus size={16} />
              Create Payment Request
            </PrimaryButton>
          </>
        }
      />

      {companyToken && gatewayStatus && (
        <div
          className="card"
          style={{
            marginBottom: 18,
            padding: '12px 16px',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            gap: 12,
            flexWrap: 'wrap',
            fontSize: 13,
          }}
        >
          <span>
            <strong>Online Gateway (Razorpay):</strong>{' '}
            {gatewayStatus.configured
              ? `Configured (${gatewayStatus.mode} mode)`
              : gatewayStatus.message}
          </span>
          <SecondaryButton size="sm" onClick={() => navigate('/portal/settings')}>
            Configure Gateway
          </SecondaryButton>
        </div>
      )}

      <div className="summary-grid-5">
        <SummaryCard
          label="Total Project Value"
          value={formatINR(summary.totalProjectValue)}
          icon={Wallet}
          tone="navy"
          compact
        />
        <SummaryCard
          label="Total Amount Received"
          value={formatINR(summary.totalReceived)}
          icon={CheckCircle2}
          tone="green"
          compact
        />
        <SummaryCard
          label="Pending Amount"
          value={formatINR(summary.pendingAmount)}
          icon={Clock}
          tone="orange"
          compact
        />
        <SummaryCard
          label="Overdue Amount"
          value={formatINR(summary.overdueAmount)}
          icon={AlertCircle}
          tone="blue"
          compact
        />
        <SummaryCard
          label="Total Transactions"
          value={summary.totalTransactions}
          icon={IndianRupee}
          tone="navy"
          compact
        />
      </div>

      <div className="toolbar">
        <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap', flex: 1 }}>
          <SearchBar
            value={search}
            onChange={setSearch}
            placeholder="Search payment ID, customer, project, or quotation..."
          />
          <select
            aria-label="Sort payments"
            className="form-control"
            style={{ width: 220 }}
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value)}
          >
            {SORT_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        </div>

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
          Loading payment records...
        </div>
      ) : loadError ? (
        <div className="card" style={{ padding: 28, textAlign: 'center' }}>
          <p className="form-error" style={{ marginBottom: 14 }}>
            {loadError}
          </p>
          <SecondaryButton onClick={loadBackendPaymentsBundle}>
            <RefreshCw size={15} />
            Retry
          </SecondaryButton>
        </div>
      ) : (
        <DataTable
          columns={columns}
          data={filteredPayments}
          emptyTitle="No payment records found"
          emptyDescription="Create a payment request for a customer or adjust your search filters."
          emptyAction={
            <PrimaryButton onClick={openCreateModal}>
              <Plus size={16} />
              Create Payment Request
            </PrimaryButton>
          }
        />
      )}

      {/* Create Payment Request Modal */}
      <Modal
        isOpen={createOpen}
        onClose={() => setCreateOpen(false)}
        title="Create Payment Request"
      >
        <form onSubmit={handleCreateSubmit} noValidate>
          <div className="form-grid">
            <SelectInput
              label="Customer"
              name="customerId"
              value={createForm.customerId}
              onChange={handleCreateFieldChange}
              placeholder="Select customer"
              required
              error={createErrors.customerId}
              options={customers.map((c) => ({
                value: c.id,
                label: `${c.name} (${c.id})`,
              }))}
            />
            <SelectInput
              label="Project (Optional)"
              name="projectId"
              value={createForm.projectId}
              onChange={handleCreateFieldChange}
              placeholder="Optional — link project"
              options={customerProjects.map((p) => ({
                value: p.id,
                label: `${p.id} — ${p.name}`,
              }))}
            />
            <SelectInput
              label="Quotation (Optional)"
              name="quotationId"
              value={createForm.quotationId}
              onChange={handleCreateFieldChange}
              placeholder="Optional — link quotation"
              options={customerQuotations.map((q) => ({
                value: q.id,
                label: `${q.quotationNumber || q.id} — ${formatINR(q.totalCost)} (${q.status})`,
              }))}
              hint={
                selectedQuotationRemaining !== null
                  ? `Remaining unscheduled quotation balance: ${formatINR(selectedQuotationRemaining)}`
                  : undefined
              }
            />
            <SelectInput
              label="Installment Type"
              name="installmentType"
              value={createForm.installmentType}
              onChange={handleCreateFieldChange}
              placeholder={null}
              options={['Booking', 'Installation', 'Final', 'Custom']}
            />
            <FormInput
              label="Payment Description"
              name="description"
              value={createForm.description}
              onChange={handleCreateFieldChange}
              placeholder="e.g. Booking Advance (40%)"
              required
              error={createErrors.description}
              className="form-full"
            />
            <FormInput
              label="Amount (₹)"
              name="amount"
              type="number"
              min="1"
              value={createForm.amount}
              onChange={handleCreateFieldChange}
              placeholder="e.g. 100000"
              required
              error={createErrors.amount}
            />
            <SelectInput
              label="Preferred Payment Mode"
              name="paymentMode"
              value={createForm.paymentMode}
              onChange={handleCreateFieldChange}
              placeholder={null}
              options={['Manual', 'Online']}
            />
            <FormInput
              label="Due Date"
              name="dueDate"
              type="date"
              value={createForm.dueDate}
              onChange={handleCreateFieldChange}
              required
              error={createErrors.dueDate}
            />
            <FormInput
              label="Payment Instructions"
              name="instructions"
              value={createForm.instructions}
              onChange={handleCreateFieldChange}
              placeholder="UPI / bank transfer remarks or payment milestone notes"
              multiline
              className="form-full"
            />
          </div>
          <div className="form-actions">
            <SecondaryButton onClick={() => setCreateOpen(false)} disabled={savingCreate}>
              Cancel
            </SecondaryButton>
            <PrimaryButton type="submit" disabled={savingCreate}>
              {savingCreate ? 'Saving...' : 'Save Payment Request'}
            </PrimaryButton>
          </div>
        </form>
      </Modal>

      {/* Review / Verify Manual Payment Modal */}
      <Modal
        isOpen={Boolean(reviewPayment)}
        onClose={() => setReviewPayment(null)}
        title={
          reviewPayment
            ? `Review Payment ${reviewPayment.id}`
            : 'Review Payment'
        }
      >
        {reviewPayment && (
          <div>
            <div className="bank-info-box" style={{ marginBottom: 16 }}>
              <div className="info-list">
                <div>
                  <div className="info-item-label">Customer</div>
                  <div className="info-item-value">
                    {reviewPayment.customerName ||
                      customerMap[reviewPayment.customerId]?.name ||
                      '—'}
                  </div>
                </div>
                <div>
                  <div className="info-item-label">Current Status</div>
                  <div className="info-item-value">
                    <StatusBadge
                      status={
                        reviewPayment.effectiveStatus ||
                        getEffectivePaymentStatus(reviewPayment)
                      }
                    />
                  </div>
                </div>
                <div>
                  <div className="info-item-label">Scheduled Amount</div>
                  <div className="info-item-value font-semibold">
                    {formatINR(reviewPayment.amount)}
                  </div>
                </div>
                <div>
                  <div className="info-item-label">Approved Paid So Far</div>
                  <div className="info-item-value font-semibold" style={{ color: 'var(--success)' }}>
                    {formatINR(reviewPayment.paidAmount)}
                  </div>
                </div>
                <div>
                  <div className="info-item-label">Submitted Method</div>
                  <div className="info-item-value">
                    {reviewPayment.paymentMethod}
                  </div>
                </div>
                <div>
                  <div className="info-item-label">Transaction Reference</div>
                  <div className="info-item-value">
                    {reviewPayment.transactionRef || 'Not submitted yet'}
                  </div>
                </div>
                <div>
                  <div className="info-item-label">Payment Date</div>
                  <div className="info-item-value">
                    {formatDate(reviewPayment.paymentDate)}
                  </div>
                </div>
                <div>
                  <div className="info-item-label">Customer Submitted Amount</div>
                  <div className="info-item-value">
                    {reviewPayment.submittedAmount
                      ? formatINR(reviewPayment.submittedAmount)
                      : '—'}
                  </div>
                </div>
              </div>
            </div>

            {reviewPayment.proofImage && (
              <div style={{ marginBottom: 16 }}>
                <div className="form-label" style={{ marginBottom: 6 }}>
                  Uploaded Payment Proof
                </div>
                <ProtectedImage
                  src={reviewPayment.proofImage}
                  token={companyToken}
                  alt="Customer payment proof"
                  style={{
                    width: '100%',
                    maxHeight: 220,
                    objectFit: 'contain',
                    borderRadius: 'var(--radius-md)',
                    border: '1px solid var(--border)',
                    backgroundColor: 'var(--page-bg)',
                  }}
                />
              </div>
            )}

            <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
              <div className="form-grid">
                <FormInput
                  label="Approved Amount (₹)"
                  name="approvedAmount"
                  type="number"
                  min="1"
                  value={approvedAmount}
                  onChange={(e) => setApprovedAmount(e.target.value)}
                  hint="Partial approval marks status as Partially Paid"
                />
                <SelectInput
                  label="Manual Status Override"
                  name="manualStatus"
                  value={manualStatus}
                  onChange={(e) => setManualStatus(e.target.value)}
                  placeholder={null}
                  options={[
                    'Pending',
                    'Verification Pending',
                    'Partially Paid',
                    'Paid',
                    'Overdue',
                    'Rejected',
                  ]}
                />
              </div>

              <FormInput
                label="Rejection Reason (Required if rejecting)"
                name="rejectReason"
                value={rejectReason}
                onChange={(e) => setRejectReason(e.target.value)}
                placeholder="e.g. UTR number does not match bank statement"
              />

              <FormInput
                label="Admin Internal Notes"
                name="internalNotes"
                value={internalNotes}
                onChange={(e) => setInternalNotes(e.target.value)}
                placeholder="Internal accounting notes (not shown publicly)"
                multiline
                rows={2}
              />

              {reviewError && <span className="form-error">{reviewError}</span>}
            </div>

            <div
              className="form-actions"
              style={{ justifyContent: 'space-between', flexWrap: 'wrap' }}
            >
              <SecondaryButton onClick={handleStatusSave} disabled={savingReview}>
                Update Status & Notes
              </SecondaryButton>
              <div style={{ display: 'flex', gap: 8 }}>
                <Button variant="danger" onClick={handleReject} disabled={savingReview}>
                  Reject Payment
                </Button>
                <PrimaryButton onClick={handleApprove} disabled={savingReview}>
                  <CheckCircle2 size={15} />
                  {savingReview ? 'Saving...' : 'Approve Payment'}
                </PrimaryButton>
              </div>
            </div>
          </div>
        )}
      </Modal>

      {/* Company Payment & Bank Settings Modal */}
      <Modal
        isOpen={settingsOpen}
        onClose={() => setSettingsOpen(false)}
        title="Company Bank & UPI Payment Details"
      >
        <form onSubmit={handleSettingsSave} noValidate>
          <div className="form-grid">
            <FormInput
              label="UPI ID"
              name="upiId"
              value={settingsForm.upiId || ''}
              onChange={(e) =>
                setSettingsForm((p) => ({ ...p, upiId: e.target.value }))
              }
              required
              error={settingsErrors.upiId}
            />
            <FormInput
              label="Account Holder Name"
              name="accountHolderName"
              value={settingsForm.accountHolderName || ''}
              onChange={(e) =>
                setSettingsForm((p) => ({
                  ...p,
                  accountHolderName: e.target.value,
                }))
              }
              required
              error={settingsErrors.accountHolderName}
            />
            <FormInput
              label="Bank Name & Branch"
              name="bankName"
              value={settingsForm.bankName || ''}
              onChange={(e) =>
                setSettingsForm((p) => ({ ...p, bankName: e.target.value }))
              }
              required
              error={settingsErrors.bankName}
            />
            <FormInput
              label="Account Number"
              name="accountNumber"
              value={settingsForm.accountNumber || ''}
              onChange={(e) =>
                setSettingsForm((p) => ({
                  ...p,
                  accountNumber: e.target.value,
                }))
              }
              required
              error={settingsErrors.accountNumber}
            />
            <FormInput
              label="IFSC Code"
              name="ifscCode"
              value={settingsForm.ifscCode || ''}
              onChange={(e) =>
                setSettingsForm((p) => ({ ...p, ifscCode: e.target.value }))
              }
              required
              error={settingsErrors.ifscCode}
            />
            <FormInput
              label="Payment Instructions"
              name="instructions"
              value={settingsForm.instructions || ''}
              onChange={(e) =>
                setSettingsForm((p) => ({ ...p, instructions: e.target.value }))
              }
              multiline
              className="form-full"
            />
          </div>
          <div className="form-actions">
            <SecondaryButton
              onClick={() => setSettingsOpen(false)}
              disabled={savingSettings}
            >
              Cancel
            </SecondaryButton>
            <PrimaryButton type="submit" disabled={savingSettings}>
              <CreditCard size={15} />
              {savingSettings ? 'Saving...' : 'Save Settings'}
            </PrimaryButton>
          </div>
        </form>
      </Modal>
    </div>
  );
}
