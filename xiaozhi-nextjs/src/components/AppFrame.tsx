"use client";

import { useState, useEffect, Suspense } from "react";
import { usePathname, useRouter } from "next/navigation";
import ChatSidebar from "@/components/ChatSidebar";
import SettingsModal from "@/components/SettingsModal";
import { MobileSidebarContext } from "@/components/MobileSidebar";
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
  const [isMobileSidebarOpen, setIsMobileSidebarOpen] = useState(false);

  const shouldFrame = FRAMED_ROUTES.has(pathname);

  useEffect(() => {
    if (typeof window !== "undefined") {
      const saved = localStorage.getItem("xiaozhi_sidebar_open");
      if (saved !== null) {
        setIsSidebarOpen(saved === "true");
      }
    }
  }, []);

  useEffect(() => {
    setIsMobileSidebarOpen(false);
  }, [pathname]);

  useEffect(() => {
    if (!isMobileSidebarOpen) return;
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.body.style.overflow = previousOverflow;
    };
  }, [isMobileSidebarOpen]);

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
    <MobileSidebarContext.Provider value={{ openMobileSidebar: () => setIsMobileSidebarOpen(true) }}>
      <div className="flex h-screen w-full overflow-hidden bg-background text-on-surface">
        {isMobileSidebarOpen && (
          <button
            type="button"
            aria-label="Đóng thanh bên"
            onClick={() => setIsMobileSidebarOpen(false)}
            className="fixed inset-0 z-40 bg-black/50 backdrop-blur-[1px] lg:hidden"
          />
        )}

        <div
          className={`fixed left-0 top-0 z-50 h-screen w-[260px] max-w-[85vw] transition-transform duration-300 ease-in-out lg:hidden ${
            isMobileSidebarOpen ? "translate-x-0" : "-translate-x-full"
          }`}
        >
          <Suspense
            fallback={
              <div className="h-screen w-full bg-background-light border-r border-outline-variant/60" />
            }
          >
            <ChatSidebar
              isOpen={true}
              onToggle={() => setIsMobileSidebarOpen(false)}
              onClose={() => setIsMobileSidebarOpen(false)}
              onNavigate={() => setIsMobileSidebarOpen(false)}
              showOverlay={false}
              user={user}
              ragMode={ragMode}
              onRagModeChange={handleRagModeChange}
              selectedDataset={selectedDataset}
              onDatasetChange={setSelectedDataset}
              onOpenProfile={(tab) => {
                setProfileModalTab(tab || "general");
                setIsProfileModalOpen(true);
                setIsMobileSidebarOpen(false);
              }}
              onLogout={handleLogout}
            />
          </Suspense>
        </div>

        <div
          className={`relative z-40 hidden h-screen flex-shrink-0 transition-all duration-300 ease-in-out lg:block ${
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

        <div className="relative flex h-screen min-w-0 flex-1 flex-col overflow-hidden">
          {children}
        </div>
      </div>
    </MobileSidebarContext.Provider>
  );
}
