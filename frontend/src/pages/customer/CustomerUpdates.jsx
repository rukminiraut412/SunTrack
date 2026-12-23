import { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Bell, CheckCheck, RefreshCw } from 'lucide-react';
import { useApp } from '../../context/useApp';
import { customerPortalApi, mapNotification } from '../../utils/apiClient';
import { PageHeader } from '../../components/PageHeader';
import { SecondaryButton } from '../../components/Button';
import { StatusBadge } from '../../components/StatusBadge';
import { EmptyState } from '../../components/EmptyState';
import { formatDateTime } from '../../utils/formatters';

const CATEGORY_FILTERS = [
  'All',
  'Site Visit',
  'Enquiry',
  'Quotation',
  'Project',
  'Payment',
  'Announcement',
];

function getNotificationDestination(item) {
  const entityType = (item.entityType || '').toLowerCase();
  const category = (item.category || '').toLowerCase();
  if (entityType === 'site_visit' || category.includes('site visit')) {
    return '/customer/site-visits';
  }
  if (entityType === 'project' || category === 'project') {
    return '/customer/project';
  }
  if (entityType === 'quotation' || category.includes('quotation')) {
    return '/customer/quotations';
  }
  if (entityType === 'payment' || category === 'payment') {
    return '/customer/payments';
  }
  if (entityType === 'enquiry' || category.includes('enquiry')) {
    return '/customer/enquiry';
  }
  return '';
}

