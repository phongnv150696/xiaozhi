"use client";

import { Suspense, useCallback, useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import {
  AlertTriangle,
  CheckCircle,
  Loader2,
  Mic2,
  PanelLeftOpen,
  RefreshCw,
  Save,
  Settings2,
} from "lucide-react";
import { api } from "@/lib/api";
import { useAuthStore } from "@/lib/store";
import { loadUserHistory } from "@/lib/userHistory";
import { MobileSidebarButton } from "@/components/MobileSidebar";

type Conversation = {
  id: string;
  title: string;
  preview?: string;
};

type DeviceConfig = {
  assistant_name: string;
  assistant_role: string;
  user_role: string;
  relationship: string;
  communication_style: string;
  tts_provider: string;
  tts_voice: string;
  notes: string;
};

type TtsVoice = {
  id: string;
  name: string;
  description: string;
  provider: string;
};

type Device = {
  device_id: string;
  client_id?: string;
  firmware_version?: string;
  ip_address?: string;
  device_type?: string;
  status: "online" | "offline";
  last_seen_text?: string;
  config?: DeviceConfig;
  has_custom_config?: boolean;
};

type HardwareStatus = {
  server: {
    status: string;
    ip: string;
    ws_port: number;
    http_port: number;
    ws_url: string;
    uptime_since: string;
  };
  devices: Device[];
  summary: { total: number; online: number; offline: number };
};

const DEFAULT_DEVICE_CONFIG: DeviceConfig = {
  assistant_name: "Xiaozhi",
  assistant_role: "trợ lý AI thân thiện, nói tiếng Việt tự nhiên",
  user_role: "người dùng phổ thông",
  relationship: "xưng hô lịch sự, gần gũi; gọi người dùng là bạn nếu chưa có tên riêng",
  communication_style: "ngắn gọn, tự nhiên, rõ ý; hỏi lại khi thiếu ngữ cảnh",
  tts_provider: "viettel_tts_provider",
  tts_voice: "hcm-diemmy",
  notes: "",
};

function loadHistory(userEmail?: string | null): Conversation[] {
  return loadUserHistory<Conversation>(userEmail);
}

function HardwareContent() {
  const router = useRouter();
  const checkAuth = useAuthStore((state) => state.checkAuth);
  const { user, logout: logoutStore } = useAuthStore();

  const isSidebarOpen = true;
  const [history, setHistory] = useState<Conversation[]>([]);
  const [status, setStatus] = useState<HardwareStatus | null>(null);
  const [selectedDeviceId, setSelectedDeviceId] = useState<string>("");
  const [deviceConfig, setDeviceConfig] = useState<DeviceConfig>(DEFAULT_DEVICE_CONFIG);
  const [ttsVoices, setTtsVoices] = useState<TtsVoice[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saveMessage, setSaveMessage] = useState<string>("");
  const [lastRefresh, setLastRefresh] = useState("");
  const [isProfileModalOpen, setIsProfileModalOpen] = useState(false);
  const [profileModalTab, setProfileModalTab] = useState("general");

  useEffect(() => {
    if (!checkAuth()) {
      router.push("/login");
      return;
    }
    setHistory(loadHistory(user?.email));
    const refreshHistory = () => setHistory(loadHistory(user?.email));
    window.addEventListener("conversation-updated", refreshHistory);
    return () => window.removeEventListener("conversation-updated", refreshHistory);
  }, [checkAuth, router, user?.email]);

  const fetchStatus = useCallback(async () => {
    try {
      const data = await api.getHardwareStatus();
      setStatus(data);
      setError(null);
      setLastRefresh(new Date().toLocaleTimeString("vi-VN"));
      if (selectedDeviceId && !data.devices?.some((device: Device) => device.device_id === selectedDeviceId)) {
        setSelectedDeviceId("");
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : "Không thể tải trạng thái thiết bị");
    } finally {
      setLoading(false);
    }
  }, [selectedDeviceId]);

  useEffect(() => {
    fetchStatus();
    const timer = setInterval(fetchStatus, 15000);
    return () => clearInterval(timer);
  }, [fetchStatus]);

  useEffect(() => {
    if (!selectedDeviceId) return;
    let cancelled = false;
    const loadConfig = async () => {
      try {
        const data = await api.getDeviceConfig(selectedDeviceId);
        if (cancelled) return;
        setDeviceConfig({ ...DEFAULT_DEVICE_CONFIG, ...(data.config || {}) });
        setTtsVoices(data.voices || []);
        setSaveMessage("");
      } catch (e) {
        if (!cancelled) {
          setError(e instanceof Error ? e.message : "Không thể tải cấu hình thiết bị");
        }
      }
    };
    loadConfig();
    return () => {
      cancelled = true;
    };
  }, [selectedDeviceId]);

  const selectedDevice = useMemo(
    () => status?.devices.find((device) => device.device_id === selectedDeviceId),
    [status?.devices, selectedDeviceId],
  );

  const voicesByProvider = useMemo(() => {
    return ttsVoices.reduce<Record<string, TtsVoice[]>>((groups, voice) => {
      const key = voice.provider || "unknown";
      groups[key] = groups[key] || [];
      groups[key].push(voice);
      return groups;
    }, {});
  }, [ttsVoices]);

  const selectedVoice = useMemo(
    () => ttsVoices.find((voice) => voice.id === deviceConfig.tts_voice),
    [deviceConfig.tts_voice, ttsVoices],
  );

  const updateConfig = (patch: Partial<DeviceConfig>) => {
    setDeviceConfig((current) => ({ ...current, ...patch }));
  };

  const saveDeviceConfig = async () => {
    if (!selectedDeviceId) return;
    setSaving(true);
    setSaveMessage("");
    try {
      const saved = await api.saveDeviceConfig(selectedDeviceId, deviceConfig);
      setDeviceConfig({ ...DEFAULT_DEVICE_CONFIG, ...(saved.config || {}) });
      setSaveMessage("Đã lưu. ESP sẽ dùng cấu hình này từ câu trả lời tiếp theo.");
      await fetchStatus();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Không thể lưu cấu hình thiết bị");
    } finally {
      setSaving(false);
    }
  };

  const logout = async () => {
    try {
      await api.logout();
    } finally {
      logoutStore();
      router.push("/login");
    }
  };

  return (
    <div className="flex h-screen overflow-hidden bg-background-light text-on-surface">
      <main className="flex min-w-0 flex-1 flex-col bg-background">
        <header className="flex h-14 items-center justify-between gap-2 border-b border-outline-variant/60 px-3 sm:px-4">
          <div className="flex min-w-0 items-center gap-2 sm:gap-3">
            <MobileSidebarButton />
            <div className="min-w-0">
              <h1 className="truncate text-base font-bold text-on-surface">Cấu hình thiết bị</h1>
              <p className="hidden truncate text-[11px] text-on-surface-variant sm:block">Persona và giọng đọc được lưu riêng cho từng ESP32.</p>
            </div>
          </div>
          <div className="flex flex-shrink-0 items-center gap-2 sm:gap-3">
            <div className="hidden items-end gap-2 sm:flex">
              <span className="text-[11px] font-bold text-on-surface-variant">Server</span>
              <span
                className={`text-xs font-black uppercase ${status?.server.status === "online" ? "text-emerald-500" : "text-on-surface-variant"
                  }`}
              >
                {status?.server.status || "offline"}
              </span>
              {lastRefresh && <span className="text-[11px] text-on-surface-variant/70">· {lastRefresh}</span>}
            </div>
            <button
              onClick={() => {
                setLoading(true);
                fetchStatus();
              }}
              className="inline-flex items-center gap-2 rounded-xl border border-outline bg-surface px-3 py-2 text-xs font-bold text-on-surface hover:bg-surface-container"
            >
              <RefreshCw className={`h-3 w-3 ${loading ? "animate-spin" : ""}`} />
              Làm mới
            </button>
          </div>
        </header>
        <div className="flex-1 overflow-y-auto px-4 py-4 sm:px-5">
          <div className="mx-auto max-w-5xl min-w-0 space-y-3">
            {error && (
              <div className="rounded-2xl border border-red-500/20 bg-red-500/10 p-4 text-sm text-red-650">
                <div className="flex items-center gap-2 font-bold">
                  <AlertTriangle className="h-4 w-4" />
                  Có lỗi khi xử lý
                </div>
                <p className="mt-1 text-xs text-red-650/80">{error}</p>
              </div>
            )}

            <section className="rounded-2xl border border-outline-variant bg-surface p-3 shadow-lg">
              <div className="mb-2 flex items-center justify-between">
                <div>
                  <p className="text-[10px] font-black uppercase tracking-[0.16em] text-on-surface-variant">Thiết bị</p>
                  <h2 className="mt-0.5 text-lg font-black text-on-surface">{status?.devices.length || 0} ESP32</h2>
                </div>
                <Settings2 className="h-4 w-4 text-emerald-500" />
              </div>

              {loading && !status ? (
                <div className="flex items-center gap-2 rounded-2xl bg-surface-container p-4 text-sm text-on-surface-variant">
                  <Loader2 className="h-4 w-4 animate-spin" />
                  Đang tải thiết bị...
                </div>
              ) : status?.devices.length ? (
                <div className="space-y-1.5">
                  {status.devices.map((device) => {
                    const active = selectedDeviceId === device.device_id;
                    const statusTimeLabel = device.status === "online" ? "Online lúc" : "Offline lúc";
                    return (
                      <button
                        key={device.device_id}
                        onClick={() => setSelectedDeviceId(active ? "" : device.device_id)}
                        className={`w-full rounded-xl border px-3 py-2 text-left transition ${active
                            ? "border-emerald-500 bg-emerald-550/10"
                            : "border-outline-variant bg-surface hover:border-outline hover:bg-surface-container"
                          }`}
                      >
                        <div className="grid gap-2 sm:grid-cols-[1fr_140px_210px] sm:items-center">
                          <div className="min-w-0 flex items-center gap-3">
                            <span className={`h-2 w-2 rounded-full ${device.status === "online" ? "bg-emerald-400" : "bg-on-surface-variant/40"}`} />
                            <div className="min-w-0">
                              <p className="truncate text-sm font-black text-on-surface">{device.device_type || "ESP32"}</p>
                              <p className="mt-0.5 truncate font-mono text-[10px] text-on-surface-variant">{device.device_id}</p>
                            </div>
                          </div>
                          <p className="font-mono text-[11px] text-on-surface-variant">{device.ip_address || "Chưa có IP"}</p>
                          <div className="text-left sm:text-right">
                            <span
                              className={`text-[10px] font-black uppercase ${device.status === "online" ? "text-emerald-550" : "text-on-surface-variant"
                                }`}
                            >
                              {device.status}
                            </span>
                            <p className="mt-0.5 text-[10px] text-on-surface-variant">
                              {statusTimeLabel}: {device.last_seen_text || "Chưa rõ"}
                            </p>
                          </div>
                        </div>
                      </button>
                    );
                  })}
                </div>
              ) : (
                <div className="rounded-2xl border border-outline-variant bg-surface-container p-5 text-sm text-on-surface-variant">
                  Chưa tìm thấy ESP32 đang kết nối.
                </div>
              )}
            </section>

            {selectedDeviceId ? (
              <section className="rounded-2xl border border-outline-variant bg-surface p-4 shadow-lg">
                <div className="mb-4 flex flex-col gap-2 border-b border-outline-variant pb-3 sm:flex-row sm:items-end sm:justify-between">
                  <div>
                    <p className="text-[10px] font-black uppercase tracking-[0.16em] text-emerald-500">Cấu hình riêng</p>
                    <h2 className="mt-1 text-2xl font-black text-on-surface">
                      {selectedDevice ? selectedDevice.device_type || "ESP32" : "Chọn một thiết bị"}
                    </h2>
                    <p className="mt-1 max-w-2xl text-xs text-on-surface-variant">
                      Cấu hình nhanh áp dụng cho câu trả lời và giọng đọc của thiết bị đã chọn.
                    </p>
                  </div>
                  {selectedDevice && (
                    <span className="font-mono text-xs text-on-surface-variant">{selectedDevice.device_id}</span>
                  )}
                </div>

                <div className="space-y-4 text-on-surface">
                  <div className="grid gap-3 lg:grid-cols-2">
                    <label className="space-y-2">
                      <span className="flex items-center gap-2 text-xs font-bold text-on-surface-variant">
                        <Settings2 className="h-3.5 w-3.5 text-indigo-455" />
                        Tên AI trên thiết bị
                      </span>
                      <input
                        value={deviceConfig.assistant_name}
                        onChange={(e) => updateConfig({ assistant_name: e.target.value })}
                        className="w-full rounded-xl border border-outline-variant bg-surface-container px-3 py-2.5 text-sm text-on-surface outline-none focus:border-emerald-500"
                        placeholder="Ví dụ: Trợ lý Minh Anh"
                      />
                    </label>
                    <label className="space-y-2">
                      <span className="text-xs font-bold text-on-surface-variant">Đối tượng đang tương tác</span>
                      <input
                        value={deviceConfig.user_role}
                        onChange={(e) => updateConfig({ user_role: e.target.value })}
                        className="w-full rounded-xl border border-outline-variant bg-surface-container px-3 py-2.5 text-sm text-on-surface outline-none focus:border-emerald-500"
                        placeholder="Ví dụ: học viên, cán bộ huấn luyện, khách hàng..."
                      />
                    </label>
                  </div>

                  <label className="space-y-2 block">
                    <span className="text-xs font-bold text-on-surface-variant">Vai trò của AI</span>
                    <textarea
                      value={deviceConfig.assistant_role}
                      onChange={(e) => updateConfig({ assistant_role: e.target.value })}
                      rows={2}
                      className="w-full resize-none rounded-xl border border-outline-variant bg-surface-container px-3 py-2.5 text-sm text-on-surface outline-none focus:border-emerald-500"
                      placeholder="AI là ai, nhiệm vụ chính là gì?"
                    />
                  </label>

                  <label className="space-y-2 block">
                    <span className="text-xs font-bold text-on-surface-variant">Phong cách trả lời</span>
                    <textarea
                      value={deviceConfig.communication_style}
                      onChange={(e) => updateConfig({ communication_style: e.target.value })}
                      rows={2}
                      className="w-full resize-none rounded-xl border border-outline-variant bg-surface-container px-3 py-2.5 text-sm text-on-surface outline-none focus:border-emerald-500"
                      placeholder="Ví dụ: tự nhiên, ngắn gọn, không máy móc, ưu tiên câu nói dễ nghe qua loa..."
                    />
                  </label>

                  <div className="rounded-2xl border border-outline-variant bg-surface-container-low/35 p-3">
                    <div className="mb-2 flex items-center justify-between gap-3">
                      <div>
                        <p className="flex items-center gap-2 text-sm font-bold text-on-surface">
                          <Mic2 className="h-4 w-4 text-emerald-500" />
                          Giọng đọc của thiết bị
                        </p>
                        <p className="mt-0.5 text-[11px] text-on-surface-variant">
                          Provider tự đổi theo giọng đã chọn. Không cần restart server.
                        </p>
                      </div>
                      {selectedVoice && (
                        <span className="rounded-full border border-outline bg-surface-container px-2.5 py-1 text-[10px] font-bold text-on-surface-variant">
                          {selectedVoice.provider === "fpt_tts_provider" ? "FPT" : "Viettel"}
                        </span>
                      )}
                    </div>

                    <select
                      value={deviceConfig.tts_voice}
                      onChange={(e) => {
                        const voice = ttsVoices.find((item) => item.id === e.target.value);
                        updateConfig({
                          tts_voice: e.target.value,
                          tts_provider: voice?.provider || deviceConfig.tts_provider,
                        });
                      }}
                      className="w-full rounded-xl border border-outline-variant bg-surface-container px-3 py-2.5 text-sm text-on-surface outline-none focus:border-emerald-500"
                    >
                      {Object.entries(voicesByProvider).map(([provider, voices]) => (
                        <optgroup key={provider} label={provider === "fpt_tts_provider" ? "FPT AI" : "Viettel AI"}>
                          {voices.map((voice) => (
                            <option key={voice.id} value={voice.id}>
                              {voice.name} - {voice.description}
                            </option>
                          ))}
                        </optgroup>
                      ))}
                    </select>
                  </div>

                  <div className="flex flex-col gap-3 border-t border-outline-variant pt-3 sm:flex-row sm:items-center sm:justify-between">
                    <div className="min-h-5">
                      {saveMessage && (
                        <p className="flex items-center gap-2 text-xs font-bold text-emerald-500">
                          <CheckCircle className="h-3.5 w-3.5" />
                          {saveMessage}
                        </p>
                      )}
                    </div>
                    <button
                      onClick={saveDeviceConfig}
                      disabled={saving}
                      className="inline-flex items-center justify-center gap-2 rounded-xl bg-on-surface px-4 py-2.5 text-sm font-black text-surface transition hover:bg-on-surface/90 disabled:cursor-not-allowed disabled:opacity-60"
                    >
                      {saving ? <Loader2 className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4" />}
                      Lưu cấu hình thiết bị
                    </button>
                  </div>
                </div>
              </section>
            ) : (
              <section className="rounded-2xl border border-dashed border-outline-variant bg-surface/60 p-5 text-center text-sm text-on-surface-variant">
                Chọn một ESP32 trong danh sách để mở cấu hình riêng.
              </section>
            )}
          </div>
        </div>
      </main>
    </div>
  );
}

export default function HardwarePage() {
  return (
    <Suspense
      fallback={
        <div className="flex h-screen items-center justify-center bg-background-light">
          <Loader2 className="h-8 w-8 animate-spin text-on-surface-variant" />
        </div>
      }
    >
      <HardwareContent />
    </Suspense>
  );
}
