export function PageHeader({ title, description, actions }) {
  return (
    <div className="page-header no-print">
      <div className="page-header-left">
        <h1 className="page-header-title">{title}</h1>
        {description && <p className="page-header-desc">{description}</p>}
      </div>
      {actions && <div className="page-header-actions">{actions}</div>}
    </div>
  );
}
