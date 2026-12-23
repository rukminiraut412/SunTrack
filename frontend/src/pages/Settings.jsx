import { useEffect, useState } from 'react';
import { RefreshCw, RotateCcw } from 'lucide-react';
import { useApp } from '../context/useApp';
import { DEFAULT_PAYMENT_SETTINGS } from '../data/sampleData';
import {
  companySettingsApi,
  mapCompanySettingsProfile,
  mapPaymentSettings,
} from '../utils/apiClient';
import { PageHeader } from '../components/PageHeader';
import { PrimaryButton, SecondaryButton } from '../components/Button';
import { FormInput } from '../components/FormInput';
import { SelectInput } from '../components/SelectInput';

function SettingsForms({
  initialCompanyProfile,
  initialPaymentSettings,
  initialUserProfile,
  initialRazorpaySettings,
  companyToken,
  syncCompanyWorkspace,
  updateCompanyProfile,
  updateCompanyPaymentSettings,
  updateUserProfile,
  addToast,
}) {
  const [companyForm, setCompanyForm] = useState(initialCompanyProfile);
  const [logoFile, setLogoFile] = useState(null);
  const [companyErrors, setCompanyErrors] = useState({});
  const [savingCompany, setSavingCompany] = useState(false);

  const [paymentForm, setPaymentForm] = useState(
    initialPaymentSettings || DEFAULT_PAYMENT_SETTINGS
  );
  const [paymentErrors, setPaymentErrors] = useState({});
  const [savingPayment, setSavingPayment] = useState(false);

  const [razorpayStatus, setRazorpayStatus] = useState(initialRazorpaySettings);
  const [razorpayForm, setRazorpayForm] = useState({
    razorpay_enabled: Boolean(initialRazorpaySettings?.razorpay_enabled),
    razorpay_mode: initialRazorpaySettings?.razorpay_mode || 'test',
    test_key_id: initialRazorpaySettings?.test_key_id || '',
    test_key_secret: '',
    test_webhook_secret: '',
    live_key_id: initialRazorpaySettings?.live_key_id || '',
    live_key_secret: '',
    live_webhook_secret: '',
    clear_test_key_secret: false,
    clear_test_webhook_secret: false,
    clear_live_key_secret: false,
    clear_live_webhook_secret: false,
  });
  const [razorpayError, setRazorpayError] = useState('');
  const [savingRazorpay, setSavingRazorpay] = useState(false);

  const [userForm, setUserForm] = useState(initialUserProfile);
  const [userErrors, setUserErrors] = useState({});
  const [savingUser, setSavingUser] = useState(false);

  const [passwordForm, setPasswordForm] = useState({
    currentPassword: '',
    newPassword: '',
    confirmPassword: '',
  });
  const [passwordErrors, setPasswordErrors] = useState({});
  const [passwordApiError, setPasswordApiError] = useState('');
  const [savingPassword, setSavingPassword] = useState(false);

  const handleLogoUpload = (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    if (companyToken) {
      setLogoFile(file);
    }
    const reader = new FileReader();
    reader.onload = () => {
      if (typeof reader.result === 'string') {
        setCompanyForm((prev) => ({ ...prev, logo: reader.result }));
      }
    };
    reader.readAsDataURL(file);
  };

  const handleCompanySubmit = async (e) => {
    e.preventDefault();
    const errs = {};
    if (!companyForm.name.trim()) errs.name = 'Company name is required.';
    if (!companyForm.email.trim() || !/^\S+@\S+\.\S+$/.test(companyForm.email)) {
      errs.email = 'Enter a valid email address.';
    }
    if (!companyForm.contact.trim() || companyForm.contact.replace(/\D/g, '').length < 10) {
      errs.contact = 'Enter a valid 10-digit contact number.';
    }
    if (!companyForm.address.trim() || companyForm.address.trim().length < 5) {
      errs.address = 'Address is required (min 5 characters).';
    }
    if (Object.keys(errs).length > 0) {
      setCompanyErrors(errs);
      return;
    }
    setCompanyErrors({});

    if (!companyToken) {
      updateCompanyProfile({
        ...companyForm,
        name: companyForm.name.trim(),
        email: companyForm.email.trim(),
        contact: companyForm.contact.trim(),
        address: companyForm.address.trim(),
      });
      return;
    }

    setSavingCompany(true);
    try {
      let updatedRaw = await companySettingsApi.updateProfile(companyToken, {
        name: companyForm.name.trim(),
        email: companyForm.email.trim(),
        contact: companyForm.contact.trim(),
        address: companyForm.address.trim(),
        location: (companyForm.location || '').trim() || undefined,
        short_description: (companyForm.shortDescription || '').trim(),
      });
      if (logoFile) {
        updatedRaw = await companySettingsApi.uploadLogo(companyToken, logoFile);
        setLogoFile(null);
      }
      const mapped = mapCompanySettingsProfile(updatedRaw);
      setCompanyForm((prev) => ({ ...prev, ...mapped }));
      syncCompanyWorkspace(updatedRaw);
      addToast('Company profile saved');
    } catch (err) {
      addToast(err?.message || 'Unable to save company profile.', 'error');
    } finally {
      setSavingCompany(false);
    }
  };

  const handlePaymentSettingsSubmit = async (e) => {
    e.preventDefault();
    const errs = {};
    if (!paymentForm.upiId?.trim()) errs.upiId = 'UPI ID is required.';
    if (!paymentForm.accountHolderName?.trim()) {
      errs.accountHolderName = 'Account holder name is required.';
    }
    if (!paymentForm.bankName?.trim()) errs.bankName = 'Bank name is required.';
    if (!paymentForm.accountNumber?.trim()) {
      errs.accountNumber = 'Account number is required.';
    }
    if (!paymentForm.ifscCode?.trim()) errs.ifscCode = 'IFSC code is required.';
    if (Object.keys(errs).length > 0) {
      setPaymentErrors(errs);
      return;
    }
    setPaymentErrors({});

    if (!companyToken) {
      updateCompanyPaymentSettings({
        upiId: paymentForm.upiId.trim(),
        accountHolderName: paymentForm.accountHolderName.trim(),
        bankName: paymentForm.bankName.trim(),
        accountNumber: paymentForm.accountNumber.trim(),
        ifscCode: paymentForm.ifscCode.trim().toUpperCase(),
        instructions: (paymentForm.instructions || '').trim(),
      });
      return;
    }

    setSavingPayment(true);
    try {
      const updated = await companySettingsApi.updatePaymentSettings(companyToken, {
        upi_id: paymentForm.upiId.trim(),
        account_holder_name: paymentForm.accountHolderName.trim(),
        bank_name: paymentForm.bankName.trim(),
        account_number: paymentForm.accountNumber.trim(),
        ifsc_code: paymentForm.ifscCode.trim().toUpperCase(),
        instructions: (paymentForm.instructions || '').trim(),
      });
      setPaymentForm(mapPaymentSettings(updated));
      addToast('Bank & UPI payment settings updated');
    } catch (err) {
      addToast(err?.message || 'Unable to save payment settings.', 'error');
    } finally {
      setSavingPayment(false);
    }
  };

  const handleRazorpaySubmit = async (e) => {
    e.preventDefault();
    if (!companyToken) return;
    setRazorpayError('');
    setSavingRazorpay(true);
    try {
      const payload = {
        razorpay_enabled: razorpayForm.razorpay_enabled,
        razorpay_mode: razorpayForm.razorpay_mode,
        test_key_id: razorpayForm.test_key_id.trim() || undefined,
        live_key_id: razorpayForm.live_key_id.trim() || undefined,
      };
      if (razorpayForm.clear_test_key_secret) {
        payload.test_key_secret = '';
      } else if (razorpayForm.test_key_secret.trim()) {
        payload.test_key_secret = razorpayForm.test_key_secret.trim();
      }
      if (razorpayForm.clear_test_webhook_secret) {
        payload.test_webhook_secret = '';
      } else if (razorpayForm.test_webhook_secret.trim()) {
        payload.test_webhook_secret = razorpayForm.test_webhook_secret.trim();
      }
      if (razorpayForm.clear_live_key_secret) {
        payload.live_key_secret = '';
      } else if (razorpayForm.live_key_secret.trim()) {
        payload.live_key_secret = razorpayForm.live_key_secret.trim();
      }
      if (razorpayForm.clear_live_webhook_secret) {
        payload.live_webhook_secret = '';
      } else if (razorpayForm.live_webhook_secret.trim()) {
        payload.live_webhook_secret = razorpayForm.live_webhook_secret.trim();
      }
      const updated = await companySettingsApi.updateRazorpaySettings(
        companyToken,
        payload
      );
      setRazorpayStatus(updated);
      setRazorpayForm((prev) => ({
        ...prev,
        razorpay_enabled: updated.razorpay_enabled,
        razorpay_mode: updated.razorpay_mode,
        test_key_id: updated.test_key_id || '',
        live_key_id: updated.live_key_id || '',
        test_key_secret: '',
        test_webhook_secret: '',
        live_key_secret: '',
        live_webhook_secret: '',
        clear_test_key_secret: false,
        clear_test_webhook_secret: false,
        clear_live_key_secret: false,
        clear_live_webhook_secret: false,
      }));
      addToast('Razorpay gateway settings saved');
    } catch (err) {
      const msg = err?.message || 'Unable to save Razorpay configuration.';
      setRazorpayError(msg);
      addToast(msg, 'error');
    } finally {
      setSavingRazorpay(false);
    }
  };

  const handleUserSubmit = async (e) => {
    e.preventDefault();
    const errs = {};
    if (!userForm.name.trim()) errs.name = 'User name is required.';
    if (!userForm.email.trim() || !/^\S+@\S+\.\S+$/.test(userForm.email)) {
      errs.email = 'Enter a valid email address.';
    }
    if (!userForm.contact.trim() || userForm.contact.replace(/\D/g, '').length < 10) {
      errs.contact = 'Enter a valid 10-digit contact number.';
    }
    if (!userForm.role.trim()) errs.role = 'Role is required.';
    if (Object.keys(errs).length > 0) {
      setUserErrors(errs);
      return;
    }
    setUserErrors({});

    if (!companyToken) {
      updateUserProfile({
        name: userForm.name.trim(),
        email: userForm.email.trim(),
        contact: userForm.contact.trim(),
        role: userForm.role.trim(),
      });
      return;
    }

    setSavingUser(true);
    try {
      const updatedUser = await companySettingsApi.updateUserProfile(companyToken, {
        name: userForm.name.trim(),
        email: userForm.email.trim(),
        contact: userForm.contact.trim(),
        role: userForm.role.trim(),
      });
      setUserForm((prev) => ({ ...prev, ...updatedUser }));
      syncCompanyWorkspace({ id: companyForm.id, name: companyForm.name }, updatedUser);
      addToast('User profile updated');
    } catch (err) {
      addToast(err?.message || 'Unable to update user profile.', 'error');
    } finally {
      setSavingUser(false);
    }
  };

  const handlePasswordSubmit = async (e) => {
    e.preventDefault();
    const errs = {};
    if (!passwordForm.currentPassword) {
      errs.currentPassword = 'Enter your current password.';
    }
    if (!passwordForm.newPassword || passwordForm.newPassword.length < 6) {
      errs.newPassword = 'New password must be at least 6 characters.';
    }
    if (passwordForm.confirmPassword !== passwordForm.newPassword) {
      errs.confirmPassword = 'Passwords do not match.';
    }
    if (Object.keys(errs).length > 0) {
      setPasswordErrors(errs);
      return;
    }
    setPasswordErrors({});
    setPasswordApiError('');

    if (!companyToken) {
      setPasswordForm({
        currentPassword: '',
        newPassword: '',
        confirmPassword: '',
      });
      addToast('Password updated successfully');
      return;
    }

    setSavingPassword(true);
    try {
      await companySettingsApi.changePassword(companyToken, {
        current_password: passwordForm.currentPassword,
        new_password: passwordForm.newPassword,
        confirm_password: passwordForm.confirmPassword,
      });
      setPasswordForm({
        currentPassword: '',
        newPassword: '',
        confirmPassword: '',
      });
      addToast('Password updated successfully');
    } catch (err) {
      const msg = err?.message || 'Unable to update password.';
      setPasswordApiError(msg);
      addToast(msg, 'error');
    } finally {
      setSavingPassword(false);
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 22 }}>
      <form onSubmit={handleCompanySubmit} className="card" noValidate>
        <div className="card-header">
          <h2 className="card-title">Company Profile</h2>
        </div>
        <div className="card-body">
          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: 16,
              marginBottom: 20,
              flexWrap: 'wrap',
            }}
          >
            {companyForm.logo ? (
              <img
                src={companyForm.logo}
                alt="Company logo"
                style={{
                  width: 64,
                  height: 64,
                  objectFit: 'contain',
                  borderRadius: 8,
                  border: '1px solid var(--border)',
                  padding: 4,
                }}
              />
            ) : (
              <div
                style={{
                  width: 64,
                  height: 64,
                  borderRadius: 8,
                  border: '1px dashed #CBD5E1',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  color: 'var(--secondary-text)',
                  fontSize: 12,
                }}
              >
                No Logo
              </div>
            )}
            <div>
              <label
                htmlFor="company-logo-upload"
                className="form-label"
                style={{ display: 'block', marginBottom: 6 }}
              >
                Company Logo
              </label>
              <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                <input
                  id="company-logo-upload"
                  type="file"
                  accept="image/*"
                  onChange={handleLogoUpload}
                />
                {companyForm.logo && !companyToken && (
                  <SecondaryButton
                    size="sm"
                    onClick={() =>
                      setCompanyForm((prev) => ({ ...prev, logo: '' }))
                    }
                  >
                    Remove
                  </SecondaryButton>
                )}
              </div>
            </div>
          </div>

          <div className="form-grid">
            <FormInput
              label="Company Name"
              name="name"
              value={companyForm.name}
              onChange={(e) =>
                setCompanyForm((p) => ({ ...p, name: e.target.value }))
              }
              required
              error={companyErrors.name}
            />
            <FormInput
              label="Company Email"
              name="email"
              type="email"
              value={companyForm.email}
              onChange={(e) =>
                setCompanyForm((p) => ({ ...p, email: e.target.value }))
              }
              required
              error={companyErrors.email}
            />
            <FormInput
              label="Contact Number"
              name="contact"
              value={companyForm.contact}
              onChange={(e) =>
                setCompanyForm((p) => ({ ...p, contact: e.target.value }))
              }
              required
              error={companyErrors.contact}
            />
            <FormInput
              label="Office Address"
              name="address"
              value={companyForm.address}
              onChange={(e) =>
                setCompanyForm((p) => ({ ...p, address: e.target.value }))
              }
              required
              error={companyErrors.address}
            />
            <FormInput
              label="City / Service Location"
              name="location"
              value={companyForm.location || ''}
              onChange={(e) =>
                setCompanyForm((p) => ({ ...p, location: e.target.value }))
              }
              placeholder="e.g. Pune"
            />
            <FormInput
              label="Public Directory Summary"
              name="shortDescription"
              value={companyForm.shortDescription || ''}
              onChange={(e) =>
                setCompanyForm((p) => ({ ...p, shortDescription: e.target.value }))
              }
              placeholder="Short description shown on Explore Companies"
            />
          </div>

          <div className="form-actions">
            <PrimaryButton type="submit" disabled={savingCompany}>
              {savingCompany ? 'Saving...' : 'Save Changes'}
            </PrimaryButton>
          </div>
        </div>
      </form>

      <form onSubmit={handlePaymentSettingsSubmit} className="card" noValidate>
        <div className="card-header">
          <h2 className="card-title">Payment & Bank Details</h2>
        </div>
        <div className="card-body">
          <div className="form-grid">
            <FormInput
              label="UPI ID"
              name="upiId"
              value={paymentForm.upiId || ''}
              onChange={(e) =>
                setPaymentForm((p) => ({ ...p, upiId: e.target.value }))
              }
              placeholder="e.g. company@okicici"
              required
              error={paymentErrors.upiId}
            />
            <FormInput
              label="Account Holder Name"
              name="accountHolderName"
              value={paymentForm.accountHolderName || ''}
              onChange={(e) =>
                setPaymentForm((p) => ({
                  ...p,
                  accountHolderName: e.target.value,
                }))
              }
              required
              error={paymentErrors.accountHolderName}
            />
            <FormInput
              label="Bank Name & Branch"
              name="bankName"
              value={paymentForm.bankName || ''}
              onChange={(e) =>
                setPaymentForm((p) => ({ ...p, bankName: e.target.value }))
              }
              required
              error={paymentErrors.bankName}
            />
            <FormInput
              label="Account Number"
              name="accountNumber"
              value={paymentForm.accountNumber || ''}
              onChange={(e) =>
                setPaymentForm((p) => ({
                  ...p,
                  accountNumber: e.target.value,
                }))
              }
              required
              error={paymentErrors.accountNumber}
            />
            <FormInput
              label="IFSC Code"
              name="ifscCode"
              value={paymentForm.ifscCode || ''}
              onChange={(e) =>
                setPaymentForm((p) => ({ ...p, ifscCode: e.target.value }))
              }
              required
              error={paymentErrors.ifscCode}
            />
            <FormInput
              label="Default Payment Instructions"
              name="instructions"
              value={paymentForm.instructions || ''}
              onChange={(e) =>
                setPaymentForm((p) => ({ ...p, instructions: e.target.value }))
              }
              placeholder="Instructions shown to customers during manual payment"
              multiline
              className="form-full"
            />
          </div>
          <div className="form-actions">
            <PrimaryButton type="submit" disabled={savingPayment}>
              {savingPayment ? 'Saving...' : 'Save Payment Details'}
            </PrimaryButton>
          </div>
        </div>
      </form>

      {companyToken && (
        <form onSubmit={handleRazorpaySubmit} className="card" noValidate>
          <div className="card-header">
            <h2 className="card-title">Online Payment Gateway (Razorpay)</h2>
          </div>
          <div className="card-body">
            <p
              style={{
                fontSize: 13,
                color: 'var(--secondary-text)',
                marginBottom: 14,
              }}
            >
              Configure your solar company&apos;s own Razorpay merchant keys. API secrets are encrypted at rest and never returned to the browser. When disabled or unconfigured, customers use Manual UPI / Bank Transfer / Cash payment proof submission.
            </p>

            <div className="form-grid" style={{ marginBottom: 14 }}>
              <div className="form-group">
                <label className="form-label" htmlFor="rzp-enabled-toggle">
                  Enable Online Razorpay Checkout
                </label>
                <label
                  htmlFor="rzp-enabled-toggle"
                  style={{
                    display: 'inline-flex',
                    alignItems: 'center',
                    gap: 8,
                    fontSize: 14,
                    cursor: 'pointer',
                  }}
                >
                  <input
                    id="rzp-enabled-toggle"
                    type="checkbox"
                    checked={razorpayForm.razorpay_enabled}
                    onChange={(e) =>
                      setRazorpayForm((p) => ({
                        ...p,
                        razorpay_enabled: e.target.checked,
                      }))
                    }
                  />
                  <span>
                    {razorpayStatus?.active_mode_configured
                      ? `Configured (${razorpayForm.razorpay_mode} mode)`
                      : 'Currently using Manual Payments only'}
                  </span>
                </label>
              </div>
              <SelectInput
                label="Active Mode"
                name="razorpay_mode"
                value={razorpayForm.razorpay_mode}
                onChange={(e) =>
                  setRazorpayForm((p) => ({ ...p, razorpay_mode: e.target.value }))
                }
                placeholder={null}
                options={['test', 'live']}
              />
              <FormInput
                label="Test Key ID"
                name="test_key_id"
                value={razorpayForm.test_key_id}
                onChange={(e) =>
                  setRazorpayForm((p) => ({ ...p, test_key_id: e.target.value }))
                }
                placeholder="rzp_test_..."
              />
              <div>
                <FormInput
                  label={
                    razorpayStatus?.has_test_key_secret
                      ? 'Test Key Secret (Saved — leave blank to keep)'
                      : 'Test Key Secret'
                  }
                  name="test_key_secret"
                  type="password"
                  value={razorpayForm.test_key_secret}
                  onChange={(e) =>
                    setRazorpayForm((p) => ({
                      ...p,
                      test_key_secret: e.target.value,
                      clear_test_key_secret: false,
                    }))
                  }
                  placeholder="Enter Razorpay test key secret"
                />
                {razorpayStatus?.has_test_key_secret && (
                  <label style={{ display: 'inline-flex', alignItems: 'center', gap: 6, fontSize: 12, marginTop: 4, color: 'var(--secondary-text)', cursor: 'pointer' }}>
                    <input
                      type="checkbox"
                      checked={razorpayForm.clear_test_key_secret}
                      onChange={(e) =>
                        setRazorpayForm((p) => ({
                          ...p,
                          clear_test_key_secret: e.target.checked,
                          test_key_secret: e.target.checked ? '' : p.test_key_secret,
                        }))
                      }
                    />
                    <span>Clear saved test key secret</span>
                  </label>
                )}
              </div>
              <div>
                <FormInput
                  label={
                    razorpayStatus?.has_test_webhook_secret
                      ? 'Test Webhook Secret (Saved — leave blank to keep)'
                      : 'Test Webhook Secret'
                  }
                  name="test_webhook_secret"
                  type="password"
                  value={razorpayForm.test_webhook_secret}
                  onChange={(e) =>
                    setRazorpayForm((p) => ({
                      ...p,
                      test_webhook_secret: e.target.value,
                      clear_test_webhook_secret: false,
                    }))
                  }
                  placeholder="Enter Razorpay test webhook secret"
                />
                {razorpayStatus?.has_test_webhook_secret && (
                  <label style={{ display: 'inline-flex', alignItems: 'center', gap: 6, fontSize: 12, marginTop: 4, color: 'var(--secondary-text)', cursor: 'pointer' }}>
                    <input
                      type="checkbox"
                      checked={razorpayForm.clear_test_webhook_secret}
                      onChange={(e) =>
                        setRazorpayForm((p) => ({
                          ...p,
                          clear_test_webhook_secret: e.target.checked,
                          test_webhook_secret: e.target.checked ? '' : p.test_webhook_secret,
                        }))
                      }
                    />
                    <span>Clear saved test webhook secret</span>
                  </label>
                )}
              </div>
              <FormInput
                label="Live Key ID (Optional)"
                name="live_key_id"
                value={razorpayForm.live_key_id}
                onChange={(e) =>
                  setRazorpayForm((p) => ({ ...p, live_key_id: e.target.value }))
                }
                placeholder="rzp_live_..."
              />
              <div>
                <FormInput
                  label={
                    razorpayStatus?.has_live_key_secret
                      ? 'Live Key Secret (Saved — leave blank to keep)'
                      : 'Live Key Secret (Optional)'
                  }
                  name="live_key_secret"
                  type="password"
                  value={razorpayForm.live_key_secret}
                  onChange={(e) =>
                    setRazorpayForm((p) => ({
                      ...p,
                      live_key_secret: e.target.value,
                      clear_live_key_secret: false,
                    }))
                  }
                  placeholder="Enter Razorpay live key secret"
                />
                {razorpayStatus?.has_live_key_secret && (
                  <label style={{ display: 'inline-flex', alignItems: 'center', gap: 6, fontSize: 12, marginTop: 4, color: 'var(--secondary-text)', cursor: 'pointer' }}>
                    <input
                      type="checkbox"
                      checked={razorpayForm.clear_live_key_secret}
                      onChange={(e) =>
                        setRazorpayForm((p) => ({
                          ...p,
                          clear_live_key_secret: e.target.checked,
                          live_key_secret: e.target.checked ? '' : p.live_key_secret,
                        }))
                      }
                    />
                    <span>Clear saved live key secret</span>
                  </label>
                )}
              </div>
              <div>
                <FormInput
                  label={
                    razorpayStatus?.has_live_webhook_secret
                      ? 'Live Webhook Secret (Saved — leave blank to keep)'
                      : 'Live Webhook Secret (Optional)'
                  }
                  name="live_webhook_secret"
                  type="password"
                  value={razorpayForm.live_webhook_secret}
                  onChange={(e) =>
                    setRazorpayForm((p) => ({
                      ...p,
                      live_webhook_secret: e.target.value,
                      clear_live_webhook_secret: false,
                    }))
                  }
                  placeholder="Enter Razorpay live webhook secret"
                />
                {razorpayStatus?.has_live_webhook_secret && (
                  <label style={{ display: 'inline-flex', alignItems: 'center', gap: 6, fontSize: 12, marginTop: 4, color: 'var(--secondary-text)', cursor: 'pointer' }}>
                    <input
                      type="checkbox"
                      checked={razorpayForm.clear_live_webhook_secret}
                      onChange={(e) =>
                        setRazorpayForm((p) => ({
                          ...p,
                          clear_live_webhook_secret: e.target.checked,
                          live_webhook_secret: e.target.checked ? '' : p.live_webhook_secret,
                        }))
                      }
                    />
                    <span>Clear saved live webhook secret</span>
                  </label>
                )}
              </div>
            </div>

            {razorpayError && (
              <div className="form-error" style={{ marginBottom: 10 }}>
                {razorpayError}
              </div>
            )}

            <div className="form-actions">
              <PrimaryButton type="submit" disabled={savingRazorpay}>
                {savingRazorpay ? 'Saving...' : 'Save Razorpay Settings'}
              </PrimaryButton>
            </div>
          </div>
        </form>
      )}

      <form onSubmit={handleUserSubmit} className="card" noValidate>
        <div className="card-header">
          <h2 className="card-title">User Profile</h2>
        </div>
        <div className="card-body">
          <div className="form-grid">
            <FormInput
              label="User Name"
              name="userName"
              value={userForm.name}
              onChange={(e) =>
                setUserForm((p) => ({ ...p, name: e.target.value }))
              }
              required
              error={userErrors.name}
            />
            <FormInput
              label="Email"
              name="userEmail"
              type="email"
              value={userForm.email}
              onChange={(e) =>
                setUserForm((p) => ({ ...p, email: e.target.value }))
              }
              required
              error={userErrors.email}
            />
            <FormInput
              label="Contact"
              name="userContact"
              value={userForm.contact}
              onChange={(e) =>
                setUserForm((p) => ({ ...p, contact: e.target.value }))
              }
              required
              error={userErrors.contact}
            />
            <FormInput
              label="Role"
              name="userRole"
              value={userForm.role}
              onChange={(e) =>
                setUserForm((p) => ({ ...p, role: e.target.value }))
              }
              required
              error={userErrors.role}
            />
          </div>
          <div className="form-actions">
            <PrimaryButton type="submit" disabled={savingUser}>
              {savingUser ? 'Saving...' : 'Save Profile'}
            </PrimaryButton>
          </div>
        </div>
      </form>

      <form onSubmit={handlePasswordSubmit} className="card" noValidate>
        <div className="card-header">
          <h2 className="card-title">Change Password</h2>
        </div>
        <div className="card-body">
          <div className="form-grid-3">
            <FormInput
              label="Current Password"
              name="currentPassword"
              type="password"
              value={passwordForm.currentPassword}
              onChange={(e) =>
                setPasswordForm((p) => ({
                  ...p,
                  currentPassword: e.target.value,
                }))
              }
              required
              error={passwordErrors.currentPassword}
            />
            <FormInput
              label="New Password"
              name="newPassword"
              type="password"
              value={passwordForm.newPassword}
              onChange={(e) =>
                setPasswordForm((p) => ({
                  ...p,
                  newPassword: e.target.value,
                }))
              }
              required
              error={passwordErrors.newPassword}
            />
            <FormInput
              label="Confirm New Password"
              name="confirmPassword"
              type="password"
              value={passwordForm.confirmPassword}
              onChange={(e) =>
                setPasswordForm((p) => ({
                  ...p,
                  confirmPassword: e.target.value,
                }))
              }
              required
              error={passwordErrors.confirmPassword}
            />
          </div>
          {passwordApiError && (
            <div className="form-error" style={{ marginTop: 10 }}>
              {passwordApiError}
            </div>
          )}
          <div className="form-actions">
            <PrimaryButton type="submit" disabled={savingPassword}>
              {savingPassword ? 'Updating...' : 'Update Password'}
            </PrimaryButton>
          </div>
        </div>
      </form>
    </div>
  );
}

