import type { Locale } from "../../i18n";
import { Button } from "../ui/Button";
import type { PlanDetail, PlanIssue } from "./types";
import { useT } from "./PlannerForms";

function statusKey(status?: string): string {
  if (status === "approved") return "statusApproved";
  if (status === "under_review") return "statusUnderReview";
  return "statusDraft";
}

export function formatDuration(locale: Locale, minutes: number): string {
  const t = useT(locale);
  if (minutes < 60) {
    return t("plannerMinutes", { count: minutes });
  }
  const hours = Math.floor(minutes / 60);
  const rest = minutes % 60;
  const hoursLabel = t("plannerHours", { count: hours });
  return rest ? `${hoursLabel} ${t("plannerMinutes", { count: rest })}` : hoursLabel;
}

export function StatusPill({ locale, status }: { locale: Locale; status?: string }) {
  const t = useT(locale);
  return <span className={`pill pill-${status ?? "draft"}`}>{t(statusKey(status))}</span>;
}

export function PlanOverview({
  plan,
  locale,
  busy,
  onEdit,
  onApprove,
  onSubmitReview,
  onDuplicate,
  onArchive,
  onOpenValidation,
}: {
  plan: PlanDetail;
  locale: Locale;
  busy: boolean;
  onEdit: () => void;
  onApprove: () => void;
  onSubmitReview: () => void;
  onDuplicate: () => void;
  onArchive: () => void;
  onOpenValidation: () => void;
}) {
  const t = useT(locale);
  const allocation = plan.allocation;
  const sessionCount = (plan.days ?? []).reduce(
    (sum, day) => sum + (day.sessions?.length ?? 0),
    0,
  );
  const levelKey = `level${(plan.training_level ?? "intermediate")
    .charAt(0)
    .toUpperCase()}${(plan.training_level ?? "intermediate").slice(1)}`;

  return (
    <section className="planner-overview">
      <header className="planner-overview-head">
        <div>
          <h2>{plan.title}</h2>
          <p className="muted">
            {plan.main_subject || t("notSet")} · {plan.target_audience || t("notSet")}
          </p>
        </div>
        <div className="planner-overview-actions">
          <StatusPill locale={locale} status={plan.status} />
          <Button variant="secondary" onClick={onEdit} disabled={busy}>
            {t("plannerEditPlan")}
          </Button>
          <Button variant="ghost" onClick={onDuplicate} disabled={busy}>
            {t("plannerDuplicatePlan")}
          </Button>
          <Button variant="ghost" onClick={onArchive} disabled={busy}>
            {t("plannerArchivePlan")}
          </Button>
          {plan.status !== "approved" ? (
            <>
              <Button
                variant="secondary"
                onClick={onSubmitReview}
                disabled={busy || plan.status === "under_review"}
              >
                {t("plannerSubmitReview")}
              </Button>
              <Button variant="primary" onClick={onApprove} disabled={busy}>
                {t("plannerApprove")}
              </Button>
            </>
          ) : null}
        </div>
      </header>

      <dl className="planner-facts">
        <div>
          <dt>{t("plannerLevel")}</dt>
          <dd>{t(levelKey)}</dd>
        </div>
        <div>
          <dt>{t("plannerLanguage")}</dt>
          <dd>
            {plan.training_language === "ar"
              ? t("langArabic")
              : plan.training_language === "mixed"
                ? t("langMixed")
                : t("langEnglish")}
          </dd>
        </div>
        <div>
          <dt>{t("plannerTotalDays")}</dt>
          <dd>
            {plan.days?.length ?? 0} / {plan.total_training_days}
          </dd>
        </div>
        <div>
          <dt>{t("plannerDailyHours")}</dt>
          <dd>{plan.daily_training_hours}</dd>
        </div>
        <div>
          <dt>{t("plannerSessionsCount", { count: sessionCount })}</dt>
          <dd>{t("plannerRevision", { revision: plan.revision ?? 1 })}</dd>
        </div>
      </dl>

      <div className="planner-stats">
        <div className="stat-card">
          <span className="stat-label">{t("plannerInstructional")}</span>
          <strong>{formatDuration(locale, allocation.instructional_minutes)}</strong>
        </div>
        <div className="stat-card">
          <span className="stat-label">{t("plannerBreaks")}</span>
          <strong>{formatDuration(locale, allocation.break_minutes)}</strong>
        </div>
        <div className="stat-card">
          <span className="stat-label">{t("plannerUtilization")}</span>
          <strong>{allocation.utilization_percent}%</strong>
        </div>
        <button type="button" className="stat-card stat-card-action" onClick={onOpenValidation}>
          <span className="stat-label">{t("plannerValidationTitle")}</span>
          <strong>
            {plan.validation.error_count
              ? t("plannerValidationErrors", { count: plan.validation.error_count })
              : plan.validation.warning_count
                ? t("plannerValidationWarnings", { count: plan.validation.warning_count })
                : t("plannerValidationValid")}
          </strong>
        </button>
      </div>

      {plan.description ? <p className="planner-description">{plan.description}</p> : null}
    </section>
  );
}

