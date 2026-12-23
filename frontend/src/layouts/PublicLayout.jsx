import { Link, Outlet } from 'react-router-dom';
import { PublicNavbar } from '../components/PublicNavbar';

export function PublicLayout() {
  return (
    <div className="public-shell">
      <PublicNavbar />
      <main className="public-main">
        <Outlet />
      </main>
      <footer className="public-footer">
        <div className="public-footer-inner">
          <div>
            <strong>SunTrack</strong> — Connecting solar customers with verified solar
            installation companies.
          </div>
          <div className="public-footer-links">
            <Link to="/">Home</Link>
            <Link to="/companies">Explore Companies</Link>
            <Link to="/customer-login">Customer Portal</Link>
            <Link to="/login">Company Login</Link>
            <Link to="/register">Register Your Company</Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
