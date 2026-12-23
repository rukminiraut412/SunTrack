import { useLocation, useNavigate } from 'react-router-dom';
import { CheckCircle2, ArrowRight, Copy, KeyRound } from 'lucide-react';
import { useApp } from '../context/useApp';
import { Button, PrimaryButton, SecondaryButton } from '../components/Button';

export function EnquirySuccess() {
  const location = useLocation();
  const navigate = useNavigate();
  const { addToast, loginCustomerByToken } = useApp();
  const state = location.state || {};

  const accessPath = state.accessToken
    ? `/customer-access/${state.accessToken}`
    : '/customer-login';
  const fullAccessUrl = `${window.location.origin}${accessPath}`;

  const handleCopyLink = () => {
    navigator.clipboard?.writeText(fullAccessUrl);
    addToast('Customer portal access link copied');
  };

  const handleOpenPortal = async () => {
    if (state.accessToken) {
      try {
        await loginCustomerByToken(state.accessToken);
        navigate('/customer');
        return;
      } catch {
        // Fallback to customer login when access token cannot be verified
      }
    }
    navigate('/customer-login');
  };

  if (!state.referenceId) {
    return (
      <div className="public-container" style={{ maxWidth: 680, paddingTop: 48 }}>
        <div className="card" style={{ padding: 36, textAlign: 'center' }}>
          <h1
            style={{
              fontSize: 22,
              fontWeight: 700,
              color: 'var(--primary-navy)',
              marginBottom: 10,
            }}
          >
            No Recent Enquiry Submission Found
          </h1>
          <p
            style={{
              color: 'var(--secondary-text)',
              fontSize: 14,
              lineHeight: 1.6,
              marginBottom: 22,
            }}
          >
            Submit an enquiry with a verified solar company to receive your live
            enquiry reference number and private customer portal link.
          </p>
          <div style={{ display: 'flex', justifyContent: 'center', gap: 12, flexWrap: 'wrap' }}>
            <SecondaryButton onClick={() => navigate('/companies')}>
              Explore Companies
            </SecondaryButton>
            <PrimaryButton onClick={() => navigate('/enquiry')}>
              Submit Enquiry
              <ArrowRight size={16} />
            </PrimaryButton>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="public-container" style={{ maxWidth: 680, paddingTop: 48 }}>
      <div className="card" style={{ padding: 36, textAlign: 'center' }}>
        <div
          style={{
            width: 58,
            height: 58,
            borderRadius: '50%',
            backgroundColor: 'var(--success-bg)',
            color: 'var(--success)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            margin: '0 auto 18px',
          }}
        >
          <CheckCircle2 size={30} />
        </div>

        <h1
          style={{
            fontSize: 22,
            fontWeight: 700,
            color: 'var(--primary-navy)',
            marginBottom: 10,
          }}
        >
          Enquiry Submitted
        </h1>

        <p
          style={{
            color: 'var(--main-text)',
            fontSize: 15,
            lineHeight: 1.6,
            marginBottom: 22,
          }}
        >
          Your enquiry has been submitted successfully. The selected solar company
          will contact you soon.
        </p>

        <div
          style={{
            backgroundColor: 'var(--page-bg)',
            border: '1px solid var(--border)',
            borderRadius: 'var(--radius-md)',
            padding: '16px 20px',
            marginBottom: 20,
            textAlign: 'left',
            display: 'grid',
            gridTemplateColumns: 'repeat(2, minmax(0, 1fr))',
            gap: 12,
          }}
        >
          <div>
            <div className="info-item-label">Enquiry Reference Number</div>
            <div
              className="info-item-value"
              style={{ fontWeight: 700, color: 'var(--primary-navy)' }}
            >
              {state.referenceId}
            </div>
          </div>
          <div>
            <div className="info-item-label">Selected Solar Company</div>
            <div className="info-item-value">
              {state.companyName || 'Registered SunTrack Partner'}
            </div>
          </div>
        </div>

        {state.accessToken && (
          <div
            style={{
              backgroundColor: '#FFFBEB',
              border: '1px solid #FDE68A',
              borderRadius: 'var(--radius-md)',
              padding: '16px 18px',
              marginBottom: 26,
              textAlign: 'left',
            }}
          >
            <div
              style={{
                fontSize: 12,
                fontWeight: 700,
                color: 'var(--primary-navy)',
                marginBottom: 6,
                display: 'flex',
                alignItems: 'center',
                gap: 6,
              }}
            >
              <KeyRound size={14} color="var(--warning)" />
              Your Private Customer Portal Access Link
            </div>
            <p
              style={{
                fontSize: 13,
                color: 'var(--secondary-text)',
                marginBottom: 10,
              }}
            >
              Bookmark this unique link to track your enquiry, site visit schedule,
              quotations, and project progress:
            </p>
            <div
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: 8,
                flexWrap: 'wrap',
              }}
            >
              <code
                style={{
                  flex: 1,
                  minWidth: 200,
                  padding: '8px 10px',
                  backgroundColor: '#FFFFFF',
                  border: '1px solid var(--border)',
                  borderRadius: 'var(--radius-sm)',
                  fontSize: 12,
                  wordBreak: 'break-all',
                }}
              >
                {fullAccessUrl}
              </code>
              <SecondaryButton size="sm" onClick={handleCopyLink}>
                <Copy size={14} />
                Copy Link
              </SecondaryButton>
            </div>
          </div>
        )}

        <div
          style={{
            display: 'flex',
            justifyContent: 'center',
            gap: 12,
            flexWrap: 'wrap',
          }}
        >
          <SecondaryButton onClick={() => navigate('/')}>
            Back to Home
          </SecondaryButton>
          <Button variant="navy" onClick={() => navigate('/companies')}>
            Explore More Companies
          </Button>
          <PrimaryButton onClick={handleOpenPortal}>
            Open My Customer Portal
            <ArrowRight size={16} />
          </PrimaryButton>
        </div>
      </div>
    </div>
  );
}
