import { useEffect } from "react";

export type ToastTone = "success" | "error";

export interface ToastMessage {
  id: number;
  tone: ToastTone;
  message: string;
}

interface ToastProps {
  toast: ToastMessage | null;
  onDismiss: () => void;
  dismissLabel: string;
}

export function Toast({ toast, onDismiss, dismissLabel }: ToastProps) {
  useEffect(() => {
    if (!toast) {
      return;
    }
    const timer = setTimeout(onDismiss, 4000);
    return () => clearTimeout(timer);
  }, [toast, onDismiss]);

  if (!toast) {
    return null;
  }

  return (
    <div className={`toast toast-${toast.tone}`} role="status" aria-live="polite">
      <span>{toast.message}</span>
      <button type="button" className="toast-close" onClick={onDismiss} aria-label={dismissLabel}>
        ×
      </button>
    </div>
  );
}