export function Settings() {
  const {
    activeCompany,
    companyToken,
    syncCompanyWorkspace,
    updateCompanyProfile,
    updateCompanyPaymentSettings,
    updateUserProfile,
    addToast,
    resetDemoData,
  } = useApp();

  const [bundle, setBundle] = useState(null);
  const [razorpaySettings, setRazorpaySettings] = useState(null);
  const [loading, setLoading] = useState(Boolean(companyToken));
  const [loadError, setLoadError] = useState('');

  const reload = async () => {
    if (!companyToken) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setLoadError('');
    try {
      const [overview, rzp] = await Promise.all([
        companySettingsApi.getAllSettings(companyToken),
        companySettingsApi.getRazorpaySettings(companyToken).catch(() => null),
      ]);
      setBundle(overview);
      setRazorpaySettings(rzp);
    } catch (err) {
      setLoadError(err?.message || 'Unable to load settings.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (!companyToken) return undefined;
    let active = true;
    Promise.all([
      companySettingsApi.getAllSettings(companyToken),
      companySettingsApi.getRazorpaySettings(companyToken).catch(() => null),
    ])
      .then(([overview, rzp]) => {
        if (!active) return;
        setBundle(overview);
        setRazorpaySettings(rzp);
        setLoadError('');
      })
      .catch((err) => {
        if (!active) return;
        setLoadError(err?.message || 'Unable to load settings.');
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [companyToken]);

  const initialProfile = companyToken
    ? mapCompanySettingsProfile(bundle?.profile) || activeCompany.profile
    : activeCompany.profile;
  const initialPayment = companyToken
    ? mapPaymentSettings(bundle?.payment_settings) || DEFAULT_PAYMENT_SETTINGS
    : activeCompany.paymentSettings;
  const initialUser = companyToken
    ? bundle?.user || activeCompany.user
    : activeCompany.user;

  return (
    <div>
      <PageHeader
        title="Settings"
        description="Manage company profile details, bank/UPI details, online gateway credentials, and account security."
        actions={
          companyToken ? (
            <SecondaryButton onClick={reload} disabled={loading}>
              <RefreshCw size={15} />
              Refresh
            </SecondaryButton>
          ) : (
            <SecondaryButton onClick={resetDemoData}>
              <RotateCcw size={15} />
              Reset Demo Data
            </SecondaryButton>
          )
        }
      />

      {loading ? (
        <div
          className="card"
          style={{ padding: 36, textAlign: 'center', color: 'var(--secondary-text)' }}
        >
          Loading settings...
        </div>
      ) : loadError ? (
        <div className="card" style={{ padding: 28, textAlign: 'center' }}>
          <p className="form-error" style={{ marginBottom: 14 }}>
            {loadError}
          </p>
          <SecondaryButton onClick={reload}>
            <RefreshCw size={15} />
            Retry
          </SecondaryButton>
        </div>
      ) : (
        <SettingsForms
          key={
            companyToken
              ? `${bundle?.profile?.id || 'api'}-${bundle?.profile?.updated_at || ''}`
              : activeCompany.id
          }
          initialCompanyProfile={initialProfile}
          initialPaymentSettings={initialPayment}
          initialUserProfile={initialUser}
          initialRazorpaySettings={razorpaySettings}
          companyToken={companyToken}
          syncCompanyWorkspace={syncCompanyWorkspace}
          updateCompanyProfile={updateCompanyProfile}
          updateCompanyPaymentSettings={updateCompanyPaymentSettings}
          updateUserProfile={updateUserProfile}
          addToast={addToast}
        />
      )}
    </div>
  );
}
