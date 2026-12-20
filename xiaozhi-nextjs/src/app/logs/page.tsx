"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import AppShell from "@/components/AppShell";
import TacticalCard from "@/components/TacticalCard";
import { useAuthStore } from "@/lib/store";
import { api } from "@/lib/api";
import { Circle, FileText } from "lucide-react";

export default function LogsPage() {
  const router = useRouter();
  const checkAuth = useAuthStore((state) => state.checkAuth);
  const [logs, setLogs] = useState<any[]>([]);

  useEffect(() => {
    if (!checkAuth()) {
      router.push("/login");
      return;
    }

    const fetchLogs = async () => {
      try {
        const data = await api.getSystemLogs();
        setLogs(data.logs || []);
      } catch (error) {
        console.error("Failed to fetch logs:", error);
      }
    };

    fetchLogs();
  }, [checkAuth, router]);

  const rightPanel = (
    <div className="space-y-4">
      <h2 className="text-sm font-semibold text-on-surface">Tóm tắt</h2>
      <div className="rounded-2xl border border-outline-variant/70 bg-surface-container p-3">
        <p className="text-xs text-on-surface-variant">Số log</p>
        <p className="mt-1 text-lg font-semibold text-on-surface">{logs.length}</p>
      </div>
      <div className="rounded-2xl border border-outline-variant/70 bg-surface-container p-3">
        <p className="text-xs text-on-surface-variant">Cập nhật</p>
        <p className="mt-1 text-sm text-on-surface">Realtime</p>
      </div>
    </div>
  );

  return (
    <AppShell rightPanel={rightPanel}>
      <TacticalCard title="System Logs" icon={<FileText className="h-4 w-4" />}>
        <div className="space-y-2">
          {logs.length > 0 ? (
            logs.map((log, index) => (
              <div
                key={index}
                className="p-3 bg-surface-container rounded flex items-start gap-3"
              >
                <Circle className="mt-0.5 h-3 w-3 text-primary" />
                <div className="flex-1">
                  <p className="text-sm text-on-surface">{log.message}</p>
                  <p className="text-xs text-on-surface-variant mt-1">
                    {log.timestamp}
                  </p>
                </div>
              </div>
            ))
          ) : (
            <div className="text-center py-12">
              <FileText className="mx-auto mb-4 h-14 w-14 text-on-surface-variant" />
              <p className="text-on-surface-variant">Chưa có log nào được ghi nhận</p>
            </div>
          )}
        </div>
      </TacticalCard>
    </AppShell>
  );
}
