import { Link } from 'react-router-dom';
import { Bell, Building2, Menu } from 'lucide-react';
import { useApp } from '../context/useApp';
import { getInitials } from '../utils/formatters';

export function CustomerTopbar({ pageTitle, onMenuClick }) {
  const { customerAccount, customerToken, customerUnreadCount } = useApp();

  if (!customerAccount) return null;
  const { company, customer } = customerAccount;

  const unreadCount = customerToken
    ? customerUnreadCount
    : (company.customerUpdates || []).filter(
        (u) => u.customerId === customer.id && !u.read
      ).length;

  return (
    <header className="topbar no-print">
      <div className="topbar-left">
        <button
          type="button"
          className="topbar-menu-btn"
          onClick={onMenuClick}
          aria-label="Toggle customer navigation menu"
        >
          <Menu size={18} />
        </button>
        <h2 className="topbar-title">{pageTitle}</h2>
      </div>

      <div className="topbar-right">
        <div className="company-switcher" title="Selected Solar Company">
          <Building2 size={15} color="var(--primary-navy)" />
          <span
            style={{
              fontSize: 13,
              fontWeight: 600,
              color: 'var(--primary-navy)',
            }}
          >
            {company.profile.name}
          </span>
        </div>

        <Link
          to="/customer/updates"
          className="topbar-icon-btn"
          aria-label="Updates and notifications"
          title="Updates & Notifications"
        >
          <Bell size={18} />
          {unreadCount > 0 && <span className="notification-dot" />}
        </Link>

        <div className="user-chip">
          <div className="user-avatar">{getInitials(customer.name)}</div>
          <div className="user-meta">
            <span className="user-name">{customer.name}</span>
            <span className="user-role">Customer ({customer.id})</span>
          </div>
        </div>
      </div>
    </header>
  );
}
