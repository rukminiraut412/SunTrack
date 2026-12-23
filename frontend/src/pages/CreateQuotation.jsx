import { useEffect, useMemo, useState } from 'react';
import { useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { ArrowLeft } from 'lucide-react';
import { useApp } from '../context/useApp';
import {
  companyCustomerApi,
  companyEnquiryApi,
  companyQuotationApi,
  mapCompanyEnquiry,
  mapCustomer,
  mapQuotation,
} from '../utils/apiClient';
import { PageHeader } from '../components/PageHeader';
import { PrimaryButton, SecondaryButton } from '../components/Button';
import { FormInput } from '../components/FormInput';
import { SelectInput } from '../components/SelectInput';
import {
  calculateQuotationTotal,
  formatINR,
  getTodayISO,
} from '../utils/formatters';

const PANEL_BRANDS = [
  'Waaree Mono PERC',
  'Adani Bifacial TopCon',
  'Tata Power Solar Mono',
  'Vikram Solar Eldora',
  'RenewSys Deserv',
];

const INVERTER_BRANDS = [
  'Growatt On-Grid',
  'Sungrow Commercial',
  'Luminous Hybrid',
  'Havells Enviro GT',
  'Polycab On-Grid',
];

function buildInitialForm(existing, searchParams, enquiries) {
  if (existing) {
    return {
      ...existing,
      systemCapacity: String(existing.systemCapacity ?? ''),
      panelCount: String(existing.panelCount ?? ''),
      panelWattage: String(existing.panelWattage ?? ''),
      inverterCapacity: String(existing.inverterCapacity ?? ''),
      structureCost: String(existing.structureCost ?? ''),
      additionalCharges: String(existing.additionalCharges ?? '0'),
      taxRate: String(existing.taxRate ?? '0'),
      discount: String(existing.discount ?? '0'),
      terms: existing.terms || '',
    };
  }

  const enquiryIdParam = searchParams.get('enquiryId') || '';
  const enq = enquiryIdParam
    ? enquiries.find((e) => e.id === enquiryIdParam)
    : null;

  return {
    id: '',
    customerId: enq ? enq.customerId : searchParams.get('customerId') || '',
    enquiryId: enq ? enq.id : enquiryIdParam,
    systemCapacity: enq ? String(enq.systemCapacity) : '',
    panelBrand: '',
    panelCount: '',
    panelWattage: '540',
    inverterBrand: '',
    inverterCapacity: enq ? String(enq.systemCapacity) : '',
    batteryDetails: '',
    structureCost: '',
    additionalCharges: '0',
    taxRate: '0',
    discount: '0',
    quotationDate: getTodayISO(),
    terms: '',
    status: 'Draft',
  };
}

function QuotationFormBody({ existing, customers, enquiries, searchParams }) {
  const navigate = useNavigate();
  const { companyToken, addToast, saveQuotation } = useApp();

  const [form, setForm] = useState(() =>
    buildInitialForm(existing, searchParams, enquiries)
  );
  const [errors, setErrors] = useState({});
  const [submitError, setSubmitError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const subtotal = useMemo(() => {
    const struct = Number(form.structureCost) || 0;
    const add = Number(form.additionalCharges) || 0;
    return Math.max(0, struct + add);
  }, [form.structureCost, form.additionalCharges]);

  const taxAmount = useMemo(() => {
    const rate = Number(form.taxRate) || 0;
    return Math.round(subtotal * (rate / 100) * 100) / 100;
  }, [subtotal, form.taxRate]);

  const totalCost = useMemo(() => {
    if (companyToken) {
      const disc = Number(form.discount) || 0;
      return Math.max(0, subtotal + taxAmount - disc);
    }
    return calculateQuotationTotal({
      structureCost: form.structureCost,
      additionalCharges: form.additionalCharges,
      discount: form.discount,
    });
  }, [companyToken, subtotal, taxAmount, form.discount, form.structureCost, form.additionalCharges]);

  const availableEnquiries = useMemo(() => {
    if (!form.customerId) return enquiries;
    return enquiries.filter((e) => e.customerId === form.customerId);
  }, [enquiries, form.customerId]);

  const panelOptions = useMemo(() => {
    if (form.panelBrand && !PANEL_BRANDS.includes(form.panelBrand)) {
      return [form.panelBrand, ...PANEL_BRANDS];
    }
    return PANEL_BRANDS;
  }, [form.panelBrand]);

  const inverterOptions = useMemo(() => {
    if (form.inverterBrand && !INVERTER_BRANDS.includes(form.inverterBrand)) {
      return [form.inverterBrand, ...INVERTER_BRANDS];
    }
    return INVERTER_BRANDS;
  }, [form.inverterBrand]);

  const handleChange = (e) => {
    const { name, value } = e.target;
    setForm((prev) => {
      const updated = { ...prev, [name]: value };
      if (name === 'enquiryId' && value) {
        const enq = enquiries.find((item) => item.id === value);
        if (enq) {
          updated.customerId = enq.customerId;
          if (!updated.systemCapacity) {
            updated.systemCapacity = String(enq.systemCapacity);
          }
          if (!updated.inverterCapacity) {
            updated.inverterCapacity = String(enq.systemCapacity);
          }
        }
      }
      if (name === 'customerId' && prev.enquiryId) {
        const enq = enquiries.find((item) => item.id === prev.enquiryId);
        if (enq && enq.customerId !== value) {
          updated.enquiryId = '';
        }
      }
      return updated;
    });
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    const nextErrors = {};
    if (!form.customerId) nextErrors.customerId = 'Please select a customer.';
    if (!form.systemCapacity || Number(form.systemCapacity) <= 0) {
      nextErrors.systemCapacity = 'Enter valid system capacity in kW.';
    }
    if (!form.panelBrand) nextErrors.panelBrand = 'Select solar panel brand.';
    if (!form.panelCount || Number(form.panelCount) <= 0) {
      nextErrors.panelCount = 'Enter number of panels.';
    }
    if (!form.panelWattage || Number(form.panelWattage) <= 0) {
      nextErrors.panelWattage = 'Enter panel wattage.';
    }
    if (!form.inverterBrand) {
      nextErrors.inverterBrand = 'Select inverter brand.';
    }
    if (!form.inverterCapacity || Number(form.inverterCapacity) <= 0) {
      nextErrors.inverterCapacity = 'Enter inverter capacity.';
    }
    if (form.structureCost === '' || Number(form.structureCost) < 0) {
      nextErrors.structureCost = 'Enter structure and installation cost.';
    }
    if (!companyToken && (!form.structureCost || Number(form.structureCost) <= 0)) {
      nextErrors.structureCost = 'Enter structure and installation cost.';
    }

    if (Object.keys(nextErrors).length > 0) {
      setErrors(nextErrors);
      return;
    }

    if (!companyToken) {
      const savedId = saveQuotation({
        ...form,
        systemCapacity: Number(form.systemCapacity),
        panelCount: Number(form.panelCount),
        panelWattage: Number(form.panelWattage),
        inverterCapacity: Number(form.inverterCapacity),
        structureCost: Number(form.structureCost) || 0,
        additionalCharges: Number(form.additionalCharges) || 0,
        discount: Number(form.discount) || 0,
        totalCost,
        quotationDate: form.quotationDate || getTodayISO(),
      });
      navigate(`/portal/quotations/${savedId}`);
      return;
    }

    setErrors({});
    setSubmitError('');
    setSubmitting(true);
    try {
      let saved;
      if (existing) {
        saved = await companyQuotationApi.updateQuotation(companyToken, existing.id, {
          system_capacity: Number(form.systemCapacity),
          panel_brand: form.panelBrand,
          panel_count: Number(form.panelCount),
          panel_wattage: Number(form.panelWattage),
          inverter_brand: form.inverterBrand,
          inverter_capacity: Number(form.inverterCapacity),
          battery_details: (form.batteryDetails || '').trim(),
          structure_cost: Number(form.structureCost) || 0,
          additional_charges: Number(form.additionalCharges) || 0,
          tax_rate: Number(form.taxRate) || 0,
          discount: Number(form.discount) || 0,
          terms: (form.terms || '').trim(),
        });
        if (existing.status === 'Draft' && form.status === 'Sent') {
          saved = await companyQuotationApi.sendQuotation(companyToken, saved.id);
        }
        addToast(`Quotation ${saved.quotation_number || saved.id} updated`);
      } else {
        saved = await companyQuotationApi.createQuotation(companyToken, {
          customer_id: form.customerId,
          enquiry_id: form.enquiryId || null,
          system_capacity: Number(form.systemCapacity),
          panel_brand: form.panelBrand,
          panel_count: Number(form.panelCount),
          panel_wattage: Number(form.panelWattage),
          inverter_brand: form.inverterBrand,
          inverter_capacity: Number(form.inverterCapacity),
          battery_details: (form.batteryDetails || '').trim(),
          structure_cost: Number(form.structureCost) || 0,
          additional_charges: Number(form.additionalCharges) || 0,
          tax_rate: Number(form.taxRate) || 0,
          discount: Number(form.discount) || 0,
          quotation_date: form.quotationDate || getTodayISO(),
          terms: (form.terms || '').trim(),
        });
        if (form.status === 'Sent') {
          saved = await companyQuotationApi.sendQuotation(companyToken, saved.id);
        }
        addToast(
          form.status === 'Sent'
            ? `Quotation ${saved.quotation_number || saved.id} created & sent to customer`
            : `Quotation ${saved.quotation_number || saved.id} created`
        );
      }
      navigate(`/portal/quotations/${saved.id}`);
    } catch (err) {
      const msg = err?.message || 'Unable to save quotation.';
      setSubmitError(msg);
      addToast(msg, 'error');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <form onSubmit={handleSubmit} className="card" noValidate>
      <div className="card-body">
        <div className="form-grid">
          <SelectInput
            label="Select Customer"
            name="customerId"
            value={form.customerId}
            onChange={handleChange}
            placeholder="Choose customer"
            required
            disabled={Boolean(existing && companyToken)}
            error={errors.customerId}
            options={customers.map((c) => ({
              value: c.id,
              label: `${c.name} (${c.location})`,
            }))}
          />
          <SelectInput
            label="Select Enquiry (Optional)"
            name="enquiryId"
            value={form.enquiryId}
            onChange={handleChange}
            placeholder="Optional — link to enquiry"
            disabled={Boolean(existing && companyToken)}
            options={availableEnquiries.map((e) => ({
              value: e.id,
              label: `${e.id} — ${e.solarRequirement} (${e.systemCapacity} kW)`,
            }))}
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
          <SelectInput
            label="Quotation Status"
            name="status"
            value={form.status}
            onChange={handleChange}
            placeholder={null}
            disabled={Boolean(existing && companyToken && existing.status !== 'Draft')}
            options={
              companyToken
                ? existing && existing.status !== 'Draft'
                  ? [existing.status]
                  : ['Draft', 'Sent']
                : ['Draft', 'Sent', 'Accepted', 'Rejected']
            }
          />

          <SelectInput
            label="Solar Panel Brand"
            name="panelBrand"
            value={form.panelBrand}
            onChange={handleChange}
            placeholder="Select panel brand"
            required
            error={errors.panelBrand}
            options={panelOptions}
          />
          <div className="form-grid" style={{ gap: 12 }}>
            <FormInput
              label="Number of Panels"
              name="panelCount"
              type="number"
              min="1"
              value={form.panelCount}
              onChange={handleChange}
              placeholder="e.g. 10"
              required
              error={errors.panelCount}
            />
            <FormInput
              label="Panel Wattage (W)"
              name="panelWattage"
              type="number"
              min="100"
              value={form.panelWattage}
              onChange={handleChange}
              placeholder="e.g. 540"
              required
              error={errors.panelWattage}
            />
          </div>

          <SelectInput
            label="Inverter Brand"
            name="inverterBrand"
            value={form.inverterBrand}
            onChange={handleChange}
            placeholder="Select inverter brand"
            required
            error={errors.inverterBrand}
            options={inverterOptions}
          />
          <FormInput
            label="Inverter Capacity (kW)"
            name="inverterCapacity"
            type="number"
            min="1"
            step="0.5"
            value={form.inverterCapacity}
            onChange={handleChange}
            placeholder="e.g. 5"
            required
            error={errors.inverterCapacity}
          />

          <FormInput
            label="Battery Details (Optional)"
            name="batteryDetails"
            value={form.batteryDetails}
            onChange={handleChange}
            placeholder="e.g. 5 kWh LiFePO4 Lithium Battery Bank (leave blank for On-Grid)"
            className="form-full"
          />
        </div>

        <hr
          style={{
            border: 'none',
            borderTop: '1px solid var(--border)',
            margin: '24px 0',
          }}
        />

        <div className="form-grid" style={{ marginBottom: 20 }}>
          <FormInput
            label="Structure & Installation Cost (₹)"
            name="structureCost"
            type="number"
            min="0"
            value={form.structureCost}
            onChange={handleChange}
            placeholder="e.g. 275000"
            required
            error={errors.structureCost}
          />
          <FormInput
            label="Additional Charges (₹)"
            name="additionalCharges"
            type="number"
            min="0"
            value={form.additionalCharges}
            onChange={handleChange}
            placeholder="e.g. 15000"
            hint="Net metering, cabling, earthing"
          />
          {companyToken && (
            <FormInput
              label="Tax / GST (%)"
              name="taxRate"
              type="number"
              min="0"
              max="100"
              step="0.1"
              value={form.taxRate}
              onChange={handleChange}
              placeholder="e.g. 13.8"
            />
          )}
          <FormInput
            label="Discount (₹)"
            name="discount"
            type="number"
            min="0"
            value={form.discount}
            onChange={handleChange}
            placeholder="e.g. 8000"
          />
        </div>

        <div className="quotation-summary-box">
          <div className="quotation-summary-row">
            <span>Structure & Installation Cost</span>
            <span>{formatINR(form.structureCost)}</span>
          </div>
          <div className="quotation-summary-row">
            <span>Additional Charges</span>
            <span>+ {formatINR(form.additionalCharges)}</span>
          </div>
          {companyToken && Number(form.taxRate) > 0 && (
            <div className="quotation-summary-row">
              <span>Tax ({form.taxRate}%)</span>
              <span>+ {formatINR(taxAmount)}</span>
            </div>
          )}
          <div className="quotation-summary-row">
            <span>Discount</span>
            <span>- {formatINR(form.discount)}</span>
          </div>
          <div className="quotation-summary-total">
            <span>Total Cost</span>
            <span>{formatINR(totalCost)}</span>
          </div>
        </div>

        {submitError && (
          <div className="form-error" style={{ marginTop: 12 }}>
            {submitError}
          </div>
        )}

        <div className="form-actions">
          <SecondaryButton
            onClick={() => navigate('/portal/quotations')}
            disabled={submitting}
          >
            Cancel
          </SecondaryButton>
          <PrimaryButton type="submit" disabled={submitting}>
            {submitting
              ? 'Saving...'
              : existing
                ? 'Save Quotation Changes'
                : 'Save & Preview Quotation'}
          </PrimaryButton>
        </div>
      </div>
    </form>
  );
}

export function CreateQuotation() {
  const { id } = useParams();
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const { activeCompany, companyToken } = useApp();

  const [customers, setCustomers] = useState([]);
  const [enquiries, setEnquiries] = useState([]);
  const [existingBackend, setExistingBackend] = useState(null);
  const [loading, setLoading] = useState(Boolean(companyToken));
  const [loadError, setLoadError] = useState('');

  useEffect(() => {
    if (!companyToken) return undefined;
    let active = true;
    Promise.all([
      companyCustomerApi.listCustomers(companyToken),
      companyEnquiryApi.listEnquiries(companyToken),
      id ? companyQuotationApi.getQuotation(companyToken, id) : Promise.resolve(null),
    ])
      .then(([custRows, enqRows, quoteData]) => {
        if (!active) return;
        setCustomers(Array.isArray(custRows) ? custRows.map(mapCustomer) : []);
        setEnquiries(Array.isArray(enqRows) ? enqRows.map(mapCompanyEnquiry) : []);
        setExistingBackend(quoteData ? mapQuotation(quoteData) : null);
        setLoadError('');
      })
      .catch((err) => {
        if (!active) return;
        setLoadError(err?.message || 'Unable to load quotation form data.');
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [companyToken, id]);

  const existing = companyToken
    ? existingBackend
    : id
      ? activeCompany.quotations.find((q) => q.id === id)
      : null;

  const formCustomers = companyToken ? customers : activeCompany.customers;
  const formEnquiries = companyToken ? enquiries : activeCompany.enquiries;

  return (
    <div>
      <PageHeader
        title={
          existing
            ? `Edit Quotation (${existing.quotationNumber || existing.id})`
            : 'Create Quotation'
        }
        description="Configure solar equipment specifications and calculate the total proposal cost."
        actions={
          <SecondaryButton onClick={() => navigate('/portal/quotations')}>
            <ArrowLeft size={16} />
            Back to Quotations
          </SecondaryButton>
        }
      />
      {loading ? (
        <div
          className="card"
          style={{ padding: 36, textAlign: 'center', color: 'var(--secondary-text)' }}
        >
          Loading quotation editor...
        </div>
      ) : loadError ? (
        <div className="card" style={{ padding: 28, textAlign: 'center' }}>
          <p className="form-error">{loadError}</p>
        </div>
      ) : (
        <QuotationFormBody
          key={`${companyToken ? 'api' : activeCompany.id}-${id || 'new'}-${existing?.version || 1}`}
          existing={existing}
          customers={formCustomers}
          enquiries={formEnquiries}
          searchParams={searchParams}
        />
      )}
    </div>
  );
}
