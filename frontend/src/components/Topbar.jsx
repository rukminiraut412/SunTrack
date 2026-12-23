import { useCallback, useEffect, useRef, useState } from 'react';
import { Bell, Building2, Menu } from 'lucide-react';
import { useApp } from '../context/useApp';
import { companyNotificationApi, mapNotification } from '../utils/apiClient';
import { formatDateTime, getInitials } from '../utils/formatters';

export function Topbar({ pageTitle, onMenuClick }) {
  const {
    companies,
    activeCompany,
    companyToken,
    companyUnreadCount,
    setCompanyUnreadCount,
    refreshCompanyUnreadCount,
    switchCompany,
    markNotificationsRead,
  } = useApp();
  const [notifOpen, setNotifOpen] = useState(false);
  const [backendNotifs, setBackendNotifs] = useState([]);
  const [notifLoading, setNotifLoading] = useState(false);
  const notifRef = useRef(null);

  const unreadCount = companyToken
    ? companyUnreadCount
    : activeCompany.notifications.filter((n) => n.unread).length;

  const loadBackendNotifications = useCallback(async () => {
    if (!companyToken) return;
    setNotifLoading(true);
    try {
      const rows = await companyNotificationApi.listNotifications(companyToken);
      const mapped = Array.isArray(rows) ? rows.map(mapNotification) : [];
      setBackendNotifs(mapped);
      setCompanyUnreadCount(mapped.filter((n) => !n.read).length);
    } catch {
      // Non-blocking dropdown error
    } finally {
      setNotifLoading(false);
    }
  }, [companyToken, setCompanyUnreadCount]);

  useEffect(() => {
    const handleClickOutside = (e) => {
      if (notifRef.current && !notifRef.current.contains(e.target)) {
        setNotifOpen(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const handleToggleNotif = () => {
    const nextOpen = !notifOpen;
    setNotifOpen(nextOpen);
    if (nextOpen && companyToken) {
      loadBackendNotifications();
    }
  };

  const handleMarkAllRead = async () => {
    if (!companyToken) {
      markNotificationsRead();
      return;
    }
    try {
      await companyNotificationApi.markAllRead(companyToken);
      setBackendNotifs((prev) => prev.map((n) => ({ ...n, read: true })));
      setCompanyUnreadCount(0);
    } catch {
      // Ignore transient error
    }
  };

  const handleMarkSingleRead = async (notif) => {
    if (!companyToken || notif.read) return;
    try {
      await companyNotificationApi.markRead(companyToken, notif.id);
      setBackendNotifs((prev) =>
        prev.map((n) => (n.id === notif.id ? { ...n, read: true } : n))
      );
      await refreshCompanyUnreadCount();
    } catch {
      // Ignore transient error
    }
  };

  const displayedNotifs = companyToken
    ? backendNotifs
    : activeCompany.notifications.map((n) => ({
        id: n.id,
        title: n.title,
        message: '',
        timeLabel: n.time,
        read: !n.unread,
      }));

  return (
    <header className="topbar no-print">
      <div className="topbar-left">
        <button
          type="button"
          className="topbar-menu-btn"
          onClick={onMenuClick}
          aria-label="Toggle navigation menu"
        >
          <Menu size={18} />
        </button>
        <h2 className="topbar-title">{pageTitle}</h2>
      </div>

      <div className="topbar-right">
        {companyToken ? (
          <div className="company-switcher" title={activeCompany.profile.name}>
            <Building2 size={15} color="var(--primary-navy)" />
            <span className="company-switcher-label">Company:</span>
            <span className="font-semibold" style={{ fontSize: 13, color: 'var(--primary-navy)' }}>
              {activeCompany.profile.name}
            </span>
          </div>
        ) : (
          <div className="company-switcher" title="Switch demo solar company">
            <Building2 size={15} color="var(--primary-navy)" />
            <span className="company-switcher-label">Company:</span>
            <select
              aria-label="Active company workspace"
              className="company-switcher-select"
              value={activeCompany.id}
              onChange={(e) => switchCompany(e.target.value)}
            >
              {companies.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.profile.name}
                </option>
              ))}
            </select>
          </div>
        )}

        <div className="notification-wrapper" ref={notifRef}>
          <button
            type="button"
            className="topbar-icon-btn"
            aria-label="Notifications"
            onClick={handleToggleNotif}
          >
            <Bell size={18} />
            {unreadCount > 0 && <span className="notification-dot" />}
          </button>

          {notifOpen && (
            <div className="notification-dropdown">
              <div className="notification-header">
                <span>Notifications ({unreadCount} unread)</span>
                {unreadCount > 0 && (
                  <button
                    type="button"
                    className="notification-clear"
                    onClick={handleMarkAllRead}
                  >
                    Mark all read
                  </button>
                )}
              </div>
              <div className="notification-list">
                {notifLoading ? (
                  <div className="notification-item text-muted">
                    Loading notifications...
                  </div>
                ) : displayedNotifs.length === 0 ? (
                  <div className="notification-item text-muted">
                    No recent notifications.
                  </div>
                ) : (
                  displayedNotifs.map((n) => (
                    <button
                      key={n.id}
                      type="button"
                      onClick={() => handleMarkSingleRead(n)}
                      className={`notification-item ${!n.read ? 'unread' : ''}`}
                      style={{
                        width: '100%',
                        textAlign: 'left',
                        background: 'none',
                        border: 'none',
                        cursor: companyToken && !n.read ? 'pointer' : 'default',
                      }}
                    >
                      <div className="notification-item-title">{n.title}</div>
                      {n.message && (
                        <div
                          style={{
                            fontSize: 12,
                            color: 'var(--secondary-text)',
                            marginTop: 2,
                          }}
                        >
                          {n.message}
                        </div>
                      )}
                      <div className="notification-item-time">
                        {n.timeLabel || formatDateTime(n.createdAt)}
                      </div>
                    </button>
                  ))
                )}
              </div>
            </div>
          )}
        </div>

        <div className="user-chip">
          <div className="user-avatar">
            {getInitials(activeCompany.user.name)}
          </div>
          <div className="user-meta">
            <span className="user-name">{activeCompany.user.name}</span>
            <span className="user-role">{activeCompany.user.role}</span>
          </div>
        </div>
      </div>
    </header>
  );
}
