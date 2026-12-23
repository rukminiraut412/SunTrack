import { useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  CreditCard,
  Landmark,
  Loader2,
  ShieldAlert,
  Smartphone,
  XCircle,
} from 'lucide-react';
import { Modal } from './Modal';
import { Button, PrimaryButton, SecondaryButton } from './Button';
import { FormInput } from './FormInput';
import {
  DEMO_ONLINE_METHODS,
  executeDemoOnlinePayment,
} from '../utils/demoPaymentGateway';
import { formatINR } from '../utils/formatters';

const METHOD_ICONS = {
  'Online (UPI)': Smartphone,
  'Online (Card)': CreditCard,
  'Online (Net Banking)': Landmark,
};

export function DemoPaymentModal({
  isOpen,
  onClose,
  payment,
  companyName,
  customerName,
  onPaymentComplete,
  onViewReceipt,
  onSwitchToManual,
}) {
  const remainingAmount = payment
    ? Math.max(0, (Number(payment.amount) || 0) - (Number(payment.paidAmount) || 0))
    : 0;

  const [selectedMethod, setSelectedMethod] = useState('Online (UPI)');
  const [upiHandle, setUpiHandle] = useState('customer@okicici');
  const [cardLast4, setCardLast4] = useState('4242');
  const [bankName, setBankName] = useState('HDFC Bank');
  const [simulateOutcome, setSimulateOutcome] = useState('success');
  const [step, setStep] = useState('checkout'); // 'checkout' | 'processing' | 'success' | 'failure'
  const [result, setResult] = useState(null);

  if (!payment) return null;

  const handleClose = () => {
    setStep('checkout');
    setResult(null);
    onClose();
  };

  const handlePayNow = async (e) => {
    e.preventDefault();
    setStep('processing');
    const gatewayResponse = await executeDemoOnlinePayment({
      paymentId: payment.id,
      amount: remainingAmount,
      method: selectedMethod,
      customerName,
      simulateOutcome,
    });
    const recordedTxn = onPaymentComplete(payment.id, gatewayResponse);
    setResult({ ...gatewayResponse, txnId: recordedTxn?.id });
    setStep(gatewayResponse.success ? 'success' : 'failure');
  };

  return (
    <Modal
      isOpen={isOpen}
      onClose={step === 'processing' ? () => {} : handleClose}
      title="Online Payment Checkout (DEMO)"
    >
      <div className="demo-banner">
        <AlertTriangle size={16} style={{ flexShrink: 0 }} />
        <span>
          <strong>DEMO MODE:</strong> This is a simulated online payment flow. No
          real money is transferred or charged.
        </span>
      </div>

      {step === 'checkout' && (
        <form onSubmit={handlePayNow}>
          <div className="bank-info-box" style={{ marginBottom: 18 }}>
            <div
              style={{
                display: 'flex',
                justifyContent: 'space-between',
                alignItems: 'center',
                gap: 12,
                flexWrap: 'wrap',
              }}
            >
              <div>
                <div style={{ fontSize: 12, color: 'var(--secondary-text)' }}>
                  Paying To: <strong>{companyName}</strong>
                </div>
                <div style={{ fontWeight: 600, marginTop: 2 }}>
                  {payment.id} — {payment.description}
                </div>
              </div>
              <div style={{ textAlign: 'right' }}>
                <div style={{ fontSize: 12, color: 'var(--secondary-text)' }}>
                  Payable Amount
                </div>
                <div
                  style={{
                    fontSize: 22,
                    fontWeight: 700,
                    color: 'var(--primary-navy)',
                  }}
                >
                  {formatINR(remainingAmount)}
                </div>
              </div>
            </div>
          </div>

          <div className="form-label" style={{ marginBottom: 8 }}>
            Select Payment Method
          </div>
          <div className="payment-method-grid">
            {DEMO_ONLINE_METHODS.map((m) => {
              const Icon = METHOD_ICONS[m.id] || CreditCard;
              const isSelected = selectedMethod === m.id;
              return (
                <button
                  key={m.id}
                  type="button"
                  className={`payment-method-card ${isSelected ? 'selected' : ''}`}
                  onClick={() => setSelectedMethod(m.id)}
                >
                  <Icon
                    size={18}
                    color={
                      isSelected ? 'var(--primary-navy)' : 'var(--secondary-text)'
                    }
                  />
                  <span style={{ fontWeight: 600, fontSize: 13 }}>{m.label}</span>
                  <span style={{ fontSize: 11, color: 'var(--secondary-text)' }}>
                    {m.description}
                  </span>
                </button>
              );
            })}
          </div>

          {selectedMethod === 'Online (UPI)' && (
            <FormInput
              label="Demo UPI ID"
              name="upiHandle"
              value={upiHandle}
              onChange={(e) => setUpiHandle(e.target.value)}
              placeholder="name@okicici"
              hint="Simulated UPI handle for demo confirmation"
            />
          )}

          {selectedMethod === 'Online (Card)' && (
            <div className="form-grid">
              <FormInput
                label="Demo Card Number"
                name="cardLast4"
                value={`•••• •••• •••• ${cardLast4}`}
                onChange={(e) =>
                  setCardLast4(e.target.value.replace(/\D/g, '').slice(-4) || '4242')
                }
              />
              <FormInput
                label="Expiry / CVV (Demo)"
                name="cardExpiry"
                value="12/29 • •••"
                readOnly
              />
            </div>
          )}

          {selectedMethod === 'Online (Net Banking)' && (
            <div className="form-group">
              <label htmlFor="demo-bank-select" className="form-label">
                Select Demo Bank
              </label>
              <select
                id="demo-bank-select"
                className="form-control"
                value={bankName}
                onChange={(e) => setBankName(e.target.value)}
              >
                <option value="HDFC Bank">HDFC Bank (Demo)</option>
                <option value="ICICI Bank">ICICI Bank (Demo)</option>
                <option value="State Bank of India">State Bank of India (Demo)</option>
                <option value="Axis Bank">Axis Bank (Demo)</option>
              </select>
            </div>
          )}

          <div
            style={{
              marginTop: 16,
              padding: '10px 12px',
              borderRadius: 'var(--radius-md)',
              border: '1px dashed #CBD5E1',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              gap: 12,
              flexWrap: 'wrap',
              fontSize: 12,
            }}
          >
            <span style={{ color: 'var(--secondary-text)' }}>
              Demo Gateway Simulation Result:
            </span>
            <div style={{ display: 'flex', gap: 12 }}>
              <label style={{ display: 'inline-flex', alignItems: 'center', gap: 5, cursor: 'pointer' }}>
                <input
                  type="radio"
                  name="simOutcome"
                  checked={simulateOutcome === 'success'}
                  onChange={() => setSimulateOutcome('success')}
                />
                <span>Success</span>
              </label>
              <label style={{ display: 'inline-flex', alignItems: 'center', gap: 5, cursor: 'pointer' }}>
                <input
                  type="radio"
                  name="simOutcome"
                  checked={simulateOutcome === 'failure'}
                  onChange={() => setSimulateOutcome('failure')}
                />
                <span>Simulate Failure</span>
              </label>
            </div>
          </div>

          <div className="form-actions">
            <SecondaryButton onClick={handleClose}>Cancel</SecondaryButton>
            <PrimaryButton type="submit">
              Pay {formatINR(remainingAmount)} Now (Demo)
            </PrimaryButton>
          </div>
        </form>
      )}

      {step === 'processing' && (
        <div style={{ padding: '36px 16px', textAlign: 'center' }}>
          <Loader2
            size={36}
            color="var(--primary-navy)"
            style={{ marginBottom: 14 }}
          />
          <div style={{ fontSize: 16, fontWeight: 600, marginBottom: 6 }}>
            Processing Simulated {selectedMethod} Payment...
          </div>
          <p style={{ color: 'var(--secondary-text)', fontSize: 13 }}>
            Please wait while the demo payment gateway confirms your transaction.
          </p>
        </div>
      )}

      {step === 'success' && result && (
        <div style={{ textAlign: 'center', padding: '12px 6px' }}>
          <div
            style={{
              width: 56,
              height: 56,
              borderRadius: '50%',
              backgroundColor: 'var(--success-bg)',
              color: 'var(--success)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              margin: '0 auto 14px',
            }}
          >
            <CheckCircle2 size={30} />
          </div>
          <h3 style={{ fontSize: 19, fontWeight: 700, color: 'var(--primary-navy)', marginBottom: 6 }}>
            Demo Payment Confirmed
          </h3>
          <p style={{ color: 'var(--secondary-text)', marginBottom: 18 }}>
            Simulated payment of <strong>{formatINR(result.amount)}</strong> succeeded.
          </p>
          <div className="bank-info-box" style={{ textAlign: 'left', marginBottom: 20 }}>
            <div className="info-list">
              <div>
                <div className="info-item-label">Demo Transaction Reference</div>
                <div className="info-item-value font-semibold">
                  {result.transactionRef}
                </div>
              </div>
              <div>
                <div className="info-item-label">Payment Method</div>
                <div className="info-item-value">{result.paymentMethod} (DEMO)</div>
              </div>
              <div>
                <div className="info-item-label">Receipt ID</div>
                <div className="info-item-value">{result.txnId || payment.id}</div>
              </div>
              <div>
                <div className="info-item-label">Status</div>
                <div className="info-item-value">Paid (Simulated)</div>
              </div>
            </div>
          </div>
          <div style={{ display: 'flex', justifyContent: 'center', gap: 10, flexWrap: 'wrap' }}>
            <SecondaryButton onClick={handleClose}>Close</SecondaryButton>
            {onViewReceipt && (
              <PrimaryButton
                onClick={() => {
                  handleClose();
                  onViewReceipt(payment.id);
                }}
              >
                View Payment Receipt
              </PrimaryButton>
            )}
          </div>
        </div>
      )}

      {step === 'failure' && result && (
        <div style={{ textAlign: 'center', padding: '12px 6px' }}>
          <div
            style={{
              width: 56,
              height: 56,
              borderRadius: '50%',
              backgroundColor: 'var(--danger-bg)',
              color: 'var(--danger)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              margin: '0 auto 14px',
            }}
          >
            <XCircle size={30} />
          </div>
          <h3 style={{ fontSize: 19, fontWeight: 700, color: 'var(--danger)', marginBottom: 6 }}>
            Demo Payment Failed
          </h3>
          <p style={{ color: 'var(--secondary-text)', marginBottom: 16 }}>
            {result.errorMessage}
          </p>
          <div className="bank-info-box" style={{ textAlign: 'left', marginBottom: 20 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 13 }}>
              <ShieldAlert size={16} color="var(--danger)" />
              <span>
                Demo Reference: <strong>{result.transactionRef}</strong>
              </span>
            </div>
          </div>
          <div style={{ display: 'flex', justifyContent: 'center', gap: 10, flexWrap: 'wrap' }}>
            <SecondaryButton onClick={handleClose}>Cancel</SecondaryButton>
            {onSwitchToManual && (
              <Button
                variant="navy"
                onClick={() => {
                  handleClose();
                  onSwitchToManual(payment);
                }}
              >
                Pay via Manual UPI / Bank
              </Button>
            )}
            <PrimaryButton
              onClick={() => {
                setSimulateOutcome('success');
                setStep('checkout');
              }}
            >
              Retry Demo Payment
            </PrimaryButton>
          </div>
        </div>
      )}
    </Modal>
  );
}
