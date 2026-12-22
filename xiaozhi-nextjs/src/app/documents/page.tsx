"use client";

import { useState, useEffect, useRef, useCallback, Suspense } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import Link from "next/link";
import { motion, AnimatePresence } from "framer-motion";
import { api } from "@/lib/api";
import { useAuthStore, useUiStore } from "@/lib/store";
import { loadUserHistory, saveUserHistory } from "@/lib/userHistory";
import { useDialog } from "@/lib/dialog";
import { useClickOutside } from "@/lib/useClickOutside";
import { MobileSidebarButton } from "@/components/MobileSidebar";
import {
  Bot,
  ChevronDown,
  ChevronUp,
  Loader2,
  Database,
  Sparkles,
  Plus,
  Trash2,
  BookOpen,
  X,
  FileText,
  PanelLeftClose,
  PanelLeftOpen,
  Library,
  Search,
  Volume2,
  ArrowUpRight,
  Shield,
  Key,
  User,
  LogOut,
  SquarePen,
  MoreHorizontal,
  Cpu,
  RefreshCw,
  Upload,
  ArrowLeft,
  Settings,
  Folder,
  FolderOpen,
  CheckCircle2,
  Truck,
} from "lucide-react";

interface Message {
  id: string;
  type: "user" | "system";
  content: string;
  timestamp: string;
  audio_url?: string;
  matches?: any[];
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

interface Document {
  name: string;
  size: number;
  modified: string;
}

interface Dataset {
  id: string;
  name: string;
  desc: string;
  icon: any;
  color: string;
}

const DATASETS: Dataset[] = [
  { id: "chinh_tri", name: "Dataset Chính trị", desc: "Tài liệu học tập chính trị quân khu, nghị quyết đảng bộ.", icon: BookOpen, color: "text-blue-600 bg-blue-50 border-blue-200 dark:text-blue-400 dark:bg-blue-950/45 dark:border-blue-900/40" },
  { id: "quan_su", name: "Dataset Quân sự", desc: "Quy định tác chiến, điều lệnh đội ngũ, tài liệu huấn luyện chiến đấu.", icon: Shield, color: "text-red-600 bg-red-50 border-red-200 dark:text-red-400 dark:bg-red-950/45 dark:border-red-900/40" },
  { id: "hau_can", name: "Dataset Hậu cần", desc: "Quy chế bảo đảm hậu cần, định mức ăn quân nhu quân trang.", icon: Truck, color: "text-amber-600 bg-amber-50 border-amber-200 dark:text-amber-400 dark:bg-amber-950/45 dark:border-amber-900/40" },
  { id: "ky_thuat", name: "Dataset Kỹ thuật", desc: "Hướng dẫn kỹ thuật thiết bị, quy trình sửa chữa bảo dưỡng.", icon: Cpu, color: "text-indigo-650 bg-indigo-50 border-indigo-200 dark:text-indigo-400 dark:bg-indigo-950/45 dark:border-indigo-900/40" },
  { id: "other", name: "Dataset Tài liệu khác", desc: "Các văn bản pháp luật, hướng dẫn học tập và tệp tự tải lên.", icon: Folder, color: "text-on-surface-variant bg-surface-container border-outline-variant dark:text-zinc-400 dark:bg-zinc-900/60 dark:border-zinc-800" },
];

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

function notifyHistoryUpdate() {
  if (typeof window !== "undefined") {
    window.dispatchEvent(new Event("conversation-updated"));
  }
}

function DocumentsContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const checkAuth = useAuthStore((state) => state.checkAuth);
  const { user, logout: logoutStore } = useAuthStore();
  const { alert, confirm } = useDialog();

  // Collapsible Sidebar state - ChatGPT style
  const isSidebarOpen = true;
  const [history, setHistory] = useState<Conversation[]>([]);
  const [currentConvId, setCurrentConvId] = useState<string | null>(null);

  // Profile Modal/Dropdown inside ChatGPT Sidebar
  const [showProfileDropdown, setShowProfileDropdown] = useState(false);
  const [isProfileModalOpen, setIsProfileModalOpen] = useState(false);
  const [profileModalTab, setProfileModalTab] = useState("general");

  // Model select
  const [selectedModel, setSelectedModel] = useState("auto");
  const [showModelMenu, setShowModelMenu] = useState(false);
  const modelMenuRef = useClickOutside<HTMLDivElement>(() => {
    setShowModelMenu(false);
  }, showModelMenu);
  const [availableModels, setAvailableModels] = useState<any[]>([]);

  // Documents Page state
  const [documents, setDocuments] = useState<Document[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isUploading, setIsUploading] = useState(false);
  const [isRebuilding, setIsRebuilding] = useState(false);
  const [activeTab, setActiveTab] = useState<"all" | "text" | "audio">("all");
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

