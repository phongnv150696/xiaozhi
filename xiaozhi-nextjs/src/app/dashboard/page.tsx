"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import AppShell from "@/components/AppShell";
import { useAuthStore } from "@/lib/store";
import api from "@/lib/api";
import { useDialog } from "@/lib/dialog";
import {
  BarChart3,
  BookOpen,
  Clock,
  Folder,
  History,
  LineChart,
  MessageSquare,
  PieChart as PieChartIcon,
  RefreshCw,
  Settings,
  Users,
} from "lucide-react";
import { 
  AreaChart, Area, BarChart, Bar,
  XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer,
  PieChart, Pie, Cell
} from 'recharts';

interface QueryTrendPoint {
  time: string;
  queries: number;
  success: number;
}

interface IntentUsagePoint {
  name: string;
  value: number;
  color: string;
}

interface ResponseTimePoint {
  hour: string;
  time: number;
}

interface DocumentCategoryPoint {
  category: string;
  count: number;
}

interface RecentActivity {
  user: string;
  action: string;
  time: string;
  status: "success" | "warning" | "info";
}

interface DashboardCharts {
  queryTrend: QueryTrendPoint[];
  intentUsage: IntentUsagePoint[];
  responseTime: ResponseTimePoint[];
  documentCategory: DocumentCategoryPoint[];
}

interface DashboardStats {
  totalDocuments: number;
  totalQueries: number;
  activeUsers: number;
  avgResponseTime: number;
  charts: DashboardCharts;
  recentActivities: RecentActivity[];
}

const EMPTY_STATS: DashboardStats = {
  totalDocuments: 0,
  totalQueries: 0,
  activeUsers: 0,
  avgResponseTime: 0,
  charts: {
    queryTrend: [
      { time: "00:00", queries: 0, success: 0 },
      { time: "04:00", queries: 0, success: 0 },
      { time: "08:00", queries: 0, success: 0 },
      { time: "12:00", queries: 0, success: 0 },
      { time: "16:00", queries: 0, success: 0 },
      { time: "20:00", queries: 0, success: 0 },
    ],
    intentUsage: [{ name: "Chưa có dữ liệu", value: 1, color: "#64748b" }],
    responseTime: [
      { hour: "00h", time: 0 },
      { hour: "04h", time: 0 },
      { hour: "08h", time: 0 },
      { hour: "12h", time: 0 },
      { hour: "16h", time: 0 },
      { hour: "20h", time: 0 },
    ],
    documentCategory: [{ category: "Chưa có", count: 0 }],
  },
  recentActivities: [],
};

function normalizeDashboardData(data: Partial<DashboardStats>): DashboardStats {
  return {
    totalDocuments: data.totalDocuments ?? 0,
    totalQueries: data.totalQueries ?? 0,
    activeUsers: data.activeUsers ?? 0,
    avgResponseTime: data.avgResponseTime ?? 0,
    charts: {
      queryTrend: data.charts?.queryTrend?.length
        ? data.charts.queryTrend
        : EMPTY_STATS.charts.queryTrend,
      intentUsage: data.charts?.intentUsage?.length
        ? data.charts.intentUsage
        : EMPTY_STATS.charts.intentUsage,
      responseTime: data.charts?.responseTime?.length
        ? data.charts.responseTime
        : EMPTY_STATS.charts.responseTime,
      documentCategory: data.charts?.documentCategory?.length
        ? data.charts.documentCategory
        : EMPTY_STATS.charts.documentCategory,
    },
    recentActivities: Array.isArray(data.recentActivities) ? data.recentActivities : [],
  };
}

