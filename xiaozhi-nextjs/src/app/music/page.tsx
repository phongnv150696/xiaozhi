"use client";

import { useState, useEffect, useRef } from "react";
import AppShell from "@/components/AppShell";
import axios from "axios";
import { AudioLines, Pause, Play, Search, Music2, Volume2 } from "lucide-react";
import { api } from "@/lib/api";

interface AudioFile {
  name: string;
  filename: string;
  size: number;
  url: string;
}

export default function MusicPage() {
  const [audioFiles, setAudioFiles] = useState<AudioFile[]>([]);
  const [currentTrack, setCurrentTrack] = useState<AudioFile | null>(null);
  const [isPlaying, setIsPlaying] = useState(false);
  const [currentTime, setCurrentTime] = useState(0);
  const [duration, setDuration] = useState(0);
  const [searchQuery, setSearchQuery] = useState("");
  const audioRef = useRef<HTMLAudioElement>(null);

  // Helper lấy URL động của máy chủ âm thanh (cổng 5002) dựa trên IP của API chính (cổng 5000)
  const getAudioServerUrl = () => {
    // Trích xuất baseURL từ cấu hình Axios của lớp api
    const apiBase = api['client'].defaults.baseURL || 'http://localhost:5000';
    return apiBase.replace(':5000', ':5002');
  };

  useEffect(() => {
    loadAudioFiles();
  }, []);

  const loadAudioFiles = async () => {
    try {
      const audioServer = getAudioServerUrl();
      const response = await axios.get(`${audioServer}/api/audio/list`);
      setAudioFiles(response.data.files);
    } catch (error) {
      console.error("Error loading audio files:", error);
    }
  };

  const playTrack = (track: AudioFile) => {
    setCurrentTrack(track);
    setIsPlaying(true);
  };

  const togglePlayPause = () => {
    if (audioRef.current) {
      if (isPlaying) {
        audioRef.current.pause();
      } else {
        audioRef.current.play();
      }
      setIsPlaying(!isPlaying);
    }
  };

  const handleTimeUpdate = () => {
    if (audioRef.current) {
      setCurrentTime(audioRef.current.currentTime);
    }
  };

  const handleLoadedMetadata = () => {
    if (audioRef.current) {
      setDuration(audioRef.current.duration);
    }
  };

  const handleSeek = (e: React.ChangeEvent<HTMLInputElement>) => {
    const time = parseFloat(e.target.value);
    setCurrentTime(time);
    if (audioRef.current) {
      audioRef.current.currentTime = time;
    }
  };

  const formatTime = (time: number) => {
    const minutes = Math.floor(time / 60);
    const seconds = Math.floor(time % 60);
    return `${minutes}:${seconds.toString().padStart(2, "0")}`;
  };

  const filteredFiles = audioFiles.filter((file) =>
    file.name.toLowerCase().includes(searchQuery.toLowerCase())
  );

  useEffect(() => {
    if (currentTrack && audioRef.current) {
      const audioServer = getAudioServerUrl();
      audioRef.current.src = `${audioServer}${currentTrack.url}`;
      audioRef.current.play();
      setIsPlaying(true);
    }
  }, [currentTrack]);

  const rightPanel = (
    <div className="space-y-4">
      <h2 className="text-sm font-semibold text-on-surface">Đang phát</h2>
      {currentTrack ? (
        <div className="rounded-2xl border border-outline-variant/70 bg-surface-container p-3">
          <p className="text-xs text-on-surface-variant">Bài hát</p>
          <p className="mt-1 text-sm font-medium text-on-surface truncate">{currentTrack.name}</p>
          <div className="mt-2 flex items-center gap-2 text-xs text-on-surface-variant">
            <Volume2 className="h-3 w-3" />
            <span>{isPlaying ? 'Đang phát' : 'Tạm dừng'}</span>
          </div>
        </div>
      ) : (
        <div className="rounded-2xl border border-outline-variant/70 bg-surface-container p-3">
          <p className="text-sm text-on-surface-variant">Chưa chọn bài hát</p>
        </div>
      )}
      <div className="rounded-2xl border border-outline-variant/70 bg-surface-container p-3">
        <p className="text-xs text-on-surface-variant">Danh sách</p>
        <p className="mt-1 text-lg font-semibold text-on-surface">{audioFiles.length}</p>
      </div>
    </div>
  );

  return (
    <AppShell rightPanel={rightPanel} topBarSearch={false}>
      <div className="relative pb-24">
        {/* Search */}
        <div className="mb-6">
          <div className="relative max-w-md">
            <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-on-surface-variant" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Tìm kiếm bài hát..."
              className="input-tactical w-full pl-10"
            />
          </div>
        </div>

        {/* Track List */}
        <div className="space-y-2">
          {filteredFiles.map((file) => (
            <div
              key={file.filename}
              onClick={() => playTrack(file)}
              className={`flex items-center gap-4 p-4 rounded-2xl cursor-pointer transition-colors ${
                currentTrack?.filename === file.filename
                  ? "bg-primary/10 border border-primary"
                  : "bg-surface-container hover:bg-surface-container-high border border-outline-variant/70"
              }`}
            >
              <div className="flex items-center justify-center w-10 h-10 rounded-xl bg-primary/10">
                {currentTrack?.filename === file.filename && isPlaying ? (
                  <Pause className="h-5 w-5 text-primary" />
                ) : (
                  <Play className="h-5 w-5 text-primary" />
                )}
              </div>
              <div className="flex-1">
                <div className="font-medium text-on-surface">{file.name}</div>
                <div className="text-sm text-on-surface-variant">
                  {(file.size / 1024 / 1024).toFixed(2)} MB
                </div>
              </div>
              {currentTrack?.filename === file.filename && (
                <div className="flex items-center gap-2">
                  <AudioLines className="h-5 w-5 text-primary" />
                </div>
              )}
            </div>
          ))}
        </div>

        {/* Audio Player */}
        {currentTrack && (
          <div className="fixed bottom-0 left-64 right-0 bg-surface/90 backdrop-blur border-t border-outline-variant/70 p-4 md:p-6 z-40">
            <div className="max-w-7xl mx-auto">
              <div className="flex items-center gap-6">
                {/* Track Info */}
                <div className="flex-1 min-w-0">
                  <div className="font-medium text-on-surface mb-1 truncate">
                    {currentTrack.name}
                  </div>
                  <div className="text-sm text-on-surface-variant">
                    {formatTime(currentTime)} / {formatTime(duration)}
                  </div>
                </div>

                {/* Controls */}
                <div className="flex items-center gap-4">
                  <button
                    onClick={togglePlayPause}
                    className="w-12 h-12 rounded-full bg-primary hover:bg-primary/80 flex items-center justify-center transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/40"
                  >
                    {isPlaying ? (
                      <Pause className="h-6 w-6 text-on-primary" />
                    ) : (
                      <Play className="h-6 w-6 text-on-primary" />
                    )}
                  </button>
                </div>

                {/* Progress Bar */}
                <div className="flex-1">
                  <input
                    type="range"
                    min="0"
                    max={duration || 0}
                    value={currentTime}
                    onChange={handleSeek}
                    className="w-full h-2 bg-surface-container-highest rounded-lg appearance-none cursor-pointer [&::-webkit-slider-thumb]:appearance-none [&::-webkit-slider-thumb]:w-4 [&::-webkit-slider-thumb]:h-4 [&::-webkit-slider-thumb]:rounded-full [&::-webkit-slider-thumb]:bg-primary"
                  />
                </div>
              </div>
            </div>
          </div>
        )}

        {/* Hidden Audio Element */}
        <audio
          ref={audioRef}
          onTimeUpdate={handleTimeUpdate}
          onLoadedMetadata={handleLoadedMetadata}
          onEnded={() => setIsPlaying(false)}
        />
      </div>
    </AppShell>
  );
}
