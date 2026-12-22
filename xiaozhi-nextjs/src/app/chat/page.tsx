"use client";

import { useState, useEffect, useRef, useCallback, Suspense } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import Link from "next/link";
import ReactMarkdown from "react-markdown";
import { api } from "@/lib/api";
import { useAuthStore, useUiStore, UsageLimits } from "@/lib/store";
import { loadUserHistory, saveUserHistory } from "@/lib/userHistory";
import { useDialog } from "@/lib/dialog";
import { useClickOutside } from "@/lib/useClickOutside";
import { MobileSidebarButton } from "@/components/MobileSidebar";
import {
  Bot,
  ChevronDown,
  ChevronUp,
  ChevronRight,
  Send,
  Loader2,
  Database,
  Sparkles,
  Mic,
  MicOff,
  Plus,
  Trash2,
  BookOpen,
  Info,
  X,
  FileText,
  PanelLeftClose,
  PanelLeftOpen,
  Library,
  FolderKanban,
  LayoutGrid,
  Search,
  Volume2,
  Compass,
  ArrowUpRight,
  ExternalLink,
  Shield,
  Key,
  User,
  LogOut,
  SquarePen,
  Code,
  MoreHorizontal,
  Cpu,
  Clock,
} from "lucide-react";

interface Message {
  id: string;
  type: "user" | "system";
  content: string;
  timestamp: string;
  audio_url?: string;
  matches?: SearchMatch[];
}

type ChatHistoryTurn = {
  role: "user" | "assistant";
  content: string;
};

interface SearchMatch {
  id?: string;
  child_id?: string;
  title?: string;
  content?: string;
  source?: string;
  path?: string;
  score?: number;
  rrf_score?: number;
  lexical_score?: number;
  lexical_rank?: number;
  vector_similarity?: number;
  vector_rank?: number;
  child_content?: string;
}

interface Conversation {
  id: string;
  title: string;
  preview: string;
  messages: Message[];
  created_at: string;
  updated_at: string;
  message_count: number;
}

type TtsVoiceOption = {
  id: string;
  name: string;
  provider?: string;
  region?: "Bắc" | "Trung" | "Nam";
  gender?: "Nam" | "Nữ";
};

const TTS_PROVIDERS = [
  { id: "viettel_tts_provider", label: "Viettel" },
  { id: "fpt_tts_provider", label: "FPT" },
];

const FALLBACK_TTS_VOICES: TtsVoiceOption[] = [
  { id: "hn-quynhanh", name: "Quỳnh Anh", provider: "viettel_tts_provider", gender: "Nữ", region: "Bắc" },
  { id: "hcm-diemmy", name: "Diễm My", provider: "viettel_tts_provider", gender: "Nữ", region: "Nam" },
  { id: "hue-maingoc", name: "Mai Ngọc", provider: "viettel_tts_provider", gender: "Nữ", region: "Trung" },
  { id: "hn-phuongtrang", name: "Phương Trang", provider: "viettel_tts_provider", gender: "Nữ", region: "Bắc" },
  { id: "hn-thaochi", name: "Thảo Chi", provider: "viettel_tts_provider", gender: "Nữ", region: "Bắc" },
  { id: "hn-thanhha", name: "Thanh Hà", provider: "viettel_tts_provider", gender: "Nữ", region: "Bắc" },
  { id: "hcm-phuongly", name: "Phương Ly", provider: "viettel_tts_provider", gender: "Nữ", region: "Nam" },
  { id: "hcm-thuydung", name: "Thùy Dung", provider: "viettel_tts_provider", gender: "Nữ", region: "Nam" },
  { id: "hn-thanhtung", name: "Thanh Tùng", provider: "viettel_tts_provider", gender: "Nam", region: "Bắc" },
  { id: "hue-baoquoc", name: "Bảo Quốc", provider: "viettel_tts_provider", gender: "Nam", region: "Trung" },
  { id: "hcm-minhquan", name: "Minh Quân", provider: "viettel_tts_provider", gender: "Nam", region: "Nam" },
  { id: "hn-thanhphuong", name: "Thanh Phương", provider: "viettel_tts_provider", gender: "Nữ", region: "Bắc" },
  { id: "hn-namkhanh", name: "Nam Khánh", provider: "viettel_tts_provider", gender: "Nam", region: "Bắc" },
  { id: "hn-leyen", name: "Lê Yến", provider: "viettel_tts_provider", gender: "Nữ", region: "Nam" },
  { id: "hn-tienquan", name: "Tiến Quân", provider: "viettel_tts_provider", gender: "Nam", region: "Bắc" },
  { id: "hcm-thuyduyen", name: "Thùy Duyên", provider: "viettel_tts_provider", gender: "Nữ", region: "Nam" },
  { id: "banmai", name: "Ban Mai", provider: "fpt_tts_provider", gender: "Nữ", region: "Bắc" },
  { id: "leminh", name: "Lê Minh", provider: "fpt_tts_provider", gender: "Nam", region: "Bắc" },
  { id: "myan", name: "Mỹ An", provider: "fpt_tts_provider", gender: "Nữ", region: "Trung" },
  { id: "thuminh", name: "Thu Minh", provider: "fpt_tts_provider", gender: "Nữ", region: "Bắc" },
  { id: "giahuy", name: "Gia Huy", provider: "fpt_tts_provider", gender: "Nam", region: "Trung" },
  { id: "linhsan", name: "Linh San", provider: "fpt_tts_provider", gender: "Nữ", region: "Nam" },
  { id: "lannhi", name: "Lan Nhi", provider: "fpt_tts_provider", gender: "Nữ", region: "Nam" },
];

function getProviderLabel(provider?: string) {
  return TTS_PROVIDERS.find((item) => item.id === provider)?.label || "TTS";
}

function normalizeTtsVoice(voice: TtsVoiceOption): TtsVoiceOption {
  const name = voice.name
    .replace(/^Viettel\s*-\s*/i, "")
    .replace(/^FPT\s*-\s*/i, "")
    .replace(/\s*\(([^)]*)\)\s*$/, " - $1");
  const region = voice.region || (name.includes("miền Bắc") ? "Bắc" : name.includes("miền Trung") ? "Trung" : name.includes("miền Nam") || name.includes("HCM") ? "Nam" : undefined);
  const gender = voice.gender || (name.includes("Nam ") || name.includes("Nam miền") ? "Nam" : name.includes("Nữ") ? "Nữ" : undefined);
  const displayName = name
    .replace(/\s*-\s*(Nam|Nữ)\s*miền\s*(Bắc|Trung|Nam)/i, "")
    .replace(/\s*-\s*HCM/i, "")
    .trim();
  return {
    ...voice,
    provider: voice.provider || "viettel_tts_provider",
    name: displayName || voice.name,
    region,
    gender,
  };
}

function loadHistory(userEmail?: string | null): Conversation[] {
  return loadUserHistory<Conversation>(userEmail);
}

function saveHistory(convs: Conversation[], userEmail?: string | null) {
  try {
    saveUserHistory(convs, userEmail);
  } catch (e) {
    console.error("Failed to save history:", e);
  }
}

function generateConvId(): string {
  return Date.now().toString(36) + Math.random().toString(36).substring(2, 8);
}

function notifyHistoryUpdate() {
  if (typeof window !== "undefined") {
    window.dispatchEvent(new Event("conversation-updated"));
  }
}

function ChatContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const checkAuth = useAuthStore((state) => state.checkAuth);
  const { user, logout: logoutStore } = useAuthStore();
  const { alert, confirm } = useDialog();
  
  const [messages, setMessages] = useState<Message[]>([]);
  const [expandedRegions, setExpandedRegions] = useState<Record<string, boolean>>({
    "Bắc": false,
    "Trung": false,
    "Nam": false,
  });
  const [isLoading, setIsLoading] = useState(false);
  const [selectedModel, setSelectedModel] = useState("auto");
  const [showModelMenu, setShowModelMenu] = useState(false);
  const [availableModels, setAvailableModels] = useState<any[]>([]);
  const [selectedTtsVoice, setSelectedTtsVoice] = useState("hcm-diemmy");
  const [selectedTtsProvider, setSelectedTtsProvider] = useState("viettel_tts_provider");
  const [availableTtsVoices, setAvailableTtsVoices] = useState<any[]>([]);
  const [showVoiceMenu, setShowVoiceMenu] = useState(false);
  const [voiceProviderFilter, setVoiceProviderFilter] = useState("viettel_tts_provider");
  const [voiceSaveStatus, setVoiceSaveStatus] = useState("");
  const [currentConvId, setCurrentConvId] = useState<string | null>(null);
  const [history, setHistory] = useState<Conversation[]>([]);
  const [query, setQuery] = useState("");
  const [upgradeModal, setUpgradeModal] = useState<{
    isOpen: boolean;
    title: string;
    message: string;
    limitType: "daily_chat" | "premium_model" | "document_count" | "file_size" | null;
  }>({
    isOpen: false,
    title: "",
    message: "",
    limitType: null,
  });

  // Daily chat limit and countdown states
  const [usageLimits, setUsageLimits] = useState<UsageLimits | null>(null);
  const [countdownSeconds, setCountdownSeconds] = useState<number>(0);

  const formatCountdown = (totalSec: number) => {
    if (totalSec <= 0) return "00:00:00";
    const h = Math.floor(totalSec / 3600);
    const m = Math.floor((totalSec % 3600) / 60);
    const s = totalSec % 60;
    const pad = (n: number) => n.toString().padStart(2, "0");
    return `${pad(h)}:${pad(m)}:${pad(s)}`;
  };

  useEffect(() => {
    if (user?.usage_limits) {
      setUsageLimits(user.usage_limits);
      setCountdownSeconds(user.usage_limits.reset_seconds || 0);
    }
  }, [user?.usage_limits]);

  useEffect(() => {
    api.getUsageLimits().then((res) => {
      if (res) {
        setUsageLimits(res);
        setCountdownSeconds(res.reset_seconds || 0);
      }
    }).catch(() => {});
  }, []);

  useEffect(() => {
    if (countdownSeconds <= 0) return;
    const timer = setInterval(() => {
      setCountdownSeconds((prev) => {
        if (prev <= 1) {
          api.getUsageLimits().then((res) => {
            if (res) {
              setUsageLimits(res);
              setCountdownSeconds(res.reset_seconds || 0);
            }
          }).catch(() => {});
          return 0;
        }
        return prev - 1;
      });
    }, 1000);
    return () => clearInterval(timer);
  }, [countdownSeconds]);

  const isPremiumModel = (modelId: string) => {
    const premiumKeywords = ['gpt-4', 'gemini-1.5-pro', 'gemini-pro', 'gemini-2.5-pro', 'claude'];
    return premiumKeywords.some(kw => modelId.toLowerCase().includes(kw));
  };
  
  // RAGFlow features: Selected dataset/filter & Citation Drawer
  const [selectedCitation, setSelectedCitation] = useState<SearchMatch | null>(null);
  const { ragMode, setRagMode, selectedDataset, setSelectedDataset } = useUiStore();
  const isSidebarOpen = true;

  // Click outside handlers for floating menus
  const modelMenuRef = useClickOutside<HTMLDivElement>(() => {
    setShowModelMenu(false);
  }, showModelMenu);

  const voiceMenuRef = useClickOutside<HTMLDivElement>(() => {
    setShowVoiceMenu(false);
  }, showVoiceMenu);

  const citationRef = useClickOutside<HTMLDivElement>(() => {
    setSelectedCitation(null);
  }, Boolean(selectedCitation));

  // Profile Modal/Dropdown inside ChatGPT Sidebar
  const [showProfileDropdown, setShowProfileDropdown] = useState(false);
  const [isProfileModalOpen, setIsProfileModalOpen] = useState(false);
  const [profileModalTab, setProfileModalTab] = useState("general");

  // Speech to text states
  const [isListening, setIsListening] = useState(false);
  const recognitionRef = useRef<any>(null);

  const loadLocalHistory = () => {
    setHistory(loadHistory(user?.email));
  };

  useEffect(() => {
    loadLocalHistory();
    window.addEventListener("conversation-updated", loadLocalHistory);
    return () => window.removeEventListener("conversation-updated", loadLocalHistory);
  }, [user?.email]);

  useEffect(() => {
    if (typeof window !== "undefined") {
      const SpeechRecognition =
        (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
      if (SpeechRecognition) {
        const rec = new SpeechRecognition();
        rec.continuous = true;
        rec.interimResults = false;
        rec.lang = "vi-VN";
        
        rec.onstart = () => {
          setIsListening(true);
        };
        
        rec.onend = () => {
          setIsListening(false);
        };
        
        rec.onresult = (event: any) => {
          const transcript = event.results[event.results.length - 1][0].transcript;
          setQuery((prev) => (prev ? prev + " " + transcript : transcript));
        };
        
        recognitionRef.current = rec;
      }
    }
  }, []);

  useEffect(() => {
    const fetchConfigAndModels = async () => {
      if (!checkAuth()) {
        router.push("/login");
        return;
      }
      try {
        const config = await api.getModelConfig();
        const modelsData = await api.getAvailableModels();
        const models = modelsData?.models || [];
        setAvailableModels(models);

        if (models.length > 0) {
          const modelExists = models.some((m: any) => m.id === config.model);
          if (modelExists) {
            setSelectedModel(config.model);
          } else {
            // Model was hidden because of quota limit reached -> auto select first available model
            setSelectedModel(models[0].id);
            api.saveModelConfig(models[0].id).catch(() => {});
          }
        } else if (config.model) {
          setSelectedModel(config.model);
        }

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
        console.error("Failed to load settings in chat:", error);
      }
    };
    fetchConfigAndModels();
  }, [checkAuth, router]);

  const toggleListening = () => {
    if (!recognitionRef.current) {
      alert("Trình duyệt của bạn không hỗ trợ nhận diện giọng nói.", { kind: "error" });
      return;
    }
    if (isListening) {
      recognitionRef.current.stop();
    } else {
      recognitionRef.current.start();
    }
  };

  const messagesEndRef = useRef<HTMLDivElement>(null);
  const messagesRef = useRef<Message[]>([]);
  const activeConvId = searchParams.get("id");
  const ttsVoiceOptions = (availableTtsVoices.length ? availableTtsVoices : FALLBACK_TTS_VOICES).map(normalizeTtsVoice);
  const selectedTtsVoiceInfo = ttsVoiceOptions.find(
    (voice) => voice.id === selectedTtsVoice && voice.provider === selectedTtsProvider
  );
  const selectedTtsProviderLabel = getProviderLabel(selectedTtsProvider);
  const filteredTtsVoices = ttsVoiceOptions.filter((voice) => voice.provider === voiceProviderFilter);
  const groupedTtsVoices = (["Bắc", "Trung", "Nam"] as const)
    .map((region) => ({
      region,
      voices: filteredTtsVoices.filter((voice) => voice.region === region),
    }))
    .filter((group) => group.voices.length > 0);

  useEffect(() => {
    messagesRef.current = messages;
  }, [messages]);

  useEffect(() => {
    if (activeConvId) {
      const hist = loadHistory(user?.email);
      const selected = hist.find((c) => c.id === activeConvId);
      if (selected) {
        setMessages(selected.messages);
        setCurrentConvId(activeConvId);
      } else {
        setMessages([]);
        setCurrentConvId(null);
      }
    } else {
      setMessages([]);
      setCurrentConvId(null);
    }
  }, [activeConvId, user?.email]);

  const [quickPrompts, setQuickPrompts] = useState<string[]>([
    "Chủ đề Phong trào thi đua Quyết thắng năm 2026 là gì?",
    "Nêu nội dung '3 thực chất' trong huấn luyện?",
    "Tiêu chuẩn xem phim và nhận báo chí của hạ sĩ quan, binh sĩ?",
    "Chỉ đạo '2 kiên định, 2 đẩy mạnh, 2 ngăn ngừa' gồm những gì?",
  ]);

  useEffect(() => {
    // Prevent render-time navigation loops/warnings:
    // only redirect after mount and only when auth has definitively resolved.
    try {
      const ok = checkAuth();
      if (!ok) router.push("/login");
    } catch (e) {
      // ignore transient auth-store errors
    }
  }, [checkAuth, router]);

  useEffect(() => {
    const fetchSuggestedQuestions = async () => {
      try {
        const response = await api.getSuggestedQuestions();
        if (response && Array.isArray(response.questions) && response.questions.length > 0) {
          const cleanList = response.questions.filter((q: string) => {
            if (!q || typeof q !== "string") return false;
            const lower = q.toLowerCase();
            return (
              !lower.includes("http") &&
              !lower.includes("quota") &&
              !lower.includes("rate-limit") &&
              !lower.includes("exceeded") &&
              !lower.includes("googleapis") &&
              !lower.includes("aistudio") &&
              q.trim().length > 6
            );
          });
          if (cleanList.length > 0) {
            setQuickPrompts(cleanList);
          }
        }
      } catch (error) {
        console.error("Failed to fetch suggested questions:", error);
      }
    };
    const fetchRagMode = async () => {
      try {
        const response = await api.getRagMode();
        if (response && typeof response.rag_mode === "boolean") {
          setRagMode(response.rag_mode);
        }
      } catch (error) {
        console.error("Failed to fetch RAG mode:", error);
      }
    };
    fetchSuggestedQuestions();
    fetchRagMode();
  }, []);

  const handleToggleRagMode = async (enabled: boolean) => {
    setRagMode(enabled);
    try {
      await api.saveRagMode(enabled);
    } catch (error) {
      console.error("Failed to save RAG mode:", error);
    }
  };

  const handleSelectTtsVoice = async (voice: string, provider?: string) => {
    setSelectedTtsVoice(voice);
    if (provider) setSelectedTtsProvider(provider);
    setShowVoiceMenu(false);
    setVoiceSaveStatus("Đang lưu...");
    try {
      const response = await api.saveTtsVoice(voice, provider);
      setVoiceSaveStatus(response?.requires_restart ? "Đã lưu, cần restart voice server" : "Đã lưu, áp dụng từ câu tiếp theo");
    } catch (error) {
      console.error("Failed to save TTS voice:", error);
      setVoiceSaveStatus("Lưu giọng nói thất bại");
    }
    setTimeout(() => setVoiceSaveStatus(""), 3500);
  };

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages, isLoading]);

  const saveToHistory = useCallback((msgs: Message[], convId: string | null) => {
    if (msgs.length === 0) return;

    const firstUserMsg = msgs.find((m) => m.type === "user");
    const title = firstUserMsg
      ? firstUserMsg.content.length > 25
        ? firstUserMsg.content.substring(0, 25) + "..."
        : firstUserMsg.content
      : "Hội thoại mới";

    const lastMsg = msgs[msgs.length - 1];
    const preview = lastMsg
      ? lastMsg.content.length > 70
        ? lastMsg.content.substring(0, 70) + "..."
        : lastMsg.content
      : "";

    const now = new Date().toISOString();
    const targetId = convId || generateConvId();

    const conversation: Conversation = {
      id: targetId,
      title,
      preview,
      messages: msgs,
      created_at: convId ? "" : now,
      updated_at: now,
      message_count: msgs.length,
    };

    const hist = loadHistory(user?.email);
    const existingIdx = hist.findIndex((c) => c.id === conversation.id);

    if (existingIdx >= 0) {
      hist[existingIdx] = { ...hist[existingIdx], ...conversation, created_at: hist[existingIdx].created_at };
    } else {
      hist.unshift({ ...conversation, created_at: now });
    }

    saveHistory(hist, user?.email);
    notifyHistoryUpdate();

    if (!convId) {
      setCurrentConvId(targetId);
      router.push(`/chat?id=${targetId}`);
    }
  }, [router, user?.email]);

  const handleSearch = async (searchQuery: string) => {
    if (!searchQuery.trim() || isLoading) return;

    if (usageLimits?.is_limit_reached) {
      setUpgradeModal({
        isOpen: true,
        title: "Đã đạt giới hạn câu hỏi miễn phí hôm nay",
        message: `Bạn đã sử dụng hết ${usageLimits.daily_limit} lượt yêu cầu miễn phí trong ngày hôm nay. Cuộc trò chuyện tiếp theo sẽ được mở lại sau ${formatCountdown(countdownSeconds)} (lúc 00:00). Hãy nâng cấp Pro để trò chuyện không giới hạn.`,
        limitType: "daily_chat"
      });
      return;
    }

    const userMessage: Message = {
      id: Date.now().toString(),
      type: "user",
      content: searchQuery,
      timestamp: new Date().toLocaleTimeString("vi-VN"),
    };
    const recentHistory: ChatHistoryTurn[] = [...messagesRef.current, userMessage]
      .slice(-8)
      .map((message) => ({
        role: message.type === "user" ? "user" : "assistant",
        content: message.content,
      }));

    setMessages((prev) => [...prev, userMessage]);
    setQuery("");
    setIsLoading(true);

    try {
      // Determine search mode based on ragMode toggle
      // ragMode=true → search in documents (RAG), ragMode=false → ask model directly (General)
      const searchMode = ragMode ? 'rag' : 'general';
      const response = await api.search(searchQuery, { 
        model: selectedModel,
        dataset: selectedDataset || undefined,
        mode: searchMode,
        history: recentHistory,
      });

      if (response.usage_limits) {
        setUsageLimits(response.usage_limits);
        setCountdownSeconds(response.usage_limits.reset_seconds || 0);
      }

      const matches: SearchMatch[] = Array.isArray(response.matches) ? response.matches : [];
      
      const buildMatchesFallback = (items: SearchMatch[]) => {
        if (!items.length) {
          return "Không tìm thấy kết quả phù hợp.";
        }
        return items
          .slice(0, 3)
          .map((match, idx) => `**[Tài liệu ${idx + 1}]** ${match.title}\n${(match.content || "").slice(0, 250)}...`)
          .join("\n\n");
      };

      let messageContent = (response.message || "").trim();
      const lower = messageContent.toLowerCase();
      const isQuotaErr = 
        lower.includes("quota exceeded") || 
        lower.includes("resource has been exhausted") || 
        lower.includes("rate-limits") || 
        lower.includes("googleapis.com") ||
        lower.includes("limit exceeded on free tier");

      if (isQuotaErr) {
        messageContent = "⚠️ Mô hình hiện tại đã đạt giới hạn yêu cầu (Quota limit). Hệ thống đã tự động lọc và chuyển sang mô hình dự phòng còn lượt, vui lòng gửi lại câu hỏi.";
        api.getAvailableModels().then((data) => {
          if (data?.models) {
            setAvailableModels(data.models);
            if (data.models.length > 0 && !data.models.some((m: any) => m.id === selectedModel)) {
              setSelectedModel(data.models[0].id);
            }
          }
        }).catch(() => {});
      } else if (!messageContent || messageContent.includes("❌") || messageContent.includes("WinError") || messageContent.includes("lỗi khi gọi mô hình")) {
        messageContent = buildMatchesFallback(matches);
      }

      const systemMessage: Message = {
        id: (Date.now() + 1).toString(),
        type: "system",
        content: messageContent,
        timestamp: new Date().toLocaleTimeString("vi-VN"),
        audio_url: response.audio_url || undefined,
        matches: matches,
      };

      setMessages((prev) => {
        const next = [...prev, systemMessage];
        saveToHistory(next, currentConvId);
        return next;
      });
      setIsLoading(false);
    } catch (error) {
      console.error(error);
      const apiError = error as { response?: { data?: { error?: string; message?: string } } };
      const errCode = apiError.response?.data?.error;
      const serverMessage = apiError.response?.data?.message;

      if (errCode === "DAILY_LIMIT_EXCEEDED" || errCode === "PREMIUM_MODEL_RESTRICTED") {
        const uLimits = (apiError.response?.data as any)?.usage_limits;
        if (uLimits) {
          setUsageLimits(uLimits);
          setCountdownSeconds(uLimits.reset_seconds || 0);
        }
        setUpgradeModal({
          isOpen: true,
          title: errCode === "DAILY_LIMIT_EXCEEDED" ? "Đã đạt giới hạn câu hỏi miễn phí hôm nay" : "Tính năng chỉ dành cho Pro",
          message: serverMessage || "Vui lòng nâng cấp tài khoản để tiếp tục sử dụng.",
          limitType: errCode === "DAILY_LIMIT_EXCEEDED" ? "daily_chat" : "premium_model"
        });
        setIsLoading(false);
        return;
      }

      const errorMessage =
        apiError.response?.data?.error === "INSUFFICIENT_CREDIT"
          ? apiError.response?.data?.message || "Tài khoản đã hết credit. Vui lòng nạp thêm để tiếp tục sử dụng."
          : "Không kết nối được server hoặc có lỗi xảy ra. Hãy thử lại.";
      const systemMessage: Message = {
        id: (Date.now() + 1).toString(),
        type: "system",
        content: errorMessage,
        timestamp: new Date().toLocaleTimeString("vi-VN"),
      };
      setMessages((prev) => [...prev, systemMessage]);
      setIsLoading(false);
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSearch(query);
    }
  };

  const handleNewConversation = () => {
    router.push("/chat");
    setTimeout(() => {
      window.location.href = "/chat";
    }, 50);
  };

  const deleteConversation = (id: string, e: React.MouseEvent) => {
    e.stopPropagation();
    e.preventDefault();
    confirm("Xóa lịch sử cuộc hội thoại này?", {
      title: "Xóa lịch sử",
      confirmText: "Xóa",
      cancelText: "Giữ lại",
    }).then((ok) => {
      if (!ok) return;
      try {
        const hist = loadHistory(user?.email);
        const updated = hist.filter((c: any) => c.id !== id);
        saveHistory(updated, user?.email);
        notifyHistoryUpdate();
        
        if (activeConvId === id) {
          router.push("/chat");
        }
      } catch (err) {
        console.error(err);
      }
    });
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
      setMessages([]);
      setHistory([]);
      setCurrentConvId(null);
      logoutStore();
      router.push("/login");
    }
  };

  return (
    <div className="flex h-screen overflow-hidden bg-background-light text-on-surface font-sans relative">
      {/* 2. Main Chat Workspace */}
      <div className="flex min-w-0 flex-1 flex-col relative h-full bg-background overflow-hidden">
        
        {/* Top Header navbar */}
        <header className="h-14 flex items-center justify-between gap-2 px-3 sm:px-4 border-b border-outline-variant/60 bg-background z-30">
          <div className="flex min-w-0 items-center gap-1 sm:gap-2">
            <MobileSidebarButton />
            {/* Model Selector Dropdown - ChatGPT style */}
            <div ref={modelMenuRef} className="relative">
              <button
                onClick={() => {
                  setShowModelMenu((prev) => {
                    if (!prev) setShowVoiceMenu(false);
                    return !prev;
                  });
                }}
                className="flex items-center gap-1 px-3 py-1.5 text-on-surface font-bold hover:bg-surface-container-high/65 rounded-xl transition-colors text-base"
              >
                <span>ChatGPT</span>
                <ChevronDown className="w-3.5 h-3.5 text-on-surface-variant" />
              </button>

              {showModelMenu && (
                <div className="absolute left-0 top-full mt-1.5 z-50 w-56 max-h-60 overflow-y-auto rounded-xl border border-outline-variant bg-surface-container-low p-1 shadow-2xl">
                  {availableModels.map((model) => (
                    <button
                      key={model.id}
                      onClick={async () => {
                        if (isPremiumModel(model.id) && user?.billing?.plan !== 'pro') {
                          setUpgradeModal({
                            isOpen: true,
                            title: "Tính năng chỉ dành cho Pro",
                            message: "Mô hình AI cao cấp này chỉ dành cho tài khoản Pro. Hãy nâng cấp để sử dụng.",
                            limitType: "premium_model"
                          });
                          setShowModelMenu(false);
                          return;
                        }
                        setSelectedModel(model.id);
                        setShowModelMenu(false);
                        try {
                          await api.saveModelConfig(model.id);
                        } catch (e) {
                          console.error("Failed to save model:", e);
                        }
                      }}
                      className={`w-full rounded-lg px-2.5 py-1.5 text-left text-xs transition-colors flex flex-col gap-0.5 ${
                        selectedModel === model.id ? "bg-surface-container-highest text-on-surface font-semibold" : "text-on-surface-variant hover:bg-surface-container/50 hover:text-on-surface"
                      }`}
                    >
                      <span className="block truncate w-full">{model.name}</span>
                      <span className="block text-[8px] text-zinc-500 font-bold uppercase">{model.provider}</span>
                    </button>
                  ))}
                  {availableModels.length === 0 && (
                    ["gemini-2.5-flash", "gemini-2.5-pro", "auto"].map((model) => (
                      <button
                        key={model}
                        onClick={async () => {
                          if (isPremiumModel(model) && user?.billing?.plan !== 'pro') {
                            setUpgradeModal({
                              isOpen: true,
                              title: "Tính năng chỉ dành cho Pro",
                              message: "Mô hình AI cao cấp này chỉ dành cho tài khoản Pro. Hãy nâng cấp để sử dụng.",
                              limitType: "premium_model"
                            });
                            setShowModelMenu(false);
                            return;
                          }
                          setSelectedModel(model);
                          setShowModelMenu(false);
                          try {
                            await api.saveModelConfig(model);
                          } catch (e) {
                            console.error(e);
                          }
                        }}
                        className={`w-full rounded-lg px-2.5 py-1.5 text-left text-xs transition-colors ${
                          selectedModel === model ? "bg-surface-container-highest text-on-surface font-semibold" : "text-on-surface-variant hover:bg-surface-container/50"
                        }`}
                      >
                        {model}
                      </button>
                    ))
                  )}
                </div>
              )}
            </div>
          </div>

          <div className="flex items-center gap-1.5">
            <div ref={voiceMenuRef} className="relative">
              <button
                type="button"
                onClick={() => {
                  setShowVoiceMenu((prev) => {
                    if (!prev) {
                      setVoiceProviderFilter(selectedTtsProvider);
                      setShowModelMenu(false);
                    }
                    return !prev;
                  });
                }}
                className="inline-flex items-center gap-1.5 bg-transparent hover:bg-surface-container-high rounded-xl px-3 py-1.5 text-xs text-on-surface-variant hover:text-on-surface font-bold transition-all"
                title="Chọn giọng nói TTS cho ESP"
              >
                <Volume2 className="w-3.5 h-3.5 text-emerald-500" />
                <span>
                  {selectedTtsVoiceInfo
                    ? `${selectedTtsVoiceInfo.name} · ${selectedTtsProviderLabel}`
                    : selectedTtsVoice}
                </span>
                <ChevronDown className="w-3 h-3 text-on-surface-variant" />
              </button>

              {showVoiceMenu && (
                <div className="absolute right-0 top-full mt-1.5 z-50 w-[min(360px,calc(100vw-1.5rem))] rounded-2xl border border-outline-variant bg-surface-container-low p-3 shadow-2xl">
                  <div className="border-b border-outline-variant pb-3">
                    <p className="text-[9px] font-black uppercase tracking-wider text-on-surface-variant">Giọng phản hồi ESP</p>
                    <p className="mt-1 text-[10px] text-on-surface-variant/70">Chọn nhà cung cấp trước, sau đó chọn giọng theo miền.</p>
                    <div className="mt-3 grid grid-cols-2 gap-1 rounded-xl border border-outline-variant bg-surface p-1">
                      {TTS_PROVIDERS.map((provider) => (
                        <button
                          key={provider.id}
                          type="button"
                          onClick={() => setVoiceProviderFilter(provider.id)}
                          className={`rounded-lg px-3 py-1.5 text-[10px] font-black transition-colors ${
                            voiceProviderFilter === provider.id
                              ? "bg-surface-container-highest text-on-surface"
                              : "text-on-surface-variant hover:bg-surface-container/60 hover:text-on-surface"
                          }`}
                        >
                          {provider.label}
                        </button>
                      ))}
                    </div>
                  </div>

                  <div className="mt-3 max-h-[360px] overflow-y-auto pr-1">
                    {groupedTtsVoices.map((group) => {
                      const isExpanded = expandedRegions[group.region] !== false;
                      return (
                        <div key={group.region} className="mb-3 last:mb-0">
                          <button
                            type="button"
                            onClick={() => setExpandedRegions(prev => ({
                              ...prev,
                              [group.region]: !isExpanded
                            }))}
                            className="w-full mb-1.5 flex items-center justify-between px-1 py-1 hover:bg-surface-container-high rounded-lg transition-colors text-left"
                          >
                            <div className="flex items-center gap-1.5">
                              {isExpanded ? (
                                <ChevronDown className="w-3 h-3 text-on-surface-variant" />
                              ) : (
                                <ChevronRight className="w-3 h-3 text-on-surface-variant" />
                              )}
                              <span className="text-[9px] font-black uppercase tracking-wider text-on-surface-variant">
                                Miền {group.region}
                              </span>
                            </div>
                            <span className="text-[9px] font-bold text-on-surface-variant/60">{group.voices.length} giọng</span>
                          </button>
                          
                          {isExpanded && (
                            <div className="grid grid-cols-1 gap-1.5 px-1 pb-1">
                              {group.voices.map((voice) => {
                                const isSelected = selectedTtsVoice === voice.id && selectedTtsProvider === voice.provider;
                                return (
                                  <button
                                    key={`${voice.provider}:${voice.id}`}
                                    type="button"
                                    onClick={() => handleSelectTtsVoice(voice.id, voice.provider)}
                                    className={`w-full rounded-xl border px-3.5 py-2 text-left transition-colors flex items-center justify-between ${
                                      isSelected
                                        ? "border-emerald-500/40 bg-emerald-500/10 text-emerald-400"
                                        : "border-outline-variant bg-surface-container text-on-surface-variant hover:border-outline hover:bg-surface-container-high hover:text-on-surface"
                                    }`}
                                  >
                                    <span className="text-xs font-bold">
                                      {voice.name}
                                    </span>
                                    <span className={`text-[9px] font-black px-2 py-0.5 rounded-full ${
                                      voice.gender === "Nam"
                                        ? "bg-blue-500/10 text-blue-300"
                                        : "bg-rose-500/10 text-rose-300"
                                    }`}>
                                      {voice.gender || "TTS"}
                                    </span>
                                  </button>
                                );
                              })}
                            </div>
                          )}
                        </div>
                      );
                    })}
                    {groupedTtsVoices.length === 0 && (
                      <p className="px-3 py-6 text-center text-xs text-zinc-500">Không có giọng nào cho dịch vụ này.</p>
                    )}
                  </div>
                </div>
              )}
            </div>

            {voiceSaveStatus && (
              <span className="hidden md:inline text-[10px] font-bold text-amber-400 max-w-[180px] truncate">
                {voiceSaveStatus}
              </span>
            )}

          </div>
        </header>

        {/* Message scroll container */}
        <div className="flex-1 overflow-y-auto px-4 py-8 md:px-0 bg-background">
          <div className="mx-auto max-w-3xl">
            {messages.length === 0 ? (
              <div className="flex flex-col items-center justify-center text-center mt-12 md:mt-24 select-none">
                <h1 className="text-3xl font-bold tracking-tight text-on-surface mb-8">
                  Hôm nay bạn có câu hỏi gì?
                </h1>

                {/* Grid of quick prompts */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3 max-w-2xl px-4 w-full">
                  {quickPrompts.map((prompt) => (
                    <button
                      key={prompt}
                      onClick={() => handleSearch(prompt)}
                      className="px-4 py-3 text-left text-xs font-semibold text-on-surface-variant bg-surface-container hover:bg-surface-container-high border border-outline-variant rounded-xl transition-all shadow-sm hover:border-outline flex items-center justify-between group"
                    >
                      <span className="pr-4 leading-relaxed">{prompt}</span>
                      <ArrowUpRight className="w-3.5 h-3.5 text-on-surface-variant group-hover:text-on-surface group-hover:translate-x-0.5 group-hover:-translate-y-0.5 transition-all flex-shrink-0" />
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              <div className="space-y-6 pb-36">
                {messages.map((message) => (
                  <div key={message.id} className="flex flex-col">
                    {message.type === "user" ? (
                      /* User prompt bubble - clean right aligned */
                      <div className="flex justify-end mb-2">
                        <div className="bg-surface-container-high text-on-surface font-medium rounded-2xl rounded-tr-sm px-4 py-2.5 max-w-[70%] text-xs leading-relaxed border border-outline-variant">
                          {message.content}
                        </div>
                      </div>
                    ) : (
                      /* AI Assistant Response - ChatGPT flat row design */
                      <div className="flex gap-4 mb-2 items-start py-2">
                        <div className="h-7 w-7 rounded-full bg-indigo-50 border border-indigo-200 text-indigo-600 dark:bg-indigo-950 dark:border-indigo-500/25 dark:text-indigo-400 flex items-center justify-center flex-shrink-0 mt-0.5 shadow-sm">
                          <Bot className="h-4 w-4" />
                        </div>
                        <div className="flex-1 min-w-0 flex flex-col">
                          <div className="prose prose-sm max-w-none text-on-surface font-medium leading-relaxed dark:prose-invert text-[13px]">
                            <ReactMarkdown>{message.content}</ReactMarkdown>
                          </div>
                          
                          {/* Audio Player */}
                          {message.audio_url && (
                            <div className="mt-3 bg-surface-container p-2.5 rounded-xl border border-outline-variant flex flex-col gap-1 max-w-sm">
                              <p className="text-[9px] font-bold text-on-surface-variant uppercase tracking-wider flex items-center gap-1">
                                <Volume2 className="w-3 h-3 text-indigo-400" />
                                <span>Phát âm thanh</span>
                              </p>
                              <audio src={message.audio_url} controls autoPlay className="w-full h-8 dark:filter dark:invert opacity-80 outline-none" />
                            </div>
                          )}

                          {/* Reference documents */}
                          {message.matches && message.matches.length > 0 && (
                            <div className="mt-4 pt-3 border-t border-outline-variant/80 flex flex-col gap-2">
                              <div className="flex items-center gap-1.5 text-[9px] font-black text-on-surface-variant uppercase tracking-wider">
                                <Database className="w-3 h-3 text-indigo-400" />
                                <span>Tài liệu tham chiếu ({message.matches.length}):</span>
                              </div>
                              <div className="flex flex-wrap gap-1.5 mt-0.5">
                                {message.matches.map((match, idx) => (
                                  <button
                                    key={idx}
                                    onClick={() => setSelectedCitation(match)}
                                    className="inline-flex items-center gap-1 bg-surface-container hover:bg-surface-container-high hover:text-on-surface text-on-surface-variant text-[10.5px] font-bold px-2.5 py-1 rounded-lg border border-outline-variant transition-colors"
                                  >
                                    <span className="flex items-center justify-center w-3.5 h-3.5 rounded-full bg-surface-container-high text-on-surface-variant group-hover:text-on-surface text-[8.5px] font-bold mr-0.5">
                                      {idx + 1}
                                    </span>
                                    <span className="max-w-[130px] truncate">{match.title || match.source}</span>
                                  </button>
                                ))}
                              </div>
                            </div>
                          )}
                        </div>
                      </div>
                    )}
                  </div>
                ))}
                
                {isLoading && (
                  <div className="flex gap-4 mb-2 items-start py-2">
                    <div className="h-7 w-7 rounded-full bg-indigo-950 border border-indigo-500/25 flex items-center justify-center text-indigo-400 flex-shrink-0 mt-0.5 shadow-sm animate-pulse">
                      <Bot className="h-4 w-4" />
                    </div>
                    <div className="flex-1 flex items-center gap-2 text-zinc-400 text-xs font-semibold mt-1">
                      <Loader2 className="h-4.5 w-4.5 animate-spin text-indigo-400" />
                      <span>Đang trích xuất tri thức...</span>
                    </div>
                  </div>
                )}
                <div ref={messagesEndRef} />
              </div>
            )}
          </div>
        </div>

        {/* Input Bar Section - ChatGPT Rounded Pill Design */}
        <div className="absolute bottom-0 left-0 right-0 bg-gradient-to-t from-background via-background to-transparent px-4 py-5 md:px-0 z-20">
          <div className="mx-auto max-w-3xl">
            
            {/* ChatGPT-style Rate Limit Banner when free limit reached */}
            {usageLimits?.is_limit_reached && (
              <div className="mb-2.5 p-3.5 rounded-2xl bg-gradient-to-r from-amber-500/15 via-rose-500/15 to-indigo-500/15 border border-amber-500/40 backdrop-blur-md flex flex-col sm:flex-row sm:items-center justify-between gap-3 shadow-xl animate-in fade-in slide-in-from-bottom-2">
                <div className="flex items-center gap-3">
                  <div className="w-9 h-9 rounded-xl bg-amber-500/20 border border-amber-500/50 flex items-center justify-center flex-shrink-0 text-amber-400">
                    <Clock className="w-5 h-5 animate-pulse" />
                  </div>
                  <div>
                    <div className="flex items-center gap-2">
                      <p className="text-xs font-bold text-amber-200">
                        Đã đạt giới hạn yêu cầu miễn phí trong ngày
                      </p>
                      <span className="text-[10px] bg-amber-500/25 border border-amber-500/30 px-2 py-0.5 rounded text-amber-300 font-mono font-bold">
                        {usageLimits.daily_used}/{usageLimits.daily_limit} lượt
                      </span>
                    </div>
                    <p className="text-[11.5px] text-zinc-300 mt-1 flex flex-wrap items-center gap-1.5">
                      <span>Cuộc trò chuyện tiếp theo mở lại sau:</span>
                      <span className="font-mono font-bold text-white text-xs bg-zinc-900/90 px-2.5 py-0.5 rounded border border-zinc-700/80 tracking-widest text-amber-300">
                        {formatCountdown(countdownSeconds)}
                      </span>
                      <span className="text-zinc-400 text-[10.5px]">(lúc 00:00)</span>
                    </p>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => setUpgradeModal({
                    isOpen: true,
                    title: "Nâng cấp gói Pro",
                    message: `Bạn đã sử dụng hết ${usageLimits.daily_limit} lượt chat miễn phí hôm nay. Mở lại sau ${formatCountdown(countdownSeconds)}. Nâng cấp Pro để trò chuyện không giới hạn.`,
                    limitType: "daily_chat"
                  })}
                  className="flex-shrink-0 px-4 py-2 rounded-xl bg-gradient-to-r from-indigo-500 via-purple-500 to-pink-500 hover:opacity-90 text-white text-xs font-extrabold shadow-lg transition-all active:scale-95 flex items-center justify-center gap-1.5"
                >
                  <Sparkles className="w-3.5 h-3.5 text-yellow-300" />
                  <span>Nâng cấp Pro</span>
                </button>
              </div>
            )}

            {/* Input pill */}
            <div className="bg-surface-container rounded-[28px] border border-outline-variant p-2.5 shadow-xl transition-all focus-within:border-outline bg-opacity-95 backdrop-blur relative flex flex-col gap-1.5">
              
              {/* Scope/Dataset filter details inside the editor */}
              {ragMode && selectedDataset && (
                <div className="inline-flex items-center gap-1.5 bg-surface-container-low text-on-surface-variant text-[9px] font-black uppercase px-2.5 py-1 rounded-full border border-outline-variant shadow-sm w-fit ml-2">
                  <Database className="w-2.5 h-2.5 text-indigo-400" />
                  <span>Tìm trong: {selectedDataset}</span>
                  <X className="w-2.5 h-2.5 ml-1 cursor-pointer hover:text-on-surface" onClick={() => setSelectedDataset("")} />
                </div>
              )}

              {(!ragMode || (usageLimits && !usageLimits.is_unlimited && !usageLimits.is_limit_reached)) && (
                <div className="flex items-center gap-1.5 ml-2">
                  {!ragMode && (
                    <span
                      role="img"
                      title="Hỏi trực tiếp Model GPT (Không dùng tài liệu)"
                      aria-label="Hỏi trực tiếp Model GPT (Không dùng tài liệu)"
                      className="inline-flex items-center justify-center w-6 h-6 rounded-full bg-surface-container-low text-yellow-500 border border-outline-variant shadow-sm"
                    >
                      <Sparkles className="w-3 h-3 animate-pulse" />
                    </span>
                  )}

                  {/* Daily quota status for normal accounts */}
                  {usageLimits && !usageLimits.is_unlimited && !usageLimits.is_limit_reached && (
                    <span
                      role="img"
                      title={`Lượt chat hôm nay: ${usageLimits.daily_used}/${usageLimits.daily_limit} (còn ${usageLimits.daily_remaining} lượt)`}
                      aria-label={`Lượt chat hôm nay: ${usageLimits.daily_used}/${usageLimits.daily_limit} (còn ${usageLimits.daily_remaining} lượt)`}
                      className="inline-flex items-center justify-center w-6 h-6 rounded-full bg-surface-container-low text-zinc-400 border border-outline-variant shadow-sm"
                    >
                      <Clock className="w-3 h-3" />
                    </span>
                  )}
                </div>
              )}

              <div className="flex items-center w-full px-2">
                {/* Left Attachment button */}
                <Link
                  href="/documents"
                  className="flex items-center justify-center w-8 h-8 rounded-full text-on-surface-variant hover:text-on-surface hover:bg-surface-container-high transition-colors mr-1 flex-shrink-0"
                  title="Quản lý và tải lên tài liệu"
                >
                  <Plus className="w-4.5 h-4.5" />
                </Link>

                <textarea
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  onKeyDown={handleKeyDown}
                  disabled={Boolean(usageLimits?.is_limit_reached)}
                  placeholder={
                    usageLimits?.is_limit_reached
                      ? `Đã đạt giới hạn câu hỏi miễn phí hôm nay (${usageLimits.daily_limit}/${usageLimits.daily_limit}). Mở lại sau ${formatCountdown(countdownSeconds)}...`
                      : "Hỏi bất kỳ điều gì..."
                  }
                  rows={1}
                  className={`flex-1 bg-transparent text-on-surface placeholder:text-on-surface-variant/40 outline-none text-sm resize-none font-medium py-1 px-1 max-h-32 overflow-y-auto leading-relaxed ${
                    usageLimits?.is_limit_reached ? "cursor-not-allowed opacity-60" : ""
                  }`}
                />

                {/* Right controls: Speech, Audio output helper, and Send */}
                <div className="flex items-center gap-1 flex-shrink-0 ml-1">
                  <button 
                    type="button"
                    onClick={toggleListening}
                    disabled={Boolean(usageLimits?.is_limit_reached)}
                    className={`flex items-center justify-center w-8 h-8 rounded-full transition-all ${
                      usageLimits?.is_limit_reached
                        ? "text-zinc-600 cursor-not-allowed"
                        : isListening
                        ? "bg-red-650 text-white animate-pulse"
                        : "text-zinc-400 hover:text-zinc-200 hover:bg-zinc-800"
                    }`}
                    title={usageLimits?.is_limit_reached ? "Đã đạt giới hạn câu hỏi hôm nay" : (isListening ? "Đang ghi âm giọng nói..." : "Ghi âm giọng nói")}
                  >
                    {isListening ? (
                      <MicOff className="w-4 h-4" />
                    ) : (
                      <Mic className="w-4 h-4" />
                    )}
                  </button>

                  <button 
                    type="button"
                    className="flex items-center justify-center w-8 h-8 rounded-full text-zinc-400 hover:text-zinc-250 hover:bg-zinc-800 transition-colors"
                    title="Chế độ giọng nói (Voice Mode)"
                  >
                    <Volume2 className="w-4 h-4" />
                  </button>

                  <button
                    onClick={() => handleSearch(query)}
                    disabled={!query.trim() || isLoading || Boolean(usageLimits?.is_limit_reached)}
                    className={`w-8 h-8 rounded-full flex items-center justify-center transition-all shadow-md active:scale-95 ${
                      query.trim() && !isLoading && !usageLimits?.is_limit_reached
                        ? "bg-white text-black hover:bg-zinc-200"
                        : "bg-zinc-800 text-zinc-600 cursor-not-allowed"
                    }`}
                  >
                    <Send className="w-3.5 h-3.5 fill-current" />
                  </button>
                </div>
              </div>
            </div>

            <p className="text-[10px] text-zinc-550 text-center mt-2.5 font-semibold leading-none select-none">
              Trợ lý AI có thể đưa ra kết quả chưa chính xác. Hãy kiểm tra lại các tài liệu trích dẫn nguồn.
            </p>
          </div>
        </div>
      </div>

      {/* 3. Citation Inspector Drawer (ChatGPT Sleek Right panel) */}
      {selectedCitation && (
        <div ref={citationRef} className="absolute inset-y-0 right-0 w-full md:w-[420px] bg-surface-container border-l border-outline-variant/80 shadow-2xl z-50 flex flex-col animate-slide-in-right text-on-surface">
          
          {/* Header */}
          <div className="flex items-center justify-between p-4 border-b border-outline-variant">
            <div className="flex items-center gap-2">
              <Info className="w-4 h-4 text-indigo-400" />
              <h3 className="font-bold text-sm text-on-surface">Thông tin trích dẫn</h3>
            </div>
            <button 
              onClick={() => setSelectedCitation(null)}
              className="p-1 rounded-lg hover:bg-surface-container-high text-on-surface-variant hover:text-on-surface transition-colors"
            >
              <X className="w-4.5 h-4.5" />
            </button>
          </div>

          {/* Content */}
          <div className="flex-1 overflow-y-auto p-4 space-y-4 text-on-surface-variant">
            
            {/* File info card */}
            <div className="bg-surface p-3.5 rounded-xl border border-outline-variant">
              <div className="flex items-center gap-2 mb-2">
                <FileText className="w-4 h-4 text-indigo-400" />
                <span className="text-xs font-bold text-on-surface truncate">{selectedCitation.source}</span>
              </div>
              <p className="text-[9px] font-black text-on-surface-variant uppercase tracking-wider">Tiêu đề đề mục:</p>
              <p className="text-xs font-semibold text-on-surface mt-0.5 leading-relaxed">{selectedCitation.title}</p>
            </div>

            {/* Fusion Stats Grid */}
            <div className="grid grid-cols-2 gap-2">
              <div className="bg-zinc-900/60 p-3 rounded-xl border border-zinc-850 text-center">
                <p className="text-[9px] font-black text-indigo-400 uppercase tracking-wider">RRF Score</p>
                <p className="text-lg font-black text-white mt-1">{selectedCitation.rrf_score ? selectedCitation.rrf_score.toFixed(4) : "0.00"}</p>
              </div>
              <div className="bg-surface-container-low p-3 rounded-xl border border-outline-variant text-center">
                <p className="text-[9px] font-black text-indigo-400 uppercase tracking-wider">Rerank Score</p>
                <p className="text-lg font-black text-on-surface mt-1">{selectedCitation.score ? selectedCitation.score.toFixed(1) : "0.0"}</p>
              </div>
              
              <div className="bg-surface-container-low/50 p-2.5 rounded-xl border border-outline-variant/60">
                <p className="text-[9px] font-black text-on-surface-variant uppercase tracking-wider">Lexical Match</p>
                <p className="text-xs font-bold text-on-surface mt-1">Rank: #{selectedCitation.lexical_rank || "N/A"}</p>
                <p className="text-[10px] text-on-surface-variant font-bold">Score: {selectedCitation.lexical_score || 0}</p>
              </div>
              <div className="bg-surface-container-low/50 p-2.5 rounded-xl border border-outline-variant/60">
                <p className="text-[9px] font-black text-on-surface-variant uppercase tracking-wider">Vector Similarity</p>
                <p className="text-xs font-bold text-on-surface mt-1">Rank: #{selectedCitation.vector_rank || "N/A"}</p>
                <p className="text-[10px] text-on-surface-variant font-bold">Similarity: {selectedCitation.vector_similarity ? selectedCitation.vector_similarity.toFixed(4) : "0.00"}</p>
              </div>
            </div>

            {/* Parent Chunk */}
            <div className="space-y-1.5">
              <label className="block text-[9px] font-black text-on-surface-variant uppercase tracking-wider">Ngữ cảnh gốc đầy đủ (Parent Chunk):</label>
              <div className="bg-surface p-3.5 rounded-xl border border-outline-variant text-xs font-medium text-on-surface leading-relaxed max-h-60 overflow-y-auto whitespace-pre-wrap">
                {selectedCitation.content}
              </div>
            </div>

            {/* Child Chunk */}
            {selectedCitation.child_content && (
              <div className="space-y-1.5">
                <label className="block text-[9px] font-black text-on-surface-variant uppercase tracking-wider">Đoạn tìm khớp trực tiếp (Child Chunk):</label>
                <div className="bg-yellow-950/15 p-3.5 rounded-xl border border-yellow-900/35 text-xs font-medium text-on-surface leading-relaxed max-h-48 overflow-y-auto whitespace-pre-wrap">
                  {selectedCitation.child_content}
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Upgrade Plan Modal */}
      {upgradeModal.isOpen && (
        <div className="fixed inset-0 z-[110] flex items-center justify-center bg-black/85 backdrop-blur-sm transition-opacity duration-300">
          <div className="w-full max-w-md rounded-2xl border border-outline-variant bg-surface/95 p-6 shadow-2xl relative overflow-hidden backdrop-blur-md flex flex-col items-center text-center animate-fade-in-up text-on-surface">
            {/* Ambient Background Glow */}
            <div className="absolute top-0 left-1/2 -translate-x-1/2 w-64 h-32 bg-indigo-500/10 blur-[80px] rounded-full pointer-events-none" />

            <button 
              onClick={() => setUpgradeModal({ ...upgradeModal, isOpen: false })}
              className="absolute top-4 right-4 rounded-lg p-1 text-zinc-500 hover:bg-zinc-800 hover:text-zinc-200 transition-colors"
            >
              <X className="h-4 w-4" />
            </button>

            {/* Icon Banner */}
            <div className="relative mt-2 mb-4">
              <div className="w-16 h-16 rounded-full bg-gradient-to-tr from-indigo-500/20 via-purple-500/20 to-pink-500/20 border border-indigo-500/20 flex items-center justify-center relative">
                {upgradeModal.limitType === 'daily_chat' && (
                  <Sparkles className="w-8 h-8 text-yellow-400 animate-pulse" />
                )}
                {upgradeModal.limitType === 'premium_model' && (
                  <Cpu className="w-8 h-8 text-indigo-400" />
                )}
                {upgradeModal.limitType === 'document_count' && (
                  <Library className="w-8 h-8 text-emerald-400" />
                )}
                {upgradeModal.limitType === 'file_size' && (
                  <FileText className="w-8 h-8 text-rose-400" />
                )}
              </div>
            </div>

            <h3 className="text-base font-black text-white tracking-tight px-2">
              {upgradeModal.title}
            </h3>
            
            <p className="text-zinc-400 text-xs mt-2.5 px-4 leading-relaxed font-medium">
              {upgradeModal.message}
            </p>

            {upgradeModal.limitType === 'daily_chat' && countdownSeconds > 0 && (
              <div className="my-3 py-2.5 px-4 rounded-xl bg-zinc-900/90 border border-amber-500/30 flex items-center justify-center gap-2 text-xs font-mono shadow-inner">
                <Clock className="w-4 h-4 text-amber-400 animate-pulse" />
                <span className="text-zinc-300">Mở lại sau:</span>
                <span className="text-amber-300 font-bold tracking-wider text-sm">{formatCountdown(countdownSeconds)}</span>
                <span className="text-zinc-500 text-[10px]">(lúc 00:00)</span>
              </div>
            )}

            {/* Premium Benefits List */}
            <div className="w-full text-left my-5 bg-surface-container rounded-xl border border-outline-variant p-4 space-y-2.5">
              <p className="text-[9px] font-black uppercase tracking-wider text-on-surface-variant mb-1">Đặc quyền nâng cấp Pro:</p>
              
              <div className="flex items-start gap-2.5 text-xs text-on-surface">
                <span className="text-emerald-400 font-bold mt-0.5">✓</span>
                <span>Trò chuyện không giới hạn lượt dùng mỗi ngày</span>
              </div>
              <div className="flex items-start gap-2.5 text-xs text-on-surface">
                <span className="text-emerald-400 font-bold mt-0.5">✓</span>
                <span>Sử dụng mô hình AI cao cấp nhất (GPT-4, Gemini Pro...)</span>
              </div>
              <div className="flex items-start gap-2.5 text-xs text-on-surface">
                <span className="text-emerald-400 font-bold mt-0.5">✓</span>
                <span>Tải lên và lưu trữ tài liệu thư viện không giới hạn</span>
              </div>
              <div className="flex items-start gap-2.5 text-xs text-on-surface">
                <span className="text-emerald-400 font-bold mt-0.5">✓</span>
                <span>Tốc độ phản hồi ưu tiên, độ chính xác tìm kiếm tối đa</span>
              </div>
            </div>

            {/* Action Buttons */}
            <button
              onClick={() => {
                setUpgradeModal({ ...upgradeModal, isOpen: false });
              }}
              className="w-full py-3 rounded-xl bg-gradient-to-r from-indigo-500 via-purple-500 to-pink-500 hover:opacity-95 text-white font-extrabold text-xs tracking-wider uppercase transition-all shadow-lg shadow-indigo-500/25 active:scale-[0.98]"
            >
              Đã hiểu
            </button>

            <button
              onClick={() => setUpgradeModal({ ...upgradeModal, isOpen: false })}
              className="mt-3.5 text-xs text-on-surface-variant hover:text-on-surface font-bold transition-colors"
            >
              Đóng
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

export default function ChatPage() {
  return (
    <Suspense fallback={
      <div className="h-screen flex items-center justify-center bg-background-light">
        <Loader2 className="w-8 h-8 animate-spin text-on-surface-variant" />
      </div>
    }>
      <ChatContent />
    </Suspense>
  );
}
