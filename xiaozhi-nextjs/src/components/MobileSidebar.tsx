"use client";

import { createContext, useContext } from "react";
import { Menu } from "lucide-react";

type MobileSidebarContextValue = {
  openMobileSidebar: () => void;
};

export const MobileSidebarContext = createContext<MobileSidebarContextValue>({
  openMobileSidebar: () => {},
});

export function useMobileSidebar() {
  return useContext(MobileSidebarContext);
}

export function MobileSidebarButton({ className = "" }: { className?: string }) {
  const { openMobileSidebar } = useMobileSidebar();

  return (
    <button
      type="button"
      onClick={openMobileSidebar}
      aria-label="Mở thanh bên"
      className={`flex h-9 w-9 flex-shrink-0 items-center justify-center rounded-lg text-on-surface-variant transition-colors hover:bg-surface-container-high/60 hover:text-on-surface lg:hidden ${className}`}
    >
      <Menu className="h-5 w-5" />
    </button>
  );
}
