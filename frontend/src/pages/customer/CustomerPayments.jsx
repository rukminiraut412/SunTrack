import { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  AlertCircle,
  CalendarClock,
  CheckCircle2,
  CreditCard,
  Info,
  Receipt,
  RefreshCw,
  Upload,
  Wallet,
  X,
} from 'lucide-react';
import { useApp } from '../../context/useApp';
import { DEFAULT_PAYMENT_SETTINGS } from '../../data/sampleData';
import {
  customerPortalApi,
  mapPayment,
  mapPaymentSettings,
} from '../../utils/apiClient';
import { PageHeader } from '../../components/PageHeader';
import { SummaryCard } from '../../components/SummaryCard';
import { Button, PrimaryButton, SecondaryButton } from '../../components/Button';
import { DataTable } from '../../components/DataTable';
import { StatusBadge } from '../../components/StatusBadge';
import { Modal } from '../../components/Modal';
import { FormInput } from '../../components/FormInput';
import { SelectInput } from '../../components/SelectInput';
import { DemoPaymentModal } from '../../components/DemoPaymentModal';
import {
  formatDate,
  formatINR,
  getEffectivePaymentStatus,
  getTodayISO,
} from '../../utils/formatters';

function loadRazorpayCheckoutScript() {
  if (typeof window !== 'undefined' && window.Razorpay) {
    return Promise.resolve(window.Razorpay);
  }
  return new Promise((resolve, reject) => {
    const existing = document.querySelector('script[data-suntrack-razorpay="1"]');
    if (existing) {
      existing.addEventListener('load', () => resolve(window.Razorpay));
      existing.addEventListener('error', () =>
        reject(new Error('Failed to load Razorpay Checkout SDK.'))
      );
      return;
    }
    const script = document.createElement('script');
    script.src = 'https://checkout.razorpay.com/v1/checkout.js';
    script.async = true;
    script.dataset.suntrackRazorpay = '1';
    script.onload = () => {
      if (window.Razorpay) {
        resolve(window.Razorpay);
      } else {
        reject(new Error('Razorpay Checkout SDK unavailable.'));
      }
    };
    script.onerror = () =>
      reject(new Error('Unable to load Razorpay Checkout script.'));
    document.body.appendChild(script);
  });
}

