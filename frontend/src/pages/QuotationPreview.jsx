import { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, Pencil, Printer, Send, Sun } from 'lucide-react';
import { useApp } from '../context/useApp';
import {
  companyCustomerApi,
  companyQuotationApi,
  companySettingsApi,
  mapCompanySettingsProfile,
  mapCustomer,
  mapQuotation,
} from '../utils/apiClient';
import { PageHeader } from '../components/PageHeader';
import { PrimaryButton, SecondaryButton } from '../components/Button';
import { StatusBadge } from '../components/StatusBadge';
import { EmptyState } from '../components/EmptyState';
import { formatDate, formatINR } from '../utils/formatters';

export function QuotationPreview() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { activeCompany, companyToken, addToast, sendQuotationToCustomer } =
    useApp();

  const [quotationData, setQuotationData] = useState(null);
  const [customerData, setCustomerData] = useState(null);
  const [profileData, setProfileData] = useState(null);
  const [loading, setLoading] = useState(Boolean(companyToken));
  const [loadError, setLoadError] = useState('');
  const [sending, setSending] = useState(false);

  useEffect(() => {
    if (!companyToken) return undefined;
    let active = true;
    companyQuotationApi
      .getQuotation(companyToken, id)
      .then(async (qtRaw) => {
        if (!active) return;
        const mappedQt = mapQuotation(qtRaw);
        setQuotationData(mappedQt);
        const [custRes, profRes] = await Promise.all([
          mappedQt?.customerId
            ? companyCustomerApi.getCustomer(companyToken, mappedQt.customerId).catch(() => null)
            : Promise.resolve(null),
          companySettingsApi.getProfile(companyToken).catch(() => null),
        ]);
        if (!active) return;
        setCustomerData(custRes ? mapCustomer(custRes) : null);
        setProfileData(profRes ? mapCompanySettingsProfile(profRes) : null);
        setLoadError('');
      })
      .catch((err) => {
        if (!active) return;
        setQuotationData(null);
        setLoadError(err?.message || 'Quotation was not found.');
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [companyToken, id]);

  const quotation = companyToken
    ? quotationData
    : activeCompany.quotations.find((q) => q.id === id);
  const customer = companyToken
    ? customerData ||
      (quotation
        ? {
            name: quotation.customerName,
            contact: quotation.customerContact,
            email: quotation.customerEmail,
            address: '',
            location: '',
          }
        : null)
    : quotation
      ? activeCompany.customers.find((c) => c.id === quotation.customerId)
      : null;
  const company = companyToken
    ? profileData || activeCompany.profile
    : activeCompany.profile;

  if (loading) {
    return (
      <div
        className="card"
        style={{ padding: 36, textAlign: 'center', color: 'var(--secondary-text)' }}
      >
        Loading quotation preview...
      </div>
    );
  }

  if (!quotation) {
    return (
      <div className="card">
        <EmptyState
          title="Quotation not found"
          description={
            loadError || 'This quotation does not exist in the active company workspace.'
          }
          action={
            <SecondaryButton onClick={() => navigate('/portal/quotations')}>
              <ArrowLeft size={16} />
              Back to Quotations
            </SecondaryButton>
          }
        />
      </div>
    );
  }

  const handleSendToCustomer = async () => {
    if (!companyToken) {
      sendQuotationToCustomer(quotation.id);
      return;
    }
    setSending(true);
    try {
      const updated = await companyQuotationApi.sendQuotation(
        companyToken,
        quotation.id
      );
      setQuotationData(mapQuotation(updated));
      addToast(
        `Quotation ${quotation.quotationNumber || quotation.id} sent to customer`
      );
    } catch (err) {
      addToast(err?.message || 'Unable to send quotation.', 'error');
    } finally {
      setSending(false);
    }
  };

  return (
    <div>
      <PageHeader
        title={`Quotation ${quotation.quotationNumber || quotation.id}`}
        description="Printable solar proposal preview"
        actions={
          <>
            <SecondaryButton onClick={() => navigate('/portal/quotations')}>
              <ArrowLeft size={16} />
              Back
            </SecondaryButton>
            {quotation.status !== 'Accepted' && (
              <SecondaryButton
                onClick={() => navigate(`/portal/quotations/${quotation.id}/edit`)}
              >
                <Pencil size={16} />
                Edit
              </SecondaryButton>
            )}
            {quotation.status === 'Draft' && (
              <SecondaryButton onClick={handleSendToCustomer} disabled={sending}>
                <Send size={16} />
                {sending ? 'Sending...' : 'Send to Customer'}
              </SecondaryButton>
            )}
            <PrimaryButton onClick={() => window.print()}>
              <Printer size={16} />
              Print Quotation
            </PrimaryButton>
          </>
        }
      />

      <div className="quotation-paper">
        <div className="quotation-paper-header">
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 10 }}>
              {company.logo ? (
                <img
                  src={company.logo}
                  alt={company.name}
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
                  {company.name}
                </div>
                <div style={{ fontSize: 12, color: 'var(--secondary-text)' }}>
                  Powered by SunTrack Solar Platform
                </div>
              </div>
            </div>
            <div style={{ fontSize: 13, color: 'var(--secondary-text)', maxWidth: 380 }}>
              <div>{company.address}</div>
              <div>
                {company.email} | {company.contact}
              </div>
            </div>
          </div>

          <div style={{ textAlign: 'right' }}>
            <div
              style={{
                fontSize: 22,
                fontWeight: 700,
                color: 'var(--primary-navy)',
                letterSpacing: '0.02em',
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
            {customer ? (
              <div style={{ fontSize: 14, lineHeight: 1.6 }}>
                <div className="font-semibold" style={{ fontSize: 15 }}>
                  {customer.name}
                </div>
                {customer.address && <div>{customer.address}</div>}
                {customer.location && <div>Location: {customer.location}</div>}
                <div>Phone: {customer.contact}</div>
                <div>Email: {customer.email}</div>
              </div>
            ) : (
              <p className="text-muted">Customer information unavailable.</p>
            )}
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
                      Includes {quotation.panelCount} × {quotation.panelWattage}W{' '}
                      {quotation.panelBrand} modules, {quotation.inverterBrand}{' '}
                      inverter, GI mounting structure, and standard installation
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
                  <td
                    style={{
                      fontWeight: 700,
                      fontSize: 16,
                      color: 'var(--primary-navy)',
                    }}
                  >
                    Total Payable Amount
                  </td>
                  <td
                    style={{
                      textAlign: 'right',
                      fontWeight: 700,
                      fontSize: 18,
                      color: 'var(--primary-navy)',
                    }}
                  >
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
                Payment schedule: 50% advance with purchase order, 40% upon material
                delivery, and 10% after commissioning.
              </li>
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

        <div className="signature-area">
          <div className="signature-box">Customer Acceptance Signature</div>
          <div className="signature-box" style={{ textAlign: 'right' }}>
            Authorized Signatory — {company.name}
          </div>
        </div>
      </div>
    </div>
  );
}
