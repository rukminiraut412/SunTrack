import { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, MapPin, X } from 'lucide-react';
import { useApp } from '../context/useApp';
import { mapPublicCompany, publicApi } from '../utils/apiClient';
import { PageHeader } from '../components/PageHeader';
import { PrimaryButton, SecondaryButton } from '../components/Button';
import { EmptyState } from '../components/EmptyState';
import { FormInput } from '../components/FormInput';
import { SelectInput } from '../components/SelectInput';
import { getInitials } from '../utils/formatters';

const REQUIREMENT_OPTIONS = ['Residential', 'Commercial', 'Industrial'];

export function PublicEnquiry() {
  const { companyId } = useParams();
  const navigate = useNavigate();
  const { addToast } = useApp();

  const [companies, setCompanies] = useState([]);
  const [selectedCompanyId, setSelectedCompanyId] = useState(() => companyId || '');
  const [loadingCompany, setLoadingCompany] = useState(true);
  const [loadError, setLoadError] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState('');

  useEffect(() => {
    let active = true;

    const request = companyId
      ? publicApi.getCompany(companyId).then((data) => {
          if (!active) return;
          const mapped = mapPublicCompany(data);
          setCompanies(mapped ? [mapped] : []);
          setSelectedCompanyId(companyId);
          setLoadError('');
        })
      : publicApi.getCompanies().then((rows) => {
          if (!active) return;
          const mapped = Array.isArray(rows) ? rows.map(mapPublicCompany) : [];
          setCompanies(mapped);
          setSelectedCompanyId((prev) =>
            prev && mapped.some((c) => c.id === prev) ? prev : mapped[0]?.id || ''
          );
          setLoadError('');
        });

    request
      .catch((err) => {
        if (!active) return;
        setCompanies([]);
        setLoadError(
          err?.message ||
            (companyId
              ? 'Selected solar company was not found or is inactive.'
              : 'Unable to load solar companies.')
        );
      })
      .finally(() => {
        if (active) setLoadingCompany(false);
      });

    return () => {
      active = false;
    };
  }, [companyId]);

  const selectedCompany = companies.find(
    (c) => c.id === (companyId || selectedCompanyId)
  );

  const [form, setForm] = useState({
    customerName: '',
    customerContact: '',
    customerEmail: '',
    siteAddress: '',
    siteLocation: '',
    solarRequirement: 'Residential',
    systemCapacity: '',
    monthlyBill: '',
    photos: [],
    notes: '',
  });
  const [errors, setErrors] = useState({});

  useEffect(() => {
    return () => {
      form.photos.forEach((item) => {
        if (item?.previewUrl) {
          URL.revokeObjectURL(item.previewUrl);
        }
      });
    };
    // Only revoke remaining object URLs on unmount
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleChange = (e) => {
    const { name, value } = e.target;
    setForm((prev) => ({ ...prev, [name]: value }));
  };

  const handlePhotoUpload = (e) => {
    const files = Array.from(e.target.files || []);
    if (files.length === 0) return;

    const allowedTypes = new Set(['image/jpeg', 'image/png', 'image/webp']);
    const validItems = [];
    for (const file of files) {
      if (!allowedTypes.has(file.type)) {
        addToast('Only JPG, PNG, and WEBP site images are supported.', 'error');
        continue;
      }
      if (file.size > 10 * 1024 * 1024) {
        addToast(`${file.name} exceeds the 10 MB upload limit.`, 'error');
        continue;
      }
      validItems.push({
        file,
        previewUrl: URL.createObjectURL(file),
        name: file.name,
      });
    }

    if (validItems.length > 0) {
      setForm((prev) => {
        const combined = [...prev.photos, ...validItems];
        if (combined.length > 5) {
          addToast('Maximum 5 site photos can be attached per enquiry.', 'warning');
          combined.slice(5).forEach((extra) => {
            if (extra?.previewUrl) URL.revokeObjectURL(extra.previewUrl);
          });
        }
        return {
          ...prev,
          photos: combined.slice(0, 5),
        };
      });
    }
    e.target.value = '';
  };

  const removePhoto = (index) => {
    setForm((prev) => {
      const target = prev.photos[index];
      if (target?.previewUrl) {
        URL.revokeObjectURL(target.previewUrl);
      }
      return {
        ...prev,
        photos: prev.photos.filter((_, idx) => idx !== index),
      };
    });
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    const targetId = companyId || selectedCompanyId;
    const nextErrors = {};

    if (!targetId) nextErrors.companyId = 'Please select a solar company.';
    if (!form.customerName.trim() || form.customerName.trim().length < 2) {
      nextErrors.customerName = 'Customer name is required (min 2 characters).';
    }
    if (
      !form.customerContact.trim() ||
      form.customerContact.replace(/\D/g, '').length < 10
    ) {
      nextErrors.customerContact = 'Enter a valid 10-digit mobile number.';
    }
    if (
      !form.customerEmail.trim() ||
      !/^\S+@\S+\.\S+$/.test(form.customerEmail)
    ) {
      nextErrors.customerEmail = 'Enter a valid email address.';
    }
    if (!form.siteAddress.trim() || form.siteAddress.trim().length < 5) {
      nextErrors.siteAddress = 'Installation address is required (min 5 characters).';
    }
    if (!form.siteLocation.trim() || form.siteLocation.trim().length < 2) {
      nextErrors.siteLocation = 'City is required.';
    }
    if (!form.solarRequirement) {
      nextErrors.solarRequirement = 'Select solar requirement.';
    }
    if (!form.systemCapacity || Number(form.systemCapacity) <= 0) {
      nextErrors.systemCapacity = 'Enter required system capacity in kW.';
    }

    if (Object.keys(nextErrors).length > 0) {
      setErrors(nextErrors);
      return;
    }

    setErrors({});
    setSubmitError('');
    setSubmitting(true);

    try {
      const payload = new FormData();
      payload.append('company_id', targetId);
      payload.append('customer_name', form.customerName.trim());
      payload.append('customer_contact', form.customerContact.trim());
      payload.append('customer_email', form.customerEmail.trim());
      payload.append('site_location', form.siteLocation.trim());
      payload.append('site_address', form.siteAddress.trim());
      payload.append('solar_requirement', form.solarRequirement);
      payload.append('system_capacity', String(Number(form.systemCapacity)));
      if (form.monthlyBill !== '' && form.monthlyBill !== null) {
        payload.append('monthly_bill', String(Number(form.monthlyBill)));
      }
      payload.append('notes', form.notes.trim());
      form.photos.forEach((item) => {
        if (item?.file) {
          payload.append('photos', item.file);
        }
      });

      const res = await publicApi.submitEnquiry(payload);
      addToast('Enquiry submitted successfully');
      navigate('/enquiry-success', {
        state: {
          referenceId: res.reference_id,
          companyName: res.company_name,
          companyId: res.company_id,
          customerId: res.customer_id,
          accessToken: res.access_token,
        },
      });
    } catch (err) {
      const msg = err?.message || 'Unable to submit your enquiry. Please try again.';
      setSubmitError(msg);
      addToast(msg, 'error');
    } finally {
      setSubmitting(false);
    }
  };

  if (loadingCompany) {
    return (
      <div className="public-container" style={{ maxWidth: 880 }}>
        <PageHeader
          title="Request Solar Installation"
          description="Submit your rooftop details directly to your selected solar company. No account needed."
        />
        <div className="card" style={{ padding: 36, textAlign: 'center', color: 'var(--secondary-text)' }}>
          Loading solar company details...
        </div>
      </div>
    );
  }

  if (loadError || companies.length === 0) {
    return (
      <div className="public-container" style={{ maxWidth: 880 }}>
        <div className="card">
          <EmptyState
            title="Solar company unavailable"
            description={
              loadError ||
              'No active solar companies are currently available to receive enquiries.'
            }
            action={
              <SecondaryButton onClick={() => navigate('/companies')}>
                <ArrowLeft size={16} />
                Explore Solar Companies
              </SecondaryButton>
            }
          />
        </div>
      </div>
    );
  }

  return (
    <div className="public-container" style={{ maxWidth: 880 }}>
      <PageHeader
        title="Request Solar Installation"
        description="Submit your rooftop details directly to your selected solar company. No account needed."
        actions={
          <SecondaryButton onClick={() => navigate('/companies')}>
            <ArrowLeft size={16} />
            Explore Companies
          </SecondaryButton>
        }
      />

      {selectedCompany && (
        <div className="selected-company-banner">
          <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
            <div
              className="company-logo-avatar"
              style={{ width: 42, height: 42, fontSize: 14 }}
            >
              {selectedCompany.profile.logo ? (
                <img
                  src={selectedCompany.profile.logo}
                  alt={selectedCompany.profile.name}
                />
              ) : (
                getInitials(selectedCompany.profile.name)
              )}
            </div>
            <div>
              <div style={{ fontSize: 12, color: 'var(--warning)', fontWeight: 600 }}>
                Sending Enquiry To
              </div>
              <div style={{ fontWeight: 700, color: 'var(--primary-navy)' }}>
                {selectedCompany.profile.name}
              </div>
              <div
                style={{
                  fontSize: 12,
                  color: 'var(--secondary-text)',
                  display: 'flex',
                  alignItems: 'center',
                  gap: 4,
                }}
              >
                <MapPin size={12} />
                {selectedCompany.profile.location}
              </div>
            </div>
          </div>

          {companyId && (
            <Link to="/companies" className="auth-link" style={{ fontSize: 13 }}>
              Change Company
            </Link>
          )}
        </div>
      )}

      <form onSubmit={handleSubmit} className="card" noValidate>
        <div className="card-body">
          <div className="form-grid">
            {!companyId && (
              <SelectInput
                label="Select Solar Company"
                name="selectedCompanyId"
                value={selectedCompanyId}
                onChange={(e) => setSelectedCompanyId(e.target.value)}
                required
                error={errors.companyId}
                className="form-full"
                options={companies.map((c) => ({
                  value: c.id,
                  label: `${c.profile.name} — ${c.profile.location}`,
                }))}
              />
            )}

            <FormInput
              label="Customer Name"
              name="customerName"
              value={form.customerName}
              onChange={handleChange}
              placeholder="e.g. Rohan Deshmukh"
              required
              error={errors.customerName}
            />
            <FormInput
              label="Mobile Number"
              name="customerContact"
              value={form.customerContact}
              onChange={handleChange}
              placeholder="+91 98230 55441"
              required
              error={errors.customerContact}
            />
            <FormInput
              label="Email"
              name="customerEmail"
              type="email"
              value={form.customerEmail}
              onChange={handleChange}
              placeholder="you@example.com"
              required
              error={errors.customerEmail}
            />
            <FormInput
              label="City"
              name="siteLocation"
              value={form.siteLocation}
              onChange={handleChange}
              placeholder="e.g. Pune"
              required
              error={errors.siteLocation}
            />
            <FormInput
              label="Installation Address"
              name="siteAddress"
              value={form.siteAddress}
              onChange={handleChange}
              placeholder="House/Building name, street, landmark, pincode"
              required
              error={errors.siteAddress}
              className="form-full"
            />
            <SelectInput
              label="Solar Requirement"
              name="solarRequirement"
              value={form.solarRequirement}
              onChange={handleChange}
              placeholder={null}
              required
              error={errors.solarRequirement}
              options={REQUIREMENT_OPTIONS}
            />
            <FormInput
              label="Required System Capacity (kW)"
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
              label="Monthly Electricity Bill (₹)"
              name="monthlyBill"
              type="number"
              min="0"
              value={form.monthlyBill}
              onChange={handleChange}
              placeholder="e.g. 4500"
              hint="Optional — helps estimate system sizing"
            />

            <div className="form-group form-full">
              <label htmlFor="public-site-photos" className="form-label">
                Upload Site Photos
              </label>
              <input
                id="public-site-photos"
                type="file"
                accept="image/jpeg,image/png,image/webp"
                multiple
                className="form-control"
                onChange={handlePhotoUpload}
              />
              <span className="form-hint">
                Optional: upload up to 5 JPG, PNG, or WEBP photos of your terrace or roof area.
              </span>
              {form.photos.length > 0 && (
                <div className="photo-preview-grid">
                  {form.photos.map((item, idx) => (
                    <div key={idx} className="photo-preview-item">
                      <img src={item.previewUrl} alt={`Site preview ${idx + 1}`} />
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
              label="Additional Message"
              name="notes"
              value={form.notes}
              onChange={handleChange}
              placeholder="Roof type, preferred call timing, subsidy questions..."
              multiline
              className="form-full"
            />
          </div>

          {submitError && (
            <div
              className="form-error"
              role="alert"
              style={{ marginTop: 14, display: 'block' }}
            >
              {submitError}
            </div>
          )}

          <div className="form-actions">
            <SecondaryButton
              type="button"
              disabled={submitting}
              onClick={() => navigate('/companies')}
            >
              Cancel
            </SecondaryButton>
            <PrimaryButton type="submit" disabled={submitting}>
              {submitting ? 'Submitting Enquiry...' : 'Submit Enquiry'}
            </PrimaryButton>
          </div>
        </div>
      </form>
    </div>
  );
}