  // selected dataset workspace & tabs inside workspace
  const { selectedDataset: sharedSelectedDataset, setSelectedDataset: setSharedSelectedDataset } = useUiStore();
  const selectedDatasetId = sharedSelectedDataset || null;
  const setSelectedDatasetId = (value: string | null) => setSharedSelectedDataset(value || "");
  const [workspaceTab, setWorkspaceTab] = useState<"files" | "config" | "test">("files");

  // Configuration settings
  const [chunkSize, setChunkSize] = useState<number>(400);
  const [chunkOverlap, setChunkOverlap] = useState<number>(100);
  const [parserType, setParserType] = useState<string>("law");

  // RAG Test search
  const [testQuery, setTestQuery] = useState("");
  const [testMatches, setTestMatches] = useState<any[]>([]);
  const [isTesting, setIsTesting] = useState(false);

  const loadLocalHistory = () => {
    setHistory(loadHistory(user?.email));
  };

  useEffect(() => {
    loadLocalHistory();
    window.addEventListener("conversation-updated", loadLocalHistory);
    return () => window.removeEventListener("conversation-updated", loadLocalHistory);
  }, [user?.email]);

  useEffect(() => {
    const fetchConfigAndModels = async () => {
      if (!checkAuth()) {
        router.push("/login");
        return;
      }
      try {
        const config = await api.getModelConfig();
        if (config.model) {
          setSelectedModel(config.model);
        }
        const modelsData = await api.getAvailableModels();
        if (modelsData && modelsData.models) {
          setAvailableModels(modelsData.models);
        }
      } catch (error) {
        console.error(error);
      }
    };
    fetchConfigAndModels();
  }, [checkAuth, router]);

  const loadDocuments = async () => {
    try {
      const data = await api.getDocuments();
      setDocuments(data.documents || []);
    } catch (error) {
      console.error("Error loading documents:", error);
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    if (!checkAuth()) {
      router.push("/login");
      return;
    }
    setDocuments([]);
    setIsLoading(true);
    loadDocuments();
  }, [checkAuth, router, user?.email]);

  useEffect(() => {
    if (selectedDatasetId) {
      setWorkspaceTab("files");
      setActiveTab("all");
    }
  }, [selectedDatasetId]);

  const getDocDataset = (filename: string): string => {
    const name = filename.toLowerCase();
    if (name.includes("chinh_tri")) return "chinh_tri";
    if (name.includes("quan_su")) return "quan_su";
    if (name.includes("hau_can")) return "hau_can";
    if (name.includes("ky_thuat")) return "ky_thuat";
    return "other";
  };

  const handleUpload = async (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (!file) return;

    // Enforce Free tier limits client-side immediately
    if (user?.billing?.plan !== 'pro') {
      if (file.size > 2 * 1024 * 1024) {
        setUpgradeModal({
          isOpen: true,
          title: "Kích thước tệp quá lớn",
          message: "Gói Free chỉ hỗ trợ tải lên tài liệu tối đa 2MB. Vui lòng nâng cấp Pro để tải lên tệp lớn hơn.",
          limitType: "file_size"
        });
        event.target.value = "";
        return;
      }

      if (documents.length >= 3) {
        setUpgradeModal({
          isOpen: true,
          title: "Vượt quá giới hạn tài liệu",
          message: "Gói Free chỉ được lưu trữ tối đa 3 tài liệu trong thư viện. Vui lòng nâng cấp Pro để lưu trữ không giới hạn.",
          limitType: "document_count"
        });
        event.target.value = "";
        return;
      }
    }

    let uploadFile = file;
    if (selectedDatasetId && selectedDatasetId !== "other") {
      const extension = file.name.substring(file.name.lastIndexOf("."));
      const baseName = file.name.substring(0, file.name.lastIndexOf("."));
      if (!baseName.toLowerCase().includes(selectedDatasetId)) {
        const newName = `${selectedDatasetId}_${baseName}${extension}`;
        uploadFile = new File([file], newName, { type: file.type });
      }
    }

    setIsUploading(true);
    try {
      await api.uploadDocument(uploadFile);
      await alert("Tài liệu đã được tải lên thành công!", { kind: "success" });
      loadDocuments();
    } catch (error: any) {
      const errCode = error.response?.data?.error;
      const serverMessage = error.response?.data?.message;
      if (errCode === "FILE_SIZE_LIMIT_EXCEEDED" || errCode === "DOCUMENT_COUNT_LIMIT_EXCEEDED") {
        setUpgradeModal({
          isOpen: true,
          title: errCode === "FILE_SIZE_LIMIT_EXCEEDED" ? "Kích thước tệp quá lớn" : "Vượt quá giới hạn tài liệu",
          message: serverMessage || "Vui lòng nâng cấp gói Pro để tiếp tục.",
          limitType: errCode === "FILE_SIZE_LIMIT_EXCEEDED" ? "file_size" : "document_count"
        });
      } else {
        await alert(`Lỗi: ${serverMessage || error.response?.data?.error || error.message}`, { kind: "error" });
      }
    } finally {
      setIsUploading(false);
      event.target.value = "";
    }
  };

