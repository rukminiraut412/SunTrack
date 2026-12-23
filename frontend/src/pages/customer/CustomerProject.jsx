import { useCallback, useEffect, useState } from 'react';
import {
  CheckSquare,
  FolderKanban,
  RefreshCw,
  Square,
  UserCheck,
} from 'lucide-react';
import { useApp } from '../../context/useApp';
import { DEFAULT_PROJECT_MILESTONES } from '../../data/sampleData';
import { customerPortalApi, mapProject } from '../../utils/apiClient';
import { PageHeader } from '../../components/PageHeader';
import { SecondaryButton } from '../../components/Button';
import { StatusBadge } from '../../components/StatusBadge';
import { EmptyState } from '../../components/EmptyState';
import { formatDate, formatDateTime } from '../../utils/formatters';

export function CustomerProject() {
  const { customerAccount, customerToken } = useApp();

  const [projects, setProjects] = useState([]);
  const [updatesByProject, setUpdatesByProject] = useState({});
  const [loading, setLoading] = useState(Boolean(customerToken));
  const [loadError, setLoadError] = useState('');

  const fetchProjects = useCallback(async () => {
    if (!customerToken) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setLoadError('');
    try {
      const rows = await customerPortalApi.listProjects(customerToken);
      const mapped = Array.isArray(rows) ? rows.map(mapProject) : [];
      setProjects(mapped);
      const updateEntries = await Promise.all(
        mapped.map(async (p) => {
          try {
            const upds = await customerPortalApi.getProjectUpdates(customerToken, p.id);
            return [p.id, Array.isArray(upds) ? upds : []];
          } catch {
            return [p.id, p.progressUpdates || []];
          }
        })
      );
      setUpdatesByProject(Object.fromEntries(updateEntries));
    } catch (err) {
      setLoadError(err?.message || 'Unable to load your installation projects.');
    } finally {
      setLoading(false);
    }
  }, [customerToken]);

  useEffect(() => {
    if (!customerToken) return;
    let active = true;
    customerPortalApi
      .listProjects(customerToken)
      .then(async (rows) => {
        if (!active) return;
        const mapped = Array.isArray(rows) ? rows.map(mapProject) : [];
        setProjects(mapped);
        const updateEntries = await Promise.all(
          mapped.map(async (p) => {
            try {
              const upds = await customerPortalApi.getProjectUpdates(customerToken, p.id);
              return [p.id, Array.isArray(upds) ? upds : []];
            } catch {
              return [p.id, p.progressUpdates || []];
            }
          })
        );
        if (!active) return;
        setUpdatesByProject(Object.fromEntries(updateEntries));
        setLoadError('');
      })
      .catch((err) => {
        if (!active) return;
        setLoadError(err?.message || 'Unable to load your installation projects.');
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [customerToken]);

  if (!customerAccount) return null;
  const { company, customer } = customerAccount;

  const myProjects = customerToken
    ? projects
    : company.projects.filter((p) => p.customerId === customer.id);

  return (
    <div>
      <PageHeader
        title="My Project"
        description={`Track installation progress, assigned engineer, and milestones managed by ${company.profile.name}.`}
        actions={
          customerToken ? (
            <SecondaryButton onClick={fetchProjects} disabled={loading}>
              <RefreshCw size={15} />
              Refresh
            </SecondaryButton>
          ) : null
        }
      />

      {loading ? (
        <div
          className="card"
          style={{ padding: 36, textAlign: 'center', color: 'var(--secondary-text)' }}
        >
          Loading projects...
        </div>
      ) : loadError ? (
        <div className="card" style={{ padding: 28, textAlign: 'center' }}>
          <p className="form-error" style={{ marginBottom: 14 }}>
            {loadError}
          </p>
          <SecondaryButton onClick={fetchProjects}>
            <RefreshCw size={15} />
            Retry
          </SecondaryButton>
        </div>
      ) : myProjects.length === 0 ? (
        <div className="card">
          <EmptyState
            icon={FolderKanban}
            title="No active installation project yet"
            description="Once your quotation is accepted and installation is scheduled, your project milestones will appear here."
          />
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 22 }}>
          {myProjects.map((project) => {
            const milestones = project.milestones || DEFAULT_PROJECT_MILESTONES;
            const completedCount = milestones.filter((m) => m.completed).length;
            const progressPct =
              customerToken && typeof project.progressPercentage === 'number'
                ? project.progressPercentage
                : milestones.length
                  ? Math.round((completedCount / milestones.length) * 100)
                  : 0;
            const updates = customerToken
              ? updatesByProject[project.id] || project.progressUpdates || []
              : project.progressUpdates || [];

            return (
              <div
                key={project.id}
                style={{ display: 'flex', flexDirection: 'column', gap: 18 }}
              >
                <div className="card">
                  <div className="card-header">
                    <div>
                      <h2 className="card-title">{project.name}</h2>
                      <span style={{ fontSize: 12, color: 'var(--secondary-text)' }}>
                        Project ID: {project.id}
                        {project.quotationNumber
                          ? ` • Quotation: ${project.quotationNumber}`
                          : ''}
                      </span>
                    </div>
                    <StatusBadge status={project.status} />
                  </div>
                  <div className="card-body">
                    <div className="info-list" style={{ marginBottom: 16 }}>
                      <div>
                        <div className="info-item-label">Installation Capacity</div>
                        <div className="info-item-value">
                          {project.systemCapacity} kW
                        </div>
                      </div>
                      <div>
                        <div className="info-item-label">Project Status</div>
                        <div className="info-item-value">
                          <StatusBadge status={project.status} />
                        </div>
                      </div>
                      <div>
                        <div className="info-item-label">
                          Assigned Installation Engineer
                        </div>
                        <div
                          className="info-item-value"
                          style={{ display: 'flex', alignItems: 'center', gap: 6 }}
                        >
                          <UserCheck size={14} color="var(--primary-navy)" />
                          <span>
                            {project.assignedEmployeeName || 'To be assigned'}
                          </span>
                        </div>
                      </div>
                      <div>
                        <div className="info-item-label">Start Date</div>
                        <div className="info-item-value">
                          {formatDate(project.startDate)}
                        </div>
                      </div>
                      <div>
                        <div className="info-item-label">Expected Completion</div>
                        <div className="info-item-value">
                          {formatDate(project.expectedCompletion)}
                        </div>
                      </div>
                      {project.siteLocation && (
                        <div>
                          <div className="info-item-label">Site Location</div>
                          <div className="info-item-value">
                            {project.siteLocation}
                          </div>
                        </div>
                      )}
                    </div>
                    {project.description && (
                      <div>
                        <div className="info-item-label">Project Scope</div>
                        <div className="info-item-value">{project.description}</div>
                      </div>
                    )}
                  </div>
                </div>

                <div className="detail-grid" style={{ marginBottom: 0 }}>
                  <div className="card">
                    <div className="card-header">
                      <h2 className="card-title">Installation Milestones</h2>
                      <span
                        className="font-semibold"
                        style={{ color: 'var(--primary-navy)' }}
                      >
                        {progressPct}% Completed
                      </span>
                    </div>
                    <div className="card-body">
                      <div className="progress-bar-track">
                        <div
                          className="progress-bar-fill"
                          style={{ width: `${progressPct}%` }}
                        />
                      </div>

                      <div className="checklist">
                        {milestones.map((item) => (
                          <div
                            key={item.id}
                            className={`checklist-item ${item.completed ? 'done' : ''}`}
                            style={{ cursor: 'default' }}
                          >
                            {item.completed ? (
                              <CheckSquare size={18} color="var(--success)" />
                            ) : (
                              <Square size={18} color="var(--secondary-text)" />
                            )}
                            <span
                              style={{
                                fontWeight: item.completed ? 600 : 500,
                                color: item.completed
                                  ? 'var(--main-text)'
                                  : 'var(--secondary-text)',
                              }}
                            >
                              {item.title || item.label}
                            </span>
                          </div>
                        ))}
                      </div>
                    </div>
                  </div>

                  <div className="card">
                    <div className="card-header">
                      <h2 className="card-title">Progress Updates</h2>
                    </div>
                    <div className="card-body">
                      {updates.length === 0 ? (
                        <p className="text-muted">
                          No field progress updates posted yet.
                        </p>
                      ) : (
                        <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
                          {updates.map((upd) => (
                            <div
                              key={upd.id}
                              style={{
                                paddingBottom: 12,
                                borderBottom: '1px solid var(--border)',
                              }}
                            >
                              {upd.title && (
                                <div
                                  className="font-semibold"
                                  style={{ fontSize: 14, marginBottom: 2 }}
                                >
                                  {upd.title}
                                </div>
                              )}
                              <div style={{ fontSize: 13, marginBottom: 4 }}>
                                {upd.description || upd.message}
                              </div>
                              <div
                                style={{
                                  fontSize: 11,
                                  color: 'var(--secondary-text)',
                                }}
                              >
                                {formatDateTime(upd.update_date || upd.created_at || upd.createdAt)}
                              </div>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