export function TimeAllocationPanel({ plan, locale }: { plan: PlanDetail; locale: Locale }) {
  const t = useT(locale);
  if (!plan.days?.length) {
    return <p className="empty-note">{t("plannerTimeNoDays")}</p>;
  }

  return (
    <section className="planner-time">
      <h2>{t("plannerTimeTitle")}</h2>
      <table className="data-table">
        <thead>
          <tr>
            <th>{t("plannerTabDays")}</th>
            <th>{t("plannerTimeWorking")}</th>
            <th>{t("plannerTimeInstructional")}</th>
            <th>{t("plannerTimeBreaks")}</th>
            <th>{t("plannerTimeUnallocated")}</th>
            <th>{t("plannerUtilization")}</th>
          </tr>
        </thead>
        <tbody>
          {(plan.allocation.days ?? []).map((day) => (
            <tr key={day.day_id} className={day.overbooked_minutes ? "row-danger" : undefined}>
              <td>
                {t("plannerDay", { number: day.day_number })}
                <span className="muted">
                  {" "}
                  ·{" "}
                  <span className="time-value" dir="ltr">
                    {day.start_time}–{day.end_time}
                  </span>
                </span>
              </td>
              <td>{formatDuration(locale, day.working_minutes)}</td>
              <td>{formatDuration(locale, day.instructional_minutes)}</td>
              <td>{formatDuration(locale, day.break_minutes)}</td>
              <td>
                {day.unallocated_minutes < 0
                  ? `−${formatDuration(locale, Math.abs(day.unallocated_minutes))}`
                  : formatDuration(locale, day.unallocated_minutes)}
              </td>
              <td>
                <div className="util-bar" aria-hidden="true">
                  <span style={{ width: `${Math.min(day.utilization_percent, 100)}%` }} />
                </div>
                <span className="muted">{day.utilization_percent}%</span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <div className="planner-stats">
        <div className="stat-card">
          <span className="stat-label">{t("plannerTimeWorking")}</span>
          <strong>{formatDuration(locale, plan.allocation.total_working_minutes)}</strong>
        </div>
        <div className="stat-card">
          <span className="stat-label">{t("plannerTimeInstructional")}</span>
          <strong>{formatDuration(locale, plan.allocation.instructional_minutes)}</strong>
        </div>
        <div className="stat-card">
          <span className="stat-label">{t("plannerTimeBreaks")}</span>
          <strong>{formatDuration(locale, plan.allocation.break_minutes)}</strong>
        </div>
        <div className="stat-card">
          <span className="stat-label">{t("plannerTimeUnallocated")}</span>
          <strong>
            {formatDuration(locale, Math.max(plan.allocation.unallocated_minutes, 0))}
          </strong>
        </div>
      </div>
    </section>
  );
}

export function ValidationPanel({
  plan,
  locale,
  onNavigate,
}: {
  plan: PlanDetail;
  locale: Locale;
  onNavigate: (issue: PlanIssue) => void;
}) {
  const t = useT(locale);
  const issues = plan.validation.issues ?? [];
  if (!issues.length) {
    return (
      <section className="planner-validation">
        <h2>{t("plannerValidationTitle")}</h2>
        <p className="empty-note">{t("plannerValidationValid")}</p>
      </section>
    );
  }

  const groups: Array<{ level: PlanIssue["level"]; label: string }> = [
    { level: "error", label: t("plannerValidationLevelError") },
    { level: "warning", label: t("plannerValidationLevelWarning") },
    { level: "valid", label: t("plannerValidationLevelValid") },
  ];

  return (
    <section className="planner-validation">
      <h2>{t("plannerValidationTitle")}</h2>
      {groups.map((group) => {
        const items = issues.filter((issue) => issue.level === group.level);
        if (!items.length) {
          return null;
        }
        return (
          <div key={group.level} className="validation-group">
            <h3 className={`validation-heading level-${group.level}`}>
              {group.label} ({items.length})
            </h3>
            <ul>
              {items.map((issue, index) => (
                <li key={`${issue.code}-${issue.target_id ?? "plan"}-${index}`}>
                  <span className="validation-code">{issue.code}</span>
                  <span className="validation-message" dir="auto">
                    {issue.message}
                  </span>
                  {issue.target_id ? (
                    <Button variant="ghost" onClick={() => onNavigate(issue)}>
                      {t("plannerGoToTopics")}
                    </Button>
                  ) : null}
                </li>
              ))}
            </ul>
          </div>
        );
      })}
    </section>
  );
}