  const handleDelete = async (filename: string) => {
    const ok = await confirm(`Xóa tệp "${filename}" khỏi hệ thống?`, {
      title: "Xóa tệp",
      confirmText: "Xóa",
    });
    if (!ok) return;

    try {
      await api.deleteDocument(filename);
      await alert("Tệp đã được xóa thành công!", { kind: "success" });
      loadDocuments();
    } catch (error: any) {
      await alert(`Lỗi: ${error.response?.data?.error || error.message}`, { kind: "error" });
    }
  };

  const handleRebuildIndex = async () => {
    const ok = await confirm("Đồng bộ lại chỉ mục tìm kiếm? Hệ thống sẽ cập nhật lại toàn bộ dữ liệu tài liệu và có thể mất vài phút.", {
      title: "Đồng bộ dữ liệu",
      confirmText: "Đồng bộ",
    });
    if (!ok) return;

    setIsRebuilding(true);
    try {
      await api.rebuildVectorIndex();
      await alert("Đồng bộ dữ liệu tài liệu thành công!", { kind: "success" });
    } catch (error: any) {
      await alert(`Lỗi: ${error.response?.data?.error || error.message}`, { kind: "error" });
    } finally {
      setIsRebuilding(false);
    }
  };

  const handleTestSearch = async () => {
    if (!testQuery.trim() || isTesting) return;
    setIsTesting(true);
    try {
      const response = await api.search(testQuery, { 
        model: "auto", 
        dataset: selectedDatasetId || undefined 
      });
      setTestMatches(Array.isArray(response.matches) ? response.matches : []);
    } catch (error) {
      console.error(error);
      await alert("Lỗi khi tìm kiếm thử nghiệm tài liệu", { kind: "error" });
    } finally {
      setIsTesting(false);
    }
  };

  const formatFileSize = (bytes: number) => {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  };

  const currentCategoryDocs = documents.filter(
    (doc) => getDocDataset(doc.name) === selectedDatasetId
  );

  const textDocsCount = currentCategoryDocs.filter((doc) => {
    const ext = doc.name.substring(doc.name.lastIndexOf(".")).toLowerCase();
    return [".md", ".txt", ".pdf", ".docx"].includes(ext);
  }).length;

  const audioDocsCount = currentCategoryDocs.filter((doc) => {
    const ext = doc.name.substring(doc.name.lastIndexOf(".")).toLowerCase();
    return [".wav", ".mp3"].includes(ext);
  }).length;

  const getWorkspaceDocs = () => {
    return currentCategoryDocs.filter((doc) => {
      const ext = doc.name.substring(doc.name.lastIndexOf(".")).toLowerCase();
      const isText = [".md", ".txt", ".pdf", ".docx"].includes(ext);
      const isAudio = [".wav", ".mp3"].includes(ext);
      
      if (activeTab === "text") return isText;
      if (activeTab === "audio") return isAudio;
      return true;
    });
  };

  const getDatasetDocCount = (datasetId: string) => {
    return documents.filter((doc) => getDocDataset(doc.name) === datasetId).length;
  };

  const handleLogout = async () => {
    const ok = await confirm("Bạn có chắc chắn muốn đăng xuất không?", {
      title: "Đăng xuất",
      confirmText: "Đăng xuất",
    });
    if (!ok) return;
    try {
      await api.logout();
      setDocuments([]);
      setHistory([]);
      logoutStore();
      router.push("/login");
    } catch {
      setDocuments([]);
      setHistory([]);
      logoutStore();
      router.push("/login");
    }
  };

