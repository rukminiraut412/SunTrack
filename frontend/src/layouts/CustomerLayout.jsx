import { useState } from 'react';
import { Outlet, useLocation } from 'react-router-dom';
import { CustomerSidebar } from '../components/CustomerSidebar';
import { CustomerTopbar } from '../components/CustomerTopbar';

function getCustomerPageTitle(pathname) {
  if (pathname === '/customer' || pathname === '/customer/') return 'Overview';
  if (pathname === '/customer/enquiry') return 'My Enquiry';
  if (pathname === '/customer/site-visits') return 'Site Visits';
  if (pathname.startsWith('/customer/quotations/')) return 'Quotation Details';
  if (pathname === '/customer/quotations') return 'My Quotations';
  if (pathname === '/customer/project') return 'My Project';
  if (pathname.startsWith('/customer/payments/') && pathname.endsWith('/receipt')) {
    return 'Payment Receipt';
  }
  if (pathname === '/customer/payments') return 'My Payments';
  if (pathname === '/customer/updates') return 'Updates & Notifications';
  if (pathname === '/customer/contact') return 'Contact Company';
  return 'Customer Portal';
}

export function CustomerLayout() {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const { pathname } = useLocation();
  const pageTitle = getCustomerPageTitle(pathname);

  return (
    <div className="app-shell">
      <CustomerSidebar
        isOpen={sidebarOpen}
        onClose={() => setSidebarOpen(false)}
      />
      <div className="main-area">
        <CustomerTopbar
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
