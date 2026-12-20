"use client";

import { motion, useReducedMotion } from "framer-motion";
import { ExternalLink, FileText } from "lucide-react";

interface SourceCardProps {
  title: string;
  content: string;
  source: string;
  score?: number;
  onClick?: () => void;
}

export default function SourceCard({
  title,
  content,
  source,
  score,
  onClick,
}: SourceCardProps) {
  const shouldReduceMotion = useReducedMotion();

  return (
    <motion.div
      initial={shouldReduceMotion ? false : { opacity: 0, y: 10 }}
      animate={shouldReduceMotion ? undefined : { opacity: 1, y: 0 }}
      transition={shouldReduceMotion ? undefined : { duration: 0.2 }}
      className="source-card cursor-pointer"
      onClick={onClick}
    >
      <div className="flex items-start justify-between mb-3">
        <h3 className="font-bold text-on-surface text-sm flex-1">{title}</h3>
        {score && (
          <span className="score-badge ml-2">
            {(score * 100).toFixed(0)}%
          </span>
        )}
      </div>
      
      <p className="text-xs text-on-surface-variant mb-3 line-clamp-3">
        {content}
      </p>
      
      <div className="flex items-center justify-between pt-3 border-t border-outline-variant/10">
        <div className="flex items-center gap-2 text-[10px] text-on-surface-variant">
          <FileText className="h-3 w-3" />
          <span className="font-mono">{source}</span>
        </div>
        <button className="text-primary hover:text-tertiary transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/40 rounded">
          <ExternalLink className="h-4 w-4" />
        </button>
      </div>
    </motion.div>
  );
}
