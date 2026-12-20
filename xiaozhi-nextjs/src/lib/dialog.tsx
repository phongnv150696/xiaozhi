"use client";

import { createContext, useCallback, useContext, useState } from "react";
import { AlertCircle, CheckCircle2, HelpCircle, Info, XCircle } from "lucide-react";

type DialogKind = "info" | "success" | "error" | "confirm";

type DialogState = {
  open: boolean;
  kind: DialogKind;
  title: string;
  message: string;
  confirmText: string;
  cancelText: string;
  resolver?: (value: boolean) => void;
};

type DialogContextValue = {
  alert: (message: string, options?: { title?: string; kind?: Exclude<DialogKind, "confirm"> }) => Promise<void>;
  confirm: (message: string, options?: { title?: string; confirmText?: string; cancelText?: string }) => Promise<boolean>;
};

const DialogContext = createContext<DialogContextValue | null>(null);

function inferKind(message: string): Exclude<DialogKind, "confirm"> {
  if (message.includes("❌") || /lỗi|thất bại/i.test(message)) return "error";
  if (message.includes("✅") || /thành công|đã gửi|đã cập nhật/i.test(message)) return "success";
  return "info";
}

function cleanMessage(message: string) {
  return message.replace(/^[✅❌]\s*/, "").trim();
}

function dialogIcon(kind: DialogKind) {
  if (kind === "success") return <CheckCircle2 className="h-5 w-5" />;
  if (kind === "error") return <XCircle className="h-5 w-5" />;
  if (kind === "confirm") return <HelpCircle className="h-5 w-5" />;
  return <Info className="h-5 w-5" />;
}

function accentClass(kind: DialogKind) {
  if (kind === "success") return "bg-emerald-500/10 text-emerald-600 dark:text-emerald-400";
  if (kind === "error") return "bg-red-500/10 text-red-600 dark:text-red-400";
  if (kind === "confirm") return "bg-amber-500/10 text-amber-600 dark:text-amber-400";
  return "bg-indigo-500/10 text-indigo-600 dark:text-indigo-400";
}

export function DialogProvider({ children }: { children: React.ReactNode }) {
  const [dialog, setDialog] = useState<DialogState>({
    open: false,
    kind: "info",
    title: "",
    message: "",
    confirmText: "OK",
    cancelText: "Hủy",
  });

  const close = useCallback((value: boolean) => {
    setDialog((current) => {
      current.resolver?.(value);
      return { ...current, open: false, resolver: undefined };
    });
  }, []);

  const alert = useCallback<DialogContextValue["alert"]>((message, options) => {
    const kind = options?.kind || inferKind(message);
    return new Promise<void>((resolve) => {
      setDialog({
        open: true,
        kind,
        title: options?.title || (kind === "error" ? "Có lỗi xảy ra" : kind === "success" ? "Thành công" : "Thông báo"),
        message: cleanMessage(message),
        confirmText: "Đóng",
        cancelText: "Hủy",
        resolver: () => resolve(),
      });
    });
  }, []);

  const confirm = useCallback<DialogContextValue["confirm"]>((message, options) => {
    return new Promise<boolean>((resolve) => {
      setDialog({
        open: true,
        kind: "confirm",
        title: options?.title || "Xác nhận",
        message,
        confirmText: options?.confirmText || "Xác nhận",
        cancelText: options?.cancelText || "Hủy",
        resolver: resolve,
      });
    });
  }, []);

  return (
    <DialogContext.Provider value={{ alert, confirm }}>
      {children}
      {dialog.open && (
        <div className="fixed inset-0 z-[200] flex items-center justify-center bg-black/80 p-4 backdrop-blur-sm">
          <div className="w-full max-w-sm rounded-2xl border border-outline-variant bg-surface p-6 shadow-2xl">
            <div className="flex items-start gap-3">
              <div className={`mt-0.5 rounded-xl p-2 ${accentClass(dialog.kind)}`}>
                {dialogIcon(dialog.kind)}
              </div>
              <div className="min-w-0 flex-1">
                <h3 className="text-base font-bold text-on-surface">{dialog.title}</h3>
                <p className="mt-2 whitespace-pre-line text-sm leading-relaxed text-on-surface-variant">
                  {dialog.message}
                </p>
              </div>
            </div>

            <div className="mt-6 flex justify-end items-center gap-2.5">
              {dialog.kind === "confirm" && (
                <button
                  type="button"
                  onClick={() => close(false)}
                  className="rounded-xl border border-outline bg-surface-container px-4 py-2 text-sm font-semibold text-on-surface-variant transition-colors hover:bg-surface-container-high hover:text-on-surface"
                >
                  {dialog.cancelText || "Hủy"}
                </button>
              )}
              <button
                type="button"
                onClick={() => close(true)}
                className={`rounded-xl px-5 py-2 text-sm font-bold text-white transition-all shadow-md ${
                  dialog.kind === "error" || dialog.kind === "confirm"
                    ? "bg-red-600 hover:bg-red-500"
                    : "bg-indigo-600 hover:bg-indigo-500"
                }`}
                style={{
                  backgroundColor: dialog.kind === "error" || dialog.kind === "confirm" ? "#dc2626" : "#4f46e5",
                  color: "#ffffff",
                  display: "inline-flex",
                  alignItems: "center",
                  justifyContent: "center",
                }}
              >
                {dialog.confirmText || (dialog.kind === "confirm" ? "Xác nhận" : "Đóng")}
              </button>
            </div>
          </div>
        </div>
      )}
    </DialogContext.Provider>
  );
}

export function useDialog() {
  const context = useContext(DialogContext);
  if (!context) {
    throw new Error("useDialog must be used within DialogProvider");
  }
  return context;
}
