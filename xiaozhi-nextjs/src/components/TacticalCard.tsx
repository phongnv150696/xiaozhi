"use client";

import { ReactNode } from "react";

interface TacticalCardProps {
  title?: string;
  icon?: ReactNode;
  children: ReactNode;
  className?: string;
  action?: ReactNode;
}

export default function TacticalCard({
  title,
  icon,
  children,
  className = "",
  action,
}: TacticalCardProps) {
  return (
    <div className={`overflow-hidden rounded-2xl border border-outline-variant bg-surface shadow-lg ${className}`}>
      {(title || icon || action) && (
        <div className="flex items-center justify-between gap-3 border-b border-outline-variant px-5 py-3.5">
          <div className="flex items-center gap-2.5 min-w-0">
            {icon && (
              <span className="flex h-7 w-7 flex-shrink-0 items-center justify-center rounded-lg border border-outline bg-surface-container-high text-indigo-550 dark:text-indigo-300">
                {icon}
              </span>
            )}
            {title && (
              <h3 className="truncate text-[13px] font-bold text-on-surface">{title}</h3>
            )}
          </div>
          {action && <div className="flex-shrink-0">{action}</div>}
        </div>
      )}
      <div className="p-5">{children}</div>
    </div>
  );
}
