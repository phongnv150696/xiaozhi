"use client";

import { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import {
  X,
  Settings,
  Smile,
  CreditCard,
  User,
  HelpCircle,
  CheckCircle2,
  Shield,
  Key,
  Volume2,
  Database,
  Sparkles,
  Loader2,
  UserCheck,
  Check,
  Ban,
  Trash2,
  Search,
  Clock,
  RefreshCw,
  Lock,
  Eye,
  EyeOff,
} from "lucide-react";
import { useAuthStore } from "@/lib/store";
import { api } from "@/lib/api";
import { useDialog } from "@/lib/dialog";
import { useTheme } from "@/components/ThemeProvider";

interface SettingsModalProps {
  isOpen: boolean;
  onClose: () => void;
  initialTab?: string;
  ragMode?: boolean;
  onRagModeChange?: (enabled: boolean) => void;
}

export default function SettingsModal({
  isOpen,
  onClose,
  initialTab = "general",
  ragMode = true,
  onRagModeChange,
}: SettingsModalProps) {
  const router = useRouter();
  const { user, logout: logoutStore } = useAuthStore();
  const { alert, confirm } = useDialog();
  const { theme, setTheme } = useTheme();
  const [activeTab, setActiveTab] = useState(initialTab === "personalization" ? "storage" : initialTab);

  // Storage stats settings
  const [documents, setDocuments] = useState<any[]>([]);
  const [totalStorageSize, setTotalStorageSize] = useState(0);
  const [storageLoading, setStorageLoading] = useState(false);

  // Bug Report settings
  const [isReportModalOpen, setIsReportModalOpen] = useState(false);
  const [reportContent, setReportContent] = useState("");
  const [sendingReport, setSendingReport] = useState(false);

  // TTS Voice settings
  const [selectedTtsVoice, setSelectedTtsVoice] = useState("hcm-diemmy");
  const [selectedTtsProvider, setSelectedTtsProvider] = useState("viettel_tts_provider");
  const [availableTtsVoices, setAvailableTtsVoices] = useState<any[]>([]);
  const [voiceSaveStatus, setVoiceSaveStatus] = useState("");
  const [checkingUpdate, setCheckingUpdate] = useState(false);
  const [updateStatus, setUpdateStatus] = useState("");

  // Change password state
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPasswords, setShowPasswords] = useState(false);
  const [passwordSaving, setPasswordSaving] = useState(false);
  const [passwordError, setPasswordError] = useState("");
  const [passwordStatus, setPasswordStatus] = useState("");

  // Admin user approval state
  const [adminUsers, setAdminUsers] = useState<any[]>([]);
  const [usersLoading, setUsersLoading] = useState(false);
  const [userFilter, setUserFilter] = useState<"all" | "pending" | "active" | "blocked">("all");
  const [searchUserQuery, setSearchUserQuery] = useState("");
  const [actionLoadingId, setActionLoadingId] = useState<number | null>(null);

  const isPro = Boolean(
    user?.billing?.plan === "pro" ||
    (user?.billing?.total_topup_usd && user.billing.total_topup_usd > 0)
  );

  useEffect(() => {
    if (isOpen) {
      setActiveTab(initialTab === "personalization" ? "storage" : initialTab);
    }
  }, [isOpen, initialTab]);

  useEffect(() => {
    if (!isOpen) return;
    const fetchTtsSettings = async () => {
      try {
        const ttsData = await api.getTtsVoiceConfig();
        if (ttsData && ttsData.voice) {
          setSelectedTtsVoice(ttsData.voice);
        }
        if (ttsData && ttsData.provider) {
          setSelectedTtsProvider(ttsData.provider);
        }
        if (ttsData && Array.isArray(ttsData.voices)) {
          setAvailableTtsVoices(ttsData.voices);
        }
      } catch (error) {
        console.error("Failed to load TTS settings in modal:", error);
      }
    };
    fetchTtsSettings();
  }, [isOpen]);

  useEffect(() => {
    if (!isOpen || activeTab !== "storage") return;
    const fetchStorageStats = async () => {
      setStorageLoading(true);
      try {
        const data = await api.getDocuments();
        const docs = data.documents || [];
        setDocuments(docs);
        const total = docs.reduce((acc: number, doc: any) => acc + (doc.size || 0), 0);
        setTotalStorageSize(total);
      } catch (error) {
        console.error("Failed to load documents for storage tab:", error);
      } finally {
        setStorageLoading(false);
      }
    };
    fetchStorageStats();
  }, [isOpen, activeTab]);

  const fetchUsers = async () => {
    setUsersLoading(true);
    try {
      const data = await api.getUsers();
      setAdminUsers(data.users || []);
    } catch (err: any) {
      console.error("Failed to load users:", err);
    } finally {
      setUsersLoading(false);
    }
  };

  useEffect(() => {
    if (!isOpen) return;
    if (user?.role === "admin") {
      fetchUsers();
    }
  }, [isOpen, user?.role, activeTab]);

  if (!isOpen) return null;

  const handleUpdateUserStatus = async (userId: number, newStatus: "active" | "blocked" | "pending") => {
    setActionLoadingId(userId);
    try {
      await api.updateUserStatus(String(userId), newStatus);
      setAdminUsers((prev) =>
        prev.map((u) => (u.id === userId ? { ...u, status: newStatus } : u))
      );
      const actionName =
        newStatus === "active"
          ? "Phê duyệt"
          : newStatus === "blocked"
            ? "Khóa"
            : "Chuyển về chờ duyệt";
      await alert(`${actionName} tài khoản thành công!`, { kind: "success" });
    } catch (err: any) {
      const msg = err.response?.data?.message || err.message || "Thao tác thất bại";
      await alert(`Lỗi: ${msg}`, { kind: "error" });
    } finally {
      setActionLoadingId(null);
    }
  };

  const handleDeleteUser = async (userId: number, userIdentifier: string) => {
    const ok = await confirm(`Bạn có chắc chắn muốn xóa vĩnh viễn tài khoản "${userIdentifier}"?`, {
      title: "Xóa tài khoản",
      confirmText: "Xóa vĩnh viễn",
    });
    if (!ok) return;

    setActionLoadingId(userId);
    try {
      await api.deleteUser(String(userId));
      setAdminUsers((prev) => prev.filter((u) => u.id !== userId));
      await alert(`Đã xóa tài khoản thành công!`, { kind: "success" });
    } catch (err: any) {
      const msg = err.response?.data?.message || err.message || "Xóa thất bại";
      await alert(`Lỗi: ${msg}`, { kind: "error" });
    } finally {
      setActionLoadingId(null);
    }
  };

  const handleSelectTtsVoice = async (voice: string, provider: string) => {
    setSelectedTtsVoice(voice);
    setSelectedTtsProvider(provider);
    setVoiceSaveStatus("Đang lưu...");
    try {
      const response = await api.saveTtsVoice(voice, provider);
      setVoiceSaveStatus(
        response?.requires_restart
          ? "Đã lưu, cần restart voice server"
          : "Đã lưu thành công!"
      );
    } catch (error) {
      console.error("Failed to save TTS voice:", error);
      setVoiceSaveStatus("Lưu thất bại");
    }
    setTimeout(() => setVoiceSaveStatus(""), 3000);
  };

  const handleCheckUpdate = () => {
    setCheckingUpdate(true);
    setUpdateStatus("");
    setTimeout(() => {
      setCheckingUpdate(false);
      setUpdateStatus("Ứng dụng của bạn đã được cập nhật bản mới nhất.");
    }, 1500);
  };

  const handleChangePassword = async (e: React.FormEvent) => {
    e.preventDefault();
    setPasswordError("");
    setPasswordStatus("");

    if (!currentPassword || !newPassword || !confirmPassword) {
      setPasswordError("Vui lòng nhập đầy đủ mật khẩu hiện tại, mật khẩu mới và xác nhận.");
      return;
    }
    if (newPassword.length < 8) {
      setPasswordError("Mật khẩu mới cần tối thiểu 8 ký tự.");
      return;
    }
    if (!/[A-Za-z]/.test(newPassword) || !/\d/.test(newPassword)) {
      setPasswordError("Mật khẩu mới cần có ít nhất một chữ cái và một chữ số.");
      return;
    }
    if (newPassword !== confirmPassword) {
      setPasswordError("Xác nhận mật khẩu mới không khớp.");
      return;
    }
    if (newPassword === currentPassword) {
      setPasswordError("Mật khẩu mới phải khác mật khẩu hiện tại.");
      return;
    }

    setPasswordSaving(true);
    try {
      await api.changePassword(currentPassword, newPassword);
      setPasswordStatus("Đổi mật khẩu thành công. Vui lòng đăng nhập lại.");
      setCurrentPassword("");
      setNewPassword("");
      setConfirmPassword("");
      await alert("Đổi mật khẩu thành công! Vui lòng đăng nhập lại bằng mật khẩu mới.", { kind: "success" });
      logoutStore();
      onClose();
      router.push("/login");
    } catch (err: any) {
      const msg =
        err.response?.data?.error ||
        err.response?.data?.message ||
        "Không thể đổi mật khẩu. Vui lòng thử lại.";
      setPasswordError(msg);
    } finally {
      setPasswordSaving(false);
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
      onClose();
    }
  };

  const formatBytes = (bytes: number) => {
    if (bytes === 0) return "0 B";
    const k = 1024;
    const sizes = ["B", "KB", "MB", "GB"];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + " " + sizes[i];
  };

  const pendingCount = adminUsers.filter((u) => u.status === "pending").length;
  const activeCount = adminUsers.filter((u) => u.status === "active").length;
  const blockedCount = adminUsers.filter((u) => u.status === "blocked").length;

  const filteredUsers = adminUsers.filter((u) => {
    if (userFilter !== "all" && u.status !== userFilter) return false;
    if (searchUserQuery.trim()) {
      const q = searchUserQuery.toLowerCase();
      const matchEmail = (u.email || "").toLowerCase().includes(q);
      const matchName = (u.full_name || "").toLowerCase().includes(q);
      if (!matchEmail && !matchName) return false;
    }
    return true;
  });

  const menuItems = [
    { id: "general", label: "Chung", icon: Settings },
    ...(user?.role === "admin"
      ? [{ id: "users", label: "Phê duyệt tài khoản", icon: UserCheck, badge: pendingCount }]
      : []),
    { id: "storage", label: "Bộ nhớ lưu trữ", icon: Database },
    { id: "billing", label: "Thanh toán", icon: CreditCard },
    { id: "profile", label: "Hồ sơ", icon: User },
    { id: "password", label: "Đổi mật khẩu", icon: Lock },
    { id: "help", label: "Trợ giúp", icon: HelpCircle },
  ];

  return (
    <div className="fixed inset-0 z-[120] flex items-center justify-center bg-black/80 backdrop-blur-sm p-2 sm:p-4">
      {/* Modal Container */}
      <div className="w-full max-w-4xl h-[90dvh] sm:h-[600px] md:h-[560px] rounded-2xl border border-outline-variant bg-surface overflow-hidden flex flex-col md:flex-row shadow-2xl relative animate-fade-in-up text-on-surface">

        {/* Left Sidebar */}
        <div className="w-full md:w-60 bg-surface-container-low border-b md:border-b-0 md:border-r border-outline-variant/60 p-3 sm:p-4 flex flex-col justify-between flex-shrink-0 select-none">
          <div>
            {/* Header / Close button */}
            <div className="flex items-center justify-between mb-3 md:mb-6">
              <span className="text-[10px] font-black uppercase tracking-[0.2em] text-on-surface-variant">Thiết lập</span>
              <button
                onClick={onClose}
                className="p-1 rounded-lg text-on-surface-variant hover:bg-surface-container-high hover:text-on-surface transition-colors"
                title="Đóng cài đặt"
              >
                <X className="h-4.5 w-4.5" />
              </button>
            </div>

            {/* Nav list */}
            <nav className="flex gap-1 overflow-x-auto pb-1 md:block md:space-y-1 md:overflow-visible md:pb-0">
              {menuItems.map((item) => {
                const Icon = item.icon;
                const isActive = activeTab === item.id;
                return (
                  <button
                    key={item.id}
                    onClick={() => setActiveTab(item.id)}
                    className={`flex shrink-0 items-center justify-between gap-2 whitespace-nowrap rounded-xl px-3 py-2 text-xs font-semibold transition-colors md:w-full ${isActive
                      ? "bg-surface-container-highest text-on-surface"
                      : "text-on-surface-variant hover:bg-surface-container-high/45 hover:text-on-surface"
                      }`}
                  >
                    <div className="flex items-center gap-2 md:gap-3">
                      <Icon className={`h-4 w-4 ${isActive ? "text-indigo-400" : "text-on-surface-variant"}`} />
                      <span>{item.label}</span>
                    </div>
                    {Boolean(item.badge && item.badge > 0) && (
                      <span className="px-1.5 py-0.5 rounded-full bg-amber-500/20 text-amber-400 border border-amber-500/30 text-[9px] font-bold">
                        {item.badge}
                      </span>
                    )}
                  </button>
                );
              })}
            </nav>
          </div>

          {/* Bottom Logout in Sidebar */}
          <button
            onClick={handleLogout}
            className="mt-2 flex items-center gap-3 rounded-xl px-3 py-2 text-left text-xs font-semibold text-on-surface-variant transition-colors hover:bg-red-500/10 hover:text-red-500 md:mt-0"
          >
            <User className="h-4 w-4 text-on-surface-variant/70" />
            <span>Đăng xuất tài khoản</span>
          </button>
        </div>

        {/* Right Content Panel */}
        <div className="flex-1 min-w-0 p-4 sm:p-6 overflow-y-auto flex flex-col bg-surface">

          {/* Tab 1: General */}
          {activeTab === "general" && (
            <div className="space-y-6 text-on-surface">
              <div>
                <h3 className="text-base font-black text-on-surface">Chung</h3>
                <p className="text-[11px] text-on-surface-variant mt-0.5">Quản lý các thiết lập chung và cập nhật phần mềm.</p>
              </div>

              {/* Version & Update Block */}
              <div className="bg-surface-container rounded-xl border border-outline-variant p-4 flex items-center justify-between">
                <div>
                  <h4 className="text-xs font-bold text-on-surface">Bản cập nhật ứng dụng</h4>
                  <p className="text-[10px] text-on-surface-variant mt-1">Phiên bản hiện tại: 1.2026.133</p>
                </div>
                <button
                  onClick={handleCheckUpdate}
                  disabled={checkingUpdate}
                  className="px-3.5 py-1.5 rounded-lg border border-outline bg-surface hover:bg-surface-container text-[10px] font-bold text-on-surface transition-colors disabled:opacity-50"
                >
                  {checkingUpdate ? "Đang kiểm tra..." : "Kiểm tra bản cập nhật"}
                </button>
              </div>

              {updateStatus && (
                <p className="text-xs font-bold text-emerald-400">{updateStatus}</p>
              )}

              {/* Theme Settings */}
              <div className="space-y-2">
                <label className="text-xs font-bold text-on-surface-variant">Giao diện mặc định</label>
                <div className="grid grid-cols-2 gap-3 max-w-md">
                  <div
                    onClick={() => setTheme("dark")}
                    className={`border rounded-xl p-3 text-center cursor-pointer transition-colors ${theme === "dark"
                      ? "border-indigo-500/35 bg-indigo-500/5 text-indigo-400"
                      : "border-outline-variant bg-surface-container hover:border-outline text-on-surface-variant"
                      }`}
                  >
                    <p className={`text-xs font-black ${theme === "dark" ? "text-indigo-400" : "text-on-surface"}`}>Giao diện tối</p>
                    <p className={`text-[9px] font-semibold mt-0.5 ${theme === "dark" ? "text-indigo-400" : "text-on-surface-variant/60"}`}>
                      {theme === "dark" ? "Đã áp dụng" : "Áp dụng"}
                    </p>
                  </div>
                  <div
                    onClick={() => setTheme("light")}
                    className={`border rounded-xl p-3 text-center cursor-pointer transition-colors ${theme === "light"
                      ? "border-indigo-500/35 bg-indigo-500/5 text-indigo-400"
                      : "border-outline-variant bg-surface-container hover:border-outline text-on-surface-variant"
                      }`}
                  >
                    <p className={`text-xs font-black ${theme === "light" ? "text-indigo-400" : "text-on-surface"}`}>Giao diện sáng</p>
                    <p className={`text-[9px] font-semibold mt-0.5 ${theme === "light" ? "text-indigo-400" : "text-on-surface-variant/60"}`}>
                      {theme === "light" ? "Đã áp dụng" : "Áp dụng"}
                    </p>
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* Tab: Users Management (Admin only) */}
          {activeTab === "users" && (
            <div className="space-y-4 text-on-surface flex flex-col h-full">
              {/* Header tối giản */}
              <div className="flex items-center justify-between pb-1 border-b border-outline-variant/40">
                <div className="flex items-center gap-2">
                  <h3 className="text-sm font-bold text-on-surface">Phê duyệt tài khoản</h3>
                  {pendingCount > 0 && (
                    <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-amber-500/15 text-amber-400 border border-amber-500/25">
                      {pendingCount} chờ duyệt
                    </span>
                  )}
                </div>
                <div className="flex items-center gap-2">
                  <div className="relative">
                    <Search className="w-3.5 h-3.5 absolute left-2.5 top-1/2 -translate-y-1/2 text-on-surface-variant/60" />
                    <input
                      type="text"
                      value={searchUserQuery}
                      onChange={(e) => setSearchUserQuery(e.target.value)}
                      placeholder="Tìm tài khoản..."
                      className="w-40 bg-surface-container/60 rounded-lg pl-7 pr-2.5 py-1 text-xs text-on-surface border border-outline-variant/60 outline-none focus:border-outline placeholder:text-on-surface-variant/50"
                    />
                  </div>
                  <button
                    onClick={fetchUsers}
                    disabled={usersLoading}
                    className="p-1.5 rounded-lg border border-outline-variant/60 hover:bg-surface-container text-on-surface-variant hover:text-on-surface transition-colors"
                    title="Làm mới"
                  >
                    <RefreshCw className={`w-3.5 h-3.5 ${usersLoading ? "animate-spin" : ""}`} />
                  </button>
                </div>
              </div>

              {/* Bộ lọc tối giản dạng segment text */}
              <div className="flex items-center gap-4 text-xs font-semibold text-on-surface-variant border-b border-outline-variant/30 pb-2">
                {[
                  { id: "all", label: `Tất cả (${adminUsers.length})` },
                  { id: "pending", label: `Chờ duyệt (${pendingCount})`, highlight: pendingCount > 0 },
                  { id: "active", label: `Đã duyệt (${activeCount})` },
                  { id: "blocked", label: `Đã khóa (${blockedCount})` },
                ].map((tab) => (
                  <button
                    key={tab.id}
                    onClick={() => setUserFilter(tab.id as any)}
                    className={`transition-colors relative pb-1 ${userFilter === tab.id
                      ? "text-on-surface font-bold after:absolute after:bottom-[-9px] after:left-0 after:right-0 after:h-[2px] after:bg-indigo-400 after:rounded-full"
                      : tab.highlight
                        ? "text-amber-400 hover:text-amber-300"
                        : "hover:text-on-surface"
                      }`}
                  >
                    {tab.label}
                  </button>
                ))}
              </div>

              {/* Danh sách người dùng tối giản (Clean Row Cards) */}
              <div className="flex-1 overflow-y-auto space-y-2 pr-1">
                {usersLoading && adminUsers.length === 0 ? (
                  <div className="py-16 flex flex-col items-center justify-center text-on-surface-variant/70">
                    <Loader2 className="w-5 h-5 animate-spin text-indigo-400 mb-2" />
                    <span className="text-xs">Đang tải danh sách...</span>
                  </div>
                ) : filteredUsers.length === 0 ? (
                  <div className="py-16 text-center text-on-surface-variant/60 text-xs">
                    {searchUserQuery.trim()
                      ? "Không tìm thấy tài khoản phù hợp."
                      : userFilter === "pending"
                        ? "Không có tài khoản nào đang chờ phê duyệt."
                        : "Chưa có tài khoản nào."}
                  </div>
                ) : (
                  filteredUsers.map((u) => {
                    const isSelf = u.email === user?.email;
                    const isActing = actionLoadingId === u.id;
                    const initials = (u.full_name || u.email || "U")
                      .substring(0, 2)
                      .toUpperCase();

                    return (
                      <div
                        key={u.id}
                        className="flex items-center justify-between p-3 rounded-xl border border-outline-variant/50 bg-surface-container/30 hover:bg-surface-container/60 transition-colors"
                      >
                        {/* Thông tin bên trái */}
                        <div className="flex items-center gap-3 min-w-0">
                          <div className="w-8 h-8 rounded-full bg-surface-container-high border border-outline-variant flex items-center justify-center text-[11px] font-bold text-on-surface-variant shrink-0">
                            {initials}
                          </div>
                          <div className="min-w-0">
                            <div className="flex items-center gap-2">
                              <span className="text-xs font-semibold text-on-surface truncate select-all">
                                {u.email}
                              </span>
                              {u.role === "admin" && (
                                <span className="px-1.5 py-0.2 rounded text-[9px] font-black uppercase bg-purple-500/10 text-purple-400 border border-purple-500/20 whitespace-nowrap">
                                  Admin
                                </span>
                              )}
                            </div>
                            <div className="text-[11px] text-on-surface-variant/70 flex items-center gap-2 truncate mt-0.5">
                              {u.full_name && <span>{u.full_name}</span>}
                              {u.full_name && <span>•</span>}
                              <span>{u.created_at ? new Date(u.created_at).toLocaleDateString("vi-VN") : "—"}</span>
                            </div>
                          </div>
                        </div>

                        {/* Trạng thái & Thao tác bên phải */}
                        <div className="flex items-center gap-3 shrink-0 ml-3">
                          {/* Status pill không bao giờ wrap */}
                          {u.status === "pending" && (
                            <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[10px] font-semibold bg-amber-500/10 text-amber-400 border border-amber-500/20 whitespace-nowrap">
                              <span className="w-1.5 h-1.5 rounded-full bg-amber-400 animate-pulse" />
                              Chờ duyệt
                            </span>
                          )}
                          {u.status === "active" && (
                            <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[10px] font-semibold bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 whitespace-nowrap">
                              <span className="w-1.5 h-1.5 rounded-full bg-emerald-400" />
                              Hoạt động
                            </span>
                          )}
                          {u.status === "blocked" && (
                            <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[10px] font-semibold bg-rose-500/10 text-rose-400 border border-rose-500/20 whitespace-nowrap">
                              <span className="w-1.5 h-1.5 rounded-full bg-rose-400" />
                              Đã khóa
                            </span>
                          )}

                          {/* Hành động */}
                          {isSelf ? (
                            <span className="text-[11px] text-on-surface-variant/40 italic px-2">
                              (Bạn)
                            </span>
                          ) : isActing ? (
                            <Loader2 className="w-4 h-4 animate-spin text-indigo-400" />
                          ) : (
                            <div className="flex items-center gap-1">
                              {u.status === "pending" && (
                                <>
                                  <button
                                    onClick={() => handleUpdateUserStatus(u.id, "active")}
                                    className="px-2.5 py-1 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white font-semibold text-xs flex items-center gap-1 transition-colors shadow-sm"
                                  >
                                    <Check className="w-3.5 h-3.5" />
                                    Duyệt
                                  </button>
                                  <button
                                    onClick={() => handleDeleteUser(u.id, u.email)}
                                    className="p-1.5 rounded-lg text-on-surface-variant/60 hover:text-rose-400 hover:bg-rose-500/10 transition-colors"
                                    title="Xóa"
                                  >
                                    <Trash2 className="w-3.5 h-3.5" />
                                  </button>
                                </>
                              )}
                              {u.status === "active" && (
                                <>
                                  <button
                                    onClick={() => handleUpdateUserStatus(u.id, "blocked")}
                                    className="px-2 py-1 rounded-lg text-on-surface-variant hover:text-rose-400 hover:bg-rose-500/10 text-xs font-medium transition-colors"
                                    title="Khóa tài khoản"
                                  >
                                    Khóa
                                  </button>
                                  <button
                                    onClick={() => handleDeleteUser(u.id, u.email)}
                                    className="p-1.5 rounded-lg text-on-surface-variant/40 hover:text-rose-400 hover:bg-rose-500/10 transition-colors"
                                    title="Xóa"
                                  >
                                    <Trash2 className="w-3.5 h-3.5" />
                                  </button>
                                </>
                              )}
                              {u.status === "blocked" && (
                                <>
                                  <button
                                    onClick={() => handleUpdateUserStatus(u.id, "active")}
                                    className="px-2.5 py-1 rounded-lg text-emerald-400 hover:bg-emerald-500/10 text-xs font-semibold transition-colors"
                                    title="Mở khóa"
                                  >
                                    Mở khóa
                                  </button>
                                  <button
                                    onClick={() => handleDeleteUser(u.id, u.email)}
                                    className="p-1.5 rounded-lg text-on-surface-variant/40 hover:text-rose-400 hover:bg-rose-500/10 transition-colors"
                                    title="Xóa"
                                  >
                                    <Trash2 className="w-3.5 h-3.5" />
                                  </button>
                                </>
                              )}
                            </div>
                          )}
                        </div>
                      </div>
                    );
                  })
                )}
              </div>
            </div>
          )}

          {/* Tab 2: Storage */}
          {activeTab === "storage" && (
            <div className="space-y-6 text-on-surface">
              <div>
                <h3 className="text-base font-black text-on-surface">Bộ nhớ lưu trữ</h3>
                <p className="text-[11px] text-on-surface-variant mt-0.5">Quản lý dung lượng tài liệu RAG đã tải lên hệ thống.</p>
              </div>

              {/* Storage capacity visualization */}
              <div className="bg-surface-container rounded-xl border border-outline-variant p-4 space-y-5">

                {/* Storage Capacity */}
                <div className="space-y-2">
                  <div className="flex justify-between items-center text-xs font-bold">
                    <span className="text-on-surface-variant">Dung lượng tài liệu</span>
                    {storageLoading ? (
                      <span className="text-[10px] text-on-surface-variant flex items-center gap-1.5 font-bold">
                        <Loader2 className="w-3 h-3 animate-spin" /> Đang kiểm tra...
                      </span>
                    ) : (
                      <div className="flex items-center gap-2">
                        <span className="text-on-surface">
                          {formatBytes(totalStorageSize)} / {isPro ? "Vô hạn (Pro)" : "6 MB (Free)"}
                        </span>
                        {!isPro && (
                          <span className={`px-1.5 py-0.5 rounded text-[9px] font-bold ${totalStorageSize > 6 * 1024 * 1024
                            ? "bg-rose-500/10 text-rose-400 border border-rose-500/20"
                            : "bg-indigo-500/10 text-indigo-400 border border-indigo-500/20"
                            }`}>
                            {((totalStorageSize / (6 * 1024 * 1024)) * 100).toFixed(0)}% đã dùng
                          </span>
                        )}
                      </div>
                    )}
                  </div>

                  {/* Progress bar */}
                  <div className="w-full bg-surface-container-high rounded-full h-2 overflow-hidden">
                    <div
                      className={`h-2 rounded-full transition-all duration-500 ${!isPro && totalStorageSize > 6 * 1024 * 1024 ? "bg-rose-500" : "bg-indigo-550"
                        }`}
                      style={{
                        width: `${isPro ? Math.min(100, (totalStorageSize / (100 * 1024 * 1024)) * 100) : Math.min(100, (totalStorageSize / (6 * 1024 * 1024)) * 100)}%`
                      }}
                    />
                  </div>
                </div>

                {/* Divider */}
                {!isPro && <div className="border-t border-outline-variant/40 my-1" />}

                {/* File Count */}
                <div className="space-y-2">
                  <div className="flex justify-between items-center text-xs font-bold">
                    <span className="text-on-surface-variant">Số lượng tài liệu</span>
                    {storageLoading ? (
                      <span className="text-[10px] text-on-surface-variant flex items-center gap-1.5 font-bold">
                        <Loader2 className="w-3 h-3 animate-spin" /> Đang kiểm tra...
                      </span>
                    ) : (
                      <div className="flex items-center gap-2">
                        <span className="text-on-surface">
                          {documents.length} tệp / {isPro ? "Không giới hạn" : "tối đa 3"}
                        </span>
                        {!isPro && (
                          <span className={`px-1.5 py-0.5 rounded text-[9px] font-bold ${documents.length > 3
                            ? "bg-rose-500/10 text-rose-400 border border-rose-500/20"
                            : "bg-indigo-500/10 text-indigo-400 border border-indigo-500/20"
                            }`}>
                            {((documents.length / 3) * 100).toFixed(0)}% đã dùng
                          </span>
                        )}
                      </div>
                    )}
                  </div>

                  {/* Progress bar */}
                  <div className="w-full bg-surface-container-high rounded-full h-2 overflow-hidden">
                    <div
                      className={`h-2 rounded-full transition-all duration-500 ${!isPro && documents.length > 3 ? "bg-rose-500" : "bg-indigo-550"
                        }`}
                      style={{
                        width: `${isPro ? Math.min(100, (documents.length / 100) * 100) : Math.min(100, (documents.length / 3) * 100)}%`
                      }}
                    />
                  </div>
                </div>

              </div>
            </div>
          )}

          {/* Tab 3: Billing */}
          {activeTab === "billing" && (
            <div className="space-y-5 text-on-surface">
              <div className="flex items-center justify-between">
                <div>
                  <h3 className="text-base font-black text-on-surface">Thành toán</h3>
                  <p className="text-[11px] text-on-surface-variant mt-0.5">Thông tin đăng ký gói và lịch sử giao dịch.</p>
                </div>
              </div>

              {/* Plan Box */}
              <div className="bg-surface-container rounded-xl border border-outline-variant p-4 flex items-center justify-between">
                <div>
                  <h4 className="text-xs font-bold text-indigo-400 flex items-center gap-1">
                    <Sparkles className="w-3.5 h-3.5 fill-current" />
                    {isPro ? "Gói Pro (Plus)" : "Gói Standard (Free)"}
                  </h4>
                  <p className="text-[10px] text-on-surface-variant mt-2 leading-relaxed max-w-sm">
                    {isPro
                      ? "Bạn đang sở hữu đặc quyền Pro. Gói tự động gia hạn (10.000đ/tháng) vào ngày 8 thg 7, 2026."
                      : "Tài khoản của bạn đang áp dụng hạn mức gói Free (Tối đa 15 lượt chat/ngày, 3 tài liệu)."}
                  </p>
                </div>
                {isPro && (
                  <span className="px-2.5 py-1 rounded-lg bg-emerald-950/45 text-emerald-400 text-[10px] font-black border border-emerald-900/50 uppercase">
                    Hoạt động
                  </span>
                )}
              </div>

              {/* Payment History */}
              <div className="space-y-2">
                <h4 className="text-xs font-bold text-on-surface-variant">Lịch sử thanh toán</h4>
                <div className="border border-outline-variant rounded-xl overflow-hidden">
                  <table className="w-full text-left border-collapse bg-surface-container">
                    <thead>
                      <tr className="bg-surface-container-low border-b border-outline-variant text-[9px] font-black uppercase text-on-surface-variant">
                        <th className="p-3">Ngày</th>
                        <th className="p-3">Số tiền</th>
                        <th className="p-3">Trạng thái</th>
                        <th className="p-3 text-right">Hành động</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-outline-variant/40 text-[11px] font-semibold text-on-surface-variant">
                      {isPro ? (
                        <tr>
                          <td className="p-3 text-on-surface">8 thg 6, 2026</td>
                          <td className="p-3 text-on-surface">10.000 đ</td>
                          <td className="p-3">
                            <span className="bg-emerald-950/45 text-emerald-400 px-1.5 py-0.5 rounded text-[9px] font-black border border-emerald-900/50">Đã thanh toán</span>
                          </td>
                          <td className="p-3 text-right">
                            <button className="text-indigo-400 hover:underline">Xem</button>
                          </td>
                        </tr>
                      ) : (
                        <tr>
                          <td className="p-3" colSpan={4}>
                            <p className="text-center text-[10px] text-on-surface-variant/80 py-3 italic">Chưa có giao dịch thanh toán nào.</p>
                          </td>
                        </tr>
                      )}
                    </tbody>
                  </table>
                </div>
              </div>

              {/* Billing Info */}
              <div className="bg-surface-container rounded-xl border border-outline-variant p-4 space-y-2.5">
                <div className="flex justify-between items-center mb-1">
                  <span className="text-[10px] font-black uppercase tracking-wider text-on-surface-variant">Thông tin thanh toán</span>
                </div>
                <div className="grid grid-cols-3 text-xs leading-relaxed">
                  <span className="text-on-surface-variant">Họ và tên:</span>
                  <span className="col-span-2 text-on-surface font-bold">{user?.fullName || "Phong Nguyen"}</span>
                </div>
                <div className="grid grid-cols-3 text-xs leading-relaxed">
                  <span className="text-on-surface-variant">Phương thức:</span>
                  <span className="col-span-2 text-on-surface font-bold">{isPro ? "Chuyển khoản QR" : "Không có"}</span>
                </div>
              </div>
            </div>
          )}

          {/* Tab 4: Profile */}
          {activeTab === "profile" && (
            <div className="space-y-5 text-on-surface">
              <div>
                <h3 className="text-base font-black text-on-surface">Hồ sơ cá nhân</h3>
                <p className="text-[11px] text-on-surface-variant mt-0.5">Thông tin tài khoản chính và mã token tích hợp.</p>
              </div>

              <div className="grid grid-cols-3 gap-2 bg-surface-container p-4 rounded-xl border border-outline-variant text-xs">
                <div className="col-span-1 text-on-surface-variant flex flex-col gap-2.5">
                  <span>Họ và tên:</span>
                  <span>Email:</span>
                  <span>Vai trò hệ thống:</span>
                </div>
                <div className="col-span-2 text-on-surface font-bold flex flex-col gap-2.5">
                  <span className="truncate">{user?.fullName || "Chưa cập nhật"}</span>
                  <span className="truncate">{user?.email || "admin@xiaozhi.local"}</span>
                  <span className="flex items-center gap-1 text-indigo-400">
                    <Shield className="h-3.5 w-3.5" />
                    <span className="capitalize">{user?.role || "user"}</span>
                  </span>
                </div>
              </div>

              <div className="bg-surface-container-low/40 border border-outline-variant rounded-xl p-4">
                <h4 className="font-bold text-on-surface text-xs flex items-center gap-1.5 mb-2">
                  <Key className="h-4 w-4 text-indigo-400" />
                  Mã API Tích hợp (Token)
                </h4>
                <p className="text-[10px] text-on-surface-variant leading-relaxed mb-3">
                  Sử dụng Token này để gửi các yêu cầu WebSocket từ thiết bị nhúng ESP32 hoặc API ngoài.
                </p>
                <div className="flex items-center gap-2 bg-surface-container px-3 py-2.5 rounded-lg border border-outline-variant">
                  <code className="text-[10.5px] font-bold text-on-surface truncate flex-1 select-all">
                    {typeof window !== "undefined"
                      ? localStorage.getItem("xiaozhi_backend_url") || "http://localhost:5000"
                      : "http://localhost:5000"}
                  </code>
                </div>
              </div>
            </div>
          )}

          {/* Tab: Change Password */}
          {activeTab === "password" && (
            <div className="space-y-5 text-on-surface">
              <div>
                <h3 className="text-base font-black text-on-surface">Đổi mật khẩu tài khoản</h3>
                <p className="text-[11px] text-on-surface-variant mt-0.5">
                  Cập nhật mật khẩu đăng nhập cho tài khoản {user?.email || "của bạn"}.
                </p>
              </div>

              <form onSubmit={handleChangePassword} className="space-y-4 max-w-md">
                <div className="space-y-1.5">
                  <label className="text-xs font-bold text-on-surface-variant">Mật khẩu hiện tại</label>
                  <div className="flex items-center gap-2 rounded-xl border border-outline-variant bg-surface-container px-3.5 py-2.5 focus-within:border-outline">
                    <Lock className="h-4 w-4 flex-shrink-0 text-on-surface-variant/70" />
                    <input
                      type={showPasswords ? "text" : "password"}
                      value={currentPassword}
                      onChange={(e) => setCurrentPassword(e.target.value)}
                      placeholder="Nhập mật khẩu hiện tại"
                      autoComplete="current-password"
                      className="min-w-0 flex-1 bg-transparent text-xs font-medium text-on-surface outline-none placeholder:text-on-surface-variant/50"
                    />
                  </div>
                </div>

                <div className="space-y-1.5">
                  <label className="text-xs font-bold text-on-surface-variant">Mật khẩu mới</label>
                  <div className="flex items-center gap-2 rounded-xl border border-outline-variant bg-surface-container px-3.5 py-2.5 focus-within:border-outline">
                    <Lock className="h-4 w-4 flex-shrink-0 text-on-surface-variant/70" />
                    <input
                      type={showPasswords ? "text" : "password"}
                      value={newPassword}
                      onChange={(e) => setNewPassword(e.target.value)}
                      placeholder="Tối thiểu 8 ký tự, có chữ cái và số"
                      autoComplete="new-password"
                      className="min-w-0 flex-1 bg-transparent text-xs font-medium text-on-surface outline-none placeholder:text-on-surface-variant/50"
                    />
                  </div>
                </div>

                <div className="space-y-1.5">
                  <label className="text-xs font-bold text-on-surface-variant">Xác nhận mật khẩu mới</label>
                  <div className="flex items-center gap-2 rounded-xl border border-outline-variant bg-surface-container px-3.5 py-2.5 focus-within:border-outline">
                    <Lock className="h-4 w-4 flex-shrink-0 text-on-surface-variant/70" />
                    <input
                      type={showPasswords ? "text" : "password"}
                      value={confirmPassword}
                      onChange={(e) => setConfirmPassword(e.target.value)}
                      placeholder="Nhập lại mật khẩu mới"
                      autoComplete="new-password"
                      className="min-w-0 flex-1 bg-transparent text-xs font-medium text-on-surface outline-none placeholder:text-on-surface-variant/50"
                    />
                  </div>
                </div>

                <button
                  type="button"
                  onClick={() => setShowPasswords((prev) => !prev)}
                  className="inline-flex items-center gap-1.5 text-[11px] font-semibold text-on-surface-variant hover:text-on-surface transition-colors"
                >
                  {showPasswords ? <EyeOff className="h-3.5 w-3.5" /> : <Eye className="h-3.5 w-3.5" />}
                  {showPasswords ? "Ẩn mật khẩu" : "Hiện mật khẩu"}
                </button>

                {passwordError && (
                  <div className="rounded-xl border border-red-500/25 bg-red-500/10 px-3.5 py-2.5 text-xs font-semibold text-red-400">
                    {passwordError}
                  </div>
                )}
                {passwordStatus && (
                  <div className="rounded-xl border border-emerald-500/25 bg-emerald-500/10 px-3.5 py-2.5 text-xs font-semibold text-emerald-400">
                    {passwordStatus}
                  </div>
                )}

                <div className="rounded-xl border border-outline-variant bg-surface-container-low/40 p-3.5">
                  <p className="text-[10px] font-semibold leading-relaxed text-on-surface-variant">
                    Mật khẩu mới cần tối thiểu 8 ký tự, gồm ít nhất một chữ cái và một chữ số.
                    Sau khi đổi thành công, các phiên đăng nhập khác sẽ bị thu hồi và bạn cần đăng nhập lại.
                  </p>
                </div>

                <button
                  type="submit"
                  disabled={passwordSaving}
                  className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-on-surface px-4 py-2.5 text-xs font-black text-surface transition-all hover:bg-on-surface/90 active:scale-[0.99] disabled:cursor-not-allowed disabled:opacity-50 sm:w-auto"
                >
                  {passwordSaving ? (
                    <>
                      <Loader2 className="h-4 w-4 animate-spin" />
                      Đang cập nhật...
                    </>
                  ) : (
                    <>
                      <Lock className="h-4 w-4" />
                      Đổi mật khẩu
                    </>
                  )}
                </button>
              </form>
            </div>
          )}

          {/* Tab 5: Help */}
          {activeTab === "help" && (
            <div className="space-y-5 text-on-surface">
              <div>
                <h3 className="text-base font-black text-on-surface">Trợ giúp & Hỗ trợ</h3>
                <p className="text-[11px] text-on-surface-variant mt-0.5">Tài liệu hướng dẫn và câu hỏi thường gặp.</p>
              </div>

              <div className="space-y-3 max-w-xl">
                <div className="bg-surface-container rounded-xl border border-outline-variant p-3.5">
                  <h4 className="text-xs font-bold text-on-surface">Làm thế nào để kết nối ESP32 với hệ thống?</h4>
                  <p className="text-[10px] text-on-surface-variant mt-1.5 leading-relaxed">
                    Bạn sao chép mã API Tích hợp trong tab <b>Hồ sơ</b> và điền vào trường token trong tệp cấu hình WiFi của thiết bị ESP32. Đảm bảo thiết bị nằm cùng mạng LAN hoặc trỏ đúng IP máy chủ.
                  </p>
                </div>

                <div className="bg-surface-container rounded-xl border border-outline-variant p-3.5">
                  <h4 className="text-xs font-bold text-on-surface">Đơn hàng không tự động kích hoạt?</h4>
                  <p className="text-[10px] text-on-surface-variant mt-1.5 leading-relaxed">
                    Tính năng thanh toán gói đã được gỡ khỏi giao diện hiện tại.
                  </p>
                </div>

                <div className="bg-surface-container rounded-xl border border-outline-variant p-4 flex items-center justify-between">
                  <div>
                    <h4 className="text-xs font-bold text-on-surface">Gặp sự cố khi sử dụng?</h4>
                    <p className="text-[10px] text-on-surface-variant mt-1">Gửi báo cáo lỗi trực tiếp để ban quản trị hỗ trợ bạn.</p>
                  </div>
                  <button
                    onClick={() => setIsReportModalOpen(true)}
                    className="px-3.5 py-1.5 rounded-lg border border-red-500/20 bg-red-500/10 hover:bg-red-500/20 text-[10px] font-bold text-red-400 transition-colors"
                  >
                    Báo cáo lỗi
                  </button>
                </div>
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Bug Report Modal */}
      {isReportModalOpen && (
        <div className="fixed inset-0 z-[200] flex items-center justify-center bg-black/85 backdrop-blur-sm p-4">
          <div className="w-full max-w-md rounded-2xl border border-outline-variant bg-surface/95 p-6 shadow-2xl relative overflow-hidden backdrop-blur-md flex flex-col animate-fade-in-up text-on-surface">

            <button
              onClick={() => {
                setIsReportModalOpen(false);
                setReportContent("");
              }}
              className="absolute top-4 right-4 rounded-lg p-1 text-on-surface-variant hover:bg-surface-container hover:text-on-surface transition-colors"
              title="Đóng"
            >
              <X className="h-4 w-4" />
            </button>

            <h3 className="text-base font-black text-on-surface tracking-tight mb-4">
              Chuyện gì đã xảy ra?
            </h3>

            <textarea
              value={reportContent}
              onChange={(e) => setReportContent(e.target.value.substring(0, 2000))}
              placeholder="Hãy cho chúng tôi biết về sự cố bạn gặp phải"
              rows={6}
              className="w-full resize-none rounded-xl border border-outline-variant bg-surface-container px-4 py-3 text-xs text-on-surface outline-none focus:border-outline placeholder:text-on-surface-variant/70 leading-relaxed font-medium"
            />

            <div className="flex items-center justify-between mt-4">
              <span className="text-[10px] text-on-surface-variant font-bold">
                Đã sử dụng {reportContent.length}/2000 ký tự
              </span>
              <button
                onClick={async () => {
                  if (!reportContent.trim()) return;
                  setSendingReport(true);
                  // Simulate API call to send report
                  setTimeout(async () => {
                    setSendingReport(false);
                    await alert("Cảm ơn bạn đã gửi báo cáo lỗi! Chúng tôi sẽ xem xét sớm nhất.", { kind: "success" });
                    setIsReportModalOpen(false);
                    setReportContent("");
                  }, 1000);
                }}
                disabled={sendingReport || !reportContent.trim()}
                className="rounded-xl bg-on-surface hover:bg-on-surface/90 text-surface px-5 py-2 text-xs font-black transition-all active:scale-[0.98] disabled:opacity-50 disabled:cursor-not-allowed"
              >
                {sendingReport ? "Đang gửi..." : "Gửi"}
              </button>
            </div>

          </div>
        </div>
      )}
    </div>
  );
}
