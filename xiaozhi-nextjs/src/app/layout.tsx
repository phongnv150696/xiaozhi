import type { Metadata, Viewport } from "next";
import { Inter, JetBrains_Mono } from "next/font/google";
import "./globals.css";
import { ThemeProvider } from "@/components/ThemeProvider";
import AppFrame from "@/components/AppFrame";
import { DialogProvider } from "@/lib/dialog";

const inter = Inter({ 
  subsets: ["latin"],
  variable: "--font-inter",
});

const jetbrainsMono = JetBrains_Mono({
  subsets: ["latin"],
  variable: "--font-mono",
});

export const metadata: Metadata = {
  title: "Xiaozhi Core | Tactical Intelligence System",
  description: "Hệ thống tra cứu tài liệu thông minh tích hợp AI",
  manifest: "/manifest.json",
  appleWebApp: {
    capable: true,
    statusBarStyle: "black-translucent",
    title: "Xiaozhi",
  },
};

export const viewport: Viewport = {
  themeColor: "#09090b",
  width: "device-width",
  initialScale: 1,
  maximumScale: 1,
  userScalable: false,
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="vi">
      <head>
        <script
          dangerouslySetInnerHTML={{
            __html: `
              if ('serviceWorker' in navigator) {
                function registerSW() {
                  var isDev = ${process.env.NODE_ENV === 'development'};
                  var isLocalhost = ['localhost', '127.0.0.1', '0.0.0.0'].includes(window.location.hostname);
                  if (isDev || isLocalhost) {
                    // Hủy Service Worker khi chạy local để tránh dùng lại asset cũ sau khi build.
                    navigator.serviceWorker.getRegistrations().then(function(registrations) {
                      for (let registration of registrations) {
                        registration.unregister();
                        console.log('Unregistered SW in local mode');
                      }
                    });
                    if ('caches' in window) {
                      caches.keys().then(function(names) {
                        for (let name of names) {
                          caches.delete(name);
                        }
                      });
                    }
                  } else {
                    // Chỉ đăng ký Service Worker khi deploy thật.
                    navigator.serviceWorker.register('/sw.js').then(
                      function(registration) {
                        console.log('ServiceWorker registration successful in Production');
                      },
                      function(err) {
                        console.log('ServiceWorker registration failed:', err);
                      }
                    );
                  }
                }

                if (document.readyState === 'complete') {
                  registerSW();
                } else {
                  window.addEventListener('load', registerSW);
                }
              }
            `
          }}
        />
      </head>
      <body className={`${inter.variable} ${jetbrainsMono.variable} font-body antialiased`}>
        <ThemeProvider>
          <DialogProvider>
            <AppFrame>{children}</AppFrame>
          </DialogProvider>
        </ThemeProvider>
      </body>
    </html>
  );
}
