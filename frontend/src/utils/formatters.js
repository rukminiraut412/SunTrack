export function formatINR(amount) {
  const num = Number(amount) || 0;
  return new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    maximumFractionDigits: 0,
  }).format(num);
}

export function formatDate(dateStr) {
  if (!dateStr) return '—';
  const date = new Date(dateStr);
  if (Number.isNaN(date.getTime())) return dateStr;
  return date.toLocaleDateString('en-IN', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
  });
}

export function formatDateTime(dateStr) {
  if (!dateStr) return '—';
  const date = new Date(dateStr);
  if (Number.isNaN(date.getTime())) return dateStr;
  return date.toLocaleString('en-IN', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

export function getInitials(name) {
  if (!name) return 'U';
  const parts = name.trim().split(/\s+/);
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
}

export function getTodayISO() {
  const d = new Date();
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return `${y}-${m}-${day}`;
}

export function isDatePastDue(dateStr) {
  if (!dateStr) return false;
  return dateStr < getTodayISO();
}

export function isDateApproaching(dateStr, days = 5) {
  if (!dateStr) return false;
  const today = new Date(getTodayISO());
  const due = new Date(dateStr);
  if (Number.isNaN(due.getTime())) return false;
  const diffDays = Math.ceil((due - today) / (1000 * 60 * 60 * 24));
  return diffDays >= 0 && diffDays <= days;
}

export function generateNextId(items, prefix) {
  const maxNum = items.reduce((max, item) => {
    const match = String(item.id || '').match(/(\d+)$/);
    if (!match) return max;
    const n = parseInt(match[1], 10);
    return n > max ? n : max;
  }, 100);
  return `${prefix}-${maxNum + 1}`;
}

export function generateAccessToken(companyId, customerId) {
  const compSlug = String(companyId || 'st')
    .replace(/^comp-/, '')
    .slice(0, 8);
  const custSlug = String(customerId || 'c').toLowerCase();
  const rand = Math.random().toString(36).slice(2, 7);
  return `st-${compSlug}-${custSlug}-${rand}`;
}

export function calculateQuotationTotal({
  structureCost,
  additionalCharges,
  discount,
}) {
  const base = Number(structureCost) || 0;
  const extra = Number(additionalCharges) || 0;
  const disc = Number(discount) || 0;
  return Math.max(0, base + extra - disc);
}

export function getEffectivePaymentStatus(payment) {
  if (!payment) return 'Pending';
  if (
    payment.status === 'Pending' &&
    payment.dueDate &&
    isDatePastDue(payment.dueDate)
  ) {
    return 'Overdue';
  }
  return payment.status;
}
