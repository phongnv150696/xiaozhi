"use client";

import { useEffect, useState, Suspense } from "react";
import { usePathname, useRouter } from "next/navigation";
import ChatSidebar from "@/components/ChatSidebar";
import SettingsModal from "@/components/SettingsModal";
import { api } from "@/lib/api";
import { useDialog } from "@/lib/dialog";
import { useAuthStore, useUiStore } from "@/lib/store";

const FRAMED_ROUTES = new Set(["/chat", "/documents", "/hardware"]);

export default function AppFrame({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const { confirm } = useDialog();
  const { user, logout: logoutStore } = useAuthStore();
  const { ragMode, setRagMode, selectedDataset, setSelectedDataset } = useUiStore();
  const [isProfileModalOpen, setIsProfileModalOpen] = useState(false);
  const [profileModalTab, setProfileModalTab] = useState("general");
  const [isSidebarOpen, setIsSidebarOpen] = useState(true);

  const shouldFrame = FRAMED_ROUTES.has(pathname);

  useEffect(() => {
    if (typeof window !== "undefined") {
      const saved = localStorage.getItem("xiaozhi_sidebar_open");
      if (saved !== null) {
        setIsSidebarOpen(saved === "true");
      }
    }
  }, []);

  const handleToggleSidebar = () => {
    setIsSidebarOpen((prev) => {
      const next = !prev;
      if (typeof window !== "undefined") {
        localStorage.setItem("xiaozhi_sidebar_open", String(next));
      }
      return next;
    });
  };

  useEffect(() => {
    if (!shouldFrame) return;
    let mounted = true;
    api
      .getRagMode()
      .then((res) => {
        if (mounted && res && typeof res.rag_mode === "boolean") {
          setRagMode(res.rag_mode);
        }
      })
      .catch((err) => console.error("Failed to fetch RAG mode:", err));
    return () => {
      mounted = false;
    };
  }, [setRagMode, shouldFrame]);

  const handleRagModeChange = async (enabled: boolean) => {
    setRagMode(enabled);
    try {
      await api.saveRagMode(enabled);
    } catch (error) {
      console.error("Failed to save RAG mode:", error);
    }
  };

  const handleLogout = async () => {
    const ok = await confirm("Bạn có chắc chắn muốn đăng xuất không?", {
      title: "Đăng xuất",
      confirmText: "Đăng xuất",
    });
    if (!ok) return;
    try {
      await api.logout();
    } finally {
      logoutStore();
      router.push("/login");
    }
  };

  if (!shouldFrame) {
    return <>{children}</>;
  }

  return (
    <div className="flex h-screen w-screen overflow-hidden bg-background text-on-surface">
      <div
        className={`h-screen flex-shrink-0 transition-all duration-300 ease-in-out relative z-40 ${
          isSidebarOpen ? "w-[260px]" : "w-[72px]"
        }`}
      >
        <Suspense
          fallback={
            <div
              className={`h-screen bg-background-light border-r border-outline-variant/60 ${
                isSidebarOpen ? "w-[260px]" : "w-[72px]"
              }`}
            />
          }
        >
          <ChatSidebar
            isOpen={isSidebarOpen}
            onToggle={handleToggleSidebar}
            onClose={handleToggleSidebar}
            showOverlay={false}
            user={user}
            ragMode={ragMode}
            onRagModeChange={handleRagModeChange}
            selectedDataset={selectedDataset}
            onDatasetChange={setSelectedDataset}
            onOpenProfile={(tab) => {
              setProfileModalTab(tab || "general");
              setIsProfileModalOpen(true);
            }}
            onLogout={handleLogout}
          />
        </Suspense>
      </div>

      <SettingsModal
        isOpen={isProfileModalOpen}
        onClose={() => setIsProfileModalOpen(false)}
        initialTab={profileModalTab}
        ragMode={ragMode}
        onRagModeChange={handleRagModeChange}
      />

      <div className="flex-1 flex flex-col h-screen min-w-0 overflow-hidden relative">
        {children}
      </div>
    </div>
  );
}
