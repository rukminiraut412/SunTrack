import { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, Check, Printer, Sun, X } from 'lucide-react';
import { useApp } from '../../context/useApp';
import { customerPortalApi, mapQuotation } from '../../utils/apiClient';
import { PageHeader } from '../../components/PageHeader';
import { Button, PrimaryButton, SecondaryButton } from '../../components/Button';
import { StatusBadge } from '../../components/StatusBadge';
import { EmptyState } from '../../components/EmptyState';
import { formatDate, formatINR } from '../../utils/formatters';

export function CustomerQuotationView() {
  const { id } = useParams();
  const navigate = useNavigate();
  const {
    customerAccount,
    customerToken,
    addToast,
    refreshCustomerUnreadCount,
    respondToQuotation,
  } = useApp();

  const [backendQuote, setBackendQuote] = useState(null);
  const [loading, setLoading] = useState(Boolean(customerToken));
  const [loadError, setLoadError] = useState('');
  const [responding, setResponding] = useState(false);

  useEffect(() => {
    if (!customerToken) return undefined;
    let active = true;
    customerPortalApi
      .getQuotation(customerToken, id)
      .then((data) => {
        if (!active) return;
        setBackendQuote(mapQuotation(data));
        setLoadError('');
      })
      .catch((err) => {
        if (!active) return;
        setBackendQuote(null);
        setLoadError(
          err?.message || 'You do not have access to this quotation or it does not exist.'
        );
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [customerToken, id]);

  if (!customerAccount) return null;
  const { company, customer } = customerAccount;

  const quotation = customerToken
    ? backendQuote
    : company.quotations.find((q) => q.id === id && q.customerId === customer.id);

  if (loading) {
    return (
      <div
        className="card"
        style={{ padding: 36, textAlign: 'center', color: 'var(--secondary-text)' }}
      >
        Loading quotation details...
      </div>
    );
  }

  if (!quotation) {
    return (
      <div className="card">
        <EmptyState
          title="Quotation not found"
          description={
            loadError ||
            'You do not have access to this quotation or it does not exist.'
          }
          action={
            <SecondaryButton onClick={() => navigate('/customer/quotations')}>
              <ArrowLeft size={16} />
              Back to My Quotations
            </SecondaryButton>
          }
        />
      </div>
    );
  }

  const companyProfile = company.profile;
  const canRespond = customerToken
    ? quotation.status === 'Sent'
    : quotation.status === 'Sent' || quotation.status === 'Draft';

  const handleRespond = async (decision) => {
    if (!customerToken) {
      respondToQuotation(
        quotation.id,
        decision === 'Accept' ? 'Accepted' : 'Rejected'
      );
      return;
    }
    setResponding(true);
    try {
      const updated = await customerPortalApi.respondToQuotation(
        customerToken,
        quotation.id,
        { decision, note: '' }
      );
      const mapped = mapQuotation(updated);
      setBackendQuote(mapped);
      await refreshCustomerUnreadCount();
      addToast(
        decision === 'Accept'
          ? `Quotation ${mapped.quotationNumber || mapped.id} accepted`
          : `Quotation ${mapped.quotationNumber || mapped.id} rejected`,
        decision === 'Accept' ? 'success' : 'info'
      );
    } catch (err) {
      addToast(err?.message || 'Unable to submit quotation response.', 'error');
    } finally {
      setResponding(false);
    }
  };

  return (
    <div>
      <PageHeader
        title={`Quotation ${quotation.quotationNumber || quotation.id}`}
        description="Review equipment specifications and itemized costs."
        actions={
          <>
            <SecondaryButton onClick={() => navigate('/customer/quotations')}>
              <ArrowLeft size={16} />
              Back
            </SecondaryButton>
            {canRespond && (
              <>
                <Button
                  variant="danger"
                  disabled={responding}
                  onClick={() => handleRespond('Reject')}
                >
                  <X size={16} />
                  Reject
                </Button>
                <PrimaryButton
                  disabled={responding}
                  onClick={() => handleRespond('Accept')}
                >
                  <Check size={16} />
                  Accept Quotation
                </PrimaryButton>
              </>
            )}
            <Button variant="navy" onClick={() => window.print()}>
              <Printer size={16} />
              Download / Print
            </Button>
          </>
        }
      />

      <div className="quotation-paper">
        <div className="quotation-paper-header">
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 10 }}>
              {companyProfile.logo ? (
                <img
                  src={companyProfile.logo}
                  alt={companyProfile.name}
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
                  {companyProfile.name}
                </div>
                <div style={{ fontSize: 12, color: 'var(--secondary-text)' }}>
                  Powered by SunTrack Solar Platform
                </div>
              </div>
            </div>
            <div style={{ fontSize: 13, color: 'var(--secondary-text)', maxWidth: 380 }}>
              <div>{companyProfile.address}</div>
              <div>
                {companyProfile.email} | {companyProfile.contact}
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
              SOLAR QUOTATION
            </div>
            <div style={{ fontSize: 14, fontWeight: 600, marginTop: 6 }}>
              Quotation No: {quotation.quotationNumber || quotation.id}
            </div>
            <div style={{ fontSize: 13, color: 'var(--secondary-text)', marginTop: 2 }}>
              Date: {formatDate(quotation.quotationDate)}
              {quotation.version > 1 ? ` • Rev v${quotation.version}` : ''}
            </div>
            <div style={{ marginTop: 8 }}>
              <StatusBadge status={quotation.status} />
            </div>
          </div>
        </div>

        <div className="detail-grid" style={{ marginBottom: 26 }}>
          <div>
            <div className="quotation-section-title">Prepared For</div>
            <div style={{ fontSize: 14, lineHeight: 1.6 }}>
              <div className="font-semibold" style={{ fontSize: 15 }}>
                {customer.name}
              </div>
              <div>{customer.address}</div>
              <div>Location: {customer.location}</div>
              <div>Phone: {customer.contact}</div>
              <div>Email: {customer.email}</div>
            </div>
          </div>

          <div>
            <div className="quotation-section-title">System Specifications</div>
            <div className="info-list" style={{ gap: 10 }}>
              <div>
                <div className="info-item-label">System Capacity</div>
                <div className="info-item-value">{quotation.systemCapacity} kW</div>
              </div>
              <div>
                <div className="info-item-label">Solar Panels</div>
                <div className="info-item-value">
                  {quotation.panelBrand} ({quotation.panelCount} × {quotation.panelWattage}W)
                </div>
              </div>
              <div>
                <div className="info-item-label">Inverter</div>
                <div className="info-item-value">
                  {quotation.inverterBrand} ({quotation.inverterCapacity} kW)
                </div>
              </div>
              <div>
                <div className="info-item-label">Battery Backup</div>
                <div className="info-item-value">
                  {quotation.batteryDetails || 'Not Included'}
                </div>
              </div>
            </div>
          </div>
        </div>

        <div style={{ marginBottom: 26 }}>
          <div className="quotation-section-title">Itemized Cost Breakdown</div>
          <div className="table-card">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Description</th>
                  <th style={{ textAlign: 'right' }}>Amount (INR)</th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <td>
                    <div className="font-medium">
                      Solar System Supply, Mounting Structure & Installation
                    </div>
                    <div className="text-muted" style={{ fontSize: 12 }}>
                      {quotation.panelCount} × {quotation.panelWattage}W{' '}
                      {quotation.panelBrand} modules, {quotation.inverterBrand} inverter
                    </div>
                  </td>
                  <td style={{ textAlign: 'right', fontWeight: 600 }}>
                    {formatINR(quotation.structureCost)}
                  </td>
                </tr>
                <tr>
                  <td>Additional Charges (Net Metering, Cabling & Earthing)</td>
                  <td style={{ textAlign: 'right', fontWeight: 600 }}>
                    {formatINR(quotation.additionalCharges)}
                  </td>
                </tr>
                {Number(quotation.taxAmount) > 0 && (
                  <tr>
                    <td>Tax / GST ({quotation.taxRate}%)</td>
                    <td style={{ textAlign: 'right', fontWeight: 600 }}>
                      + {formatINR(quotation.taxAmount)}
                    </td>
                  </tr>
                )}
                <tr>
                  <td>Discount</td>
                  <td style={{ textAlign: 'right', color: 'var(--success)', fontWeight: 600 }}>
                    - {formatINR(quotation.discount)}
                  </td>
                </tr>
                <tr style={{ backgroundColor: '#F8FAFC' }}>
                  <td style={{ fontWeight: 700, fontSize: 16, color: 'var(--primary-navy)' }}>
                    Total Payable Amount
                  </td>
                  <td style={{ textAlign: 'right', fontWeight: 700, fontSize: 18, color: 'var(--primary-navy)' }}>
                    {formatINR(quotation.totalCost)}
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>

        <div>
          <div className="quotation-section-title">Terms & Conditions</div>
          {quotation.terms ? (
            <p style={{ color: 'var(--secondary-text)', fontSize: 13, lineHeight: 1.7 }}>
              {quotation.terms}
            </p>
          ) : (
            <ul
              style={{
                margin: 0,
                paddingLeft: 18,
                color: 'var(--secondary-text)',
                fontSize: 13,
                lineHeight: 1.7,
              }}
            >
              <li>Quotation is valid for 15 days from the date of issue.</li>
              <li>
                Standard manufacturer warranty applies to solar panels (25 years
                performance) and inverter (5 years).
              </li>
              <li>
                DISCOM net metering approval timeline is subject to state electricity
                board norms.
              </li>
            </ul>
          )}
        </div>
      </div>
    </div>
  );
}
