"use client";

import { useState, useEffect, Suspense } from "react";
import { useRouter, usePathname } from "next/navigation";
import ChatSidebar from "@/components/ChatSidebar";
import TopBar from "@/components/TopBar";
import SettingsModal from "@/components/SettingsModal";
import { useAuthStore } from "@/lib/store";
import { api } from "@/lib/api";
import { useDialog } from "@/lib/dialog";

export default function AppShell({
  children,
  rightPanel,
  topBarSearch,
}: {
  children: React.ReactNode;
  rightPanel?: React.ReactNode;
  topBarSearch?: boolean;
}) {
  const pathname = usePathname();
  const router = useRouter();
  const isChat = pathname === "/chat";
  const { confirm } = useDialog();

  const { user, logout: logoutStore } = useAuthStore();
  const [isProfileModalOpen, setIsProfileModalOpen] = useState(false);
  const [profileModalTab, setProfileModalTab] = useState("general");
  const [ragMode, setRagMode] = useState(true);
  const [isSidebarOpen, setIsSidebarOpen] = useState(false);

  useEffect(() => {
    setIsSidebarOpen(false);
  }, [pathname]);

  useEffect(() => {
    if (isChat || !isSidebarOpen) return;
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.body.style.overflow = previousOverflow;
    };
  }, [isChat, isSidebarOpen]);

  useEffect(() => {
    let mounted = true;
    api.getRagMode()
      .then((res) => {
        if (mounted && res && typeof res.rag_mode === "boolean") {
          setRagMode(res.rag_mode);
        }
      })
      .catch((err) => console.error("Failed to fetch RAG mode in AppShell:", err));
    return () => {
      mounted = false;
    };
  }, []);

  const handleRagModeChange = async (enabled: boolean) => {
    setRagMode(enabled);
    try {
      await api.saveRagMode(enabled);
    } catch (error) {
      console.error("Failed to save RAG mode in AppShell:", error);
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

  return (
    <div className="min-h-screen bg-background text-on-surface">
      {!isChat && isSidebarOpen && (
        <button
          type="button"
          aria-label="Đóng thanh bên"
          onClick={() => setIsSidebarOpen(false)}
          className="fixed inset-0 z-40 bg-black/50 backdrop-blur-[1px] lg:hidden"
        />
      )}

      {!isChat && (
        <div
          className={`fixed left-0 top-0 z-50 h-screen w-[260px] max-w-[85vw] transition-transform duration-300 ease-in-out lg:translate-x-0 ${
            isSidebarOpen ? "translate-x-0" : "-translate-x-full"
          }`}
        >
          <Suspense fallback={<div className="h-screen w-full bg-background-light border-r border-outline-variant/60" />}>
            <ChatSidebar
              showOverlay={false}
              onToggle={() => setIsSidebarOpen(false)}
              onClose={() => setIsSidebarOpen(false)}
              onNavigate={() => setIsSidebarOpen(false)}
              user={user}
              onOpenProfile={(tab) => {
                setProfileModalTab(tab || "general");
                setIsProfileModalOpen(true);
                setIsSidebarOpen(false);
              }}
              onLogout={handleLogout}
            />
          </Suspense>
        </div>
      )}

      {!isChat && (
        <SettingsModal
          isOpen={isProfileModalOpen}
          onClose={() => setIsProfileModalOpen(false)}
          initialTab={profileModalTab}
          ragMode={ragMode}
          onRagModeChange={handleRagModeChange}
        />
      )}

      <main className={isChat ? "ml-0 h-screen min-w-0" : "min-h-screen min-w-0 lg:ml-[260px]"}>
        {!isChat && <TopBar showSearch={topBarSearch} onOpenSidebar={() => setIsSidebarOpen(true)} />}

        <div className={isChat ? "pt-0" : "pt-14"}>
          <div className={`mx-auto ${isChat ? "max-w-full px-0 py-0" : "max-w-[1440px] px-4 py-4 sm:px-6 sm:py-6"}`}>
            {rightPanel && !isChat ? (
              <div className="grid min-w-0 grid-cols-1 gap-6 lg:grid-cols-[minmax(0,1fr)_280px]">
                <section className="min-w-0">{children}</section>
                <aside className="min-w-0">
                  <div className="lg:sticky lg:top-20">{rightPanel}</div>
                </aside>
              </div>
            ) : (
              <section className="min-w-0">{children}</section>
            )}
          </div>
        </div>
      </main>
    </div>
  );
}
