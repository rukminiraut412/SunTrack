export function SummaryCard({
  label,
  value,
  icon: Icon,
  tone = 'navy',
  compact = false,
}) {
  return (
    <div className="summary-card">
      <div>
        <div className="summary-card-label">{label}</div>
        <div className={`summary-card-value ${compact ? 'compact' : ''}`}>
          {value}
        </div>
      </div>
      {Icon && (
        <div className={`summary-card-icon ${tone}`}>
          <Icon size={22} />
        </div>
      )}
    </div>
  );
}