export function CustomerPayments() {
  const {
    customerAccount,
    customerToken,
    addToast,
    refreshCustomerUnreadCount,
    getCustomerPayments,
    getPaymentSummary,
    submitManualPayment,
    processDemoPayment,
  } = useApp();
  const navigate = useNavigate();

  const [backendPayments, setBackendPayments] = useState([]);
  const [backendSummary, setBackendSummary] = useState(null);
  const [backendBankSettings, setBackendBankSettings] = useState(null);
  const [gatewayStatus, setGatewayStatus] = useState(null);
  const [loading, setLoading] = useState(Boolean(customerToken));
  const [loadError, setLoadError] = useState('');

  const [instructionsTarget, setInstructionsTarget] = useState(null);
  const [rejectionTarget, setRejectionTarget] = useState(null);
  const [manualTarget, setManualTarget] = useState(null);
  const [demoTarget, setDemoTarget] = useState(null);
  const [payingOnlineId, setPayingOnlineId] = useState('');

  const [manualForm, setManualForm] = useState({
    paidAmount: '',
    paymentMethod: 'UPI',
    transactionRef: '',
    paymentDate: getTodayISO(),
    notes: '',
    proofFile: null,
    proofPreview: '',
  });
  const [manualErrors, setManualErrors] = useState({});
  const [submittingManual, setSubmittingManual] = useState(false);

  const loadCustomerPayments = useCallback(async () => {
    if (!customerToken) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setLoadError('');
    try {
      const [payRows, sumRes, instrRes, gwRes] = await Promise.all([
        customerPortalApi.listPayments(customerToken),
        customerPortalApi.getPaymentSummary(customerToken),
        customerPortalApi.getPaymentInstructions(customerToken).catch(() => null),
        customerPortalApi.getPaymentGatewayStatus(customerToken).catch(() => null),
      ]);
      setBackendPayments(Array.isArray(payRows) ? payRows.map(mapPayment) : []);
      setBackendSummary(sumRes || null);
      setBackendBankSettings(instrRes ? mapPaymentSettings(instrRes) : null);
      setGatewayStatus(gwRes || { configured: false });
    } catch (err) {
      setLoadError(err?.message || 'Unable to load payment records.');
    } finally {
      setLoading(false);
    }
  }, [customerToken]);

  useEffect(() => {
    if (!customerToken) return undefined;
    let active = true;
    Promise.all([
      customerPortalApi.listPayments(customerToken),
      customerPortalApi.getPaymentSummary(customerToken),
      customerPortalApi.getPaymentInstructions(customerToken).catch(() => null),
      customerPortalApi.getPaymentGatewayStatus(customerToken).catch(() => null),
    ])
      .then(([payRows, sumRes, instrRes, gwRes]) => {
        if (!active) return;
        setBackendPayments(Array.isArray(payRows) ? payRows.map(mapPayment) : []);
        setBackendSummary(sumRes || null);
        setBackendBankSettings(instrRes ? mapPaymentSettings(instrRes) : null);
        setGatewayStatus(gwRes || { configured: false });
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
  }, [customerToken]);

  const company = customerAccount?.company;
  const customer = customerAccount?.customer;

  const payments = useMemo(() => {
    if (customerToken) {
      return backendPayments.map((p) => ({
        ...p,
        effectiveStatus: p.effectiveStatus || getEffectivePaymentStatus(p),
      }));
    }
    if (!company || !customer) return [];
    return getCustomerPayments(customer.id, company.id).map((p) => ({
      ...p,
      effectiveStatus: getEffectivePaymentStatus(p),
    }));
  }, [customerToken, backendPayments, company, customer, getCustomerPayments]);

  const paymentHistory = useMemo(() => {
    const rows = [];
    payments.forEach((p) => {
      (p.transactions || []).forEach((t) => {
        rows.push({
          ...t,
          parentPaymentId: p.id,
          installmentDescription: p.description,
        });
      });
    });
    return rows.sort((a, b) =>
      String(b.createdAt || '').localeCompare(String(a.createdAt || ''))
    );
  }, [payments]);

  if (!customerAccount) return null;

  const summary = customerToken
    ? {
        totalQuotationAmount: Number(backendSummary?.total_quotation_amount || 0),
        totalPaid: Number(backendSummary?.total_paid || 0),
        remainingBalance: Number(backendSummary?.remaining_balance || 0),
        nextPaymentDue: backendSummary?.next_payment_due_date
          ? { dueDate: backendSummary.next_payment_due_date }
          : null,
        paymentStatus: backendSummary?.overall_status || 'Pending',
      }
    : getPaymentSummary({
        companyId: company.id,
        customerId: customer.id,
      });

  const bankSettings = customerToken
    ? backendBankSettings || DEFAULT_PAYMENT_SETTINGS
    : company.paymentSettings || DEFAULT_PAYMENT_SETTINGS;

  const isRazorpayAvailable = customerToken
    ? Boolean(gatewayStatus?.configured)
    : false;

  const closeManualModal = () => {
    if (manualForm.proofPreview?.startsWith('blob:')) {
      URL.revokeObjectURL(manualForm.proofPreview);
    }
    setManualTarget(null);
  };

  const openManualModal = (payment) => {
    const remaining = Math.max(
      0,
      (Number(payment.amount) || 0) - (Number(payment.paidAmount) || 0)
    );
    setManualTarget(payment);
    setManualForm({
      paidAmount: String(remaining || payment.amount),
      paymentMethod: 'UPI',
      transactionRef: '',
      paymentDate: getTodayISO(),
      notes: '',
      proofFile: null,
      proofPreview: '',
    });
    setManualErrors({});
  };

  const handleProofUpload = (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    if (customerToken) {
      const allowedTypes = new Set([
        'image/jpeg',
        'image/png',
        'image/webp',
        'application/pdf',
      ]);
      if (!allowedTypes.has(file.type)) {
        addToast('Only JPG, PNG, WEBP images or PDF files are supported.', 'error');
        e.target.value = '';
        return;
      }
      if (file.size > 10 * 1024 * 1024) {
        addToast('Payment proof exceeds 10 MB limit.', 'error');
        e.target.value = '';
        return;
      }
      if (manualForm.proofPreview?.startsWith('blob:')) {
        URL.revokeObjectURL(manualForm.proofPreview);
      }
      const previewUrl = file.type.startsWith('image/')
        ? URL.createObjectURL(file)
        : '';
      setManualForm((prev) => ({
        ...prev,
        proofFile: file,
        proofPreview: previewUrl,
      }));
      e.target.value = '';
      return;
    }

    const reader = new FileReader();
    reader.onload = () => {
      if (typeof reader.result === 'string') {
        setManualForm((prev) => ({ ...prev, proofPreview: reader.result }));
      }
    };
    reader.readAsDataURL(file);
    e.target.value = '';
  };

  const handleManualSubmit = async (e) => {
    e.preventDefault();
    const errs = {};
    const paidAmt = Number(manualForm.paidAmount);
    const maxPayable = Math.max(
      0,
      (Number(manualTarget.amount) || 0) - (Number(manualTarget.paidAmount) || 0)
    );

    if (!paidAmt || paidAmt <= 0) {
      errs.paidAmount = 'Enter a valid paid amount.';
    } else if (paidAmt > maxPayable) {
      errs.paidAmount = `Amount cannot exceed installment balance (${formatINR(maxPayable)}).`;
    }

    if (
      manualForm.paymentMethod !== 'Cash' &&
      !manualForm.transactionRef.trim()
    ) {
      errs.transactionRef = 'Transaction Reference / UTR ID is required.';
    }
    if (!manualForm.paymentDate) {
      errs.paymentDate = 'Payment date is required.';
    }

    if (Object.keys(errs).length > 0) {
      setManualErrors(errs);
      return;
    }

    if (!customerToken) {
      submitManualPayment(manualTarget.id, {
        ...manualForm,
        proofImage: manualForm.proofPreview,
        transactionRef:
          manualForm.transactionRef.trim() ||
          `CASH-${Date.now().toString().slice(-6)}`,
      });
      closeManualModal();
      return;
    }

    setSubmittingManual(true);
    try {
      const formData = new FormData();
      formData.append('paid_amount', String(paidAmt));
      formData.append('payment_method', manualForm.paymentMethod);
      formData.append(
        'transaction_ref',
        manualForm.transactionRef.trim() ||
          `CASH-${Date.now().toString().slice(-6)}`
      );
      formData.append('payment_date', manualForm.paymentDate);
      if (manualForm.notes.trim()) {
        formData.append('notes', manualForm.notes.trim());
      }
      if (manualForm.proofFile) {
        formData.append('proof', manualForm.proofFile);
      }
      await customerPortalApi.submitManualPayment(
        customerToken,
        manualTarget.id,
        formData
      );
      await loadCustomerPayments();
      await refreshCustomerUnreadCount();
      addToast('Manual payment proof submitted for verification');
      closeManualModal();
    } catch (err) {
      const msg = err?.message || 'Unable to submit payment proof.';
      setManualErrors({ transactionRef: msg });
      addToast(msg, 'error');
    } finally {
      setSubmittingManual(false);
    }
  };

  const handleRazorpayCheckout = async (payment) => {
    if (!customerToken) {
      setDemoTarget(payment);
      return;
    }
    setPayingOnlineId(payment.id);
    try {
      const order = await customerPortalApi.createRazorpayOrder(
        customerToken,
        payment.id
      );
      const RazorpaySDK = await loadRazorpayCheckoutScript();
      const rzp = new RazorpaySDK({
        key: order.key_id,
        amount: order.amount_paise,
        currency: order.currency,
        name: order.company_name,
        description: order.description,
        order_id: order.order_id,
        prefill: {
          name: order.customer_name,
          email: order.customer_email,
          contact: order.customer_contact,
        },
        theme: { color: '#142B4A' },
        handler: async (response) => {
          try {
            await customerPortalApi.verifyRazorpayPayment(
              customerToken,
              payment.id,
              {
                razorpay_order_id: response.razorpay_order_id,
                razorpay_payment_id: response.razorpay_payment_id,
                razorpay_signature: response.razorpay_signature,
              }
            );
            await loadCustomerPayments();
            await refreshCustomerUnreadCount();
            addToast('Online payment verified and receipt generated');
          } catch (verifyErr) {
            addToast(
              verifyErr?.message ||
                'Payment verification failed. Contact the company if funds were debited.',
              'error'
            );
          }
        },
      });
      rzp.on('payment.failed', (resp) => {
        addToast(
          resp?.error?.description || 'Online payment failed or was cancelled.',
          'error'
        );
      });
      rzp.open();
    } catch (err) {
      addToast(
        err?.message ||
          'Online payment checkout unavailable. Please use Manual UPI / Bank Transfer.',
        'error'
      );
    } finally {
      setPayingOnlineId('');
    }
  };

  const scheduleColumns = [
    {
      key: 'description',
      label: 'Installment Name',
      render: (row) => (
        <div>
          <div className="font-semibold">{row.description}</div>
          <div className="text-muted" style={{ fontSize: 12 }}>
            {row.id} • {row.installmentType}
            {row.quotationNumber || row.quotationId
              ? ` • ${row.quotationNumber || row.quotationId}`
              : ''}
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
      key: 'paymentMethod',
      label: 'Payment Method',
      render: (row) =>
        row.paymentMethod === 'Pending Selection'
          ? `${row.paymentMode} Options`
          : row.paymentMethod,
    },
    {
      key: 'actions',
      label: 'Actions',
      render: (row) => {
        const canSubmit =
          row.effectiveStatus === 'Pending' ||
          row.effectiveStatus === 'Overdue' ||
          row.effectiveStatus === 'Partially Paid' ||
          row.effectiveStatus === 'Failed' ||
          row.effectiveStatus === 'Rejected';
        return (
          <div className="table-actions" style={{ flexWrap: 'wrap' }}>
            <SecondaryButton
              size="sm"
              onClick={() => setInstructionsTarget(row)}
              title="View payment instructions"
            >
              <Info size={13} />
              Instructions
            </SecondaryButton>

            {canSubmit && (
              <>
                <Button
                  variant="navy"
                  size="sm"
                  onClick={() => openManualModal(row)}
                >
                  <Upload size={13} />
                  Submit Manual
                </Button>
                {(!customerToken || isRazorpayAvailable) && (
                  <PrimaryButton
                    size="sm"
                    disabled={payingOnlineId === row.id}
                    onClick={() => handleRazorpayCheckout(row)}
                  >
                    <CreditCard size={13} />
                    {customerToken
                      ? payingOnlineId === row.id
                        ? 'Opening...'
                        : 'Pay Online'
                      : 'Pay Online (Demo)'}
                  </PrimaryButton>
                )}
              </>
            )}

            {row.effectiveStatus === 'Rejected' && row.rejectionReason && (
              <Button
                variant="danger"
                size="sm"
                onClick={() => setRejectionTarget(row)}
              >
                <AlertCircle size={13} />
                Reason
              </Button>
            )}

            {row.paidAmount > 0 && (
              <SecondaryButton
                size="sm"
                onClick={() => navigate(`/customer/payments/${row.id}/receipt`)}
              >
                <Receipt size={13} />
                Receipt
              </SecondaryButton>
            )}
          </div>
        );
      },
    },
  ];

  const historyColumns = [
    {
      key: 'id',
      label: 'Transaction ID',
      render: (row) => (
        <div>
          <span className="font-semibold">{row.id}</span>
          {row.isDemo && (
            <span
              className="service-tag"
              style={{
                marginLeft: 6,
                backgroundColor: 'var(--warning-bg)',
                color: 'var(--warning)',
                fontSize: 10,
              }}
            >
              DEMO
            </span>
          )}
        </div>
      ),
    },
    {
      key: 'paymentDate',
      label: 'Payment Date',
      render: (row) => formatDate(row.paymentDate),
    },
    {
      key: 'amount',
      label: 'Amount',
      render: (row) => (
        <span className="font-semibold">{formatINR(row.amount)}</span>
      ),
    },
    { key: 'paymentMethod', label: 'Payment Method' },
    { key: 'transactionRef', label: 'Transaction Reference' },
    {
      key: 'verificationStatus',
      label: 'Verification Status',
      render: (row) => <StatusBadge status={row.verificationStatus} />,
    },
    {
      key: 'receipt',
      label: 'Receipt',
      render: (row) =>
        row.verificationStatus === 'Approved' ? (
          <SecondaryButton
            size="sm"
            onClick={() =>
              navigate(`/customer/payments/${row.parentPaymentId}/receipt`)
            }
          >
            <Receipt size={13} />
            Receipt
          </SecondaryButton>
        ) : (
          <span className="text-muted" style={{ fontSize: 12 }}>
            {row.verificationStatus === 'Rejected'
              ? row.rejectionReason || 'Rejected'
              : '—'}
          </span>
        ),
    },
  ];

  return (
    <div>
      <PageHeader
        title="My Payments"
        description={`View your solar quotation installments, bank/UPI details, and receipts for ${company.profile.name}.`}
        actions={
          customerToken ? (
            <SecondaryButton onClick={loadCustomerPayments} disabled={loading}>
              <RefreshCw size={15} />
              Refresh
            </SecondaryButton>
          ) : null
        }
      />

      {customerToken && gatewayStatus && !gatewayStatus.configured && (
        <div
          className="card"
          style={{
            marginBottom: 18,
            padding: '12px 16px',
            backgroundColor: '#FFFBEB',
            borderColor: '#FDE68A',
            fontSize: 13,
            color: 'var(--main-text)',
          }}
        >
          <strong>Manual Payment Mode Active:</strong> {company.profile.name} accepts payments via UPI, Bank Transfer, or Cash. Use the bank details below and click <strong>Submit Manual</strong> on your installment to upload payment proof.
        </div>
      )}

      {loading ? (
        <div
          className="card"
          style={{ padding: 36, textAlign: 'center', color: 'var(--secondary-text)' }}
        >
          Loading your payment schedule...
        </div>
      ) : loadError ? (
        <div className="card" style={{ padding: 28, textAlign: 'center' }}>
          <p className="form-error" style={{ marginBottom: 14 }}>
            {loadError}
          </p>
          <SecondaryButton onClick={loadCustomerPayments}>
            <RefreshCw size={15} />
            Retry
          </SecondaryButton>
        </div>
      ) : (
        <>
          <div className="summary-grid-5">
            <SummaryCard
              label="Total Quotation Amount"
              value={formatINR(summary.totalQuotationAmount)}
              icon={Wallet}
              tone="navy"
              compact
            />
            <SummaryCard
              label="Total Paid"
              value={formatINR(summary.totalPaid)}
              icon={CheckCircle2}
              tone="green"
              compact
            />
            <SummaryCard
              label="Remaining Balance"
              value={formatINR(summary.remainingBalance)}
              icon={CreditCard}
              tone="orange"
              compact
            />
            <SummaryCard
              label="Next Payment Due"
              value={
                summary.nextPaymentDue
                  ? formatDate(summary.nextPaymentDue.dueDate)
                  : 'None'
              }
              icon={CalendarClock}
              tone="blue"
              compact
            />
            <SummaryCard
              label="Payment Status"
              value={summary.paymentStatus}
              icon={AlertCircle}
              tone={summary.paymentStatus === 'Paid' ? 'green' : 'orange'}
              compact
            />
          </div>

          <div className="card" style={{ marginBottom: 24 }}>
            <div className="card-header">
              <h2 className="card-title">
                {company.profile.name} — Bank & UPI Payment Details
              </h2>
            </div>
            <div className="card-body">
              <div className="info-list" style={{ marginBottom: 12 }}>
                <div>
                  <div className="info-item-label">UPI ID</div>
                  <div className="info-item-value font-semibold">
                    {bankSettings.upiId || 'Not configured'}
                  </div>
                </div>
                <div>
                  <div className="info-item-label">Account Holder Name</div>
                  <div className="info-item-value">
                    {bankSettings.accountHolderName || company.profile.name}
                  </div>
                </div>
                <div>
                  <div className="info-item-label">Bank Name</div>
                  <div className="info-item-value">
                    {bankSettings.bankName || '—'}
                  </div>
                </div>
                <div>
                  <div className="info-item-label">Account Number / IFSC</div>
                  <div className="info-item-value">
                    {bankSettings.accountNumber || '—'}
                    {bankSettings.ifscCode ? ` • IFSC: ${bankSettings.ifscCode}` : ''}
                  </div>
                </div>
              </div>
              {bankSettings.instructions && (
                <div className="bank-info-box" style={{ fontSize: 13 }}>
                  <strong>Instructions:</strong> {bankSettings.instructions}
                </div>
              )}
            </div>
          </div>

          <div style={{ marginBottom: 24 }}>
            <h2
              className="card-title"
              style={{ marginBottom: 12, color: 'var(--primary-navy)' }}
            >
              Payment Schedule
            </h2>
            <DataTable
              columns={scheduleColumns}
              data={payments}
              emptyTitle="No payment installments scheduled"
              emptyDescription="Once your solar company creates payment milestones for your quotation or project, they will appear here."
            />
          </div>

          <div>
            <h2
              className="card-title"
              style={{ marginBottom: 12, color: 'var(--primary-navy)' }}
            >
              Payment History
            </h2>
            <DataTable
              columns={historyColumns}
              data={paymentHistory}
              emptyTitle="No payment transactions yet"
              emptyDescription="Submitted manual payments and verified online payments will appear in your history."
            />
          </div>
        </>
      )}

      {/* View Instructions Modal */}
      <Modal
        isOpen={Boolean(instructionsTarget)}
        onClose={() => setInstructionsTarget(null)}
        title={
          instructionsTarget
            ? `Payment Instructions — ${instructionsTarget.id}`
            : 'Payment Instructions'
        }
      >
        {instructionsTarget && (
          <div>
            <div className="bank-info-box" style={{ marginBottom: 16 }}>
              <div className="info-list">
                <div>
                  <div className="info-item-label">Installment</div>
                  <div className="info-item-value">
                    {instructionsTarget.description}
                  </div>
                </div>
                <div>
                  <div className="info-item-label">Amount Due</div>
                  <div className="info-item-value font-semibold">
                    {formatINR(
                      Math.max(
                        0,
                        (Number(instructionsTarget.amount) || 0) -
                          (Number(instructionsTarget.paidAmount) || 0)
                      )
                    )}
                  </div>
                </div>
                <div>
                  <div className="info-item-label">UPI ID</div>
                  <div className="info-item-value font-semibold">
                    {bankSettings.upiId}
                  </div>
                </div>
                <div>
                  <div className="info-item-label">Bank Account</div>
                  <div className="info-item-value">
                    {bankSettings.accountNumber} ({bankSettings.ifscCode})
                  </div>
                </div>
              </div>
            </div>
            <p style={{ color: 'var(--main-text)', marginBottom: 16 }}>
              {instructionsTarget.instructions || bankSettings.instructions}
            </p>
            <div className="form-actions">
              <SecondaryButton onClick={() => setInstructionsTarget(null)}>
                Close
              </SecondaryButton>
              <PrimaryButton
                onClick={() => {
                  const item = instructionsTarget;
                  setInstructionsTarget(null);
                  openManualModal(item);
                }}
              >
                Submit Payment Proof
              </PrimaryButton>
            </div>
          </div>
        )}
      </Modal>

      {/* View Rejected Reason Modal */}
      <Modal
        isOpen={Boolean(rejectionTarget)}
        onClose={() => setRejectionTarget(null)}
        title={`Payment Rejected — ${rejectionTarget?.id || ''}`}
        size="sm"
      >
        {rejectionTarget && (
          <div>
            <div
              style={{
                padding: '12px 14px',
                borderRadius: 'var(--radius-md)',
                backgroundColor: 'var(--danger-bg)',
                color: 'var(--danger)',
                marginBottom: 18,
                fontSize: 14,
              }}
            >
              <strong>Rejection Reason:</strong>{' '}
              {rejectionTarget.rejectionReason}
            </div>
            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 10 }}>
              <SecondaryButton onClick={() => setRejectionTarget(null)}>
                Close
              </SecondaryButton>
              <PrimaryButton
                onClick={() => {
                  const item = rejectionTarget;
                  setRejectionTarget(null);
                  openManualModal(item);
                }}
              >
                Resubmit Payment
              </PrimaryButton>
            </div>
          </div>
        )}
      </Modal>

      {/* Manual Payment Submission Modal */}
      <Modal
        isOpen={Boolean(manualTarget)}
        onClose={closeManualModal}
        title={
          manualTarget
            ? `Submit Manual Payment — ${manualTarget.id}`
            : 'Submit Manual Payment'
        }
      >
        {manualTarget && (
          <form onSubmit={handleManualSubmit} noValidate>
            <div className="bank-info-box" style={{ marginBottom: 16, fontSize: 13 }}>
              <div style={{ fontWeight: 600, marginBottom: 4 }}>
                Transfer To: {bankSettings.accountHolderName}
              </div>
              <div>
                UPI: <strong>{bankSettings.upiId}</strong> | Bank:{' '}
                {bankSettings.bankName} ({bankSettings.accountNumber}, IFSC:{' '}
                {bankSettings.ifscCode})
              </div>
            </div>

            <div className="form-grid">
              <FormInput
                label="Paid Amount (₹)"
                name="paidAmount"
                type="number"
                min="1"
                value={manualForm.paidAmount}
                onChange={(e) =>
                  setManualForm((p) => ({ ...p, paidAmount: e.target.value }))
                }
                required
                error={manualErrors.paidAmount}
              />
              <SelectInput
                label="Payment Method"
                name="paymentMethod"
                value={manualForm.paymentMethod}
                onChange={(e) =>
                  setManualForm((p) => ({ ...p, paymentMethod: e.target.value }))
                }
                placeholder={null}
                options={['UPI', 'Bank Transfer', 'Cash']}
              />
              <FormInput
                label="Transaction Reference / UTR ID"
                name="transactionRef"
                value={manualForm.transactionRef}
                onChange={(e) =>
                  setManualForm((p) => ({
                    ...p,
                    transactionRef: e.target.value,
                  }))
                }
                placeholder="e.g. UPI-434901287412 or NEFT Ref"
                required={manualForm.paymentMethod !== 'Cash'}
                error={manualErrors.transactionRef}
              />
              <FormInput
                label="Payment Date"
                name="paymentDate"
                type="date"
                value={manualForm.paymentDate}
                onChange={(e) =>
                  setManualForm((p) => ({ ...p, paymentDate: e.target.value }))
                }
                required
                error={manualErrors.paymentDate}
              />

              <div className="form-group form-full">
                <label htmlFor="payment-proof-upload" className="form-label">
                  Upload Payment Screenshot / Proof
                </label>
                <input
                  id="payment-proof-upload"
                  type="file"
                  accept="image/*,.pdf"
                  className="form-control"
                  onChange={handleProofUpload}
                />
                <span className="form-hint">
                  Upload UPI receipt, NEFT confirmation, or cash receipt (JPG, PNG, WEBP, or PDF).
                </span>
                {manualForm.proofFile && !manualForm.proofPreview && (
                  <div style={{ marginTop: 8, fontSize: 12, color: 'var(--primary-navy)' }}>
                    Attached: <strong>{manualForm.proofFile.name}</strong>
                  </div>
                )}
                {manualForm.proofPreview && (
                  <div className="photo-preview-grid">
                    <div className="photo-preview-item">
                      <img src={manualForm.proofPreview} alt="Payment proof preview" />
                      <button
                        type="button"
                        className="photo-remove-btn"
                        onClick={() => {
                          if (manualForm.proofPreview?.startsWith('blob:')) {
                            URL.revokeObjectURL(manualForm.proofPreview);
                          }
                          setManualForm((p) => ({
                            ...p,
                            proofFile: null,
                            proofPreview: '',
                          }));
                        }}
                        aria-label="Remove proof"
                      >
                        <X size={13} />
                      </button>
                    </div>
                  </div>
                )}
              </div>
            </div>

            <div className="form-actions">
              <SecondaryButton onClick={closeManualModal} disabled={submittingManual}>
                Cancel
              </SecondaryButton>
              <PrimaryButton type="submit" disabled={submittingManual}>
                {submittingManual ? 'Submitting...' : 'Submit for Verification'}
              </PrimaryButton>
            </div>
          </form>
        )}
      </Modal>

      {!customerToken && (
        <DemoPaymentModal
          isOpen={Boolean(demoTarget)}
          onClose={() => setDemoTarget(null)}
          payment={demoTarget}
          companyName={company.profile.name}
          customerName={customer.name}
          onPaymentComplete={processDemoPayment}
          onViewReceipt={(payId) => navigate(`/customer/payments/${payId}/receipt`)}
          onSwitchToManual={(item) => openManualModal(item)}
        />
      )}
    </div>
  );
}
