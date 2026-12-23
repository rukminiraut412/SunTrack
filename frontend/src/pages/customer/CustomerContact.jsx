import { useState } from 'react';
import { Mail, MapPin, Phone, Send } from 'lucide-react';
import { useApp } from '../../context/useApp';
import { customerPortalApi } from '../../utils/apiClient';
import { PageHeader } from '../../components/PageHeader';
import { FormInput } from '../../components/FormInput';
import { PrimaryButton } from '../../components/Button';
import { getInitials } from '../../utils/formatters';

export function CustomerContact() {
  const { customerAccount, customerToken, addToast, sendCustomerMessageToCompany } =
    useApp();

  const [subject, setSubject] = useState('');
  const [message, setMessage] = useState('');
  const [errors, setErrors] = useState({});
  const [sending, setSending] = useState(false);

  if (!customerAccount) return null;
  const { company } = customerAccount;
  const { profile } = company;

  const handleSubmit = async (e) => {
    e.preventDefault();
    const errs = {};
    if (!subject.trim() || subject.trim().length < 2) {
      errs.subject = 'Please enter a subject (min 2 characters).';
    }
    if (!message.trim() || message.trim().length < 2) {
      errs.message = 'Please enter your message (min 2 characters).';
    }
    if (Object.keys(errs).length > 0) {
      setErrors(errs);
      return;
    }
    setErrors({});

    if (!customerToken) {
      sendCustomerMessageToCompany({ subject, message });
      setSubject('');
      setMessage('');
      return;
    }

    setSending(true);
    try {
      await customerPortalApi.sendContactMessage(customerToken, {
        subject: subject.trim(),
        message: message.trim(),
      });
      setSubject('');
      setMessage('');
      addToast(`Message sent to ${profile.name}`);
    } catch (err) {
      const msg = err?.message || 'Unable to send message right now.';
      setErrors({ message: msg });
      addToast(msg, 'error');
    } finally {
      setSending(false);
    }
  };

  return (
    <div>
      <PageHeader
        title="Contact Company"
        description={`Reach out directly to ${profile.name} regarding your solar enquiry, quotation, or installation.`}
      />

      <div className="detail-grid">
        <div className="card">
          <div className="card-header">
            <h2 className="card-title">Company Contact Details</h2>
          </div>
          <div className="card-body">
            <div style={{ display: 'flex', alignItems: 'center', gap: 14, marginBottom: 20 }}>
              <div
                className="company-logo-avatar"
                style={{ width: 56, height: 56, fontSize: 18 }}
              >
                {profile.logo ? (
                  <img src={profile.logo} alt={profile.name} />
                ) : (
                  getInitials(profile.name)
                )}
              </div>
              <div>
                <div style={{ fontSize: 18, fontWeight: 700, color: 'var(--primary-navy)' }}>
                  {profile.name}
                </div>
                <div style={{ fontSize: 13, color: 'var(--secondary-text)' }}>
                  {profile.location}
                </div>
              </div>
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                <Phone size={16} color="var(--primary-navy)" />
                <span>{profile.contact}</span>
              </div>
              <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                <Mail size={16} color="var(--primary-navy)" />
                <span>{profile.email}</span>
              </div>
              <div style={{ display: 'flex', alignItems: 'flex-start', gap: 10 }}>
                <MapPin
                  size={16}
                  color="var(--primary-navy)"
                  style={{ marginTop: 3, flexShrink: 0 }}
                />
                <span>{profile.address}</span>
              </div>
            </div>
          </div>
        </div>

        <form onSubmit={handleSubmit} className="card" noValidate>
          <div className="card-header">
            <h2 className="card-title">Send a Message</h2>
          </div>
          <div className="card-body">
            <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
              <FormInput
                label="Subject"
                name="subject"
                value={subject}
                onChange={(e) => setSubject(e.target.value)}
                placeholder="e.g. Question about net metering timeline"
                required
                error={errors.subject}
              />
              <FormInput
                label="Message"
                name="message"
                value={message}
                onChange={(e) => setMessage(e.target.value)}
                placeholder="Write your message for the solar company team..."
                multiline
                rows={4}
                required
                error={errors.message}
              />
            </div>

            <div className="form-actions">
              <PrimaryButton type="submit" disabled={sending}>
                <Send size={15} />
                {sending ? 'Sending...' : 'Send Message'}
              </PrimaryButton>
            </div>
          </div>
        </form>
      </div>
    </div>
  );
}
