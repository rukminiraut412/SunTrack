import { useState } from 'react';
import { Outlet, useLocation } from 'react-router-dom';
import { Sidebar } from '../components/Sidebar';
import { Topbar } from '../components/Topbar';

function getPageTitle(pathname) {
  if (pathname === '/portal' || pathname === '/portal/') return 'Home';
  if (pathname.startsWith('/portal/customers/')) return 'Customer Details';
  if (pathname === '/portal/customers') return 'Customers';
  if (pathname.startsWith('/portal/enquiries/')) return 'Enquiry Details';
  if (pathname === '/portal/enquiries') return 'Enquiries';
  if (pathname === '/portal/site-visits') return 'Site Visits';
  if (pathname === '/portal/quotations/new') return 'Create Quotation';
  if (pathname.endsWith('/edit') && pathname.startsWith('/portal/quotations/')) {
    return 'Edit Quotation';
  }
  if (pathname.startsWith('/portal/quotations/')) return 'Quotation Preview';
  if (pathname === '/portal/quotations') return 'Quotations';
  if (pathname.startsWith('/portal/projects/')) return 'Project Details';
  if (pathname === '/portal/projects') return 'Projects';
  if (pathname.startsWith('/portal/payments/') && pathname.endsWith('/receipt')) {
    return 'Payment Receipt';
  }
  if (pathname === '/portal/payments') return 'Payments';
  if (pathname === '/portal/employees') return 'Employees';
  if (pathname === '/portal/settings') return 'Settings';
  return 'SunTrack Portal';
}

export function AppLayout() {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const { pathname } = useLocation();
  const pageTitle = getPageTitle(pathname);

  return (
    <div className="app-shell">
      <Sidebar isOpen={sidebarOpen} onClose={() => setSidebarOpen(false)} />
      <div className="main-area">
        <Topbar
          pageTitle={pageTitle}
          onMenuClick={() => setSidebarOpen((prev) => !prev)}
        />
        <main className="page-content">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
