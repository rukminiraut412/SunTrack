import { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { useApp } from '../context/useApp';
import { EmptyState } from '../components/EmptyState';
import { PrimaryButton, SecondaryButton } from '../components/Button';

export function CustomerAccess() {
  const { accessToken } = useParams();
  const navigate = useNavigate();
  const { loginCustomerByToken } = useApp();

  const cleanToken = (accessToken || '').trim();
  const [status, setStatus] = useState(() =>
    cleanToken ? 'verifying' : 'error'
  );
  const [errorMessage, setErrorMessage] = useState(() =>
    cleanToken ? '' : 'No customer access token was provided in this link.'
  );

  useEffect(() => {
    if (!cleanToken) return;

    let cancelled = false;
    (async () => {
      try {
        await loginCustomerByToken(cleanToken);
        if (!cancelled) {
          navigate('/customer', { replace: true });
        }
      } catch (err) {
        if (!cancelled) {
          setStatus('error');
          setErrorMessage(
            err?.message ||
              'We could not verify this customer portal access link. Please sign in using your email or mobile number.'
          );
        }
      }
    })();

    return () => {
      cancelled = true;
    };
  }, [cleanToken, loginCustomerByToken, navigate]);

  if (status === 'verifying') {
    return (
      <div className="auth-page">
        <div className="card" style={{ padding: 32, textAlign: 'center' }}>
          Opening your Customer Portal...
        </div>
      </div>
    );
  }

  return (
    <div className="auth-page">
      <div className="card" style={{ maxWidth: 480, width: '100%' }}>
        <EmptyState
          title="Invalid or Expired Customer Access Link"
          description={errorMessage}
          action={
            <div style={{ display: 'flex', gap: 10 }}>
              <SecondaryButton onClick={() => navigate('/')}>
                Public Home
              </SecondaryButton>
              <PrimaryButton onClick={() => navigate('/customer-login')}>
                Customer Login
              </PrimaryButton>
            </div>
          }
        />
      </div>
    </div>
  );
}