export function CustomerUpdates() {
  const {
    customerAccount,
    customerToken,
    refreshCustomerUnreadCount,
    setCustomerUnreadCount,
    markCustomerUpdateRead,
    markAllCustomerUpdatesRead,
    addToast,
  } = useApp();
  const navigate = useNavigate();

  const [notifications, setNotifications] = useState([]);
  const [loading, setLoading] = useState(Boolean(customerToken));
  const [loadError, setLoadError] = useState('');
  const [categoryFilter, setCategoryFilter] = useState('All');
  const [busyId, setBusyId] = useState('');
  const [markingAll, setMarkingAll] = useState(false);

  const fetchNotifications = useCallback(async () => {
    if (!customerToken) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setLoadError('');
    try {
      const [rows, countRes] = await Promise.all([
        customerPortalApi.listNotifications(customerToken),
        customerPortalApi.getUnreadCount(customerToken),
      ]);
      const mapped = Array.isArray(rows) ? rows.map(mapNotification) : [];
      setNotifications(mapped);
      setCustomerUnreadCount(Number(countRes?.unread_count || 0));
    } catch (err) {
      setLoadError(err?.message || 'Unable to load notifications.');
    } finally {
      setLoading(false);
    }
  }, [customerToken, setCustomerUnreadCount]);

  useEffect(() => {
    if (!customerToken) return;
    let active = true;
    Promise.all([
      customerPortalApi.listNotifications(customerToken),
      customerPortalApi.getUnreadCount(customerToken),
    ])
      .then(([rows, countRes]) => {
        if (!active) return;
        setNotifications(Array.isArray(rows) ? rows.map(mapNotification) : []);
        setCustomerUnreadCount(Number(countRes?.unread_count || 0));
        setLoadError('');
      })
      .catch((err) => {
        if (!active) return;
        setLoadError(err?.message || 'Unable to load notifications.');
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [customerToken, setCustomerUnreadCount]);

  const fallbackUpdates = useMemo(() => {
    if (!customerAccount) return [];
    const { company, customer } = customerAccount;
    return (company.customerUpdates || []).filter(
      (u) => u.customerId === customer.id
    );
  }, [customerAccount]);

  const sourceList = customerToken ? notifications : fallbackUpdates;

  const filteredList = useMemo(() => {
    if (categoryFilter === 'All') return sourceList;
    return sourceList.filter(
      (item) => (item.category || '').toLowerCase() === categoryFilter.toLowerCase()
    );
  }, [sourceList, categoryFilter]);

  if (!customerAccount) return null;
  const { company } = customerAccount;

  const unreadCount = sourceList.filter((u) => !u.read).length;

  const handleMarkRead = async (item) => {
    if (!customerToken) {
      markCustomerUpdateRead(item.id);
      return;
    }
    if (item.read) return;
    setBusyId(item.id);
    try {
      const updated = await customerPortalApi.markNotificationRead(
        customerToken,
        item.id
      );
      const mapped = mapNotification(updated);
      setNotifications((prev) =>
        prev.map((n) => (n.id === mapped.id ? mapped : n))
      );
      await refreshCustomerUnreadCount(customerToken);
    } catch (err) {
      addToast(err?.message || 'Failed to mark notification as read.', 'error');
    } finally {
      setBusyId('');
    }
  };

  const handleMarkAllRead = async () => {
    if (!customerToken) {
      markAllCustomerUpdatesRead();
      return;
    }
    setMarkingAll(true);
    try {
      await customerPortalApi.markAllNotificationsRead(customerToken);
      setNotifications((prev) => prev.map((n) => ({ ...n, read: true })));
      setCustomerUnreadCount(0);
      addToast('All notifications marked as read');
    } catch (err) {
      addToast(err?.message || 'Failed to mark notifications as read.', 'error');
    } finally {
      setMarkingAll(false);
    }
  };

  const handleNotificationClick = async (item) => {
    const dest = getNotificationDestination(item);
    if (!item.read) {
      await handleMarkRead(item);
    }
    if (dest) {
      navigate(dest);
    }
  };

  return (
    <div>
      <PageHeader
        title="Updates & Notifications"
        description={`Stay up to date with enquiry, site visit, quotation, and installation updates from ${company.profile.name}.`}
        actions={
          <>
            {customerToken && (
              <SecondaryButton onClick={fetchNotifications} disabled={loading}>
                <RefreshCw size={15} />
                Refresh
              </SecondaryButton>
            )}
            {unreadCount > 0 && (
              <SecondaryButton onClick={handleMarkAllRead} disabled={markingAll}>
                <CheckCheck size={16} />
                {markingAll ? 'Updating...' : `Mark All as Read (${unreadCount})`}
              </SecondaryButton>
            )}
          </>
        }
      />

      <div className="toolbar" style={{ justifyContent: 'flex-end' }}>
        <div className="filter-pills">
          {CATEGORY_FILTERS.map((cat) => (
            <button
              key={cat}
              type="button"
              className={`filter-pill ${categoryFilter === cat ? 'active' : ''}`}
              onClick={() => setCategoryFilter(cat)}
            >
              {cat}
            </button>
          ))}
        </div>
      </div>

      {loading ? (
        <div
          className="card"
          style={{ padding: 36, textAlign: 'center', color: 'var(--secondary-text)' }}
        >
          Loading notifications...
        </div>
      ) : loadError ? (
        <div className="card" style={{ padding: 28, textAlign: 'center' }}>
          <p className="form-error" style={{ marginBottom: 14 }}>
            {loadError}
          </p>
          <SecondaryButton onClick={fetchNotifications}>
            <RefreshCw size={15} />
            Retry
          </SecondaryButton>
        </div>
      ) : filteredList.length === 0 ? (
        <div className="card">
          <EmptyState
            icon={Bell}
            title="No notifications yet"
            description="Updates from your solar company will appear here automatically."
          />
        </div>
      ) : (
        <div className="card">
          <div className="card-body" style={{ padding: 0 }}>
            {filteredList.map((item) => {
              const dest = getNotificationDestination(item);
              return (
                <div
                  key={item.id}
                  role={dest ? 'button' : undefined}
                  tabIndex={dest ? 0 : undefined}
                  onClick={dest ? () => handleNotificationClick(item) : undefined}
                  onKeyDown={
                    dest
                      ? (e) => {
                          if (e.key === 'Enter' || e.key === ' ') {
                            e.preventDefault();
                            handleNotificationClick(item);
                          }
                        }
                      : undefined
                  }
                  style={{
                    padding: '18px 22px',
                    borderBottom: '1px solid var(--border)',
                    backgroundColor: item.read ? 'var(--card-bg)' : '#FFFBEB',
                    display: 'flex',
                    alignItems: 'flex-start',
                    justifyContent: 'space-between',
                    gap: 16,
                    flexWrap: 'wrap',
                    cursor: dest ? 'pointer' : 'default',
                  }}
                >
                  <div style={{ flex: 1, minWidth: 240 }}>
                    <div
                      style={{
                        display: 'flex',
                        alignItems: 'center',
                        gap: 10,
                        marginBottom: 6,
                        flexWrap: 'wrap',
                      }}
                    >
                      <span
                        className="service-tag"
                        style={{
                          backgroundColor: '#EEF2F7',
                          fontWeight: 600,
                        }}
                      >
                        {item.category}
                      </span>
                      <span className="font-semibold" style={{ fontSize: 15 }}>
                        {item.title}
                      </span>
                      {!item.read && <StatusBadge status="New" />}
                    </div>
                    <p style={{ color: 'var(--main-text)', marginBottom: 6 }}>
                      {item.message}
                    </p>
                    <span style={{ fontSize: 12, color: 'var(--secondary-text)' }}>
                      {formatDateTime(item.createdAt)}
                      {dest ? ' • Click to view section' : ''}
                    </span>
                  </div>

                  {!item.read && (
                    <SecondaryButton
                      size="sm"
                      disabled={busyId === item.id}
                      onClick={(e) => {
                        e.stopPropagation();
                        handleMarkRead(item);
                      }}
                    >
                      {busyId === item.id ? 'Marking...' : 'Mark as Read'}
                    </SecondaryButton>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}
