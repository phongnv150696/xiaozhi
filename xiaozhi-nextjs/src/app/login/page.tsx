"use client";

import { useState, FormEvent } from "react";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";
import { useAuthStore } from "@/lib/store";
import { useDialog } from "@/lib/dialog";
import { 
  Sparkles, 
  Mail, 
  Lock, 
  User, 
  ArrowRight,
  Database,
  Search,
  Cpu,
  Loader2
} from "lucide-react";

export default function LoginPage() {
  const router = useRouter();
  const setUser = useAuthStore((state) => state.setUser);
  const { alert } = useDialog();
  
  // Dual-state login/register toggle
  const [isLogin, setIsLogin] = useState(true);
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState("");

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError("");
    setIsLoading(true);

    try {
      if (isLogin) {
        const response = await api.login(email, password);
        // Fetch full profile to populate billing info immediately
        try {
          const profile = await api.getCurrentUser();
          setUser({
            email: profile.email,
            fullName: profile.full_name,
            role: profile.role,
            authenticated: true,
            billing: profile.billing,
          });
        } catch (profileErr) {
          console.error("Failed to load user profile after login:", profileErr);
          setUser({ email: response.email, authenticated: true });
        }
        router.push("/chat");
      } else {
        const response = await api.register(email, password, fullName || undefined);
        setIsLoading(false);
        await alert(
          response.message || "Đăng ký thành công! Tài khoản của bạn đang chờ Quản trị viên phê duyệt trước khi có thể đăng nhập.",
          { kind: "info", title: "Chờ phê duyệt" }
        );
        setIsLogin(true);
        setPassword("");
        return;
      }
    } catch (err: any) {
      const serverData = err.response?.data;
      const errorMessage = serverData?.message || serverData?.error || err.message || "Đã xảy ra lỗi. Vui lòng thử lại.";
      setError(errorMessage);
      setIsLoading(false);
    }
  };

  return (
    <div className="grid grid-cols-1 md:grid-cols-2 min-h-screen bg-slate-50 font-sans">
      
      {/* 1. Left Panel: RAGFlow Style Tech Showcase Panel */}
      <div className="hidden md:flex flex-col justify-between bg-slate-950 p-12 text-white relative overflow-hidden select-none">
        {/* Ambient background glowing meshes */}
        <div className="absolute top-[-20%] left-[-20%] w-[80%] h-[80%] rounded-full bg-indigo-600/10 blur-[120px]" />
        <div className="absolute bottom-[-20%] right-[-20%] w-[80%] h-[80%] rounded-full bg-violet-600/10 blur-[120px]" />

        {/* Top Header Brand */}
        <div className="flex items-center gap-2.5 z-10">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-indigo-600 text-white shadow-lg shadow-indigo-500/20">
            <Sparkles className="h-5 w-5" />
          </div>
          <div>
            <h1 className="text-base font-black tracking-wider leading-none">XIAOZHI AI</h1>
            <span className="text-[9px] font-bold text-indigo-400 tracking-widest uppercase">Smart Knowledge Assistant</span>
          </div>
        </div>

        {/* Middle Feature List */}
        <div className="my-auto max-w-lg z-10 space-y-8">
          <div className="space-y-3">
            <span className="bg-indigo-950/80 text-indigo-400 border border-indigo-500/20 text-[10px] font-extrabold uppercase px-2.5 py-1 rounded-lg w-fit">
              Xiaozhi AI Engine v4.2
            </span>
            <h2 className="text-3xl font-black tracking-tight leading-tight">
              Định vị và trích xuất tri thức doanh nghiệp chính xác
            </h2>
            <p className="text-slate-400 text-sm leading-relaxed">
              Giải pháp tra cứu tài liệu thông minh giúp trợ lý AI đưa ra câu trả lời trung thực, bám sát nguồn tài liệu nội bộ.
            </p>
          </div>

          <div className="space-y-4 pt-2">
            <div className="flex items-start gap-4">
              <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-slate-900 border border-slate-800 text-indigo-400 flex-shrink-0">
                <Database className="h-4.5 w-4.5" />
              </div>
              <div>
                <h4 className="text-sm font-bold text-slate-200">Deep Document Understanding</h4>
                <p className="text-xs text-slate-400 mt-0.5 leading-relaxed">Trích xuất cấu trúc văn bản điều/khoản/mục và các bảng biểu Word chính xác.</p>
              </div>
            </div>

            <div className="flex items-start gap-4">
              <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-slate-900 border border-slate-800 text-indigo-400 flex-shrink-0">
                <Search className="h-4.5 w-4.5" />
              </div>
              <div>
                <h4 className="text-sm font-bold text-slate-200">Reciprocal Rank Fusion (RRF)</h4>
                <p className="text-xs text-slate-400 mt-0.5 leading-relaxed">Kết hợp thế mạnh tìm kiếm từ khóa và tìm kiếm ngữ nghĩa theo thứ hạng tối ưu.</p>
              </div>
            </div>

            <div className="flex items-start gap-4">
              <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-slate-900 border border-slate-800 text-indigo-400 flex-shrink-0">
                <Cpu className="h-4.5 w-4.5" />
              </div>
              <div>
                <h4 className="text-sm font-bold text-slate-200">Nhúng phần cứng ESP32</h4>
                <p className="text-xs text-slate-400 mt-0.5 leading-relaxed">Tích hợp sẵn WebSocket API phát âm thanh thời gian thực dành cho thiết bị nhúng.</p>
              </div>
            </div>
          </div>
        </div>

        {/* Bottom Footer */}
        <p className="text-xs text-slate-500 font-medium z-10">
          © 2026 Xiaozhi AI Systems. Bảo lưu mọi quyền.
        </p>
      </div>

      {/* 2. Right Panel: Login / Register Form Panel */}
      <div className="flex items-center justify-center p-6 md:p-12 bg-white">
        <div className="w-full max-w-md space-y-8">
          
          {/* Header Brand for Mobile (Hidden on Desktop) */}
          <div className="flex md:hidden items-center gap-2 mb-8">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-600 text-white">
              <Sparkles className="h-4 w-4" />
            </div>
            <h1 className="text-sm font-black tracking-wider">XIAOZHI AI</h1>
          </div>

          <div className="space-y-2">
            <h2 className="text-2xl font-black text-slate-800 tracking-tight">
              {isLogin ? "Chào mừng quay trở lại" : "Tạo tài khoản mới"}
            </h2>
            <p className="text-xs text-slate-400 font-semibold">
              {isLogin ? "Nhập thông tin tài khoản của bạn để tiếp tục" : "Đăng ký tài khoản để bắt đầu sử dụng hệ thống"}
            </p>
          </div>

          {error && (
            <div className="bg-red-50 border border-red-200 rounded-xl p-3 text-xs font-semibold text-red-600 animate-slide-in-up">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            
            {/* Full Name field (Only shown in Register mode) */}
            {!isLogin && (
              <div className="space-y-1.5 animate-slide-in-up">
                <label className="block text-xs font-bold text-slate-600">Họ và tên</label>
                <div className="flex items-center gap-2 border border-slate-200 rounded-xl px-3.5 py-2.5 focus-within:border-slate-400 bg-slate-50/50">
                  <User className="w-4.5 h-4.5 text-slate-400 flex-shrink-0" />
                  <input
                    type="text"
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    placeholder="Nguyễn Văn A"
                    className="w-full bg-transparent text-xs font-medium text-slate-700 outline-none placeholder:text-slate-400"
                    required={!isLogin}
                  />
                </div>
              </div>
            )}

            {/* Email / Phone field */}
            <div className="space-y-1.5">
              <label className="block text-xs font-bold text-slate-600">Số điện thoại hoặc Email</label>
              <div className="flex items-center gap-2 border border-slate-200 rounded-xl px-3.5 py-2.5 focus-within:border-slate-400 bg-slate-50/50">
                <Mail className="w-4.5 h-4.5 text-slate-400 flex-shrink-0" />
                <input
                  type="text"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="0912345678 hoặc admin@xiaozhi.local"
                  className="w-full bg-transparent text-xs font-medium text-slate-700 outline-none placeholder:text-slate-400"
                  required
                />
              </div>
            </div>

            {/* Password field */}
            <div className="space-y-1.5">
              <label className="block text-xs font-bold text-slate-600">Mật khẩu</label>
              <div className="flex items-center gap-2 border border-slate-200 rounded-xl px-3.5 py-2.5 focus-within:border-slate-400 bg-slate-50/50">
                <Lock className="w-4.5 h-4.5 text-slate-400 flex-shrink-0" />
                <input
                  type="password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••"
                  className="w-full bg-transparent text-xs font-medium text-slate-700 outline-none placeholder:text-slate-400"
                  required
                />
              </div>
            </div>

            {/* Submit button */}
            <button
              type="submit"
              disabled={isLoading}
              className="flex items-center justify-center gap-2 w-full rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white font-bold text-xs py-3 shadow-md shadow-indigo-600/10 active:scale-[0.99] transition-all disabled:opacity-50 mt-6"
            >
              {isLoading ? (
                <Loader2 className="w-4 h-4 animate-spin" />
              ) : (
                <>
                  <span>{isLogin ? "Đăng nhập" : "Đăng ký tài khoản"}</span>
                  <ArrowRight className="w-4 h-4" />
                </>
              )}
            </button>
          </form>

          {/* Toggle state */}
          <div className="text-center pt-2">
            <button
              onClick={() => {
                setIsLogin(!isLogin);
                setError("");
              }}
              className="text-xs font-semibold text-slate-400 hover:text-slate-600 transition-colors"
            >
              {isLogin ? (
                <span>Chưa có tài khoản? <span className="text-indigo-600 font-bold hover:underline">Đăng ký ngay</span></span>
              ) : (
                <span>Đã có tài khoản? <span className="text-indigo-600 font-bold hover:underline">Đăng nhập ngay</span></span>
              )}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
