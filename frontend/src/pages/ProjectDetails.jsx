import { useCallback, useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import {
  ArrowLeft,
  CheckSquare,
  Plus,
  Send,
  Square,
  UserCheck,
} from 'lucide-react';
import { useApp } from '../context/useApp';
import { DEFAULT_PROJECT_MILESTONES } from '../data/sampleData';
import {
  companyEmployeeApi,
  companyProjectApi,
  mapProject,
} from '../utils/apiClient';
import { PageHeader } from '../components/PageHeader';
import { PrimaryButton, SecondaryButton } from '../components/Button';
import { StatusBadge } from '../components/StatusBadge';
import { EmptyState } from '../components/EmptyState';
import { formatDate, formatDateTime } from '../utils/formatters';

export function ProjectDetails() {
  const { id } = useParams();
  const navigate = useNavigate();
  const {
    activeCompany,
    companyToken,
    toggleProjectMilestone,
    addProjectMilestone,
    addProjectProgressUpdate,
    addToast,
  } = useApp();

  const [backendProject, setBackendProject] = useState(null);
  const [backendUpdates, setBackendUpdates] = useState([]);
  const [activeEmployees, setActiveEmployees] = useState([]);
  const [selectedEngineerId, setSelectedEngineerId] = useState('');
  const [savingEngineer, setSavingEngineer] = useState(false);
  const [engineerError, setEngineerError] = useState('');
  const [loading, setLoading] = useState(Boolean(companyToken));
  const [loadError, setLoadError] = useState('');

  const [newMilestone, setNewMilestone] = useState('');
  const [progressNote, setProgressNote] = useState('');
  const [postingUpdate, setPostingUpdate] = useState(false);

  const refreshBackendProject = useCallback(async () => {
    if (!companyToken) return;
    const [projData, updData, empData] = await Promise.all([
      companyProjectApi.getProject(companyToken, id),
      companyProjectApi.listUpdates(companyToken, id).catch(() => []),
      companyEmployeeApi.listEmployees(companyToken, { status: 'Active' }).catch(() => []),
    ]);
    const mapped = mapProject(projData);
    setBackendProject(mapped);
    setSelectedEngineerId(mapped.assignedEmployeeId || '');
    setBackendUpdates(Array.isArray(updData) ? updData : []);
    setActiveEmployees(Array.isArray(empData) ? empData : []);
  }, [companyToken, id]);

  useEffect(() => {
    if (!companyToken) return;
    let active = true;
    Promise.all([
      companyProjectApi.getProject(companyToken, id),
      companyProjectApi.listUpdates(companyToken, id).catch(() => []),
      companyEmployeeApi.listEmployees(companyToken, { status: 'Active' }).catch(() => []),
    ])
      .then(([projData, updData, empData]) => {
        if (!active) return;
        const mapped = mapProject(projData);
        setBackendProject(mapped);
        setSelectedEngineerId(mapped.assignedEmployeeId || '');
        setBackendUpdates(Array.isArray(updData) ? updData : []);
        setActiveEmployees(Array.isArray(empData) ? empData : []);
        setLoadError('');
      })
      .catch((err) => {
        if (!active) return;
        setBackendProject(null);
        setLoadError(
          err?.message || 'This project does not exist in your company workspace.'
        );
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [companyToken, id]);

  const project = companyToken
    ? backendProject
    : activeCompany.projects.find((p) => p.id === id);

  const customer =
    !companyToken && project
      ? activeCompany.customers.find((c) => c.id === project.customerId)
      : null;
  const quotation =
    !companyToken && project?.quotationId
      ? activeCompany.quotations.find((q) => q.id === project.quotationId)
      : null;

  if (loading) {
    return (
      <div
        className="card"
        style={{ padding: 36, textAlign: 'center', color: 'var(--secondary-text)' }}
      >
        Loading project details...
      </div>
    );
  }

  if (!project) {
    return (
      <div className="card">
        <EmptyState
          title="Project not found"
          description={
            loadError || 'This project does not exist in the active company workspace.'
          }
          action={
            <SecondaryButton onClick={() => navigate('/portal/projects')}>
              <ArrowLeft size={16} />
              Back to Projects
            </SecondaryButton>
          }
        />
      </div>
    );
  }

  const milestones = project.milestones || DEFAULT_PROJECT_MILESTONES;
  const completedCount = milestones.filter((m) => m.completed).length;
  const progressPct = companyToken
    ? project.progressPercentage
    : milestones.length
      ? Math.round((completedCount / milestones.length) * 100)
      : 0;
  const progressUpdates = companyToken
    ? backendUpdates
    : project.progressUpdates || [];

  const handleAssignEngineer = async (e) => {
    e.preventDefault();
    if (!companyToken) return;
    setSavingEngineer(true);
    setEngineerError('');
    try {
      const updated = await companyProjectApi.assignEmployee(
        companyToken,
        project.id,
        selectedEngineerId || null
      );
      const mapped = mapProject(updated);
      setBackendProject(mapped);
      setSelectedEngineerId(mapped.assignedEmployeeId || '');
      addToast(
        mapped.assignedEmployeeName
          ? `Project engineer assigned: ${mapped.assignedEmployeeName}`
          : 'Project engineer unassigned'
      );
    } catch (err) {
      const msg = err?.message || 'Failed to update project engineer.';
      setEngineerError(msg);
      addToast(msg, 'error');
    } finally {
      setSavingEngineer(false);
    }
  };

  const handleToggleMilestone = async (milestoneId) => {
    if (!companyToken) {
      toggleProjectMilestone(project.id, milestoneId);
      return;
    }
    try {
      const updated = await companyProjectApi.toggleMilestone(
        companyToken,
        project.id,
        milestoneId
      );
      setBackendProject(mapProject(updated));
    } catch (err) {
      addToast(err?.message || 'Failed to toggle milestone.', 'error');
    }
  };

  const handleAddMilestone = async (e) => {
    e.preventDefault();
    if (!newMilestone.trim()) return;
    if (!companyToken) {
      addProjectMilestone(project.id, newMilestone);
      setNewMilestone('');
      return;
    }
    try {
      const updated = await companyProjectApi.addMilestone(
        companyToken,
        project.id,
        newMilestone.trim()
      );
      setBackendProject(mapProject(updated));
      setNewMilestone('');
      addToast('Milestone added');
    } catch (err) {
      addToast(err?.message || 'Failed to add milestone.', 'error');
    }
  };

  const handlePostProgress = async (e) => {
    e.preventDefault();
    if (!progressNote.trim()) return;
    if (!companyToken) {
      addProjectProgressUpdate(project.id, progressNote);
      setProgressNote('');
      return;
    }
    setPostingUpdate(true);
    try {
      const formData = new FormData();
      formData.append('title', 'Installation Progress Update');
      formData.append('description', progressNote.trim());
      await companyProjectApi.postUpdate(companyToken, project.id, formData);
      await refreshBackendProject();
      setProgressNote('');
      addToast('Progress update posted & customer notified');
    } catch (err) {
      addToast(err?.message || 'Failed to post progress update.', 'error');
    } finally {
      setPostingUpdate(false);
    }
  };

  return (
    <div>
      <PageHeader
        title={project.name}
        description={`Project ID: ${project.id}`}
        actions={
          <SecondaryButton onClick={() => navigate('/portal/projects')}>
            <ArrowLeft size={16} />
            Back to Projects
          </SecondaryButton>
        }
      />

      <div className="detail-grid">
        <div className="card">
          <div className="card-header">
            <h2 className="card-title">Project Information</h2>
            <StatusBadge status={project.status} />
          </div>
          <div className="card-body">
            <div className="info-list" style={{ marginBottom: 16 }}>
              <div>
                <div className="info-item-label">Project Name</div>
                <div className="info-item-value">{project.name}</div>
              </div>
              <div>
                <div className="info-item-label">System Capacity</div>
                <div className="info-item-value">{project.systemCapacity} kW</div>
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
              <div>
                <div className="info-item-label">Assigned Installation Engineer</div>
                <div
                  className="info-item-value"
                  style={{ display: 'flex', alignItems: 'center', gap: 6 }}
                >
                  <UserCheck size={14} color="var(--primary-navy)" />
                  <span>{project.assignedEmployeeName || 'Unassigned'}</span>
                </div>
              </div>
              {project.quotationNumber && (
                <div>
                  <div className="info-item-label">Linked Quotation</div>
                  <div className="info-item-value">{project.quotationNumber}</div>
                </div>
              )}
            </div>
            <div style={{ marginBottom: companyToken ? 16 : 0 }}>
              <div className="info-item-label">Project Description</div>
              <div className="info-item-value">
                {project.description || 'No description provided.'}
              </div>
            </div>

            {companyToken && (
              <form
                onSubmit={handleAssignEngineer}
                style={{
                  paddingTop: 14,
                  borderTop: '1px solid var(--border)',
                }}
              >
                <label
                  htmlFor="project-engineer-select"
                  className="form-label"
                  style={{ display: 'block', marginBottom: 6 }}
                >
                  Assign / Change Project Engineer (Independent from Site Visit)
                </label>
                <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                  <select
                    id="project-engineer-select"
                    className="form-control"
                    style={{ flex: 1, minWidth: 220 }}
                    value={selectedEngineerId}
                    onChange={(e) => {
                      setSelectedEngineerId(e.target.value);
                      setEngineerError('');
                    }}
                  >
                    <option value="">Unassigned (Optional)</option>
                    {activeEmployees.map((emp) => (
                      <option key={emp.id} value={emp.id}>
                        {emp.name} ({emp.role})
                      </option>
                    ))}
                  </select>
                  <PrimaryButton type="submit" size="sm" disabled={savingEngineer}>
                    {savingEngineer ? 'Updating...' : 'Update Engineer'}
                  </PrimaryButton>
                </div>
                {engineerError && (
                  <div className="form-error" style={{ marginTop: 6 }}>
                    {engineerError}
                  </div>
                )}
              </form>
            )}
          </div>
        </div>

        <div className="card">
          <div className="card-header">
            <h2 className="card-title">Customer & Site Details</h2>
          </div>
          <div className="card-body">
            {companyToken ? (
              <div className="info-list">
                <div>
                  <div className="info-item-label">Customer Name</div>
                  <div className="info-item-value">{project.customerName}</div>
                </div>
                <div>
                  <div className="info-item-label">Site Location</div>
                  <div className="info-item-value">
                    {project.siteLocation || '—'}
                  </div>
                </div>
                <div>
                  <div className="info-item-label">Net Metering Status</div>
                  <div className="info-item-value">
                    {project.netMeteringStatus || 'Pending'}
                  </div>
                </div>
                <div>
                  <div className="info-item-label">Linked Quotation</div>
                  <div className="info-item-value">
                    {project.quotationNumber || project.quotationId || '—'}
                  </div>
                </div>
                <div style={{ gridColumn: '1 / -1' }}>
                  <div className="info-item-label">Installation Address</div>
                  <div className="info-item-value">
                    {project.installationAddress || '—'}
                  </div>
                </div>
              </div>
            ) : (
              <>
                {customer && (
                  <div className="info-list" style={{ marginBottom: 18 }}>
                    <div>
                      <div className="info-item-label">Customer Name</div>
                      <div className="info-item-value">{customer.name}</div>
                    </div>
                    <div>
                      <div className="info-item-label">Contact</div>
                      <div className="info-item-value">{customer.contact}</div>
                    </div>
                    <div>
                      <div className="info-item-label">Email</div>
                      <div className="info-item-value">{customer.email}</div>
                    </div>
                    <div>
                      <div className="info-item-label">Site Location</div>
                      <div className="info-item-value">{customer.location}</div>
                    </div>
                  </div>
                )}

                {quotation ? (
                  <div
                    style={{
                      paddingTop: 14,
                      borderTop: '1px solid var(--border)',
                    }}
                  >
                    <div className="info-list">
                      <div>
                        <div className="info-item-label">Linked Quotation</div>
                        <div className="info-item-value">{quotation.id}</div>
                      </div>
                      <div>
                        <div className="info-item-label">Solar Panels</div>
                        <div className="info-item-value">
                          {quotation.panelBrand} ({quotation.panelCount} ×{' '}
                          {quotation.panelWattage}W)
                        </div>
                      </div>
                      <div>
                        <div className="info-item-label">Inverter</div>
                        <div className="info-item-value">
                          {quotation.inverterBrand} ({quotation.inverterCapacity} kW)
                        </div>
                      </div>
                      <div>
                        <div className="info-item-label">Battery</div>
                        <div className="info-item-value">
                          {quotation.batteryDetails || 'Not Included'}
                        </div>
                      </div>
                    </div>
                  </div>
                ) : (
                  <p className="text-muted">No quotation linked to this project.</p>
                )}
              </>
            )}
          </div>
        </div>
      </div>

      <div className="detail-grid">
        <div className="card">
          <div className="card-header">
            <h2 className="card-title">Installation Milestones</h2>
            <span className="font-semibold" style={{ color: 'var(--primary-navy)' }}>
              {progressPct}% Completed ({completedCount}/{milestones.length})
            </span>
          </div>
          <div className="card-body">
            <div className="progress-bar-track">
              <div
                className="progress-bar-fill"
                style={{ width: `${progressPct}%` }}
              />
            </div>

            <div className="checklist" style={{ marginBottom: 18 }}>
              {milestones.map((item) => (
                <div
                  key={item.id}
                  role="button"
                  tabIndex={0}
                  className={`checklist-item ${item.completed ? 'done' : ''}`}
                  onClick={() => handleToggleMilestone(item.id)}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' || e.key === ' ') {
                      e.preventDefault();
                      handleToggleMilestone(item.id);
                    }
                  }}
                >
                  {item.completed ? (
                    <CheckSquare size={18} color="var(--success)" />
                  ) : (
                    <Square size={18} color="var(--secondary-text)" />
                  )}
                  <span
                    style={{
                      fontWeight: item.completed ? 600 : 500,
                      textDecoration: item.completed ? 'line-through' : 'none',
                      color: item.completed
                        ? 'var(--secondary-text)'
                        : 'var(--main-text)',
                    }}
                  >
                    {item.title || item.label}
                  </span>
                </div>
              ))}
            </div>

            <form
              onSubmit={handleAddMilestone}
              style={{ display: 'flex', gap: 8 }}
            >
              <input
                type="text"
                className="form-control"
                value={newMilestone}
                onChange={(e) => setNewMilestone(e.target.value)}
                placeholder="Add new installation milestone..."
              />
              <SecondaryButton type="submit">
                <Plus size={15} />
                Add
              </SecondaryButton>
            </form>
          </div>
        </div>

        <div className="card">
          <div className="card-header">
            <h2 className="card-title">Project Progress Updates</h2>
          </div>
          <div className="card-body">
            <form onSubmit={handlePostProgress} style={{ marginBottom: 20 }}>
              <label
                htmlFor="project-progress-input"
                className="form-label"
                style={{ display: 'block', marginBottom: 6 }}
              >
                Post Update for Customer
              </label>
              <textarea
                id="project-progress-input"
                rows={3}
                className="form-control"
                value={progressNote}
                onChange={(e) => setProgressNote(e.target.value)}
                placeholder="e.g. Mounting structure completed on terrace; panel installation tomorrow."
                style={{ marginBottom: 10 }}
              />
              <PrimaryButton type="submit" size="sm" disabled={postingUpdate}>
                <Send size={14} />
                {postingUpdate ? 'Posting...' : 'Post Update & Notify Customer'}
              </PrimaryButton>
            </form>

            {progressUpdates.length === 0 ? (
              <p className="text-muted">No progress updates posted yet.</p>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
                {progressUpdates.map((upd) => (
                  <div
                    key={upd.id}
                    style={{
                      paddingBottom: 10,
                      borderBottom: '1px solid var(--border)',
                    }}
                  >
                    {upd.title && (
                      <div className="font-semibold" style={{ fontSize: 13 }}>
                        {upd.title}
                      </div>
                    )}
                    <div style={{ fontSize: 13, marginBottom: 3 }}>
                      {upd.description || upd.message}
                    </div>
                    <div style={{ fontSize: 11, color: 'var(--secondary-text)' }}>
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
}
