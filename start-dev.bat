@echo off
chcp 65001 >nul
echo ===================================================
echo     🚀 XIAOZHI TACTICAL CORE - KHỞI CHẠY HỆ THỐNG
echo ===================================================
echo.

echo [1/4] Khởi động FreeLLMAPI Proxy (Port 3001)...
start "FreeLLMAPI Proxy" cmd /c "cd /d "%~dp0freellmapi\server" && npx tsx src/index.ts"
timeout /t 3 /nobreak >nul

echo [2/4] Khởi động Flask API Backend (Port 5000)...
start "Xiaozhi Backend API" cmd /k "cd /d "%~dp0" && .venv\Scripts\python api_server.py"
timeout /t 3 /nobreak >nul

echo [3/4] Khởi động Audio Server (Port 5002)...
start "Xiaozhi Audio Server" cmd /c "cd /d "%~dp0" && .venv\Scripts\python audio_server.py"
timeout /t 2 /nobreak >nul

echo [4/4] Khởi động Web Frontend (Port 3000)...
start "Xiaozhi Web Frontend" cmd /c "cd /d "%~dp0" && .venv\Scripts\python serve_frontend.py"
timeout /t 2 /nobreak >nul

echo.
echo ===================================================
echo   ✅ CÁC DỊCH VỤ ĐÃ SẴN SÀNG HOẠT ĐỘNG!
echo ===================================================
echo   🌐 Web UI:       http://localhost:3000
echo   ⚙️  Backend API:   http://localhost:5000
echo   🤖 LLM Proxy:    http://localhost:3001
echo   🎵 Audio Server:  http://localhost:5002
echo ===================================================
echo.

echo Đang mở giao diện Xiaozhi trên trình duyệt...
start http://localhost:3000

echo.
echo Nhấn phím bất kỳ để DỪNG tất cả dịch vụ...
pause >nul

echo Đang dừng tất cả tiến trình...
taskkill /FI "WindowTitle eq FreeLLMAPI Proxy*" /T /F >nul 2>&1
taskkill /FI "WindowTitle eq Xiaozhi Backend API*" /T /F >nul 2>&1
taskkill /FI "WindowTitle eq Xiaozhi Audio Server*" /T /F >nul 2>&1
taskkill /FI "WindowTitle eq Xiaozhi Web Frontend*" /T /F >nul 2>&1
echo Đã dừng toàn bộ dịch vụ thành công.
