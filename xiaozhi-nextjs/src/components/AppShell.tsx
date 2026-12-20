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
      {!isChat && (
        <div className="fixed left-0 top-0 z-50 h-screen">
          <Suspense fallback={<div className="w-[260px] h-screen bg-background-light border-r border-outline-variant/60" />}>
            <ChatSidebar
              showOverlay={false}
              user={user}
              onOpenProfile={(tab) => {
                setProfileModalTab(tab || "general");
                setIsProfileModalOpen(true);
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

      <main
        className={isChat ? "ml-0 h-screen" : "min-h-screen"}
        style={!isChat ? { marginLeft: 260 } : undefined}
      >
        {!isChat && <TopBar showSearch={topBarSearch} />}

        <div className={isChat ? "pt-0" : "pt-14"}>
          <div className={`mx-auto ${isChat ? "max-w-full px-0 py-0" : "max-w-[1440px] px-6 py-6"}`}>
            {rightPanel && !isChat ? (
              <div className="grid grid-cols-1 gap-6 lg:grid-cols-[minmax(0,1fr)_280px]">
                <section className="min-w-0">{children}</section>
                <aside className="hidden lg:block">
                  <div className="sticky top-20">{rightPanel}</div>
                </aside>
              </div>
            ) : (
              <section>{children}</section>
            )}
          </div>
        </div>
      </main>
    </div>
  );
}