  const handleNewConversation = () => {
    router.push("/chat");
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
        if (currentConvId === id) {
          setCurrentConvId(null);
        }
      } catch (err) {
        console.error(err);
      }
    });
  };

  const selectedDataset = DATASETS.find(d => d.id === selectedDatasetId);
  const workspaceDocs = getWorkspaceDocs();

  return (
    <div className="flex h-screen overflow-hidden bg-background-light text-on-surface font-sans relative">
      {/* 2. Main Workspace */}
      <div className="flex min-w-0 flex-1 flex-col relative h-full bg-background overflow-hidden">
        
        {/* Top Header navbar */}
        <header className="h-14 flex items-center justify-between gap-2 px-3 sm:px-4 border-b border-outline-variant/60 bg-background z-30">
          <div className="flex min-w-0 items-center gap-1 sm:gap-2">
            <MobileSidebarButton />
            <Link
              href="/chat"
              className="p-1.5 rounded-lg text-on-surface-variant hover:text-on-surface hover:bg-surface-container-high/80 transition-colors mr-2 flex items-center justify-center"
              title="Quay lại đoạn chat chính"
            >
              <ArrowLeft className="h-4.5 w-4.5 text-indigo-400" />
            </Link>

            {/* Model Selector Dropdown - ChatGPT style */}
            <div ref={modelMenuRef} className="relative">
              <button
                onClick={() => setShowModelMenu(!showModelMenu)}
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
                      <span className="block text-[8px] text-on-surface-variant/60 font-bold uppercase">{model.provider}</span>
                    </button>
                  ))}
                </div>
              )}
            </div>
          </div>

          <div className="flex items-center gap-1.5" />
        </header>

        {/* Content Body */}
        <div className="flex-1 overflow-y-auto p-4 sm:p-6 bg-background">
          <div className="max-w-5xl mx-auto space-y-6">

            <AnimatePresence mode="wait">
              {/* 1. Dataset Selection Grid View */}
              {!selectedDatasetId ? (
                <motion.div
                  key="grid"
                  initial={{ opacity: 0, y: 15 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, y: -15 }}
                  transition={{ duration: 0.2 }}
                  className="space-y-6"
                >
                <div className="border-b border-outline-variant pb-4">
                  <h1 className="text-xl font-bold text-on-surface flex items-center gap-2">
                    <Database className="h-5 w-5 text-indigo-400" />
                    <span>Kho dữ liệu Tri thức</span>
                  </h1>
                  <p className="text-xs text-on-surface-variant mt-1">
                    Phân loại các tập dữ liệu theo chủ đề. Chọn một thư mục để quản lý tệp tin hoặc cấu hình.
                  </p>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                  {DATASETS.map((dataset) => {
                    const Icon = dataset.icon;
                    const docCount = getDatasetDocCount(dataset.id);
                    return (
                      <div
                        key={dataset.id}
                        onClick={() => {
                          setSelectedDatasetId(dataset.id);
                          setWorkspaceTab("files");
                          setTestMatches([]);
                          setTestQuery("");
                        }}
                        className="bg-surface border border-outline-variant rounded-2xl p-5 hover:border-outline hover:bg-surface-container transition-all duration-200 cursor-pointer group flex flex-col justify-between h-48 shadow-xl"
                      >
                        <div>
                          <div className="flex items-center justify-between mb-3.5">
                            <div className={`flex h-10 w-10 items-center justify-center rounded-xl border ${dataset.color}`}>
                              <Icon className="h-5 w-5" />
                            </div>
                            <span className="text-[10px] font-bold px-2 py-0.5 rounded bg-surface-container-low border border-outline-variant text-on-surface-variant">
                              {docCount} tệp tin
                            </span>
                          </div>
                          <h3 className="font-bold text-xs text-on-surface group-hover:text-indigo-400 transition-colors">
                            {dataset.name}
                          </h3>
                          <p className="text-on-surface-variant text-[11px] mt-1.5 line-clamp-2 leading-relaxed">
                            {dataset.desc}
                          </p>
                        </div>
                        <div className="text-[9.5px] font-bold text-on-surface-variant border-t border-outline-variant pt-2 flex items-center justify-between">
                          <span>Định dạng: MD, PDF, DOCX, WAV</span>
                          <span className="text-indigo-450 group-hover:translate-x-1 transition-all">Chi tiết →</span>
                        </div>
                      </div>
                    );
                  })}
                </div>
              </motion.div>
            ) : (
              
              // 2. RAGFlow Style Dataset Workspace (Detail view)
              <motion.div
                key="detail"
                initial={{ opacity: 0, y: 15 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -15 }}
                transition={{ duration: 0.2 }}
                className="bg-surface border border-outline-variant rounded-2xl p-6 shadow-xl space-y-6"
              >
                
                {/* Header & Back Action */}
                <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-outline-variant pb-5">
                  <div className="flex items-start gap-3.5">
                    <button
                      onClick={() => setSelectedDatasetId(null)}
                      className="p-2 rounded-xl border border-outline bg-surface-container-low/40 hover:bg-surface-container hover:text-on-surface text-on-surface-variant transition-all"
                      title="Quay lại danh sách Dataset"
                    >
                      <ArrowLeft className="w-4.5 h-4.5" />
                    </button>
                    <div>
                      <div className="flex items-center gap-2 flex-wrap">
                        <h2 className="text-base font-bold text-on-surface">{selectedDataset?.name}</h2>
                        <span className="bg-emerald-950/40 text-emerald-400 text-[10px] font-black px-2 py-0.5 rounded border border-emerald-900/60 uppercase">
                          Kho dữ liệu đang hoạt động
                        </span>
                      </div>
                      <p className="text-on-surface-variant text-xs mt-1 font-semibold">{selectedDataset?.desc}</p>
                    </div>
                  </div>

                  {/* Quick action buttons */}
                  <div className="flex items-center gap-2 flex-shrink-0">
                    <button
                      onClick={handleRebuildIndex}
                      disabled={isRebuilding}
                      className="flex items-center gap-1.5 px-3.5 py-2 rounded-xl border border-outline-variant text-on-surface-variant bg-surface-container hover:bg-surface-container-high text-xs font-bold transition-all disabled:opacity-50"
                    >
                      <RefreshCw className={`w-3.5 h-3.5 text-indigo-400 ${isRebuilding ? "animate-spin" : ""}`} />
                      <span>Đồng bộ dữ liệu</span>
                    </button>

                    <label className="flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-on-surface hover:bg-on-surface/90 text-surface text-xs font-bold cursor-pointer transition-all shadow-md active:scale-98">
                      <input
                        type="file"
                        accept=".md,.txt,.pdf,.docx,.wav,.mp3"
                        onChange={handleUpload}
                        disabled={isUploading}
                        className="hidden"
                      />
                      <Upload className="w-3.5 h-3.5 text-surface" />
                      <span>{isUploading ? "Đang tải..." : "Tải lên tệp"}</span>
                    </label>
                  </div>
                </div>

                {/* Tab Selector Inside Workspace */}
                <div className="flex border-b border-outline-variant/60">
                  <button
                    onClick={() => setWorkspaceTab("files")}
                    className={`pb-3 text-xs font-bold border-b-2 px-4 transition-all ${
                      workspaceTab === "files"
                        ? "border-indigo-500 text-on-surface"
                        : "border-transparent text-on-surface-variant hover:text-on-surface"
                    }`}
                  >
                    Tệp tài liệu ({currentCategoryDocs.length})
                  </button>
                  <button
                    onClick={() => setWorkspaceTab("config")}
                    className={`pb-3 text-xs font-bold border-b-2 px-4 transition-all ${
                      workspaceTab === "config"
                        ? "border-indigo-500 text-on-surface"
                        : "border-transparent text-on-surface-variant hover:text-on-surface"
                    }`}
                  >
                    Cấu hình Chunking
                  </button>
                  <button
                    onClick={() => setWorkspaceTab("test")}
                    className={`pb-3 text-xs font-bold border-b-2 px-4 transition-all ${
                      workspaceTab === "test"
                        ? "border-indigo-500 text-on-surface"
                        : "border-transparent text-on-surface-variant hover:text-on-surface"
                    }`}
                  >
                    Tìm kiếm thử nghiệm
                  </button>
                </div>

                {/* Tab Content 1: Files List */}
                {workspaceTab === "files" && (
                  <motion.div
                    initial={{ opacity: 0, y: 8 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ duration: 0.15 }}
                    className="space-y-4"
                  >
                    {/* Type Category Tab */}
                    <div className="flex gap-1 p-1 bg-surface-container border border-outline-variant rounded-xl w-fit">
                      <button
                        onClick={() => setActiveTab("all")}
                        className={`px-3.5 py-1.5 text-xs font-bold rounded-lg transition-all ${
                          activeTab === "all"
                            ? "bg-surface-container-highest text-on-surface shadow-md"
                            : "text-on-surface-variant hover:text-on-surface"
                        }`}
                      >
                        Tất cả ({currentCategoryDocs.length})
                      </button>
                      <button
                        onClick={() => setActiveTab("text")}
                        className={`px-3.5 py-1.5 text-xs font-bold rounded-lg transition-all ${
                          activeTab === "text"
                            ? "bg-surface-container-highest text-on-surface shadow-md"
                            : "text-on-surface-variant hover:text-on-surface"
                        }`}
                      >
                        Tài liệu văn bản ({textDocsCount})
                      </button>
                      <button
                        onClick={() => setActiveTab("audio")}
                        className={`px-3.5 py-1.5 text-xs font-bold rounded-lg transition-all ${
                          activeTab === "audio"
                            ? "bg-surface-container-highest text-on-surface shadow-md"
                            : "text-on-surface-variant hover:text-on-surface"
                        }`}
                      >
                        Tệp âm thanh ({audioDocsCount})
                      </button>
                    </div>

                    {workspaceDocs.length === 0 ? (
                      <div className="text-center py-14 border border-dashed border-outline rounded-2xl">
                        <FolderOpen className="mx-auto mb-3 h-10 w-10 text-on-surface-variant/40" />
                        <p className="text-xs font-bold text-on-surface-variant">Không tìm thấy tệp tin nào</p>
                        <p className="text-[10px] text-on-surface-variant/70 mt-1">Vui lòng bấm nút "Tải lên tệp" để thêm tài liệu vào hệ thống.</p>
                      </div>
                    ) : (
                      <div className="border border-outline-variant rounded-xl overflow-x-auto shadow-2xl">
                        <table className="w-full text-left border-collapse bg-surface">
                          <thead>
                            <tr className="bg-surface-container-low border-b border-outline-variant text-on-surface-variant font-bold text-[10px] uppercase tracking-wider">
                              <th className="p-4">Tên tệp tin</th>
                              <th className="p-4">Kích thước</th>
                              <th className="p-4">Thời gian cập nhật</th>
                              <th className="p-4 text-center">Hành động</th>
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-outline-variant/60 text-on-surface text-xs font-semibold">
                            {workspaceDocs.map((doc) => {
                              const ext = doc.name.substring(doc.name.lastIndexOf(".")).toLowerCase();
                              const isAudio = [".wav", ".mp3"].includes(ext);
                              const formatLabel = ext.replace(".", "").toUpperCase();
                              return (
                                <tr key={doc.name} className="hover:bg-surface-container/30">
                                  <td className="p-4 flex items-center gap-3">
                                    {isAudio ? (
                                      <Volume2 className="h-4 w-4 text-emerald-400 flex-shrink-0" />
                                    ) : (
                                      <FileText className="h-4 w-4 text-indigo-400 flex-shrink-0" />
                                    )}
                                    <span className="font-bold text-on-surface truncate max-w-sm" title={doc.name}>{doc.name}</span>
                                    <span className={`text-[9px] px-1.5 py-0.5 rounded font-black uppercase tracking-wider ${
                                      isAudio 
                                        ? "bg-emerald-500/10 text-emerald-400 border border-emerald-500/20" 
                                        : "bg-indigo-500/10 text-indigo-400 border border-indigo-500/20"
                                    }`}>
                                      {formatLabel}
                                    </span>
                                  </td>
                                  <td className="p-4 text-on-surface-variant/80 font-bold">{formatFileSize(doc.size)}</td>
                                  <td className="p-4 text-on-surface-variant/80 font-mono">{doc.modified}</td>
                                  <td className="p-4 text-center">
                                    <button
                                      onClick={() => handleDelete(doc.name)}
                                      className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-red-950/60 bg-red-950/20 text-red-400 hover:bg-red-950/40 text-[11px] font-bold transition-all"
                                    >
                                      <Trash2 className="h-3.5 w-3.5" />
                                      <span>Xóa</span>
                                    </button>
                                  </td>
                                </tr>
                              );
                            })}
                          </tbody>
                        </table>
                      </div>
                    )}
                  </motion.div>
                )}

                {/* Tab Content 2: Configuration */}
                {workspaceTab === "config" && (
                  <motion.div
                    initial={{ opacity: 0, y: 8 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ duration: 0.15 }}
                    className="max-w-2xl space-y-5"
                  >
                    <div className="bg-surface-container-low/60 p-4 rounded-xl border border-outline-variant">
                      <h3 className="text-xs font-bold text-on-surface uppercase tracking-wider mb-2 flex items-center gap-1.5">
                        <Settings className="w-4 h-4 text-indigo-400" />
                        Cài đặt xử lý dữ liệu cho thư mục
                      </h3>
                      <p className="text-on-surface-variant text-[10.5px] leading-relaxed">
                        Thiết lập mẫu cắt tài liệu và phân phối parent-child. Mặc định hệ thống sử dụng thuật toán tối ưu tiếng Việt.
                      </p>
                    </div>

                    <div className="space-y-4">
                      {/* Parser Template selection */}
                      <div>
                        <label className="block text-xs font-bold text-on-surface-variant mb-2">Mẫu Parser (Document Parser Template)</label>
                        <div className="grid grid-cols-3 gap-3">
                          <button
                            onClick={() => setParserType("general")}
                            className={`p-3 text-left border rounded-xl transition-all ${
                              parserType === "general"
                                ? "border-indigo-500 bg-indigo-950/20 text-indigo-300"
                                : "border-outline-variant text-on-surface-variant bg-surface-container/20 hover:bg-surface-container-high/65"
                            }`}
                          >
                            <p className="text-xs font-bold">General Parser</p>
                            <p className="text-[10px] text-on-surface-variant/60 mt-1">Chia theo câu, đoạn thô.</p>
                          </button>
                          <button
                            onClick={() => setParserType("law")}
                            className={`p-3 text-left border rounded-xl transition-all ${
                              parserType === "law"
                                ? "border-indigo-500 bg-indigo-950/20 text-indigo-300"
                                : "border-outline-variant text-on-surface-variant bg-surface-container/20 hover:bg-surface-container-high/65"
                            }`}
                          >
                            <p className="text-xs font-bold">Law Parser</p>
                            <p className="text-[10px] text-on-surface-variant/60 mt-1">Nhận diện Điều/Khoản Việt Nam.</p>
                          </button>
                          <button
                            onClick={() => setParserType("table")}
                            className={`p-3 text-left border rounded-xl transition-all ${
                              parserType === "table"
                                ? "border-indigo-500 bg-indigo-950/20 text-indigo-300"
                                : "border-outline-variant text-on-surface-variant bg-surface-container/20 hover:bg-surface-container-high/65"
                            }`}
                          >
                            <p className="text-xs font-bold">Table Parser</p>
                            <p className="text-[10px] text-on-surface-variant/60 mt-1">Trích xuất bảng biểu HTML.</p>
                          </button>
                        </div>
                      </div>

                      {/* Parent Child Chunking sizes */}
                      <div className="grid grid-cols-2 gap-4 pt-2">
                        <div>
                          <label className="block text-xs font-bold text-on-surface-variant mb-1.5">Kích thước Child Chunk (Tìm kiếm)</label>
                          <input
                            type="number"
                            value={chunkSize}
                            onChange={(e) => setChunkSize(parseInt(e.target.value))}
                            className="w-full text-xs font-bold text-on-surface bg-surface border border-outline-variant rounded-lg p-2.5 outline-none focus:border-outline"
                          />
                          <span className="text-[10px] text-on-surface-variant/50 mt-1 block">Khuyên dùng: 200 - 450 ký tự</span>
                        </div>
                        <div>
                          <label className="block text-xs font-bold text-on-surface-variant mb-1.5">Độ đè chồng (Overlap)</label>
                          <input
                            type="number"
                            value={chunkOverlap}
                            onChange={(e) => setChunkOverlap(parseInt(e.target.value))}
                            className="w-full text-xs font-bold text-on-surface bg-surface border border-outline-variant rounded-lg p-2.5 outline-none focus:border-outline"
                          />
                          <span className="text-[10px] text-on-surface-variant/50 mt-1 block">Khuyên dùng: 50 - 100 ký tự</span>
                        </div>
                      </div>

                      <button
                        onClick={() => alert("Đã cập nhật cấu hình Dataset thành công!", { kind: "success" })}
                        className="mt-6 px-5 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-bold transition-all shadow-md shadow-indigo-600/10 active:scale-98"
                      >
                        Lưu cấu hình Dataset
                      </button>
                    </div>
                  </motion.div>
                )}

                {/* Tab Content 3: RAG Testing */}
                {workspaceTab === "test" && (
                  <motion.div
                    initial={{ opacity: 0, y: 8 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ duration: 0.15 }}
                    className="space-y-6"
                  >
                    <div className="bg-surface-container-low p-4 rounded-xl border border-outline-variant flex flex-col gap-3">
                      <p className="text-xs text-on-surface-variant font-bold">Tìm kiếm thử nghiệm và kiểm tra kết quả đối chiếu:</p>
                      <div className="flex gap-2">
                        <div className="flex-1 border border-outline-variant rounded-xl bg-surface-container px-3 py-2 flex items-center gap-2 shadow-sm focus-within:border-emerald-500">
                          <Search className="w-4 h-4 text-on-surface-variant/70 flex-shrink-0" />
                          <input
                            type="text"
                            value={testQuery}
                            onChange={(e) => setTestQuery(e.target.value)}
                            placeholder="Nhập câu hỏi test retrieval..."
                            className="w-full text-xs font-semibold text-on-surface bg-transparent outline-none placeholder:text-on-surface-variant/50"
                            onKeyDown={(e) => e.key === "Enter" && handleTestSearch()}
                          />
                        </div>
                        <button
                          onClick={handleTestSearch}
                          disabled={isTesting || !testQuery.trim()}
                          className="flex items-center gap-1.5 px-5 py-2 rounded-xl bg-on-surface hover:bg-on-surface/90 text-surface text-xs font-bold transition-all shadow-md disabled:opacity-50"
                        >
                          {isTesting ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Database className="w-3.5 h-3.5" />}
                          <span>Test Search</span>
                        </button>
                      </div>
                    </div>

                    {/* Matches display */}
                    <div className="space-y-4">
                      <h3 className="text-xs font-bold text-on-surface">Kết quả xếp hạng tri thức ({testMatches.length})</h3>
                      {testMatches.length === 0 ? (
                        <p className="text-xs text-on-surface-variant italic py-10 text-center border border-dashed border-outline-variant rounded-xl">
                          Chưa có kết quả tìm kiếm. Hãy nhập câu hỏi test và bấm "Test Search".
                        </p>
                      ) : (
                        <div className="space-y-3">
                          {testMatches.map((match, idx) => (
                            <div key={idx} className="bg-surface border border-outline-variant rounded-xl p-4 shadow-sm hover:border-outline transition-all flex flex-col gap-3">
                              {/* Top info and score badges */}
                              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-outline-variant pb-2">
                                <div className="flex items-center gap-2">
                                  <span className="flex items-center justify-center w-5 h-5 rounded-full bg-indigo-50 border border-indigo-200 text-indigo-600 dark:bg-indigo-950 dark:border-indigo-900 dark:text-indigo-400 text-[10px] font-bold">
                                    {idx + 1}
                                  </span>
                                  <span className="text-xs font-bold text-on-surface truncate max-w-xs">{match.title}</span>
                                </div>
                                
                                {/* Fusion ranks badges */}
                                <div className="flex items-center gap-1.5 flex-wrap">
                                  <span className="bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border border-emerald-500/20 dark:border-emerald-900/50 text-[9px] font-black px-2 py-0.5 rounded">
                                    RRF: {match.rrf_score || "N/A"}
                                  </span>
                                  <span className="bg-indigo-500/10 text-indigo-600 dark:text-indigo-400 border border-indigo-500/20 dark:border-indigo-900/50 text-[9px] font-black px-2 py-0.5 rounded">
                                    Lex Rank: #{match.lexical_rank || "N/A"}
                                  </span>
                                  <span className="bg-blue-500/10 text-blue-600 dark:text-blue-400 border border-blue-500/20 dark:border-blue-900/50 text-[9px] font-black px-2 py-0.5 rounded">
                                    Vector Rank: #{match.vector_rank || "N/A"}
                                  </span>
                                </div>
                              </div>

                              {/* Contents details */}
                              <div className="space-y-2">
                                {/* Parent */}
                                <div>
                                  <span className="text-[9px] font-bold text-on-surface-variant uppercase tracking-wider block">Ngữ cảnh đầy đủ (Parent Chunk):</span>
                                  <p className="text-xs font-semibold text-on-surface mt-1 leading-relaxed bg-surface-container border border-outline-variant p-2.5 rounded-lg max-h-32 overflow-y-auto whitespace-pre-wrap">
                                    {match.content}
                                  </p>
                                </div>
                                {/* Child */}
                                {match.child_content && (
                                  <div>
                                    <span className="text-[9px] font-bold text-on-surface-variant uppercase tracking-wider block">Đoạn tìm khớp (Child Chunk):</span>
                                    <p className="text-xs font-semibold text-on-surface mt-1 leading-relaxed bg-yellow-500/10 border border-yellow-550/20 dark:bg-yellow-950/15 dark:border-yellow-900/35 p-2.5 rounded-lg max-h-24 overflow-y-auto whitespace-pre-wrap">
                                      {match.child_content}
                                    </p>
                                  </div>
                                )}
                              </div>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  </motion.div>
                )}
              </motion.div>
            )}
          </AnimatePresence>

          </div>
        </div>

      </div>

      {/* Upgrade Plan Modal */}
      {upgradeModal.isOpen && (
        <div className="fixed inset-0 z-[110] flex items-center justify-center bg-black/85 backdrop-blur-sm transition-opacity duration-300">
          <div className="w-full max-w-md rounded-2xl border border-outline-variant bg-surface/95 p-6 shadow-2xl relative overflow-hidden backdrop-blur-md flex flex-col items-center text-center animate-fade-in-up">
            {/* Ambient Background Glow */}
            <div className="absolute top-0 left-1/2 -translate-x-1/2 w-64 h-32 bg-indigo-500/10 blur-[80px] rounded-full pointer-events-none" />

            <button 
              onClick={() => setUpgradeModal({ ...upgradeModal, isOpen: false })}
              className="absolute top-4 right-4 rounded-lg p-1 text-on-surface-variant hover:bg-surface-container-high hover:text-on-surface transition-colors"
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

            <h3 className="text-base font-black text-on-surface tracking-tight px-2">
              {upgradeModal.title}
            </h3>
            
            <p className="text-on-surface-variant text-xs mt-2.5 px-4 leading-relaxed font-medium">
              {upgradeModal.message}
            </p>

            {/* Premium Benefits List */}
            <div className="w-full text-left my-5 bg-surface-container rounded-xl border border-outline-variant p-4 space-y-2.5">
              <p className="text-[9px] font-black uppercase tracking-wider text-on-surface-variant/80 mb-1">Đặc quyền nâng cấp Pro:</p>
              
              <div className="flex items-start gap-2.5 text-xs text-on-surface-variant">
                <span className="text-emerald-500 dark:text-emerald-400 font-bold mt-0.5">✓</span>
                <span>Trò chuyện không giới hạn lượt dùng mỗi ngày</span>
              </div>
              <div className="flex items-start gap-2.5 text-xs text-on-surface-variant">
                <span className="text-emerald-500 dark:text-emerald-400 font-bold mt-0.5">✓</span>
                <span>Sử dụng mô hình AI cao cấp nhất (GPT-4, Gemini Pro...)</span>
              </div>
              <div className="flex items-start gap-2.5 text-xs text-on-surface-variant">
                <span className="text-emerald-500 dark:text-emerald-400 font-bold mt-0.5">✓</span>
                <span>Tải lên và lưu trữ tài liệu thư viện không giới hạn</span>
              </div>
              <div className="flex items-start gap-2.5 text-xs text-on-surface-variant">
                <span className="text-emerald-500 dark:text-emerald-400 font-bold mt-0.5">✓</span>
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

export default function DocumentsPage() {
  return (
    <Suspense
      fallback={
        <div className="flex h-screen items-center justify-center bg-background-light">
          <Loader2 className="h-8 w-8 animate-spin text-on-surface-variant" />
        </div>
      }
    >
      <DocumentsContent />
    </Suspense>
  );
}
