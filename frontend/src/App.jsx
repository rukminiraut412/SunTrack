import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AppProvider } from './context/AppContext';
import { useApp } from './context/useApp';
import { PublicLayout } from './layouts/PublicLayout';
import { AppLayout } from './layouts/AppLayout';
import { CustomerLayout } from './layouts/CustomerLayout';
import { ToastContainer } from './components/Toast';

// Public Portal Pages
import { PublicHome } from './pages/PublicHome';
import { ExploreCompanies } from './pages/ExploreCompanies';
import { CompanyProfile } from './pages/CompanyProfile';
import { PublicEnquiry } from './pages/PublicEnquiry';
import { EnquirySuccess } from './pages/EnquirySuccess';

// Auth & Access Pages
import { Login } from './pages/Login';
import { Register } from './pages/Register';
import { CustomerLogin } from './pages/CustomerLogin';
import { CustomerAccess } from './pages/CustomerAccess';

// Customer Portal Pages
import { CustomerOverview } from './pages/customer/CustomerOverview';
import { CustomerEnquiry } from './pages/customer/CustomerEnquiry';
import { CustomerSiteVisits } from './pages/customer/CustomerSiteVisits';
import { CustomerQuotations } from './pages/customer/CustomerQuotations';
import { CustomerQuotationView } from './pages/customer/CustomerQuotationView';
import { CustomerProject } from './pages/customer/CustomerProject';
import { CustomerPayments } from './pages/customer/CustomerPayments';
import { CustomerUpdates } from './pages/customer/CustomerUpdates';
import { CustomerContact } from './pages/customer/CustomerContact';

// Private Company Management Portal Pages
import { Home } from './pages/Home';
import { Customers } from './pages/Customers';
import { CustomerDetails } from './pages/CustomerDetails';
import { Enquiries } from './pages/Enquiries';
import { EnquiryDetails } from './pages/EnquiryDetails';
import { SiteVisits } from './pages/SiteVisits';
import { Quotations } from './pages/Quotations';
import { CreateQuotation } from './pages/CreateQuotation';
import { QuotationPreview } from './pages/QuotationPreview';
import { Projects } from './pages/Projects';
import { ProjectDetails } from './pages/ProjectDetails';
import { Payments } from './pages/Payments';
import { PaymentReceipt } from './pages/PaymentReceipt';
import { Employees } from './pages/Employees';
import { Settings } from './pages/Settings';

function ProtectedRoute({ children }) {
  const { isAuthenticated, companyAuthLoading } = useApp();
  if (companyAuthLoading) {
    return (
      <div className="auth-page">
        <div className="card" style={{ padding: 28, textAlign: 'center' }}>
          Verifying Company Admin session...
        </div>
      </div>
    );
  }
  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
  }
  return children;
}

function CustomerProtectedRoute({ children }) {
  const { customerAccount, customerAuthLoading } = useApp();
  if (customerAuthLoading) {
    return (
      <div className="auth-page">
        <div className="card" style={{ padding: 28, textAlign: 'center' }}>
          Verifying Customer Portal session...
        </div>
      </div>
    );
  }
  if (!customerAccount) {
    return <Navigate to="/customer-login" replace />;
  }
  return children;
}

function AppRoutes() {
  return (
    <Routes>
      {/* Public Website Interface */}
      <Route element={<PublicLayout />}>
        <Route path="/" element={<PublicHome />} />
        <Route path="/companies" element={<ExploreCompanies />} />
        <Route path="/companies/:companyId" element={<CompanyProfile />} />
        <Route path="/enquiry" element={<PublicEnquiry />} />
        <Route path="/enquiry/:companyId" element={<PublicEnquiry />} />
        <Route path="/enquiry-success" element={<EnquirySuccess />} />
      </Route>

      {/* Company Admin Auth */}
      <Route path="/login" element={<Login />} />
      <Route path="/register" element={<Register />} />

      {/* Customer Access & Auth */}
      <Route path="/customer-login" element={<CustomerLogin />} />
      <Route path="/customer-access/:accessToken" element={<CustomerAccess />} />

      {/* Private Customer Portal */}
      <Route
        path="/customer"
        element={
          <CustomerProtectedRoute>
            <CustomerLayout />
          </CustomerProtectedRoute>
        }
      >
        <Route index element={<CustomerOverview />} />
        <Route path="enquiry" element={<CustomerEnquiry />} />
        <Route path="site-visits" element={<CustomerSiteVisits />} />
        <Route path="quotations" element={<CustomerQuotations />} />
        <Route path="quotations/:id" element={<CustomerQuotationView />} />
        <Route path="project" element={<CustomerProject />} />
        <Route path="payments" element={<CustomerPayments />} />
        <Route
          path="payments/:id/receipt"
          element={<PaymentReceipt mode="customer" />}
        />
        <Route path="updates" element={<CustomerUpdates />} />
        <Route path="contact" element={<CustomerContact />} />
      </Route>

      {/* Private Company Management Portal */}
      <Route
        path="/portal"
        element={
          <ProtectedRoute>
            <AppLayout />
          </ProtectedRoute>
        }
      >
        <Route index element={<Home />} />
        <Route path="customers" element={<Customers />} />
        <Route path="customers/:id" element={<CustomerDetails />} />
        <Route path="enquiries" element={<Enquiries />} />
        <Route path="enquiries/:id" element={<EnquiryDetails />} />
        <Route path="site-visits" element={<SiteVisits />} />
        <Route path="quotations" element={<Quotations />} />
        <Route path="quotations/new" element={<CreateQuotation />} />
        <Route path="quotations/:id" element={<QuotationPreview />} />
        <Route path="quotations/:id/edit" element={<CreateQuotation />} />
        <Route path="projects" element={<Projects />} />
        <Route path="projects/:id" element={<ProjectDetails />} />
        <Route path="payments" element={<Payments />} />
        <Route
          path="payments/:id/receipt"
          element={<PaymentReceipt mode="company" />}
        />
        <Route path="employees" element={<Employees />} />
        <Route path="settings" element={<Settings />} />
      </Route>

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

export default function App() {
  return (
    <AppProvider>
      <BrowserRouter>
        <AppRoutes />
        <ToastContainer />
      </BrowserRouter>
    </AppProvider>
  );
}
