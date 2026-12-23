import { useState } from 'react';
import { Link, NavLink, useLocation, useNavigate } from 'react-router-dom';
import { Sun, Menu, X } from 'lucide-react';
import { useApp } from '../context/useApp';
import { Button } from './Button';

export function PublicNavbar() {
  const { isAuthenticated, customerAccount } = useApp();
  const [mobileOpen, setMobileOpen] = useState(false);
  const navigate = useNavigate();
  const location = useLocation();

  const handleAboutClick = (e) => {
    e.preventDefault();
    setMobileOpen(false);
    if (location.pathname !== '/') {
      navigate('/#about');
      setTimeout(() => {
        document.getElementById('about')?.scrollIntoView({ behavior: 'smooth' });
      }, 80);
    } else {
      document.getElementById('about')?.scrollIntoView({ behavior: 'smooth' });
    }
  };

  return (
    <header className="public-navbar">
      <div className="public-navbar-inner">
        <Link to="/" className="public-brand" onClick={() => setMobileOpen(false)}>
          <div className="sidebar-logo-mark">
            <Sun size={20} strokeWidth={2.4} />
          </div>
          <div>
            <div
              style={{
                fontSize: 18,
                fontWeight: 700,
                color: 'var(--primary-navy)',
                lineHeight: 1.15,
              }}
            >
              SunTrack
            </div>
            <div style={{ fontSize: 11, color: 'var(--secondary-text)' }}>
              Solar Discovery & Management
            </div>
          </div>
        </Link>

        <nav className="public-nav-links" aria-label="Public Navigation">
          <NavLink
            to="/"
            end
            className={({ isActive }) =>
              `public-nav-link ${isActive ? 'active' : ''}`
            }
          >
            Home
          </NavLink>
          <NavLink
            to="/companies"
            className={({ isActive }) =>
              `public-nav-link ${isActive ? 'active' : ''}`
            }
          >
            Explore Companies
          </NavLink>
          <a href="/#about" className="public-nav-link" onClick={handleAboutClick}>
            About Us
          </a>
        </nav>

        <div className="public-nav-actions">
          <Button
            variant="secondary"
            size="sm"
            onClick={() => navigate(customerAccount ? '/customer' : '/customer-login')}
          >
            Customer Portal
          </Button>
          {isAuthenticated ? (
            <Button variant="navy" size="sm" onClick={() => navigate('/portal')}>
              Company Portal
            </Button>
          ) : (
            <Button variant="secondary" size="sm" onClick={() => navigate('/login')}>
              Company Login
            </Button>
          )}
          <Button variant="primary" size="sm" onClick={() => navigate('/register')}>
            Register Your Company
          </Button>
        </div>

        <button
          type="button"
          className="public-mobile-toggle"
          onClick={() => setMobileOpen((prev) => !prev)}
          aria-label="Toggle public menu"
        >
          {mobileOpen ? <X size={18} /> : <Menu size={18} />}
        </button>
      </div>

      <div className={`public-mobile-drawer ${mobileOpen ? 'open' : ''}`}>
        <NavLink
          to="/"
          end
          className="public-nav-link"
          onClick={() => setMobileOpen(false)}
        >
          Home
        </NavLink>
        <NavLink
          to="/companies"
          className="public-nav-link"
          onClick={() => setMobileOpen(false)}
        >
          Explore Companies
        </NavLink>
        <a href="/#about" className="public-nav-link" onClick={handleAboutClick}>
          About Us
        </a>
        <div style={{ display: 'flex', flexDirection: 'column', gap: 8, paddingTop: 6 }}>
          <Button
            variant="secondary"
            onClick={() => {
              setMobileOpen(false);
              navigate(customerAccount ? '/customer' : '/customer-login');
            }}
          >
            Customer Portal
          </Button>
          {isAuthenticated ? (
            <Button
              variant="navy"
              onClick={() => {
                setMobileOpen(false);
                navigate('/portal');
              }}
            >
              Company Portal
            </Button>
          ) : (
            <Button
              variant="secondary"
              onClick={() => {
                setMobileOpen(false);
                navigate('/login');
              }}
            >
              Company Login
            </Button>
          )}
          <Button
            variant="primary"
            onClick={() => {
              setMobileOpen(false);
              navigate('/register');
            }}
          >
            Register Your Company
          </Button>
        </div>
      </div>
    </header>
  );
}
