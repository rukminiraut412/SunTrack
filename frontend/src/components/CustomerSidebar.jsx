import { NavLink, useNavigate } from 'react-router-dom';
import {
  Sun,
  LayoutDashboard,
  MessageSquare,
  CalendarClock,
  FileText,
  FolderKanban,
  Bell,
  Phone,
  LogOut,
  Globe,
  CreditCard,
} from 'lucide-react';
import { useApp } from '../context/useApp';

export function CustomerSidebar({ isOpen, onClose }) {
  const {
    customerAccount,
    customerToken,
    customerUnreadCount,
    logoutCustomer,
  } = useApp();
  const navigate = useNavigate();

  if (!customerAccount) return null;
  const { company, customer } = customerAccount;

  const unreadCount = customerToken
    ? customerUnreadCount
    : (company.customerUpdates || []).filter(
        (u) => u.customerId === customer.id && !u.read
      ).length;

  const navItems = [
    { to: '/customer', label: 'Overview', icon: LayoutDashboard, end: true },
    { to: '/customer/enquiry', label: 'My Enquiry', icon: MessageSquare },
    { to: '/customer/site-visits', label: 'Site Visits', icon: CalendarClock },
    { to: '/customer/quotations', label: 'My Quotations', icon: FileText },
    { to: '/customer/project', label: 'My Project', icon: FolderKanban },
    { to: '/customer/payments', label: 'My Payments', icon: CreditCard },
    {
      to: '/customer/updates',
      label: 'Updates & Notifications',
      icon: Bell,
      badge: unreadCount,
    },
    { to: '/customer/contact', label: 'Contact Company', icon: Phone },
  ];

  const handleLogout = () => {
    logoutCustomer();
    onClose?.();
    navigate('/customer-login');
  };

  return (
    <>
      {isOpen && <div className="sidebar-backdrop" onClick={onClose} />}
      <aside className={`sidebar no-print ${isOpen ? 'open' : ''}`}>
        <div className="sidebar-brand">
          <div className="sidebar-logo-mark">
            <Sun size={20} strokeWidth={2.4} />
          </div>
          <div className="sidebar-brand-text">
            <span className="sidebar-brand-name">SunTrack</span>
            <span className="sidebar-brand-sub">Customer Portal</span>
          </div>
        </div>

        <div className="sidebar-company-box">
          <div className="sidebar-company-label">Your Solar Partner</div>
          <div className="sidebar-company-name" title={company.profile.name}>
            {company.profile.name}
          </div>
        </div>

        <nav className="sidebar-nav" aria-label="Customer Navigation">
          {navItems.map(({ to, label, icon: Icon, end, badge }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              onClick={onClose}
              className={({ isActive }) =>
                `sidebar-link ${isActive ? 'active' : ''}`
              }
            >
              <Icon size={18} />
              <span style={{ flex: 1 }}>{label}</span>
              {badge > 0 && (
                <span
                  style={{
                    backgroundColor: 'var(--secondary-orange)',
                    color: 'var(--primary-navy)',
                    borderRadius: 999,
                    fontSize: 11,
                    fontWeight: 700,
                    padding: '1px 7px',
                  }}
                >
                  {badge}
                </span>
              )}
            </NavLink>
          ))}
        </nav>

        <div className="sidebar-footer">
          <NavLink
            to="/"
            onClick={onClose}
            className="sidebar-link"
            style={{ marginBottom: 4 }}
          >
            <Globe size={18} />
            <span>Public Website</span>
          </NavLink>
          <button
            type="button"
            className="sidebar-link sidebar-logout"
            onClick={handleLogout}
          >
            <LogOut size={18} />
            <span>Sign Out</span>
          </button>
        </div>
      </aside>
    </>
  );
}
