"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import AppShell from "@/components/AppShell";
import TacticalCard from "@/components/TacticalCard";
import { useAuthStore } from "@/lib/store";
import { Activity, Gauge, Network as NetworkIcon, PlugZap, Wifi } from "lucide-react";

export default function NetworkPage() {
  const router = useRouter();
  const checkAuth = useAuthStore((state) => state.checkAuth);

  useEffect(() => {
    if (!checkAuth()) {
      router.push("/login");
    }
  }, [checkAuth, router]);

  const rightPanel = (
    <div className="space-y-4">
      <h2 className="text-sm font-semibold text-on-surface">Status</h2>
      <div className="rounded-2xl border border-outline-variant/70 bg-surface-container p-3">
        <p className="text-xs text-on-surface-variant">Kết nối</p>
        <p className="mt-1 text-sm font-medium text-on-surface">Connected</p>
      </div>
      <div className="rounded-2xl border border-outline-variant/70 bg-surface-container p-3">
        <p className="text-xs text-on-surface-variant">IP</p>
        <p className="mt-1 text-sm font-medium text-on-surface font-mono">192.168.1.10</p>
      </div>
    </div>
  );

  return (
    <AppShell rightPanel={rightPanel}>
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <TacticalCard title="Network Status" icon={<Wifi className="h-4 w-4" />}>
              <div className="space-y-3">
                <div className="flex items-center justify-between">
                  <span className="text-sm text-on-surface-variant">Status:</span>
                  <span className="tactical-badge success">
                    <span className="status-dot online"></span>
                    Connected
                  </span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-sm text-on-surface-variant">IP Address:</span>
                  <span className="text-sm text-on-surface font-mono">192.168.1.10</span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-sm text-on-surface-variant">Gateway:</span>
                  <span className="text-sm text-on-surface font-mono">192.168.1.1</span>
                </div>
              </div>
            </TacticalCard>

            <TacticalCard title="Connected Devices" icon={<PlugZap className="h-4 w-4" />}>
              <div className="space-y-2">
                <div className="p-2 bg-surface-container rounded flex items-center justify-between">
                  <span className="text-sm text-on-surface">ESP32-S3 #1</span>
                  <span className="status-dot online"></span>
                </div>
                <div className="p-2 bg-surface-container rounded flex items-center justify-between">
                  <span className="text-sm text-on-surface">ESP32-C3 #2</span>
                  <span className="status-dot offline"></span>
                </div>
              </div>
            </TacticalCard>

            <TacticalCard title="API Endpoints" icon={<NetworkIcon className="h-4 w-4" />}>
              <div className="space-y-2 font-mono text-xs">
                <div className="p-2 bg-surface-container-lowest rounded">
                  <span className="text-emerald-400">GET</span> /api/health
                </div>
                <div className="p-2 bg-surface-container-lowest rounded">
                  <span className="text-primary">POST</span> /api/search
                </div>
                <div className="p-2 bg-surface-container-lowest rounded">
                  <span className="text-emerald-400">GET</span> /api/documents
                </div>
              </div>
            </TacticalCard>

            <TacticalCard title="Bandwidth Usage" icon={<Gauge className="h-4 w-4" />}>
              <div className="space-y-3">
                <div>
                  <div className="flex items-center justify-between mb-2">
                    <span className="text-xs text-on-surface-variant">Upload</span>
                    <span className="text-xs text-on-surface">2.4 MB/s</span>
                  </div>
                  <div className="w-full bg-surface-container-highest h-2 rounded-full overflow-hidden">
                    <div className="bg-primary h-full w-[60%]"></div>
                  </div>
                </div>
                <div>
                  <div className="flex items-center justify-between mb-2">
                    <span className="text-xs text-on-surface-variant">Download</span>
                    <span className="text-xs text-on-surface">5.8 MB/s</span>
                  </div>
                  <div className="w-full bg-surface-container-highest h-2 rounded-full overflow-hidden">
                    <div className="bg-tertiary h-full w-[85%]"></div>
                  </div>
                </div>
              </div>
            </TacticalCard>
      </div>
    </AppShell>
  );
}
