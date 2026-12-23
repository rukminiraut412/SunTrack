import { NavLink, useNavigate } from 'react-router-dom';
import {
  Sun,
  Home,
  Users,
  MessageSquare,
  CalendarClock,
  FileText,
  FolderKanban,
  Briefcase,
  Settings,
  LogOut,
  Globe,
  CreditCard,
} from 'lucide-react';
import { useApp } from '../context/useApp';

const NAV_ITEMS = [
  { to: '/portal', label: 'Home', icon: Home, end: true },
  { to: '/portal/customers', label: 'Customers', icon: Users },
  { to: '/portal/enquiries', label: 'Enquiries', icon: MessageSquare },
  { to: '/portal/site-visits', label: 'Site Visits', icon: CalendarClock },
  { to: '/portal/quotations', label: 'Quotations', icon: FileText },
  { to: '/portal/projects', label: 'Projects', icon: FolderKanban },
  { to: '/portal/payments', label: 'Payments', icon: CreditCard },
  { to: '/portal/employees', label: 'Employees', icon: Briefcase },
  { to: '/portal/settings', label: 'Settings', icon: Settings },
];

export function Sidebar({ isOpen, onClose }) {
  const { activeCompany, logout } = useApp();
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    onClose?.();
    navigate('/login');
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
            <span className="sidebar-brand-sub">Company Admin Portal</span>
          </div>
        </div>

        <div className="sidebar-company-box">
          <div className="sidebar-company-label">Company Workspace</div>
          <div className="sidebar-company-name" title={activeCompany.profile.name}>
            {activeCompany.profile.name}
          </div>
        </div>

        <nav className="sidebar-nav" aria-label="Primary Navigation">
          {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => (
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
              <span>{label}</span>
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
            <span>Logout</span>
          </button>
        </div>
      </aside>
    </>
  );
}
