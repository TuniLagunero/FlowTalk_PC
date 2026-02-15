import { useEffect, useRef, useState } from "react";
import WaveSurfer from "wavesurfer.js";
import RegionsPlugin from "wavesurfer.js/dist/plugins/regions.js";
import { Play, Pause, Volume2, VolumeX, SkipBack, SkipForward } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Slider } from "@/components/ui/slider";

interface AudioWaveformProps {
  filename?: string;
  analysisData?: any; // <--- NEW: Receives the Gemini JSON
}

export function AudioWaveform({ filename, analysisData }: AudioWaveformProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const wavesurfer = useRef<WaveSurfer | null>(null);
  const wsRegions = useRef<RegionsPlugin | null>(null);

  const [isPlaying, setIsPlaying] = useState(false);
  const [currentTime, setCurrentTime] = useState("0:00");
  const [duration, setDuration] = useState("0:00");
  const [isLoading, setIsLoading] = useState(false);
  const [isReady, setIsReady] = useState(false);
  const [volume, setVolume] = useState(0.75);
  const [isMuted, setIsMuted] = useState(false);
  const prevVolume = useRef(0.75);

  // 1. Initialize Player when filename changes
  useEffect(() => {
    if (!containerRef.current) return;

    // Clean up old instance properly
    if (wavesurfer.current) {
      wavesurfer.current.destroy();
      wavesurfer.current = null;
    }

    if (!filename) return;

    setIsLoading(true);
    setIsReady(false); // Reset ready state for new file
    // Reset Regions ref
    wsRegions.current = null;

    // Create Regions Plugin
    const regions = RegionsPlugin.create();
    wsRegions.current = regions; // Save ref 

    // Create WaveSurfer Instance
    const ws = WaveSurfer.create({
      container: containerRef.current,
      waveColor: "#93c5fd",      // Light Blue
      progressColor: "#2563eb",  // Dark Blue
      cursorColor: "#ef4444",    // Red Line
      barWidth: 3,
      barGap: 2,
      barRadius: 3,
      height: 160,
      normalize: true,
      plugins: [regions], // Attach the plugin instance
    });

    wavesurfer.current = ws;

    // Load Audio from Python Backend
    const audioUrl = `http://127.0.0.1:5000/recordings/${filename}`;
    console.log("Loading audio:", audioUrl);
    ws.load(audioUrl);

    // --- Event Listeners ---
    ws.on('ready', () => {
      setIsLoading(false);
      setIsReady(true); // Mark waveform as ready
      ws.setVolume(volume); // Sync initial volume with slider
      const totalSecs = ws.getDuration() || 0;
      setDuration(formatTime(totalSecs));
      // Regions are drawn by a separate useEffect watching analysisData and isReady
    });

    ws.on('audioprocess', () => {
      const current = ws.getCurrentTime() || 0;
      setCurrentTime(formatTime(current));
    });

    ws.on('finish', () => setIsPlaying(false));

    ws.on('error', (err) => {
      console.error("WaveSurfer Error:", err);
      setIsLoading(false);
    });

    return () => {
      // Cleanup on unmount or filename change
      ws.destroy();
      wavesurfer.current = null;
    };
  }, [filename]);

  // 2. Watch for Analysis Data updates AND isReady
  useEffect(() => {
    // Only draw when waveform is ready AND we have data
    if (isReady && wsRegions.current && analysisData && analysisData.timestamps) {
      drawRegions(analysisData.timestamps);
    }
  }, [analysisData, isReady]);

  // Helper to draw regions reliably
  const drawRegions = (timestamps: any[]) => {
    if (!wsRegions.current) return;

    console.log("Drawing Regions:", timestamps);
    wsRegions.current.clearRegions();

    timestamps.forEach((item: any) => {
      wsRegions.current?.addRegion({
        start: item.start,
        end: item.end,
        color: 'rgba(220, 38, 38, 0.25)',
        drag: false,
        resize: false,
      });
    });
  };

  // 3. Play/Pause Toggle
  const togglePlay = () => {
    if (wavesurfer.current) {
      wavesurfer.current.playPause();
      setIsPlaying(!isPlaying);
    }
  };

  // 4. Volume Control
  const handleVolumeChange = (value: number[]) => {
    const newVolume = value[0];
    setVolume(newVolume);
    setIsMuted(newVolume === 0);
    if (wavesurfer.current) {
      wavesurfer.current.setVolume(newVolume);
    }
  };

  const toggleMute = () => {
    if (isMuted) {
      // Unmute: restore previous volume
      setVolume(prevVolume.current);
      setIsMuted(false);
      if (wavesurfer.current) {
        wavesurfer.current.setVolume(prevVolume.current);
      }
    } else {
      // Mute: save current volume and set to 0
      prevVolume.current = volume;
      setVolume(0);
      setIsMuted(true);
      if (wavesurfer.current) {
        wavesurfer.current.setVolume(0);
      }
    }
  };

  // 5. Helper: Format Seconds to MM:SS
  const formatTime = (seconds: number) => {
    if (!seconds) return "0:00";
    const mins = Math.floor(seconds / 60);
    const secs = Math.floor(seconds % 60);
    return `${mins}:${secs.toString().padStart(2, '0')}`;
  };

  if (!filename) {
    return (
      <div className="h-64 flex items-center justify-center bg-card/30 rounded-xl border border-dashed border-border text-muted-foreground">
        Select a recording to visualize the waveform.
      </div>
    );
  }

  return (
    <div className="bg-card rounded-xl border border-border shadow-card p-6 space-y-4">

      {/* Waveform Container */}
      <div className="relative bg-secondary/30 rounded-lg p-4 min-h-[180px]">
        {isLoading && (
          <div className="absolute inset-0 flex items-center justify-center z-10 bg-background/50 backdrop-blur-sm">
            <span className="text-sm font-medium animate-pulse">Loading Audio...</span>
          </div>
        )}
        <div ref={containerRef} className="w-full" />
      </div>

      {/* Controls */}
      <div className="flex items-center justify-between mt-2">
        <div className="flex items-center gap-4">

          <Button variant="ghost" size="icon" onClick={() => wavesurfer.current?.skip(-5)}>
            <SkipBack className="h-4 w-4" />
          </Button>

          <Button
            size="icon"
            onClick={togglePlay}
            className="h-12 w-12 rounded-full shadow-md bg-primary hover:bg-primary/90"
          >
            {isPlaying ? <Pause className="h-5 w-5" /> : <Play className="h-5 w-5 ml-1" />}
          </Button>

          <Button variant="ghost" size="icon" onClick={() => wavesurfer.current?.skip(5)}>
            <SkipForward className="h-4 w-4" />
          </Button>

          <div className="text-sm font-mono tabular-nums text-muted-foreground ml-2">
            {currentTime} / {duration}
          </div>
        </div>

        <div className="flex items-center gap-2 text-muted-foreground">
          <Button variant="ghost" size="icon" className="h-8 w-8" onClick={toggleMute}>
            {isMuted ? <VolumeX className="h-4 w-4" /> : <Volume2 className="h-4 w-4" />}
          </Button>
          <Slider
            value={[volume]}
            onValueChange={handleVolumeChange}
            min={0}
            max={1}
            step={0.01}
            className="w-24"
          />
        </div>
      </div>
    </div>
  );
}