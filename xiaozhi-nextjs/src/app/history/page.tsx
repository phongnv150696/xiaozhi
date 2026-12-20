"use client";

import { useEffect, useState, useRef, useCallback } from "react";
import { useRouter } from "next/navigation";
import AppShell from "@/components/AppShell";
import TacticalCard from "@/components/TacticalCard";
import { useAuthStore } from "@/lib/store";
import { loadUserHistory, saveUserHistory } from "@/lib/userHistory";
import {
  History,
  MessageSquare,
  Search,
  Trash2,
  Clock,
  ChevronDown,
  ChevronUp,
  Check,
  X,
  AlertCircle,
} from "lucide-react";

// ─── Types ────────────────────────────────────────────────────────────────────
interface ChatMessage {
  id: string;
  type: "user" | "system";
  content: string;
  timestamp: string;
}

interface Conversation {
  id: string;
  title: string;
  preview: string;
  messages: ChatMessage[];
  created_at: string;
  updated_at: string;
  message_count: number;
}

// ─── Storage helper ───────────────────────────────────────────────────────────
function loadConversations(userEmail?: string | null): Conversation[] {
  return loadUserHistory<Conversation>(userEmail);
}

function saveConversations(convs: Conversation[], userEmail?: string | null) {
  try {
    saveUserHistory(convs, userEmail);
  } catch (e) {
    console.error("Failed to save conversations:", e);
  }
}

function generateId(): string {
  return Date.now().toString(36) + Math.random().toString(36).substring(2, 8);
}

function formatRelativeTime(dateStr: string): string {
  const now = Date.now();
  const date = new Date(dateStr).getTime();
  const diff = now - date;
  const mins = Math.floor(diff / 60000);
  const hours = Math.floor(diff / 3600000);
  const days = Math.floor(diff / 86400000);

  if (mins < 1) return "Vừa xong";
  if (mins < 60) return `${mins} phút trước`;
  if (hours < 24) return `${hours} giờ trước`;
  if (days < 7) return `${days} ngày trước`;
  return new Date(dateStr).toLocaleDateString("vi-VN");
}

