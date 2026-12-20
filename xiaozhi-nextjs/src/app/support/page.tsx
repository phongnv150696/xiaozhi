"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import AppShell from "@/components/AppShell";
import TacticalCard from "@/components/TacticalCard";
import { useAuthStore } from "@/lib/store";
import { useDialog } from "@/lib/dialog";
import { BookOpen, Code, Contact, Info, FileText, Mail, Clock } from "lucide-react";

export default function SupportPage() {
  const router = useRouter();
  const checkAuth = useAuthStore((state) => state.checkAuth);
  const { alert } = useDialog();
  const [title, setTitle] = useState("");
  const [content, setContent] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);

  useEffect(() => {
    if (!checkAuth()) {
      router.push("/login");
    }
  }, [checkAuth, router]);

  const rightPanel = (
    <div className="space-y-4">
      <h2 className="text-sm font-semibold text-on-surface">Liên hệ</h2>
      <div className="rounded-2xl border border-outline-variant/70 bg-surface-container p-3">
        <div className="flex items-center gap-2">
          <Mail className="h-4 w-4 text-primary" />
          <p className="text-sm font-medium text-on-surface">Email</p>
        </div>
        <p className="mt-1 text-xs text-on-surface-variant">support@xiaozhi.local</p>
      </div>
      <div className="rounded-2xl border border-outline-variant/70 bg-surface-container p-3">
        <div className="flex items-center gap-2">
          <Clock className="h-4 w-4 text-tertiary" />
          <p className="text-sm font-medium text-on-surface">Giờ làm việc</p>
        </div>
        <p className="mt-1 text-xs text-on-surface-variant">24/7</p>
      </div>
    </div>
  );

  return (
    <AppShell rightPanel={rightPanel}>
      <div className="max-w-4xl space-y-6">
            <TacticalCard title="Tài liệu" icon={<BookOpen className="h-4 w-4" />}>
              <div className="space-y-3">
                <button
                  onClick={() => window.open('https://github.com/nextlevelbuilder/ui-ux-pro-max-skill', '_blank')}
                  className="block p-3 bg-surface-container rounded hover:bg-surface-container-high transition-colors w-full text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/40"
                >
                  <div className="flex items-center gap-3">
                    <FileText className="h-4 w-4 text-primary" />
                    <div>
                      <p className="text-sm font-medium text-on-surface">
                        Quick Start Guide
                      </p>
                      <p className="text-xs text-on-surface-variant">
                        Hướng dẫn bắt đầu nhanh
                      </p>
                    </div>
                  </div>
                </button>
                <button
                  onClick={() => router.push('/chat')}
                  className="block p-3 bg-surface-container rounded hover:bg-surface-container-high transition-colors w-full text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/40"
                >
                  <div className="flex items-center gap-3">
                    <Code className="h-4 w-4 text-primary" />
                    <div>
                      <p className="text-sm font-medium text-on-surface">
                        API Documentation
                      </p>
                      <p className="text-xs text-on-surface-variant">
                        Tài liệu API đầy đủ
                      </p>
                    </div>
                  </div>
                </button>
              </div>
            </TacticalCard>

            <TacticalCard title="Liên hệ" icon={<Contact className="h-4 w-4" />}>
              <div className="space-y-4">
                <div>
                  <label className="block text-label-small text-on-surface-variant mb-2">
                    Tiêu đề
                  </label>
                  <input
                    type="text"
                    value={title}
                    onChange={(e) => setTitle(e.target.value)}
                    placeholder="Nhập tiêu đề"
                    className="input-tactical w-full"
                  />
                </div>
                <div>
                  <label className="block text-label-small text-on-surface-variant mb-2">
                    Nội dung
                  </label>
                  <textarea
                    rows={5}
                    value={content}
                    onChange={(e) => setContent(e.target.value)}
                    placeholder="Mô tả vấn đề của bạn..."
                    className="input-tactical w-full"
                  />
                </div>
                <button 
                  onClick={async () => {
                    if (!title || !content) {
                      await alert('Vui lòng điền đầy đủ thông tin', { kind: "error" });
                      return;
                    }
                    setIsSubmitting(true);
                    // Simulate API call
                    setTimeout(async () => {
                      await alert('Yêu cầu hỗ trợ đã được gửi! Chúng tôi sẽ liên hệ sớm.', { kind: "success" });
                      setTitle('');
                      setContent('');
                      setIsSubmitting(false);
                    }, 1500);
                  }}
                  disabled={isSubmitting}
                  className="btn-primary disabled:opacity-50 disabled:cursor-not-allowed focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/40"
                >
                  {isSubmitting ? 'Đang gửi...' : 'Gửi yêu cầu hỗ trợ'}
                </button>
              </div>
            </TacticalCard>

            <TacticalCard title="Thông tin hệ thống" icon={<Info className="h-4 w-4" />}>
              <div className="space-y-2 text-sm">
                <div className="flex items-center justify-between">
                  <span className="text-on-surface-variant">Version:</span>
                  <span className="text-on-surface font-mono">v1.0.0</span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-on-surface-variant">Build:</span>
                  <span className="text-on-surface font-mono">2026.04.11</span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-on-surface-variant">License:</span>
                  <span className="text-on-surface">MIT</span>
                </div>
              </div>
            </TacticalCard>
          </div>
    </AppShell>
  );
}