export default function DashboardPage() {
  const router = useRouter();
  const checkAuth = useAuthStore((state) => state.checkAuth);
  const { alert } = useDialog();
  const [stats, setStats] = useState<DashboardStats>(EMPTY_STATS);
  const [isLoading, setIsLoading] = useState(true);
  const [isSyncing, setIsSyncing] = useState(false);

  useEffect(() => {
    if (!checkAuth()) {
      router.push("/login");
      return;
    }

    const fetchStats = async () => {
      try {
        const data = await api.getDashboardStats();
        setStats(normalizeDashboardData(data));
        setIsLoading(false);
      } catch (error) {
        console.error("Failed to fetch dashboard stats:", error);
        setIsLoading(false);
      }
    };

    fetchStats();
  }, [checkAuth, router]);

  const rightPanel = (
    <div className="space-y-6">
      <div className="flex items-center justify-between pb-3 border-b border-slate-100">
        <h2 className="text-sm font-bold text-slate-900 uppercase tracking-wider">Hoạt động</h2>
        <span className="h-2 w-2 rounded-full bg-emerald-500 animate-pulse"></span>
      </div>
      <div className="space-y-3">
        {(stats.recentActivities.length
          ? stats.recentActivities
          : [{ user: "N/A", action: "Chưa có hoạt động nào", time: "" }]
        )
          .slice(0, 8)
          .map((activity, idx) => (
            <div
              key={`${activity.user}-${activity.time}-${idx}`}
              className="rounded-xl border border-slate-100 bg-slate-50/50 p-4 transition-all hover:bg-slate-50"
            >
              <p className="text-sm font-medium text-slate-800 leading-snug">{activity.action}</p>
              <p className="mt-1 text-xs text-slate-400 font-medium">
                {activity.user}
                {activity.time ? ` · ${activity.time}` : ""}
              </p>
            </div>
          ))}
      </div>
    </div>
  );

  return (
    <AppShell rightPanel={rightPanel}>
      <div className="mx-auto space-y-8">
          {/* Minimalist Header */}
          <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 pb-6 border-b border-slate-100">
            <div>
              <div className="flex items-center gap-2 text-xs text-slate-400 font-medium mb-1">
                <span>xiaozhi-core</span>
                <span>/</span>
                <span className="text-slate-600">Bảng điều khiển</span>
              </div>
              <h1 className="text-2xl font-bold text-slate-900 tracking-tight">nexu-io/xiaozhi-core</h1>
              <p className="text-xs text-slate-500 mt-1">
                {isLoading ? "Đang đồng bộ dữ liệu..." : "Hệ thống tìm kiếm tài liệu cục bộ tích hợp AI."}
              </p>
            </div>
            
            <div className="flex items-center gap-2 self-start sm:self-auto">
              <span className="rounded-lg bg-slate-100 px-3 py-1.5 text-xs font-semibold text-slate-600">
                {new Date().toLocaleDateString('vi-VN', { month: 'short', day: 'numeric', year: 'numeric' })}
              </span>
              <button 
                onClick={async () => {
                  setIsLoading(true);
                  try {
                    const data = await api.getDashboardStats();
                    setStats(normalizeDashboardData(data));
                  } catch (e) {
                    console.error(e);
                  } finally {
                    setIsLoading(false);
                  }
                }}
                className="flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-600 hover:bg-slate-50 active:scale-95 transition-all"
              >
                <RefreshCw className={`h-3 w-3 ${isLoading ? 'animate-spin' : ''}`} />
                Làm mới
              </button>
            </div>
          </div>

          {/* Minimalist KPI Cards */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
            <div className="rounded-2xl border border-slate-100 bg-white p-5 shadow-[0_1px_3px_rgba(0,0,0,0.02)]">
              <div className="flex items-center justify-between mb-3">
                <span className="text-xs font-bold text-slate-400 tracking-wider uppercase">Tài liệu</span>
                <div className="rounded-lg bg-emerald-50 p-2 text-emerald-800">
                  <Folder className="h-4 w-4 stroke-[2px]" />
                </div>
              </div>
              <h3 className="text-3xl font-extrabold text-slate-900 tracking-tight mb-1">
                {stats.totalDocuments}
              </h3>
              <p className="text-[10px] font-semibold text-emerald-800 bg-emerald-50 inline-block px-2 py-0.5 rounded">
                +12 tuần này
              </p>
            </div>

            <div className="rounded-2xl border border-slate-100 bg-white p-5 shadow-[0_1px_3px_rgba(0,0,0,0.02)]">
              <div className="flex items-center justify-between mb-3">
                <span className="text-xs font-bold text-slate-400 tracking-wider uppercase">Tổng truy vấn</span>
                <div className="rounded-lg bg-slate-100 p-2 text-slate-800">
                  <LineChart className="h-4 w-4 stroke-[2px]" />
                </div>
              </div>
              <h3 className="text-3xl font-extrabold text-slate-900 tracking-tight mb-1">
                {stats.totalQueries}
              </h3>
              <p className="text-[10px] font-semibold text-slate-700 bg-slate-100 inline-block px-2 py-0.5 rounded">
                +45 hôm nay
              </p>
            </div>

            <div className="rounded-2xl border border-slate-100 bg-white p-5 shadow-[0_1px_3px_rgba(0,0,0,0.02)]">
              <div className="flex items-center justify-between mb-3">
                <span className="text-xs font-bold text-slate-400 tracking-wider uppercase">Người dùng</span>
                <div className="rounded-lg bg-emerald-50 p-2 text-emerald-600">
                  <Users className="h-4 w-4 stroke-[2px]" />
                </div>
              </div>
              <h3 className="text-3xl font-extrabold text-slate-900 tracking-tight mb-1">
                {stats.activeUsers}
              </h3>
              <p className="text-[10px] font-semibold text-emerald-600 bg-emerald-50 inline-block px-2 py-0.5 rounded animate-pulse">
                Online
              </p>
            </div>

            <div className="rounded-2xl border border-slate-100 bg-white p-5 shadow-[0_1px_3px_rgba(0,0,0,0.02)]">
              <div className="flex items-center justify-between mb-3">
                <span className="text-xs font-bold text-slate-400 tracking-wider uppercase">Độ trễ TB</span>
                <div className="rounded-lg bg-amber-50 p-2 text-amber-600">
                  <Clock className="h-4 w-4 stroke-[2px]" />
                </div>
              </div>
              <h3 className="text-3xl font-extrabold text-slate-900 tracking-tight mb-1">
                {stats.avgResponseTime}ms
              </h3>
              <p className="text-[10px] font-semibold text-amber-600 bg-amber-50 inline-block px-2 py-0.5 rounded">
                Tối ưu hóa
              </p>
            </div>
          </div>

          {/* Minimalist Charts Grid */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="rounded-2xl border border-slate-100 bg-white p-6 shadow-[0_1px_3px_rgba(0,0,0,0.02)]">
              <div className="flex items-center gap-2.5 mb-6">
                <div className="rounded-lg bg-slate-50 p-2 text-slate-700">
                  <LineChart className="h-4 w-4 stroke-[2px]" />
                </div>
                <h2 className="text-sm font-bold text-slate-900 uppercase tracking-wider">Xu hướng truy vấn (24h)</h2>
              </div>
              <ResponsiveContainer width="100%" height={260}>
                <AreaChart data={stats.charts.queryTrend} margin={{ top: 5, right: 5, left: -20, bottom: 0 }}>
                  <defs>
                    <linearGradient id="colorQueries" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#3d493a" stopOpacity={0.1}/>
                      <stop offset="95%" stopColor="#3d493a" stopOpacity={0}/>
                    </linearGradient>
                    <linearGradient id="colorSuccess" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#10b981" stopOpacity={0.1}/>
                      <stop offset="95%" stopColor="#10b981" stopOpacity={0}/>
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" vertical={false} />
                  <XAxis dataKey="time" stroke="#94a3b8" fontSize={11} tickLine={false} />
                  <YAxis stroke="#94a3b8" fontSize={11} tickLine={false} />
                  <Tooltip 
                    contentStyle={{ backgroundColor: '#ffffff', border: '1px solid #e2e8f0', borderRadius: '12px', boxShadow: '0 4px 12px rgba(0,0,0,0.05)' }}
                    labelStyle={{ color: '#0f172a', fontWeight: 'bold' }}
                  />
                  <Area isAnimationActive={false} type="monotone" dataKey={"queries" as any} stroke="#3d493a" strokeWidth={2} fillOpacity={1} fill="url(#colorQueries)" />
                  <Area isAnimationActive={false} type="monotone" dataKey={"success" as any} stroke="#10b981" strokeWidth={2} fillOpacity={1} fill="url(#colorSuccess)" />
                </AreaChart>
              </ResponsiveContainer>
            </div>

            <div className="rounded-2xl border border-slate-100 bg-white p-6 shadow-[0_1px_3px_rgba(0,0,0,0.02)]">
              <div className="flex items-center gap-2.5 mb-6">
                <div className="rounded-lg bg-slate-50 p-2 text-slate-700">
                  <PieChartIcon className="h-4 w-4 stroke-[2px]" />
                </div>
                <h2 className="text-sm font-bold text-slate-900 uppercase tracking-wider">Phân bố ý định truy vấn</h2>
              </div>
              <ResponsiveContainer width="100%" height={260}>
                <PieChart>
                  <Pie
                    data={stats.charts.intentUsage}
                    cx="50%"
                    cy="50%"
                    labelLine={false}
                    isAnimationActive={false}
                    label={((props: any) => `${((props.percent || 0) * 100).toFixed(0)}%`) as any}
                    outerRadius={80}
                    fill="#8884d8"
                    dataKey="value"
                  >
                    {stats.charts.intentUsage.map((entry, index) => (
                      <Cell key={`cell-${index}`} fill={entry.color} />
                    ))}
                  </Pie>
                  <Tooltip 
                    contentStyle={{ backgroundColor: '#ffffff', border: '1px solid #e2e8f0', borderRadius: '12px', boxShadow: '0 4px 12px rgba(0,0,0,0.05)' }}
                  />
                </PieChart>
              </ResponsiveContainer>
            </div>

            <div className="rounded-2xl border border-slate-100 bg-white p-6 shadow-[0_1px_3px_rgba(0,0,0,0.02)]">
              <div className="flex items-center gap-2.5 mb-6">
                <div className="rounded-lg bg-slate-50 p-2 text-slate-700">
                  <BarChart3 className="h-4 w-4 stroke-[2px]" />
                </div>
                <h2 className="text-sm font-bold text-slate-900 uppercase tracking-wider">Thời gian phản hồi (ms)</h2>
              </div>
              <ResponsiveContainer width="100%" height={260}>
                <BarChart data={stats.charts.responseTime} margin={{ top: 5, right: 5, left: -20, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" vertical={false} />
                  <XAxis dataKey="hour" stroke="#94a3b8" fontSize={11} tickLine={false} />
                  <YAxis stroke="#94a3b8" fontSize={11} tickLine={false} />
                  <Tooltip 
                    contentStyle={{ backgroundColor: '#ffffff', border: '1px solid #e2e8f0', borderRadius: '12px', boxShadow: '0 4px 12px rgba(0,0,0,0.05)' }}
                    labelStyle={{ color: '#0f172a', fontWeight: 'bold' }}
                  />
                  <Bar isAnimationActive={false} dataKey="time" fill="#4a544b" radius={[4, 4, 0, 0]} barSize={24} />
                </BarChart>
              </ResponsiveContainer>
            </div>

            <div className="rounded-2xl border border-slate-100 bg-white p-6 shadow-[0_1px_3px_rgba(0,0,0,0.02)]">
              <div className="flex items-center gap-2.5 mb-6">
                <div className="rounded-lg bg-slate-50 p-2 text-slate-700">
                  <BookOpen className="h-4 w-4 stroke-[2px]" />
                </div>
                <h2 className="text-sm font-bold text-slate-900 uppercase tracking-wider">Phân loại tài liệu</h2>
              </div>
              <ResponsiveContainer width="100%" height={260}>
                <BarChart data={stats.charts.documentCategory} layout="vertical" margin={{ top: 5, right: 5, left: -10, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" horizontal={false} />
                  <XAxis type="number" stroke="#94a3b8" fontSize={11} tickLine={false} />
                  <YAxis dataKey="category" type="category" stroke="#94a3b8" fontSize={11} width={80} tickLine={false} />
                  <Tooltip 
                    contentStyle={{ backgroundColor: '#ffffff', border: '1px solid #e2e8f0', borderRadius: '12px', boxShadow: '0 4px 12px rgba(0,0,0,0.05)' }}
                    labelStyle={{ color: '#0f172a', fontWeight: 'bold' }}
                  />
                  <Bar isAnimationActive={false} dataKey="count" fill="#10b981" radius={[0, 4, 4, 0]} barSize={16} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* System status & Quick actions */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <div className="lg:col-span-2">
              <div className="rounded-2xl border border-slate-100 bg-white p-6 shadow-[0_1px_3px_rgba(0,0,0,0.02)]">
                <div className="flex items-center gap-2.5 mb-6">
                  <div className="rounded-lg bg-slate-50 p-2 text-slate-700">
                    <BarChart3 className="h-4 w-4 stroke-[2px]" />
                  </div>
                  <h2 className="text-sm font-bold text-slate-900 uppercase tracking-wider">Trạng thái hệ thống</h2>
                </div>
                <div className="space-y-5">
                  <div>
                    <div className="flex items-center justify-between mb-2">
                      <span className="text-sm text-slate-600 font-medium">Vector Database</span>
                      <span className="rounded-full bg-emerald-50 text-emerald-700 px-2.5 py-0.5 text-xs font-semibold">
                        Hoạt động tốt
                      </span>
                    </div>
                    <div className="h-2 rounded-full bg-slate-100 overflow-hidden">
                      <div className="h-full bg-emerald-500 rounded-full" style={{width: '92%'}}></div>
                    </div>
                  </div>

                  <div>
                    <div className="flex items-center justify-between mb-2">
                      <span className="text-sm text-slate-600 font-medium">API Server (Flask)</span>
                      <span className="rounded-full bg-emerald-50 text-emerald-700 px-2.5 py-0.5 text-xs font-semibold">
                        Hoạt động tốt
                      </span>
                    </div>
                    <div className="h-2 rounded-full bg-slate-100 overflow-hidden">
                      <div className="h-full bg-emerald-500 rounded-full" style={{width: '98%'}}></div>
                    </div>
                  </div>

                  <div>
                    <div className="flex items-center justify-between mb-2">
                      <span className="text-sm text-slate-600 font-medium">Embedding Model (Vietnamese)</span>
                      <span className="rounded-full bg-emerald-50 text-emerald-700 px-2.5 py-0.5 text-xs font-semibold">
                        Sẵn sàng
                      </span>
                    </div>
                    <div className="h-2 rounded-full bg-slate-100 overflow-hidden">
                      <div className="h-full bg-emerald-500 rounded-full" style={{width: '100%'}}></div>
                    </div>
                  </div>
                </div>
              </div>
            </div>

            <div>
              <div className="rounded-2xl border border-slate-100 bg-white p-6 shadow-[0_1px_3px_rgba(0,0,0,0.02)] h-full">
                <div className="flex items-center gap-2.5 mb-6">
                  <div className="rounded-lg bg-slate-50 p-2 text-slate-700">
                    <MessageSquare className="h-4 w-4 stroke-[2px]" />
                  </div>
                  <h2 className="text-sm font-bold text-slate-900 uppercase tracking-wider">Hành động nhanh</h2>
                </div>
                <div className="space-y-3">
                  <button 
                    onClick={async () => {
                      setIsSyncing(true);
                      try {
                        await api.syncVectorIndex();
                        const refreshed = await api.getDashboardStats();
                        setStats(normalizeDashboardData(refreshed));
                        await alert('Đồng bộ vector index thành công!', { kind: "success" });
                      } catch (error) {
                        console.error('Sync failed:', error);
                        await alert('Đồng bộ thất bại, vui lòng thử lại.', { kind: "error" });
                      } finally {
                        setIsSyncing(false);
                      }
                    }}
                    disabled={isSyncing}
                    className="w-full rounded-xl bg-[#3d493a] hover:bg-[#2d372b] px-4 py-3 text-sm font-semibold text-white transition-all shadow-sm active:scale-[0.98] disabled:opacity-50 disabled:cursor-not-allowed"
                  >
                    <RefreshCw className={`mr-2 inline-block h-3.5 w-3.5 ${isSyncing ? 'animate-spin' : ''}`} />
                    {isSyncing ? 'Đang đồng bộ...' : 'Đồng bộ vector index'}
                  </button>
                  <button 
                    onClick={() => router.push('/chat')}
                    className="w-full rounded-xl border border-slate-200 bg-white hover:bg-slate-50 px-4 py-3 text-sm font-semibold text-slate-700 transition-all active:scale-[0.98]"
                  >
                    <MessageSquare className="mr-2 inline-block h-3.5 w-3.5 text-slate-500" />
                    Tra cứu tài liệu
                  </button>
                  <button 
                    onClick={() => router.push('/settings')}
                    className="w-full rounded-xl border border-slate-200 bg-white hover:bg-slate-50 px-4 py-3 text-sm font-semibold text-slate-700 transition-all active:scale-[0.98]"
                  >
                    <Settings className="mr-2 inline-block h-3.5 w-3.5 text-slate-500" />
                    Cấu hình hệ thống
                  </button>
                </div>
              </div>
            </div>
          </div>
      </div>
    </AppShell>
  );
}
