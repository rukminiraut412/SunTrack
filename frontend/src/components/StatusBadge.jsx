const STATUS_VARIANT_MAP = {
  New: 'info',
  Contacted: 'warning',
  Converted: 'success',
  Rejected: 'danger',
  Draft: 'neutral',
  Sent: 'info',
  Accepted: 'success',
  Pending: 'warning',
  Scheduled: 'info',
  Rescheduled: 'warning',
  Cancelled: 'danger',
  'In Progress': 'info',
  Completed: 'success',
  Active: 'success',
  'On Leave': 'warning',
  Inactive: 'neutral',
  Paid: 'success',
  Approved: 'success',
  'Partially Paid': 'warning',
  'Verification Pending': 'info',
  Overdue: 'danger',
  Failed: 'danger',
  Unpaid: 'neutral',
};

export function StatusBadge({ status }) {
  const variant = STATUS_VARIANT_MAP[status] || 'neutral';
  return <span className={`status-badge ${variant}`}>{status}</span>;
}
