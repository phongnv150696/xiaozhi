"use client";

import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";
import { loadUserHistory, saveUserHistory } from "@/lib/userHistory";
import {
  BookOpen,
  ChevronUp,
  Cpu,
  CreditCard,
  Library,
  LogOut,
  MoreHorizontal,
  PanelLeftClose,
  PanelLeftOpen,
  Search,
  Sparkles,
  SquarePen,
  Trash2,
  User,
  Settings,
  HelpCircle,
  Database,
  UserCheck,
  Lock,
} from "lucide-react";
import { useAuthStore } from "@/lib/store";
import { useClickOutside } from "@/lib/useClickOutside";

type ConversationLike = {
  id: string;
  title: string;
  preview?: string;
};

type ChatSidebarProps = {
  isOpen?: boolean;
  onClose?: () => void;
  onToggle?: () => void;
  user?: any;
  onNewConversation?: () => void;
  onNavigate?: () => void;
  ragMode?: boolean;
  onRagModeChange?: (enabled: boolean) => void;
  selectedDataset?: string;
  onDatasetChange?: (value: string) => void;
  history?: ConversationLike[];
  currentConvId?: string | null;
  onDeleteConversation?: (id: string, event: React.MouseEvent) => void;
  onOpenProfile?: (tab?: string) => void;
  onLogout?: () => void;
  showOverlay?: boolean;
};

function loadLocalHistory(userEmail?: string | null): ConversationLike[] {
  return loadUserHistory<ConversationLike>(userEmail);
}

function getInitials(user: any) {
  if (user?.fullName) {
    return user.fullName
      .split(" ")
      .map((part: string) => part[0])
      .join("")
      .substring(0, 2)
      .toUpperCase();
  }
  return (user?.email || "Admin User").charAt(0).toUpperCase();
}

