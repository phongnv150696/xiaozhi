"use client";

import { useState, FormEvent } from "react";
import { Loader2, Search, Send, X } from "lucide-react";

interface SearchBarProps {
  onSearch: (query: string, clearInput?: () => void) => void;
  placeholder?: string;
  isLoading?: boolean;
}

export default function SearchBar({
  onSearch,
  placeholder = "Nhập câu hỏi của bạn...",
  isLoading = false,
}: SearchBarProps) {
  const [query, setQuery] = useState("");

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (query.trim() && !isLoading) {
      onSearch(query.trim(), () => setQuery(""));
    }
  };

  return (
    <form onSubmit={handleSubmit} className="relative">
      <div className="flex items-center gap-3 bg-surface-container-low rounded-lg p-4 border border-outline-variant/15 focus-within:border-outline transition-all">
        <Search className="h-4 w-4 text-on-surface-variant" />
        
        <input
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder={placeholder}
          disabled={isLoading}
          className="flex-1 bg-transparent text-on-surface placeholder:text-on-surface-variant/50 outline-none text-sm"
        />
        
        {query && (
          <button
            type="button"
            onClick={() => setQuery("")}
            className="text-on-surface-variant hover:text-on-surface transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/40 rounded"
          >
            <X className="h-4 w-4" />
          </button>
        )}
        
        <button
          type="submit"
          disabled={!query.trim() || isLoading}
          className="btn-primary px-4 py-2 text-xs disabled:opacity-50 disabled:cursor-not-allowed focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/40"
        >
          {isLoading ? (
            <span className="flex items-center gap-2">
              <Loader2 className="h-4 w-4 animate-spin" />
              Đang tìm...
            </span>
          ) : (
            <span className="flex items-center gap-2">
              <Send className="h-4 w-4" />
              Tra cứu
            </span>
          )}
        </button>
      </div>
    </form>
  );
}
