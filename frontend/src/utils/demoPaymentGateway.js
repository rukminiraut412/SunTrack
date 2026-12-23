/**
 * Isolated Demo Online Payment Gateway Service.
 * Simulates an online checkout flow (UPI / Card / Net Banking) for frontend demo purposes.
 * Kept separate from UI and AppContext so a real gateway (e.g. Razorpay) can replace it later.
 */

export const DEMO_ONLINE_METHODS = [
  {
    id: 'Online (UPI)',
    label: 'UPI',
    description: 'Google Pay, PhonePe, Paytm, BHIM UPI',
  },
  {
    id: 'Online (Card)',
    label: 'Debit / Credit Card',
    description: 'Visa, Mastercard, RuPay',
  },
  {
    id: 'Online (Net Banking)',
    label: 'Net Banking',
    description: 'HDFC, ICICI, SBI, Axis & more',
  },
];

export function executeDemoOnlinePayment({
  paymentId,
  amount,
  method,
  customerName,
  simulateOutcome = 'success',
}) {
  return new Promise((resolve) => {
    setTimeout(() => {
      const randomSuffix = Math.random().toString(36).slice(2, 8).toUpperCase();
      const timestamp = new Date().toISOString();

      if (simulateOutcome === 'failure') {
        resolve({
          success: false,
          isDemo: true,
          paymentId,
          amount: Number(amount) || 0,
          paymentMethod: method,
          transactionRef: `DEMO-FAIL-${randomSuffix}`,
          timestamp,
          errorMessage:
            'Simulated payment declined by demo bank gateway. No money was charged.',
        });
        return;
      }

      resolve({
        success: true,
        isDemo: true,
        paymentId,
        amount: Number(amount) || 0,
        paymentMethod: method,
        customerName,
        transactionRef: `DEMO-RZP-${Date.now().toString().slice(-6)}${randomSuffix}`,
        timestamp,
      });
    }, 1200);
  });
}