export default function ChatSidebar({
  isOpen = true,
  onClose,
  onToggle,
  user,
  onNewConversation,
  onNavigate,
  ragMode = true,
  onRagModeChange,
  selectedDataset = "",
  onDatasetChange,
  history,
  currentConvId,
  onDeleteConversation,
  onOpenProfile,
  onLogout,
  showOverlay = true,
}: ChatSidebarProps) {
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const [showProfileDropdown, setShowProfileDropdown] = useState(false);
  const profileRef = useClickOutside<HTMLDivElement>(() => {
    setShowProfileDropdown(false);
  }, showProfileDropdown);
  const [localHistory, setLocalHistory] = useState<ConversationLike[]>([]);
  const [searchOpen, setSearchOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");

  const storeUser = useAuthStore((state) => state.user);
  const activeUser = user || storeUser;
  const isPro = Boolean(activeUser?.billing?.plan === 'pro' || (activeUser?.billing?.total_topup_usd && activeUser.billing.total_topup_usd > 0));

  useEffect(() => {
    if (history) return;
    const refresh = () => setLocalHistory(loadLocalHistory(activeUser?.email));
    refresh();
    window.addEventListener("conversation-updated", refresh);
    return () => window.removeEventListener("conversation-updated", refresh);
  }, [history, activeUser?.email]);

  const conversations = history || localHistory;
  const activeConvId = currentConvId ?? searchParams.get("id");
  const activeDataset = selectedDataset || "";
  const compact = !isOpen;
  const normalizedSearch = searchQuery.trim().toLowerCase();
  const filteredConversations = normalizedSearch
    ? conversations.filter((conv) => {
      const title = (conv.title || "").toLowerCase();
      const preview = (conv.preview || "").toLowerCase();
      return title.includes(normalizedSearch) || preview.includes(normalizedSearch);
    })
    : conversations;

  const navItemClass = (active: boolean) =>
    `flex h-10 items-center rounded-xl text-xs font-semibold transition-colors ${compact ? "justify-center px-0 w-10 mx-auto" : "gap-2.5 px-3 w-full"
    } ${active ? "bg-surface-container-highest text-on-surface" : "text-on-surface-variant hover:bg-surface-container-high/40 hover:text-on-surface"}`;

  const handleNewConversation = () => {
    onNavigate?.();
    if (onNewConversation) {
      onNewConversation();
      return;
    }
    router.push("/chat");
  };

  const handleDeleteConversation = (id: string, event: React.MouseEvent) => {
    if (onDeleteConversation) {
      onDeleteConversation(id, event);
      return;
    }
    event.stopPropagation();
    const nextHistory = conversations.filter((conv) => conv.id !== id);
    setLocalHistory(nextHistory);
    saveUserHistory(nextHistory, activeUser?.email);
    window.dispatchEvent(new Event("conversation-updated"));
    if (activeConvId === id) {
      router.push("/chat");
    }
  };

  return (
    <>
      {showOverlay && isOpen && (
        <div onClick={onClose} className="fixed inset-0 z-30 bg-black/60 md:hidden" />
      )}

      <aside
        className={`relative flex h-full flex-shrink-0 flex-col border-r border-outline-variant bg-surface-container-low transition-all duration-300 ease-in-out w-full`}
      >
        <div className={`flex items-center p-3.5 ${compact ? "flex-col gap-2 justify-center" : "justify-between"}`}>
          {!compact ? (
            <>
              <Link href="/chat" className="flex items-center gap-2 hover:opacity-90 min-w-0" title="ChatGPT">
                <div className="flex h-8 w-8 items-center justify-center rounded-xl border border-outline bg-surface text-on-surface shadow-sm flex-shrink-0">
                  <Sparkles className="h-4 w-4 text-on-surface" />
                </div>
                <span className="text-sm font-bold leading-none tracking-tight text-on-surface truncate">ChatGPT</span>
              </Link>
              <button
                type="button"
                onClick={onToggle || onClose}
                className="rounded-lg p-1.5 text-on-surface-variant hover:bg-surface-container hover:text-on-surface transition-colors flex-shrink-0"
                title="Thu nhỏ thanh bên"
              >
                <PanelLeftClose className="h-4.5 w-4.5" />
              </button>
            </>
          ) : (
            <div className="flex flex-col items-center gap-2">
              <Link href="/chat" className="hover:opacity-90" title="ChatGPT">
                <div className="flex h-8 w-8 items-center justify-center rounded-xl border border-outline bg-surface text-on-surface shadow-sm">
                  <Sparkles className="h-4 w-4 text-on-surface" />
                </div>
              </Link>
              <button
                type="button"
                onClick={onToggle || onClose}
                className="rounded-lg p-1.5 text-on-surface-variant hover:bg-surface-container hover:text-on-surface transition-colors"
                title="Mở rộng thanh bên"
              >
                <PanelLeftOpen className="h-4.5 w-4.5" />
              </button>
            </div>
          )}
        </div>

        <div className="px-3 pb-2">
          <button
            onClick={handleNewConversation}
            className={`flex items-center rounded-xl border border-outline-variant text-xs text-on-surface outline-none hover:bg-surface-container-high/50 transition-colors ${compact ? "h-10 w-10 mx-auto justify-center px-0" : "w-full justify-between px-3.5 py-2.5"
              }`}
            title="Đoạn chat mới"
          >
            {!compact && <span className="font-semibold">Đoạn chat mới</span>}
            <SquarePen className="h-4 w-4 text-on-surface-variant" />
          </button>
        </div>

        <div className="space-y-0.5 px-3 py-1">
          <button
            type="button"
            onClick={() => {
              if (compact && onToggle) {
                onToggle();
                setSearchOpen(true);
              } else {
                setSearchOpen((prev) => !prev);
              }
            }}
            className={`w-full ${navItemClass(searchOpen && !compact)}`}
            title="Tìm kiếm đoạn chat"
          >
            <Search className="h-4 w-4 text-zinc-500" />
            {!compact && <span>Tìm kiếm đoạn chat</span>}
          </button>
          <Link href="/documents" onClick={onNavigate} className={navItemClass(pathname === "/documents")} title="Thư viện">
            <Library className={`h-4 w-4 ${pathname === "/documents" ? "text-white" : "text-zinc-500"}`} />
            {!compact && <span>Thư viện</span>}
          </Link>
          <Link href="/hardware" onClick={onNavigate} className={navItemClass(pathname === "/hardware")} title="Quản lý thiết bị">
            <Cpu className={`h-4 w-4 ${pathname === "/hardware" ? "text-white" : "text-zinc-500"}`} />
            {!compact && <span>Quản lý thiết bị</span>}
          </Link>
          <div className={navItemClass(false)} title="Thêm">
            <MoreHorizontal className="h-4 w-4 text-zinc-500" />
            {!compact && <span>Thêm</span>}
          </div>
        </div>

        {!compact && (
          <>
            <div className="mx-3 my-2 h-[1px] bg-outline-variant/60" />

            {searchOpen && (
              <div className="px-3 pb-3">
                <div className="flex items-center gap-2 rounded-xl border border-outline-variant bg-surface px-3 py-2">
                  <Search className="h-3.5 w-3.5 flex-shrink-0 text-on-surface-variant" />
                  <input
                    value={searchQuery}
                    onChange={(event) => setSearchQuery(event.target.value)}
                    placeholder="Tìm kiếm đoạn chat"
                    className="min-w-0 flex-1 bg-transparent text-xs font-semibold text-on-surface outline-none placeholder:text-on-surface-variant/40"
                    autoFocus
                  />
                  {searchQuery && (
                    <button
                      type="button"
                      onClick={() => setSearchQuery("")}
                      className="text-[10px] font-bold text-on-surface-variant hover:text-on-surface"
                    >
                      Xóa
                    </button>
                  )}
                </div>
              </div>
            )}

            <div className="px-3 pb-2">
              <label className="mb-1.5 block px-1 text-[9px] font-black uppercase tracking-wider text-on-surface-variant">
                Nguồn tri thức
              </label>
              <div className="flex rounded-lg border border-outline-variant bg-surface p-0.5">
                <button
                  onClick={() => onRagModeChange?.(true)}
                  className={`flex-1 rounded-md px-2 py-1.5 text-[10px] font-bold ${ragMode ? "bg-surface-container-highest text-on-surface" : "text-on-surface-variant hover:text-on-surface"
                    }`}
                >
                  Tra cứu tài liệu
                </button>
                <button
                  onClick={() => onRagModeChange?.(false)}
                  className={`flex-1 rounded-md px-2 py-1.5 text-[10px] font-bold ${!ragMode ? "bg-surface-container-highest text-on-surface" : "text-on-surface-variant hover:text-on-surface"
                    }`}
                >
                  Model GPT
                </button>
              </div>
            </div>

            <div className="px-3 pb-2">
              <label className="mb-1 block px-1 text-[9px] font-black uppercase tracking-wider text-on-surface-variant">
                Tìm trong phạm vi
              </label>
              <select
                value={activeDataset}
                onChange={(e) => onDatasetChange?.(e.target.value)}
                disabled={!ragMode}
                className="w-full cursor-pointer rounded-lg border border-outline-variant bg-surface p-2 text-xs font-semibold text-on-surface outline-none focus:border-outline disabled:cursor-not-allowed disabled:opacity-40"
              >
                <option value="">Toàn bộ Cơ sở tri thức</option>
                <option value="chinh_tri">Tài liệu Chính trị</option>
                <option value="quan_su">Tài liệu Quân sự</option>
                <option value="hau_can">Tài liệu Hậu cần</option>
                <option value="ky_thuat">Tài liệu Kỹ thuật</option>
              </select>
            </div>

            <div className="flex-1 select-none space-y-1 overflow-y-auto px-3 py-2">
              <p className="mb-2 px-3 text-[9px] font-black uppercase tracking-wider text-on-surface-variant">
                {normalizedSearch ? "Kết quả tìm kiếm" : "Gần đây"}
              </p>
              {filteredConversations.length === 0 ? (
                <p className="px-2 py-4 text-center text-xs italic text-on-surface-variant">
                  {normalizedSearch ? "Không tìm thấy đoạn chat" : "Chưa có đoạn chat nào"}
                </p>
              ) : (
                filteredConversations.map((conv) => {
                  const isActive = activeConvId === conv.id;
                  return (
                    <div
                      key={conv.id}
                      onClick={() => {
                        router.push(`/chat?id=${conv.id}`);
                        setSearchOpen(false);
                        setSearchQuery("");
                        onNavigate?.();
                      }}
                      className={`group relative flex cursor-pointer items-center justify-between rounded-lg px-3 py-2 text-xs font-semibold ${isActive ? "bg-surface-container text-on-surface" : "text-on-surface-variant hover:bg-surface-container/55 hover:text-on-surface"
                        }`}
                    >
                      <div className="flex min-w-0 items-center gap-2 pr-6">
                        <BookOpen className={`h-3.5 w-3.5 flex-shrink-0 ${isActive ? "text-indigo-400" : "text-on-surface-variant"}`} />
                        <span className="truncate leading-normal">{conv.title}</span>
                      </div>
                      {(onDeleteConversation || !history) && (
                        <button
                          onClick={(event) => handleDeleteConversation(conv.id, event)}
                          className="absolute right-2 rounded p-0.5 text-on-surface-variant opacity-0 hover:bg-surface-container-high hover:text-red-500 group-hover:opacity-100"
                        >
                          <Trash2 className="h-3 w-3" />
                        </button>
                      )}
                    </div>
                  );
                })
              )}
            </div>
          </>
        )}

        <div ref={profileRef} className={`relative mt-auto border-t border-outline-variant bg-surface-container-low p-2`}>
          <button
            onClick={() => setShowProfileDropdown(!showProfileDropdown)}
            className={`flex items-center rounded-xl hover:bg-surface-container transition-colors text-left ${compact ? "justify-center p-1 w-10 h-10 mx-auto" : "w-full min-w-0 justify-between p-2"}`}
            title={activeUser?.email || "Admin User"}
          >
            <div className="flex items-center gap-2 min-w-0">
              {isPro ? (
                <div className="relative flex h-8 w-8 flex-shrink-0 items-center justify-center rounded-full bg-gradient-to-tr from-indigo-500 via-purple-500 to-pink-500 p-[1.5px] shadow-md shadow-indigo-500/20">
                  <div className="flex h-full w-full items-center justify-center rounded-full bg-surface-container text-xs font-black text-on-surface">
                    {getInitials(activeUser)}
                  </div>
                  <span className="absolute -bottom-0.5 -right-0.5 flex h-3.5 w-3.5 items-center justify-center rounded-full bg-gradient-to-tr from-indigo-500 to-pink-500 p-[1px] shadow-sm">
                    <span className="flex h-full w-full items-center justify-center rounded-full bg-zinc-950 text-[7px] font-black text-indigo-300">★</span>
                  </span>
                </div>
              ) : (
                <div className="flex h-8 w-8 flex-shrink-0 items-center justify-center rounded-full border border-outline bg-surface text-xs font-bold text-on-surface">
                  {getInitials(activeUser)}
                </div>
              )}
              {!compact && (
                <div className="flex-1 overflow-hidden">
                  <p className="truncate text-xs font-bold leading-tight text-on-surface">{activeUser?.fullName || "Admin User"}</p>
                  <span className={`mt-1 block text-[9px] font-extrabold leading-none ${isPro ? "text-indigo-400 bg-indigo-500/10 px-2 py-0.5 rounded-md border border-indigo-500/20 w-fit" : "text-on-surface-variant"}`}>
                    {isPro ? 'Pro' : 'Free'}
                  </span>
                </div>
              )}
            </div>
            {!compact && (
              <svg className="w-4 h-4 text-on-surface-variant flex-shrink-0" fill="none" stroke="currentColor" strokeWidth="2" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" d="M16 11V7a4 4 0 00-8 0v4M5 9h14l1 12H4L5 9z" />
              </svg>
            )}
          </button>

          {showProfileDropdown && (
            <div className={`absolute z-50 rounded-xl border border-outline-variant bg-surface p-1.5 text-xs text-on-surface-variant shadow-2xl space-y-1 ${compact ? "left-[76px] bottom-2 w-60" : "left-3 right-3 bottom-16"}`}>
              {/* Account Block */}
              <button
                onClick={() => {
                  onOpenProfile?.('profile');
                  setShowProfileDropdown(false);
                }}
                className="flex w-full items-center justify-between rounded-lg bg-surface-container p-2.5 hover:bg-surface-container-high transition-colors text-left text-on-surface"
              >
                <div className="flex items-center gap-2.5 min-w-0">
                  {isPro ? (
                    <div className="relative flex h-8 w-8 flex-shrink-0 items-center justify-center rounded-full bg-gradient-to-tr from-indigo-500 via-purple-500 to-pink-500 p-[1.5px] shadow-sm">
                      <div className="flex h-full w-full items-center justify-center rounded-full bg-surface-container text-[10px] font-black text-on-surface">
                        {getInitials(activeUser)}
                      </div>
                    </div>
                  ) : (
                    <div className="flex h-8 w-8 flex-shrink-0 items-center justify-center rounded-full border border-outline bg-surface text-[10px] font-bold text-on-surface">
                      {getInitials(activeUser)}
                    </div>
                  )}
                  <div className="min-w-0">
                    <p className="truncate text-xs font-bold text-on-surface leading-tight">
                      {activeUser?.fullName || "Admin User"}
                    </p>
                    <p className="text-[9px] text-on-surface-variant leading-tight mt-0.5">
                      {isPro ? "Pro" : "Free"}
                    </p>
                  </div>
                </div>
                <span className="text-on-surface-variant font-bold text-xs select-none ml-2">&gt;</span>
              </button>

              <div className="h-[1px] bg-outline-variant my-1" />

              {/* Menu items */}

              {activeUser?.role === 'admin' && (
                <button
                  onClick={() => {
                    onOpenProfile?.('users');
                    setShowProfileDropdown(false);
                  }}
                  className="flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-left text-on-surface-variant hover:bg-surface-container hover:text-on-surface transition-colors"
                >
                  <UserCheck className="h-3.5 w-3.5 text-emerald-400" />
                  <span>Phê duyệt tài khoản</span>
                </button>
              )}

              <button
                onClick={() => {
                  onOpenProfile?.('storage');
                  setShowProfileDropdown(false);
                }}
                className="flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-left text-on-surface-variant hover:bg-surface-container hover:text-on-surface transition-colors"
              >
                <Database className="h-3.5 w-3.5 text-indigo-400" />
                <span>Bộ nhớ lưu trữ</span>
              </button>

              <button
                onClick={() => {
                  onOpenProfile?.('profile');
                  setShowProfileDropdown(false);
                }}
                className="flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-left text-on-surface-variant hover:bg-surface-container hover:text-on-surface transition-colors"
              >
                <User className="h-3.5 w-3.5 text-indigo-400" />
                <span>Hồ sơ</span>
              </button>

              <button
                onClick={() => {
                  onOpenProfile?.('password');
                  setShowProfileDropdown(false);
                }}
                className="flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-left text-on-surface-variant hover:bg-surface-container hover:text-on-surface transition-colors"
              >
                <Lock className="h-3.5 w-3.5 text-indigo-400" />
                <span>Đổi mật khẩu</span>
              </button>

              <button
                onClick={() => {
                  onOpenProfile?.('general');
                  setShowProfileDropdown(false);
                }}
                className="flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-left text-on-surface-variant hover:bg-surface-container hover:text-on-surface transition-colors"
              >
                <Settings className="h-3.5 w-3.5 text-on-surface-variant/70" />
                <span>Cài đặt</span>
              </button>

              <div className="h-[1px] bg-outline-variant my-1" />

              <button
                onClick={() => {
                  onOpenProfile?.('help');
                  setShowProfileDropdown(false);
                }}
                className="flex w-full items-center justify-between rounded-lg px-3 py-2 text-left text-on-surface-variant hover:bg-surface-container hover:text-on-surface transition-colors"
              >
                <div className="flex items-center gap-2.5">
                  <HelpCircle className="h-3.5 w-3.5 text-on-surface-variant/70" />
                  <span>Trợ giúp</span>
                </div>
                <span className="text-on-surface-variant text-xs font-bold mr-1">&gt;</span>
              </button>

              {onLogout && (
                <button
                  onClick={onLogout}
                  className="flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-left text-on-surface-variant hover:bg-red-500/10 hover:text-red-500 transition-colors"
                >
                  <LogOut className="h-3.5 w-3.5 text-on-surface-variant/50" />
                  <span>Đăng xuất</span>
                </button>
              )}
            </div>
          )}
        </div>
      </aside>
    </>
  );
}
