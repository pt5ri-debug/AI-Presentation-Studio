import { useCallback, useEffect, useState } from "react";
import type { ContentApproval, ContentPackageDetail, ReviewComment } from "@aps/contracts";

import { ApiError, type ApiClient } from "../../api/client";
import { translate, type Locale } from "../../i18n";
import { Button } from "../ui/Button";

export interface ReviewPanelProps {
  client: ApiClient;
  locale: Locale;
  detail: ContentPackageDetail;
  onNotify: (tone: "success" | "error", message: string) => void;
  onChanged: () => void;
}

export function ReviewPanel({
  client,
  locale,
  detail,
  onNotify,
  onChanged,
}: ReviewPanelProps) {
  const t = useCallback(
    (key: string, values?: Record<string, string | number>) => translate(locale, key, values),
    [locale],
  );
  const [approvals, setApprovals] = useState<ContentApproval[]>([]);
  const [comments, setComments] = useState<ReviewComment[]>([]);
  const [notes, setNotes] = useState("");
  const [commentBody, setCommentBody] = useState("");
  const [blocking, setBlocking] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const describe = useCallback(
    (err: unknown) =>
      err instanceof ApiError
        ? err.isNetworkError
          ? t("networkError")
          : err.message
        : t("contentActionFailed"),
    [t],
  );

  const load = useCallback(async () => {
    try {
      const [approvalItems, commentItems] = await Promise.all([
        client.listContentApprovals(detail.id),
        client.listContentComments(detail.id),
      ]);
      setApprovals(approvalItems);
      setComments(commentItems);
    } catch (err) {
      onNotify("error", describe(err));
    }
  }, [client, describe, detail.id, onNotify]);

  useEffect(() => {
    void load();
  }, [load]);

  const decide = useCallback(
    async (
      decision: "approved" | "rejected" | "revision_required",
      resolveErrors = false,
    ) => {
      setBusy(true);
      setBlocking(null);
      try {
        await client.approveContent(detail.id, {
          decision,
          notes,
          actor: "owner",
          resolve_errors: resolveErrors,
        });
        setNotes("");
        onNotify("success", t(`contentDecision_${decision}`));
        await load();
        onChanged();
      } catch (err) {
        if (err instanceof ApiError && err.status === 409) {
          setBlocking(err.message);
        } else {
          onNotify("error", describe(err));
        }
      } finally {
        setBusy(false);
      }
    },
    [client, describe, detail.id, load, notes, onChanged, onNotify, t],
  );

  const submitReview = useCallback(async () => {
    setBusy(true);
    try {
      await client.submitContentReview(detail.id);
      onNotify("success", t("contentSubmitted"));
      onChanged();
    } catch (err) {
      onNotify("error", describe(err));
    } finally {
      setBusy(false);
    }
  }, [client, describe, detail.id, onChanged, onNotify, t]);

  const addComment = useCallback(async () => {
    if (!commentBody.trim()) {
      return;
    }
    try {
      await client.addContentComment(detail.id, { body: commentBody, target_type: "package" });
      setCommentBody("");
      await load();
    } catch (err) {
      onNotify("error", describe(err));
    }
  }, [client, commentBody, describe, detail.id, load, onNotify]);

  return (
    <div className="content-stack">
      <section className="panel">
        <header className="panel-header">
          <h3>{t("contentApproval")}</h3>
          <span className="badge">{detail.status}</span>
        </header>
        <p className="setting-hint">
          {t("contentApprovalHint", {
            version: detail.current_version,
            status: detail.approval_status,
          })}
        </p>
        <div className="ai-actions">
          <Button variant="secondary" onClick={() => void submitReview()} disabled={busy}>
            {t("contentSubmitReview")}
          </Button>
          <Button variant="primary" onClick={() => void decide("approved")} disabled={busy}>
            {t("contentApprove")}
          </Button>
          <Button
            variant="secondary"
            onClick={() => void decide("revision_required")}
            disabled={busy}
          >
            {t("contentRequestRevision")}
          </Button>
          <Button variant="danger" onClick={() => void decide("rejected")} disabled={busy}>
            {t("contentReject")}
          </Button>
        </div>
        <label className="field">
          <span className="field-label">{t("contentReviewNotes")}</span>
          <textarea rows={2} value={notes} onChange={(event) => setNotes(event.target.value)} />
        </label>
        {blocking ? (
          <div className="banner banner-error" role="alert">
            <div>
              <strong>{blocking}</strong>
              <p className="banner-detail">{t("contentResolveToApprove")}</p>
            </div>
            <Button variant="ghost" onClick={() => void decide("approved", true)}>
              {t("contentApproveAnyway")}
            </Button>
          </div>
        ) : null}

        <ul className="content-list">
          {approvals.map((approval) => (
            <li key={approval.id} className="content-list-item">
              <div>
                <strong>
                  {approval.decision} · v{approval.version} · {approval.actor}
                </strong>
                <p className="setting-hint">
                  {approval.notes || "—"} · {new Date(approval.created_at).toLocaleString(locale)}
                </p>
              </div>
            </li>
          ))}
          {approvals.length === 0 ? (
            <li className="setting-hint">{t("contentNoApprovals")}</li>
          ) : null}
        </ul>
      </section>

      <section className="panel">
        <header className="panel-header">
          <h3>{t("contentComments")}</h3>
        </header>
        <ul className="content-list">
          {comments.map((comment) => (
            <li key={comment.id} className="content-list-item">
              <div>
                <strong>{comment.author}</strong>
                <p>{comment.body}</p>
                <p className="setting-hint">
                  {comment.target_type} · {comment.resolved ? t("contentResolved") : t("contentOpen")}
                </p>
              </div>
              {!comment.resolved ? (
                <Button
                  variant="ghost"
                  onClick={() =>
                    void client.resolveContentComment(comment.id).then(() => void load())
                  }
                >
                  {t("contentResolve")}
                </Button>
              ) : null}
            </li>
          ))}
          {comments.length === 0 ? (
            <li className="setting-hint">{t("contentNoComments")}</li>
          ) : null}
        </ul>
        <label className="field">
          <span className="field-label">{t("contentNewComment")}</span>
          <textarea
            rows={2}
            value={commentBody}
            onChange={(event) => setCommentBody(event.target.value)}
          />
        </label>
        <Button variant="secondary" onClick={() => void addComment()}>
          {t("contentAddComment")}
        </Button>
      </section>
    </div>
  );
}
