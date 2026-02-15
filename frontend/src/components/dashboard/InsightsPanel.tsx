import { useState, useEffect } from "react";
import { TrendingUp, AlertTriangle, RefreshCcw, Bot, Send, Save, Pause, Clock, Timer } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { cn } from "@/lib/utils";

// 1. Define the props to accept data from the parent (Index.tsx)
interface InsightsPanelProps {
  data?: {
    fluency_score?: number;
    blocks?: number;
    repetitions?: number;
    prolongations?: number;
    speaking_rate?: number;
    longest_block_duration?: number;
    clinical_note?: string;
  } | null;
  filename?: string; // NEW: To know which session to save notes for
  therapistNotes?: string; // NEW: Loaded notes from parent
  onNoteSaved?: (note: string) => void; // NEW: Callback when note is saved
}

export function InsightsPanel({ data, filename, therapistNotes, onNoteSaved }: InsightsPanelProps) {
  // 2. Extract values safely (use 0 or default text if data is missing)
  const fluencyScore = data?.fluency_score ?? 0;
  const blocks = data?.blocks ?? 0;
  const repetitions = data?.repetitions ?? 0;
  const prolongations = data?.prolongations ?? 0;
  const speakingRate = data?.speaking_rate ?? 0;
  const longestBlockDuration = data?.longest_block_duration ?? 0;
  const clinicalNote = data?.clinical_note ?? "Ready to analyze. Click the 'Analyze with Gemini' button in the center panel to start the AI assessment.";

  // NEW: State for the input field
  const [noteInput, setNoteInput] = useState("");
  const [isSaving, setIsSaving] = useState(false);
  const [saveStatus, setSaveStatus] = useState<"idle" | "saved" | "error">("idle");

  // NEW: Update input when therapistNotes changes (e.g., switching sessions)
  useEffect(() => {
    setNoteInput(therapistNotes || "");
    setSaveStatus("idle");
  }, [therapistNotes, filename]);

  // NEW: Handle saving the note
  const handleSaveNote = async () => {
    if (!filename) {
      alert("Please select a session first.");
      return;
    }

    setIsSaving(true);
    setSaveStatus("idle");

    try {
      const API_BASE_URL = import.meta.env.VITE_API_URL || "http://127.0.0.1:5000";

      const response = await fetch(`${API_BASE_URL}/api/save_note`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ filename, note: noteInput }),
      });

      if (response.ok) {
        setSaveStatus("saved");
        if (onNoteSaved) {
          onNoteSaved(noteInput);
        }
        // Reset status after 2 seconds
        setTimeout(() => setSaveStatus("idle"), 2000);
      } else {
        setSaveStatus("error");
      }
    } catch (error) {
      console.error("Failed to save note:", error);
      setSaveStatus("error");
    } finally {
      setIsSaving(false);
    }
  };

  // Handle Enter key press
  const handleKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "Enter" && !isSaving) {
      handleSaveNote();
    }
  };

  // 3. Create the stats array dynamically
  const stats = [
    {
      label: "Fluency Score",
      value: `${fluencyScore}%`,
      icon: TrendingUp,
      color: "primary" as const
    },
    {
      label: "Blocks",
      value: blocks.toString(),
      icon: AlertTriangle,
      color: "warning" as const
    },
    {
      label: "Repetitions",
      value: repetitions.toString(),
      icon: RefreshCcw,
      color: "muted" as const
    },
    {
      label: "Prolongations",
      value: prolongations.toString(),
      icon: Pause,
      color: "warning" as const
    },
    {
      label: "Speaking Rate",
      value: `${speakingRate} wpm`,
      icon: Clock,
      color: "primary" as const
    },
    {
      label: "Longest Block",
      value: `${longestBlockDuration}s`,
      icon: Timer,
      color: "warning" as const
    },
  ];

  return (
    <aside className="w-96 bg-card border-l border-border flex flex-col h-full">
      {/* Header */}
      <div className="p-5 border-b border-border">
        <h2 className="text-lg font-semibold text-foreground">Clinical Analysis</h2>
        <p className="text-sm text-muted-foreground mt-1">AI-powered insights</p>
      </div>

      {/* Stats Grid */}
      <div className="p-5 border-b border-border">
        <div className="grid grid-cols-3 gap-3">
          {stats.map((stat, index) => (
            <div
              key={stat.label}
              className={cn(
                "p-3 rounded-lg text-center animate-fade-in-up",
                stat.color === "primary" && "bg-accent",
                stat.color === "warning" && "bg-warning/10",
                stat.color === "muted" && "bg-secondary"
              )}
              style={{ animationDelay: `${index * 100}ms` }}
            >
              <stat.icon className={cn(
                "h-4 w-4 mx-auto mb-2",
                stat.color === "primary" && "text-primary",
                stat.color === "warning" && "text-warning",
                stat.color === "muted" && "text-muted-foreground"
              )} />
              <p className={cn(
                "text-xl font-bold",
                stat.color === "primary" && "text-primary",
                stat.color === "warning" && "text-warning",
                stat.color === "muted" && "text-foreground"
              )}>
                {stat.value}
              </p>
              <p className="text-xs text-muted-foreground mt-1">{stat.label}</p>
            </div>
          ))}
        </div>
      </div>

      {/* AI Chat Section */}
      <div className="flex-1 flex flex-col min-h-0">
        <div className="px-5 py-3 border-b border-border flex items-center gap-2">
          <div className="h-8 w-8 rounded-full bg-primary/10 flex items-center justify-center">
            <Bot className="h-4 w-4 text-primary" />
          </div>
          <div>
            <p className="text-sm font-medium text-foreground">Automated Clinical Report</p>
            <p className="text-xs text-muted-foreground">Powered by Gemini</p>
          </div>
        </div>

        {/* Dynamic Chat Messages */}
        <div className="flex-1 overflow-y-auto scrollbar-thin p-4 space-y-4">
          <div className="animate-fade-in-up">
            <div className="flex gap-3">
              <div className="h-7 w-7 rounded-full bg-primary/10 flex items-center justify-center shrink-0">
                <Bot className="h-3.5 w-3.5 text-primary" />
              </div>
              <div className="flex-1">
                <p className="text-sm text-foreground leading-relaxed bg-secondary/50 rounded-lg rounded-tl-none p-3">
                  {clinicalNote}
                </p>
              </div>
            </div>
          </div>
        </div>

        {/* Input Area */}
        <div className="p-4 border-t border-border">
          <div className="relative">
            <Input
              placeholder="Log Therapist Observations (Local Save)..."
              className="pr-10 bg-secondary/50 border-transparent focus:border-primary/30 focus:bg-card"
              value={noteInput}
              onChange={(e) => setNoteInput(e.target.value)}
              onKeyDown={handleKeyDown}
              disabled={!filename}
            />
            <Button
              size="icon"
              variant="ghost"
              className={cn(
                "absolute right-1 top-1/2 -translate-y-1/2 h-7 w-7",
                saveStatus === "saved" ? "text-green-500" : "text-muted-foreground hover:text-primary",
                saveStatus === "error" && "text-red-500"
              )}
              onClick={handleSaveNote}
              disabled={isSaving || !filename}
            >
              {isSaving ? (
                <Save className="h-4 w-4 animate-pulse" />
              ) : saveStatus === "saved" ? (
                <Save className="h-4 w-4" />
              ) : (
                <Send className="h-4 w-4" />
              )}
            </Button>
          </div>
          {saveStatus === "saved" && (
            <p className="text-xs text-green-500 mt-1">Note saved successfully!</p>
          )}
          {saveStatus === "error" && (
            <p className="text-xs text-red-500 mt-1">Failed to save note.</p>
          )}
        </div>
      </div>
    </aside>
  );
}