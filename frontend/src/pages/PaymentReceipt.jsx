import { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, Printer, Sun } from 'lucide-react';
import { useApp } from '../context/useApp';
import { companyPaymentApi, customerPortalApi } from '../utils/apiClient';
import { PageHeader } from '../components/PageHeader';
import { PrimaryButton, SecondaryButton } from '../components/Button';
import { StatusBadge } from '../components/StatusBadge';
import { EmptyState } from '../components/EmptyState';
import {
  formatDate,
  formatINR,
  getEffectivePaymentStatus,
} from '../utils/formatters';

export function PaymentReceipt({ mode = 'company' }) {
  const { id } = useParams();
  const navigate = useNavigate();
  const {
    activeCompany,
    companyToken,
    customerToken,
    customerAccount,
    getPaymentSummary,
  } = useApp();

  const isCustomerMode = mode === 'customer';
  const activeToken = isCustomerMode ? customerToken : companyToken;
  const backPath = isCustomerMode ? '/customer/payments' : '/portal/payments';

  const [backendReceipt, setBackendReceipt] = useState(null);
  const [loading, setLoading] = useState(Boolean(activeToken));
  const [loadError, setLoadError] = useState('');

  useEffect(() => {
    if (!activeToken) return undefined;
    let active = true;
    const req = isCustomerMode
      ? customerPortalApi.getPaymentReceipt(activeToken, id)
      : companyPaymentApi.getReceipt(activeToken, id);

    req
      .then((res) => {
        if (!active) return;
        setBackendReceipt(res);
        setLoadError('');
      })
      .catch((err) => {
        if (!active) return;
        setBackendReceipt(null);
        setLoadError(
          err?.message ||
            'You do not have access to this receipt or the payment has not been verified yet.'
        );
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [activeToken, isCustomerMode, id]);

  if (loading) {
    return (
      <div
        className="card"
        style={{ padding: 36, textAlign: 'center', color: 'var(--secondary-text)' }}
      >
        Loading payment receipt...
      </div>
    );
  }

  if (activeToken) {
    if (!backendReceipt) {
      return (
        <div className="card">
          <EmptyState
            title="Payment receipt unavailable"
            description={
              loadError ||
              'This receipt does not exist or has not been approved yet.'
            }
            action={
              <SecondaryButton onClick={() => navigate(backPath)}>
                <ArrowLeft size={16} />
                Back to Payments
              </SecondaryButton>
            }
          />
        </div>
      );
    }

    const companyLogo = isCustomerMode
      ? customerAccount?.company?.profile?.logo
      : activeCompany?.profile?.logo;

    return (
      <div>
        <PageHeader
          title={`Payment Receipt — ${backendReceipt.receipt_number || backendReceipt.payment_id}`}
          description="Printable solar payment receipt"
          actions={
            <>
              <SecondaryButton onClick={() => navigate(backPath)}>
                <ArrowLeft size={16} />
                Back to Payments
              </SecondaryButton>
              <PrimaryButton onClick={() => window.print()}>
                <Printer size={16} />
                Print / Download PDF
              </PrimaryButton>
            </>
          }
        />

        <div className="receipt-paper">
          <div className="quotation-paper-header">
            <div>
              <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 10 }}>
                {companyLogo ? (
                  <img
                    src={companyLogo}
                    alt={backendReceipt.company_name}
                    style={{
                      height: 44,
                      width: 'auto',
                      maxWidth: 140,
                      objectFit: 'contain',
                      borderRadius: 6,
                    }}
                  />
                ) : (
                  <div className="sidebar-logo-mark">
                    <Sun size={20} strokeWidth={2.4} />
                  </div>
                )}
                <div>
                  <div style={{ fontSize: 20, fontWeight: 700, color: 'var(--primary-navy)' }}>
                    {backendReceipt.company_name}
                  </div>
                  <div style={{ fontSize: 12, color: 'var(--secondary-text)' }}>
                    Powered by SunTrack Solar Platform
                  </div>
                </div>
              </div>
              <div style={{ fontSize: 13, color: 'var(--secondary-text)', maxWidth: 380 }}>
                <div>{backendReceipt.company_address}</div>
                <div>
                  {backendReceipt.company_email} | {backendReceipt.company_contact}
                </div>
              </div>
            </div>

            <div style={{ textAlign: 'right' }}>
              <div
                style={{
                  fontSize: 22,
                  fontWeight: 700,
                  color: 'var(--primary-navy)',
                }}
              >
                PAYMENT RECEIPT
              </div>
              <div style={{ fontSize: 14, fontWeight: 600, marginTop: 6 }}>
                Receipt No: {backendReceipt.receipt_number || backendReceipt.payment_id}
              </div>
              <div style={{ fontSize: 13, color: 'var(--secondary-text)', marginTop: 2 }}>
                Payment ID: {backendReceipt.payment_id}
              </div>
              <div style={{ marginTop: 8, display: 'flex', justifyContent: 'flex-end', gap: 8 }}>
                <StatusBadge status={backendReceipt.status} />
                {backendReceipt.is_demo && (
                  <span className="receipt-stamp demo">DEMO TRANSACTION</span>
                )}
              </div>
            </div>
          </div>

          <div className="detail-grid" style={{ marginBottom: 24 }}>
            <div>
              <div className="quotation-section-title">Received From</div>
              <div style={{ fontSize: 14, lineHeight: 1.65 }}>
                <div className="font-semibold" style={{ fontSize: 15 }}>
                  {backendReceipt.customer_name} ({backendReceipt.customer_id})
                </div>
                <div>Phone: {backendReceipt.customer_contact}</div>
                <div>Email: {backendReceipt.customer_email}</div>
              </div>
            </div>

            <div>
              <div className="quotation-section-title">Reference Details</div>
              <div className="info-list" style={{ gap: 10 }}>
                <div>
                  <div className="info-item-label">Project Reference</div>
                  <div className="info-item-value">
                    {backendReceipt.project_name
                      ? `${backendReceipt.project_id} — ${backendReceipt.project_name}`
                      : backendReceipt.project_id || '—'}
                  </div>
                </div>
                <div>
                  <div className="info-item-label">Quotation Reference</div>
                  <div className="info-item-value">
                    {backendReceipt.quotation_number ||
                      backendReceipt.quotation_id ||
                      '—'}
                  </div>
                </div>
                <div>
                  <div className="info-item-label">Payment Date</div>
                  <div className="info-item-value">
                    {formatDate(backendReceipt.payment_date)}
                  </div>
                </div>
                <div>
                  <div className="info-item-label">Payment Method</div>
                  <div className="info-item-value">
                    {backendReceipt.payment_method}
                  </div>
                </div>
              </div>
            </div>
          </div>

          <div style={{ marginBottom: 24 }}>
            <div className="quotation-section-title">Payment Summary</div>
            <div className="table-card">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Installment / Description</th>
                    <th>Transaction Reference</th>
                    <th style={{ textAlign: 'right' }}>Scheduled</th>
                    <th style={{ textAlign: 'right' }}>Amount Paid</th>
                  </tr>
                </thead>
                <tbody>
                  <tr>
                    <td>
                      <div className="font-medium">{backendReceipt.description}</div>
                    </td>
                    <td className="font-medium">
                      {backendReceipt.transaction_ref || '—'}
                    </td>
                    <td style={{ textAlign: 'right' }}>
                      {formatINR(backendReceipt.total_installment_amount)}
                    </td>
                    <td style={{ textAlign: 'right', fontWeight: 700, color: 'var(--success)' }}>
                      {formatINR(backendReceipt.paid_amount)}
                    </td>
                  </tr>
                  <tr style={{ backgroundColor: '#F8FAFC' }}>
                    <td colSpan={3} style={{ fontWeight: 600 }}>
                      Remaining Customer Balance
                    </td>
                    <td
                      style={{
                        textAlign: 'right',
                        fontWeight: 700,
                        color: 'var(--primary-navy)',
                      }}
                    >
                      {formatINR(backendReceipt.remaining_balance)}
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>

          <div
            style={{
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'flex-end',
              gap: 20,
              marginTop: 28,
              paddingTop: 18,
              borderTop: '1px solid var(--border)',
              flexWrap: 'wrap',
            }}
          >
            <div style={{ fontSize: 12, color: 'var(--secondary-text)' }}>
              This is a system-generated receipt from SunTrack.
            </div>
            <div className="receipt-stamp paid">
              Status: {backendReceipt.status}
            </div>
          </div>
        </div>
      </div>
    );
  }

  // Unauthenticated prototype fallback
  const company = isCustomerMode ? customerAccount?.company : activeCompany;
  const loggedInCustomer = isCustomerMode ? customerAccount?.customer : null;

  const payment = company
    ? (company.payments || []).find((p) => {
        if (p.id !== id || p.companyId !== company.id) return false;
        if (isCustomerMode && p.customerId !== loggedInCustomer?.id) return false;
        return true;
      })
    : null;

  if (!company || !payment) {
    return (
      <div className="card">
        <EmptyState
          title="Payment receipt not found"
          description="You do not have access to this receipt or the payment record does not exist."
          action={
            <SecondaryButton onClick={() => navigate(backPath)}>
              <ArrowLeft size={16} />
              Back to Payments
            </SecondaryButton>
          }
        />
      </div>
    );
  }

  const customer = company.customers.find((c) => c.id === payment.customerId);
  const quotation = payment.quotationId
    ? company.quotations.find((q) => q.id === payment.quotationId)
    : null;
  const project = payment.projectId
    ? company.projects.find((pr) => pr.id === payment.projectId)
    : null;

  const summary = getPaymentSummary({
    companyId: company.id,
    customerId: payment.customerId,
  });

  const approvedTxns = (payment.transactions || []).filter(
    (t) => t.verificationStatus === 'Approved'
  );
  const latestTxn = approvedTxns[0] || (payment.transactions || [])[0];
  const displayStatus = getEffectivePaymentStatus(payment);

  return (
    <div>
      <PageHeader
        title={`Payment Receipt — ${payment.id}`}
        description="Printable solar payment receipt"
        actions={
          <>
            <SecondaryButton onClick={() => navigate(backPath)}>
              <ArrowLeft size={16} />
              Back to Payments
            </SecondaryButton>
            <PrimaryButton onClick={() => window.print()}>
              <Printer size={16} />
              Print / Download PDF
            </PrimaryButton>
          </>
        }
      />

      <div className="receipt-paper">
        <div className="quotation-paper-header">
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 10 }}>
              {company.profile.logo ? (
                <img
                  src={company.profile.logo}
                  alt={company.profile.name}
                  style={{
                    height: 44,
                    width: 'auto',
                    maxWidth: 140,
                    objectFit: 'contain',
                    borderRadius: 6,
                  }}
                />
              ) : (
                <div className="sidebar-logo-mark">
                  <Sun size={20} strokeWidth={2.4} />
                </div>
              )}
              <div>
                <div style={{ fontSize: 20, fontWeight: 700, color: 'var(--primary-navy)' }}>
                  {company.profile.name}
                </div>
                <div style={{ fontSize: 12, color: 'var(--secondary-text)' }}>
                  Powered by SunTrack Solar Platform
                </div>
              </div>
            </div>
            <div style={{ fontSize: 13, color: 'var(--secondary-text)', maxWidth: 380 }}>
              <div>{company.profile.address}</div>
              <div>
                {company.profile.email} | {company.profile.contact}
              </div>
            </div>
          </div>

          <div style={{ textAlign: 'right' }}>
            <div
              style={{
                fontSize: 22,
                fontWeight: 700,
                color: 'var(--primary-navy)',
              }}
            >
              PAYMENT RECEIPT
            </div>
            <div style={{ fontSize: 14, fontWeight: 600, marginTop: 6 }}>
              Transaction ID: {latestTxn?.id || payment.id}
            </div>
            <div style={{ fontSize: 13, color: 'var(--secondary-text)', marginTop: 2 }}>
              Payment ID: {payment.id}
            </div>
            <div style={{ marginTop: 8, display: 'flex', justifyContent: 'flex-end', gap: 8 }}>
              <StatusBadge status={displayStatus} />
              {(payment.isDemo || latestTxn?.isDemo) && (
                <span className="receipt-stamp demo">DEMO TRANSACTION</span>
              )}
            </div>
          </div>
        </div>

        <div className="detail-grid" style={{ marginBottom: 24 }}>
          <div>
            <div className="quotation-section-title">Received From</div>
            {customer ? (
              <div style={{ fontSize: 14, lineHeight: 1.65 }}>
                <div className="font-semibold" style={{ fontSize: 15 }}>
                  {customer.name} ({customer.id})
                </div>
                <div>{customer.address}</div>
                <div>Phone: {customer.contact}</div>
                <div>Email: {customer.email}</div>
              </div>
            ) : (
              <p className="text-muted">Customer record unavailable.</p>
            )}
          </div>

          <div>
            <div className="quotation-section-title">Reference Details</div>
            <div className="info-list" style={{ gap: 10 }}>
              <div>
                <div className="info-item-label">Project Reference</div>
                <div className="info-item-value">
                  {project ? `${project.id} — ${project.name}` : payment.projectId || '—'}
                </div>
              </div>
              <div>
                <div className="info-item-label">Quotation Reference</div>
                <div className="info-item-value">
                  {quotation ? `${quotation.id} (${formatINR(quotation.totalCost)})` : payment.quotationId || '—'}
                </div>
              </div>
              <div>
                <div className="info-item-label">Payment Date</div>
                <div className="info-item-value">
                  {formatDate(latestTxn?.paymentDate || payment.paymentDate)}
                </div>
              </div>
              <div>
                <div className="info-item-label">Payment Method</div>
                <div className="info-item-value">
                  {latestTxn?.paymentMethod || payment.paymentMethod}
                </div>
              </div>
            </div>
          </div>
        </div>

        <div style={{ marginBottom: 24 }}>
          <div className="quotation-section-title">Payment Summary</div>
          <div className="table-card">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Installment / Description</th>
                  <th>Transaction Reference</th>
                  <th style={{ textAlign: 'right' }}>Scheduled</th>
                  <th style={{ textAlign: 'right' }}>Amount Paid</th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <td>
                    <div className="font-medium">{payment.description}</div>
                    <div className="text-muted" style={{ fontSize: 12 }}>
                      Installment Type: {payment.installmentType}
                    </div>
                  </td>
                  <td className="font-medium">
                    {latestTxn?.transactionRef || payment.transactionRef || '—'}
                  </td>
                  <td style={{ textAlign: 'right' }}>{formatINR(payment.amount)}</td>
                  <td style={{ textAlign: 'right', fontWeight: 700, color: 'var(--success)' }}>
                    {formatINR(payment.paidAmount)}
                  </td>
                </tr>
                <tr style={{ backgroundColor: '#F8FAFC' }}>
                  <td colSpan={3} style={{ fontWeight: 600 }}>
                    Remaining Balance for Customer Quotation / Account
                  </td>
                  <td
                    style={{
                      textAlign: 'right',
                      fontWeight: 700,
                      color: 'var(--primary-navy)',
                    }}
                  >
                    {formatINR(summary.remainingBalance)}
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>

        <div
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'flex-end',
            gap: 20,
            marginTop: 28,
            paddingTop: 18,
            borderTop: '1px solid var(--border)',
            flexWrap: 'wrap',
          }}
        >
          <div style={{ fontSize: 12, color: 'var(--secondary-text)' }}>
            This is a system-generated receipt from SunTrack.
          </div>
          <div className="receipt-stamp paid">
            Status: {displayStatus}
          </div>
        </div>
      </div>
    </div>
  );
}