// ─── Page Component ───────────────────────────────────────────────────────────
export default function HistoryPage() {
  const router = useRouter();
  const checkAuth = useAuthStore((state) => state.checkAuth);
  const user = useAuthStore((state) => state.user);
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [searchQuery, setSearchQuery] = useState("");
  const [expandedId, setExpandedId] = useState<string | null>(null);
  const [confirmDelete, setConfirmDelete] = useState<string | null>(null);

  useEffect(() => {
    if (!checkAuth()) router.push("/login");
  }, [checkAuth, router]);

  // Load conversations from localStorage
  const refresh = useCallback(() => {
    setConversations(loadConversations(user?.email));
  }, [user?.email]);

  useEffect(() => {
    refresh();
  }, [refresh]);

  // Listen for new conversations from chat page
  useEffect(() => {
    const handler = () => refresh();
    window.addEventListener("conversation-updated", handler);
    return () => window.removeEventListener("conversation-updated", handler);
  }, [refresh]);

  const handleDelete = (id: string) => {
    const updated = conversations.filter((c) => c.id !== id);
    saveConversations(updated, user?.email);
    setConversations(updated);
    setConfirmDelete(null);
    if (expandedId === id) setExpandedId(null);
  };

  const handleClearAll = () => {
    saveConversations([], user?.email);
    setConversations([]);
    setExpandedId(null);
  };

  // Filter conversations by search
  const filtered = searchQuery
    ? conversations.filter(
        (c) =>
          c.title.toLowerCase().includes(searchQuery.toLowerCase()) ||
          c.preview.toLowerCase().includes(searchQuery.toLowerCase()) ||
          c.messages.some((m) =>
            m.content.toLowerCase().includes(searchQuery.toLowerCase())
          )
      )
    : conversations;

  // Sort by updated_at descending
  filtered.sort(
    (a, b) => new Date(b.updated_at).getTime() - new Date(a.updated_at).getTime()
  );

  // ─── Stats ──────────────────────────────────────────────────────────────────
  const totalConversations = conversations.length;
  const totalMessages = conversations.reduce((sum, c) => sum + c.message_count, 0);
  const today = new Date().toDateString();
  const todayCount = conversations.filter(
    (c) => new Date(c.created_at).toDateString() === today
  ).length;

  // ─── Right Panel ────────────────────────────────────────────────────────────
  const rightPanel = (
    <div className="space-y-4">
      <h2 className="text-sm font-semibold text-on-surface">Thống kê</h2>

      <div className="rounded-2xl border border-outline-variant/70 bg-surface-container p-4">
        <div className="flex items-center gap-3 mb-3">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-primary/10">
            <History className="h-4 w-4 text-primary" />
          </div>
          <div>
            <p className="text-lg font-bold text-on-surface">{totalConversations}</p>
            <p className="text-[10px] font-medium uppercase tracking-wider text-on-surface-variant">
              Tổng hội thoại
            </p>
          </div>
        </div>
        <div className="space-y-2 text-xs">
          <div className="flex items-center justify-between">
            <span className="text-on-surface-variant">Hôm nay</span>
            <span className="font-semibold text-on-surface">{todayCount}</span>
          </div>
          <div className="flex items-center justify-between">
            <span className="text-on-surface-variant">Tổng tin nhắn</span>
            <span className="font-semibold text-on-surface">{totalMessages}</span>
          </div>
        </div>
      </div>

      {totalConversations > 0 && (
        <button
          onClick={handleClearAll}
          className="w-full rounded-2xl border border-red-200 bg-red-50 px-4 py-3 text-sm font-semibold text-red-600 transition-colors hover:bg-red-100 flex items-center justify-center gap-2"
        >
          <Trash2 className="h-4 w-4" />
          Xoá tất cả
        </button>
      )}

      <div className="rounded-2xl border border-outline-variant/70 bg-surface-container p-4">
        <p className="text-xs text-on-surface-variant leading-relaxed">
          Lịch sử hội thoại được lưu tự động trên trình duyệt. Dữ liệu không bị mất khi tải lại trang.
        </p>
      </div>
    </div>
  );

  return (
    <AppShell rightPanel={rightPanel}>
      <div className="space-y-4">
        {/* Search */}
        <div className="relative">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-on-surface-variant" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Tìm kiếm trong lịch sử hội thoại..."
            className="w-full rounded-2xl border border-outline-variant/70 bg-surface px-10 py-3 text-sm text-on-surface placeholder:text-on-surface-variant focus:outline-none focus:ring-2 focus:ring-primary/40 transition-all"
          />
          {searchQuery && (
            <button
              onClick={() => setSearchQuery("")}
              className="absolute right-3 top-1/2 -translate-y-1/2 text-on-surface-variant hover:text-on-surface transition-colors"
            >
              <X className="h-4 w-4" />
            </button>
          )}
        </div>

        {/* Conversation list */}
        {filtered.length === 0 ? (
          <div className="flex flex-col items-center justify-center py-20 text-center">
            <div className="flex h-16 w-16 items-center justify-center rounded-2xl bg-surface-container mb-4">
              <MessageSquare className="h-8 w-8 text-on-surface-variant" />
            </div>
            {searchQuery ? (
              <>
                <h2 className="text-lg font-semibold text-on-surface">Không tìm thấy</h2>
                <p className="mt-1 text-sm text-on-surface-variant">
                  Không có hội thoại nào khớp với từ khóa "{searchQuery}"
                </p>
              </>
            ) : (
              <>
                <h2 className="text-lg font-semibold text-on-surface">Chưa có hội thoại</h2>
                <p className="mt-1 text-sm text-on-surface-variant">
                  Lịch sử hội thoại sẽ xuất hiện sau khi bạn tra cứu tài liệu.
                </p>
              </>
            )}
          </div>
        ) : (
          <div className="space-y-2">
            {filtered.map((conv) => (
              <div
                key={conv.id}
                className="rounded-2xl border border-outline-variant/70 bg-surface overflow-hidden transition-all"
              >
                {/* Header */}
                <button
                  onClick={() =>
                    setExpandedId(expandedId === conv.id ? null : conv.id)
                  }
                  className="w-full flex items-center justify-between px-4 py-3.5 hover:bg-surface-container/50 transition-colors text-left"
                >
                  <div className="flex-1 min-w-0 mr-3">
                    <h3 className="text-sm font-semibold text-on-surface truncate">
                      {conv.title}
                    </h3>
                    <p className="text-xs text-on-surface-variant mt-0.5 truncate">
                      {conv.preview}
                    </p>
                    <div className="flex items-center gap-3 mt-1.5">
                      <span className="text-[10px] text-on-surface-variant flex items-center gap-1">
                        <MessageSquare className="h-3 w-3" />
                        {conv.message_count} tin nhắn
                      </span>
                      <span className="text-[10px] text-on-surface-variant flex items-center gap-1">
                        <Clock className="h-3 w-3" />
                        {formatRelativeTime(conv.updated_at)}
                      </span>
                    </div>
                  </div>
                  <div className="flex items-center gap-1 flex-shrink-0">
                    {confirmDelete === conv.id ? (
                      <>
                        <button
                          onClick={(e) => {
                            e.stopPropagation();
                            handleDelete(conv.id);
                          }}
                          className="p-1.5 rounded-lg bg-red-50 text-red-600 hover:bg-red-100 transition-colors"
                          title="Xác nhận xoá"
                        >
                          <Check className="h-3.5 w-3.5" />
                        </button>
                        <button
                          onClick={(e) => {
                            e.stopPropagation();
                            setConfirmDelete(null);
                          }}
                          className="p-1.5 rounded-lg bg-slate-100 text-slate-500 hover:bg-slate-200 transition-colors"
                          title="Huỷ"
                        >
                          <X className="h-3.5 w-3.5" />
                        </button>
                      </>
                    ) : (
                      <button
                        onClick={(e) => {
                          e.stopPropagation();
                          setConfirmDelete(conv.id);
                        }}
                        className="p-1.5 rounded-lg text-on-surface-variant hover:text-red-600 hover:bg-red-50 transition-colors"
                        title="Xoá hội thoại"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    )}
                    {expandedId === conv.id ? (
                      <ChevronUp className="h-4 w-4 text-on-surface-variant" />
                    ) : (
                      <ChevronDown className="h-4 w-4 text-on-surface-variant" />
                    )}
                  </div>
                </button>

                {/* Expanded messages */}
                {expandedId === conv.id && (
                  <div className="border-t border-outline-variant/70 bg-surface-container/30">
                    <div className="max-h-80 overflow-y-auto p-4 space-y-3">
                      {conv.messages.map((msg) => (
                        <div
                          key={msg.id}
                          className={`flex ${
                            msg.type === "user" ? "justify-end" : "justify-start"
                          }`}
                        >
                          <div
                            className={`max-w-[85%] rounded-2xl px-3.5 py-2.5 ${
                              msg.type === "user"
                                ? "bg-primary text-on-primary"
                                : "bg-surface-container border border-outline-variant/50"
                            }`}
                          >
                            <p className="text-sm whitespace-pre-wrap break-words">
                              {msg.content}
                            </p>
                            <p
                              className={`text-[10px] mt-1 ${
                                msg.type === "user"
                                  ? "text-primary-foreground/60"
                                  : "text-on-surface-variant"
                              }`}
                            >
                              {msg.timestamp}
                            </p>
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </AppShell>
  );
}
