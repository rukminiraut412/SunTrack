import { Inbox } from 'lucide-react';

export function EmptyState({
  title = 'No records found',
  description = 'Try adjusting your search or add a new record to get started.',
  icon: Icon = Inbox,
  action,
}) {
  return (
    <div className="empty-state">
      <div className="empty-state-icon">
        <Icon size={22} />
      </div>
      <div className="empty-state-title">{title}</div>
      <div className="empty-state-desc">{description}</div>
      {action && <div style={{ marginTop: 8 }}>{action}</div>}
    </div>
  );
}
