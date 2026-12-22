"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import AppShell from "@/components/AppShell";
import TacticalCard from "@/components/TacticalCard";
import { useAuthStore } from "@/lib/store";
import api from "@/lib/api";
import { useDialog } from "@/lib/dialog";
import {
  Bot,
  CloudUpload,
  Key,
  Lightbulb,
  RefreshCw,
  CheckCircle2,
  Lock,
  Eye,
  EyeOff,
} from "lucide-react";

export default function SettingsPage() {
  const router = useRouter();
  const { checkAuth, logout: logoutStore } = useAuthStore();
  const { alert } = useDialog();
  const [selectedModel, setSelectedModel] = useState("auto");
  const [apiKey, setApiKey] = useState("");
  const [backendUrl, setBackendUrl] = useState("http://localhost:5000");
  const [isSavingModel, setIsSavingModel] = useState(false);
  const [availableModels, setAvailableModels] = useState<any[]>([]);
  const [hasApiKeyConfigured, setHasApiKeyConfigured] = useState(false);
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPasswords, setShowPasswords] = useState(false);
  const [isChangingPassword, setIsChangingPassword] = useState(false);
  const [passwordError, setPasswordError] = useState("");

  useEffect(() => {
    if (!checkAuth()) {
      router.push("/login");
    } else {
      loadModelConfig();
      // Load saved backend URL
      if (typeof window !== "undefined") {
        const savedUrl = localStorage.getItem("xiaozhi_backend_url");
        if (savedUrl) {
          setBackendUrl(savedUrl);
        }
      }
    }
  }, [checkAuth, router]);

  const loadModelConfig = async () => {
    try {
      const config = await api.getModelConfig();
      if (config.model) {
        setSelectedModel(config.model);
      }
      setHasApiKeyConfigured(!!config.has_api_key);
      
      const modelsData = await api.getAvailableModels();
      if (modelsData && modelsData.models) {
        setAvailableModels(modelsData.models);
      }
    } catch (error) {
      console.error("Failed to load model config:", error);
    }
  };

  const handleChangePassword = async () => {
    setPasswordError("");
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

    setIsChangingPassword(true);
    try {
      await api.changePassword(currentPassword, newPassword);
      setCurrentPassword("");
      setNewPassword("");
      setConfirmPassword("");
      await alert("Đổi mật khẩu thành công! Vui lòng đăng nhập lại bằng mật khẩu mới.", { kind: "success" });
      logoutStore();
      router.push("/login");
    } catch (error: any) {
      setPasswordError(
        error.response?.data?.error ||
          error.response?.data?.message ||
          "Không thể đổi mật khẩu. Vui lòng thử lại."
      );
    } finally {
      setIsChangingPassword(false);
    }
  };

  const handleSaveBackendUrl = () => {
    if (!backendUrl.trim()) {
      alert("Vui lòng nhập URL Backend", { kind: "error" });
      return;
    }
    try {
      localStorage.setItem("xiaozhi_backend_url", backendUrl.trim());
      alert("Lưu địa chỉ máy chủ thành công!\nTrang web sẽ tự động tải lại để áp dụng kết nối mới.", { kind: "success" })
        .then(() => window.location.reload());
    } catch (e) {
      alert("Lỗi khi lưu vào bộ nhớ trình duyệt.", { kind: "error" });
    }
  };

  return (
    <AppShell>
      <div className="mx-auto mt-8 max-w-2xl space-y-6">
        <div className="text-center mb-8">
          <h1 className="font-sans text-[26px] font-bold tracking-tight text-on-surface">
            Cấu hình Hệ thống Xiaozhi
          </h1>
          <p className="mt-2 text-sm font-medium text-on-surface-variant">
            Tùy chỉnh kết nối máy chủ và cấu hình mô hình trí tuệ nhân tạo (LLM).
          </p>
        </div>

        <div className="w-full space-y-6">
          {/* Card 1: API Model Config */}
          <TacticalCard title="Cấu hình AI Model" icon={<Bot className="h-4.5 w-4.5" />}>
            <div className="space-y-5">
              {/* Select Model */}
              <div>
                <label className="mb-2 flex items-center gap-2 text-xs font-semibold text-on-surface-variant">
                  <Bot className="h-4 w-4 text-indigo-500 dark:text-indigo-300" />
                  Chọn Mô hình (Model)
                </label>
                <select
                  value={selectedModel}
                  onChange={(e) => setSelectedModel(e.target.value)}
                  className="w-full rounded-xl border border-outline-variant bg-surface-container px-4 py-2.5 text-sm font-semibold text-on-surface outline-none transition-all focus:border-emerald-500 capitalize"
                >
                  {Object.keys(
                    availableModels.reduce((acc: any, model: any) => {
                      const provider = model.provider || 'others';
                      if (!acc[provider]) acc[provider] = [];
                      acc[provider].push(model);
                      return acc;
                    }, {})
                  ).map((provider) => (
                    <optgroup key={provider} label={provider === 'router' ? 'Định tuyến tự động' : provider}>
                      {availableModels
                        .filter((m) => (m.provider || 'others') === provider)
                        .map((model: any) => (
                          <option key={model.id} value={model.id}>
                            {model.name}
                          </option>
                        ))}
                    </optgroup>
                  ))}
                  {availableModels.length === 0 && (
                    <optgroup label="Tự động định tuyến (FreeLLMAPI)">
                      <option value="auto">Auto (Định tuyến thông minh)</option>
                      <option value="gemini-2.5-flash">Gemini 2.5 Flash</option>
                      <option value="deepseek/deepseek-v3.1:free">DeepSeek V3.1 (Free)</option>
                    </optgroup>
                  )}
                </select>
              </div>

              {/* API Key */}
              <div>
                <label className="mb-2 flex items-center gap-2 text-xs font-semibold text-on-surface-variant">
                  <Key className="h-4 w-4 text-indigo-500 dark:text-indigo-300" />
                  FreeLLMAPI Unified API Key (Tùy chọn)
                  {hasApiKeyConfigured && (
                    <span className="ml-auto flex items-center gap-1 text-[10px] font-bold uppercase text-emerald-600 dark:text-emerald-300">
                      <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-emerald-500 dark:bg-emerald-400" />
                      Đã cấu hình
                    </span>
                  )}
                </label>
                <input
                  type="password"
                  value={apiKey}
                  onChange={(e) => setApiKey(e.target.value)}
                  placeholder={hasApiKeyConfigured ? "•••••••••••••••• (Đã cấu hình cục bộ, nhập để thay đổi)" : "Nhập FreeLLMAPI Key (để trống nếu dùng mặc định)"}
                  className="w-full rounded-xl border border-outline-variant bg-surface-container px-4 py-2.5 text-sm font-medium text-on-surface placeholder:text-on-surface-variant/50 outline-none transition-all focus:border-emerald-500 disabled:cursor-not-allowed disabled:opacity-60"
                />
                <p className="mt-2 text-[11px] font-medium text-on-surface-variant">
                  Mô hình sẽ được gọi thông qua cổng FreeLLMAPI proxy (cổng 3001). Cấu hình API key các dịch vụ khác (như Groq, OpenRouter) trực tiếp trên trang quản trị FreeLLMAPI:{" "}
                  <a
                    href="http://localhost:3001"
                    target="_blank"
                    rel="noopener noreferrer"
                    className="font-bold text-indigo-550 dark:text-indigo-300 hover:underline"
                  >
                    http://localhost:3001
                  </a>
                </p>
              </div>

              {/* Important Note Card */}
              <div className="rounded-xl border border-outline-variant bg-surface-container-low/30 p-4">
                <div className="flex items-start gap-3">
                  <div className="rounded-lg border border-outline bg-surface-container-high p-1.5">
                    <Lightbulb className="h-4 w-4 text-indigo-500 dark:text-indigo-300" />
                  </div>
                  <div>
                    <p className="mb-1 text-xs font-bold text-on-surface">Thông tin vận hành</p>
                    <ul className="space-y-1 text-[11px] font-medium text-on-surface-variant">
                      <li className="flex items-start gap-1.5">
                        <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 flex-shrink-0 text-emerald-600 dark:text-emerald-300" />
                        <span>Các cuộc gọi LLM được định tuyến qua cổng FreeLLMAPI proxy an toàn.</span>
                      </li>
                      <li className="flex items-start gap-1.5">
                        <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 flex-shrink-0 text-emerald-600 dark:text-emerald-300" />
                        <span>Có chế độ tự động chuyển đổi sang Gemini trực tiếp làm phương án dự phòng nếu Proxy gặp sự cố.</span>
                      </li>
                    </ul>
                  </div>
                </div>
              </div>

              {/* Save Button */}
              <button
                onClick={async () => {
                  setIsSavingModel(true);
                  try {
                    const result = await api.saveModelConfig(selectedModel, apiKey);
                    await alert(`Lưu cấu hình thành công!\n\nModel hoạt động: ${selectedModel}`, { kind: "success" });
                    setApiKey(""); // Clear input key for security
                    loadModelConfig(); // Refresh state
                  } catch (error: any) {
                    await alert(`Lỗi: ${error.response?.data?.error || error.message}`, { kind: "error" });
                  } finally {
                    setIsSavingModel(false);
                  }
                }}
                disabled={isSavingModel}
                className="flex w-full items-center justify-center gap-2 rounded-xl bg-on-surface py-2.5 text-sm font-bold text-surface shadow-sm transition-all duration-150 hover:bg-on-surface/90 active:scale-[0.99] disabled:cursor-not-allowed disabled:opacity-50"
              >
                {isSavingModel ? (
                  <>
                    <RefreshCw className="h-4 w-4 animate-spin" />
                    <span>Đang cập nhật...</span>
                  </>
                ) : (
                  <>
                    <CloudUpload className="h-4 w-4" />
                    <span>Lưu cấu hình</span>
                  </>
                )}
              </button>
            </div>
          </TacticalCard>

          {/* Card 2: Backend connection config */}
          <TacticalCard title="Cấu hình Kết nối Máy chủ (Backend URL)" icon={<RefreshCw className="h-4.5 w-4.5" />}>
            <div className="space-y-5">
              <div>
                <label className="mb-2 flex items-center gap-2 text-xs font-semibold text-on-surface-variant">
                  Địa chỉ IP máy chủ Backend (Ví dụ máy tính trong mạng LAN)
                </label>
                <input
                  type="text"
                  value={backendUrl}
                  onChange={(e) => setBackendUrl(e.target.value)}
                  placeholder="http://192.168.1.50:5000"
                  className="w-full rounded-xl border border-outline-variant bg-surface-container px-4 py-2.5 text-sm font-semibold text-on-surface placeholder:text-on-surface-variant/50 outline-none transition-all focus:border-emerald-500"
                />
                <p className="mt-2 text-[11px] font-medium text-on-surface-variant">
                  * Nhập địa chỉ máy tính chạy Backend Flask (cổng 5000). Mặc định là: <code className="font-bold">http://localhost:5000</code>.
                </p>
              </div>

              <button
                onClick={handleSaveBackendUrl}
                className="flex w-full items-center justify-center gap-2 rounded-xl bg-surface-container-high border border-outline text-on-surface shadow-sm transition-all duration-150 hover:bg-surface-container-highest active:scale-[0.99]"
              >
                <CloudUpload className="h-4 w-4" />
                <span>Lưu địa chỉ kết nối</span>
              </button>
            </div>
          </TacticalCard>

          {/* Card 3: Change account password */}
          <TacticalCard title="Đổi mật khẩu tài khoản" icon={<Lock className="h-4.5 w-4.5" />}>
            <div className="space-y-4">
              <div>
                <label className="mb-2 block text-xs font-semibold text-on-surface-variant">Mật khẩu hiện tại</label>
                <div className="flex items-center gap-2 rounded-xl border border-outline-variant bg-surface-container px-4 py-2.5 focus-within:border-emerald-500">
                  <Lock className="h-4 w-4 flex-shrink-0 text-on-surface-variant/70" />
                  <input
                    type={showPasswords ? "text" : "password"}
                    value={currentPassword}
                    onChange={(e) => setCurrentPassword(e.target.value)}
                    placeholder="Nhập mật khẩu hiện tại"
                    autoComplete="current-password"
                    className="min-w-0 flex-1 bg-transparent text-sm font-medium text-on-surface outline-none placeholder:text-on-surface-variant/50"
                  />
                </div>
              </div>

              <div>
                <label className="mb-2 block text-xs font-semibold text-on-surface-variant">Mật khẩu mới</label>
                <div className="flex items-center gap-2 rounded-xl border border-outline-variant bg-surface-container px-4 py-2.5 focus-within:border-emerald-500">
                  <Lock className="h-4 w-4 flex-shrink-0 text-on-surface-variant/70" />
                  <input
                    type={showPasswords ? "text" : "password"}
                    value={newPassword}
                    onChange={(e) => setNewPassword(e.target.value)}
                    placeholder="Tối thiểu 8 ký tự, có chữ cái và số"
                    autoComplete="new-password"
                    className="min-w-0 flex-1 bg-transparent text-sm font-medium text-on-surface outline-none placeholder:text-on-surface-variant/50"
                  />
                </div>
              </div>

              <div>
                <label className="mb-2 block text-xs font-semibold text-on-surface-variant">Xác nhận mật khẩu mới</label>
                <div className="flex items-center gap-2 rounded-xl border border-outline-variant bg-surface-container px-4 py-2.5 focus-within:border-emerald-500">
                  <Lock className="h-4 w-4 flex-shrink-0 text-on-surface-variant/70" />
                  <input
                    type={showPasswords ? "text" : "password"}
                    value={confirmPassword}
                    onChange={(e) => setConfirmPassword(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === "Enter") handleChangePassword();
                    }}
                    placeholder="Nhập lại mật khẩu mới"
                    autoComplete="new-password"
                    className="min-w-0 flex-1 bg-transparent text-sm font-medium text-on-surface outline-none placeholder:text-on-surface-variant/50"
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
                <div className="rounded-xl border border-red-500/25 bg-red-500/10 px-4 py-3 text-xs font-semibold text-red-500 dark:text-red-400">
                  {passwordError}
                </div>
              )}

              <p className="text-[11px] font-medium text-on-surface-variant">
                Mật khẩu mới cần tối thiểu 8 ký tự, gồm ít nhất một chữ cái và một chữ số. Sau khi đổi thành công,
                các phiên đăng nhập khác sẽ bị thu hồi và bạn cần đăng nhập lại.
              </p>

              <button
                onClick={handleChangePassword}
                disabled={isChangingPassword}
                className="flex w-full items-center justify-center gap-2 rounded-xl bg-on-surface py-2.5 text-sm font-bold text-surface shadow-sm transition-all duration-150 hover:bg-on-surface/90 active:scale-[0.99] disabled:cursor-not-allowed disabled:opacity-50"
              >
                {isChangingPassword ? (
                  <>
                    <RefreshCw className="h-4 w-4 animate-spin" />
                    <span>Đang cập nhật...</span>
                  </>
                ) : (
                  <>
                    <Lock className="h-4 w-4" />
                    <span>Đổi mật khẩu</span>
                  </>
                )}
              </button>
            </div>
          </TacticalCard>
        </div>
      </div>
    </AppShell>
  );
}
