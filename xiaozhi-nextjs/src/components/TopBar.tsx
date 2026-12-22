"use client";

import { useState } from "react";
import { useRouter, usePathname } from "next/navigation";
import { useAuthStore } from "@/lib/store";
import { api } from "@/lib/api";
import { useTheme } from "@/components/ThemeProvider";
import {
  Bell,
  Search,
  Sun,
  Moon,
  User,
  Settings,
  LogOut,
  LayoutDashboard,
  ChevronRight,
  Menu,
} from "lucide-react";

const PAGE_TITLES: Record<string, { label: string; parent?: string }> = {
  "/dashboard": { label: "Bảng điều khiển" },
  "/hardware": { label: "Quản lý Phần cứng", parent: "Hệ thống" },
  "/network": { label: "Mạng lưới hệ thống", parent: "Hệ thống" },
  "/chat": { label: "Tra cứu Tài liệu", parent: "Cơ sở dữ liệu" },
  "/documents": { label: "Quản lý Tài liệu", parent: "Cơ sở dữ liệu" },
  "/logs": { label: "Nhật ký Hệ thống", parent: "Cơ sở dữ liệu" },
  "/settings": { label: "Cài đặt hệ thống" },
  "/support": { label: "Hỗ trợ & HDSD" },
};

interface TopBarProps {
  showSearch?: boolean;
  onOpenSidebar?: () => void;
}

export default function TopBar({ showSearch = false, onOpenSidebar }: TopBarProps) {
  const router = useRouter();
  const pathname = usePathname();
  const { user, logout: logoutStore } = useAuthStore();
  const { theme, toggleTheme } = useTheme();
  const [searchQuery, setSearchQuery] = useState("");
  const [showAccountMenu, setShowAccountMenu] = useState(false);

  const pageInfo = PAGE_TITLES[pathname] || { label: "Trang" };

  return (
    <header
      className="fixed left-0 right-0 top-0 z-30 flex h-14 items-center justify-between gap-2 border-b border-outline-variant/60 bg-background/95 px-4 backdrop-blur-sm sm:px-6 lg:left-[260px]"
    >
      {/* Left: mobile menu + page breadcrumb */}
      <div className="flex min-w-0 flex-1 items-center gap-2 text-on-surface">
        {onOpenSidebar && (
          <button
            type="button"
            onClick={onOpenSidebar}
            aria-label="Mở thanh bên"
            className="-ml-1 flex h-9 w-9 flex-shrink-0 items-center justify-center rounded-lg text-on-surface-variant transition-colors hover:bg-surface-container-high/60 hover:text-on-surface lg:hidden"
          >
            <Menu className="h-5 w-5" />
          </button>
        )}
        {pageInfo.parent && (
          <>
            <span className="hidden text-xs font-medium text-on-surface-variant sm:block">{pageInfo.parent}</span>
            <ChevronRight className="hidden h-3 w-3 flex-shrink-0 text-on-surface-variant/40 sm:block" />
          </>
        )}
        <h2 className="min-w-0 truncate text-sm font-semibold text-on-surface">{pageInfo.label}</h2>
      </div>

      {/* Right: Actions Removed (Moved to Sidebar bottom-left) */}
      <div className="flex-shrink-0" />
    </header>
  );
}
