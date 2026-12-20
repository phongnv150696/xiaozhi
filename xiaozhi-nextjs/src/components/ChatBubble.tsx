"use client";

import { motion, useReducedMotion } from "framer-motion";
import ReactMarkdown from "react-markdown";

interface ChatBubbleProps {
  type: "user" | "system";
  content: string;
  timestamp?: string;
}

export default function ChatBubble({ type, content, timestamp }: ChatBubbleProps) {
  const shouldReduceMotion = useReducedMotion();

  return (
    <motion.div
      initial={shouldReduceMotion ? false : { opacity: 0, y: 20 }}
      animate={shouldReduceMotion ? undefined : { opacity: 1, y: 0 }}
      transition={shouldReduceMotion ? undefined : { duration: 0.3, ease: "easeOut" }}
      className={`flex ${type === "user" ? "justify-end" : "justify-start"} w-full`}
    >
      <div className={type === "user" ? "chat-bubble-user" : "chat-bubble-system"}>
        {type === "user" ? (
          <p className="text-sm leading-relaxed whitespace-pre-wrap break-words">{content}</p>
        ) : (
          <div className="text-sm leading-relaxed break-words prose prose-sm max-w-none dark:prose-invert">
            <ReactMarkdown>{content}</ReactMarkdown>
          </div>
        )}
        {timestamp && (
          <p className={`text-[10px] mt-2 ${type === "user" ? "text-white/60" : "text-slate-500 dark:text-slate-400"}`}>
            {timestamp}
          </p>
        )}
      </div>
    </motion.div>
  );
}
