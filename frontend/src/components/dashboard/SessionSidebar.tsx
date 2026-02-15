import { useState, useEffect } from "react"; // Import Hooks
import { Search, Loader2 } from "lucide-react";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";

// 1. Update Interface to match Python Backend JSON
interface Session {
  id: number;
  date: string;        // Comes from backend as timestamp string
  patient_id: string;  // Note: Python sends 'patient_id', not 'patientId'
  filename: string;    // We need this to tell the CenterPanel what to analyze
  status: "Analyzed" | "Pending";
  prediction?: string | null;   // Wav2Vec2 prediction (e.g., "Stutter" or "No Stutter")
  confidence?: number | null;   // Wav2Vec2 confidence (0-1)
}

interface SessionSidebarProps {
  selectedSession: string; // We use filename as the unique ID now
  onSelectSession: (filename: string) => void;
}

export function SessionSidebar({ selectedSession, onSelectSession }: SessionSidebarProps) {
  // 2. Replace hardcoded array with State
  const [sessions, setSessions] = useState<Session[]>([]);
  const [loading, setLoading] = useState(true);
  // NEW: Search State
  const [searchQuery, setSearchQuery] = useState("");

  // 3. Fetch data from Python when component loads
  useEffect(() => {
    fetch("http://127.0.0.1:5000/api/sessions")
      .then((res) => res.json())
      .then((data) => {
        setSessions(data);
        setLoading(false);
      })
      .catch((err) => {
        console.error("Failed to fetch sessions:", err);
        setLoading(false);
      });
  }, []);

  // Helper to format dates nicely
  const formatDate = (dateString: string) => {
    const d = new Date(dateString);
    return d.toLocaleDateString(undefined, { month: 'short', day: 'numeric' });
  };

  const formatTime = (dateString: string) => {
    const d = new Date(dateString);
    return d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
  };

  // NEW: Filter Logic
  const filteredSessions = sessions.filter(session => {
    const query = searchQuery.toLowerCase();
    const patientMatch = session.patient_id.toLowerCase().includes(query);
    const dateMatch = session.date.toLowerCase().includes(query);
    const formattedDateMatch = formatDate(session.date).toLowerCase().includes(query);

    return patientMatch || dateMatch || formattedDateMatch;
  });

  return (
    <aside className="w-80 bg-card border-r border-border flex flex-col h-full">
      {/* Header */}
      <div className="p-5 border-b border-border">
        <h2 className="text-lg font-semibold text-foreground mb-4">Recent Sessions</h2>
        <div className="relative">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
          <Input
            placeholder="Search patient or date..."
            className="pl-9 bg-secondary/50 border-transparent focus:border-primary/30 focus:bg-card"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
          />
        </div>
      </div>

      {/* Session List */}
      <div className="flex-1 overflow-y-auto scrollbar-thin p-3 space-y-2">
        {loading ? (
          <div className="flex flex-col items-center justify-center h-40 text-muted-foreground">
            <Loader2 className="h-6 w-6 animate-spin mb-2" />
            <span className="text-sm">Loading recordings...</span>
          </div>
        ) : filteredSessions.length === 0 ? (
          <div className="text-center p-8 text-muted-foreground text-sm">
            {sessions.length === 0
              ? <>No recordings found in database. <br /> Run your Python script to add one!</>
              : "No matching sessions found."}
          </div>
        ) : (
          filteredSessions.map((session, index) => (
            <button
              key={session.id}
              onClick={() => onSelectSession(session.filename)} // Pass FILENAME, not ID
              className={cn(
                "w-full text-left p-4 rounded-lg transition-all duration-200 animate-fade-in-up",
                "hover:bg-accent/50",
                selectedSession === session.filename
                  ? "bg-accent border border-primary/20 shadow-soft"
                  : "bg-card border border-transparent"
              )}
              style={{ animationDelay: `${index * 50}ms` }}
            >
              <div className="flex items-start justify-between gap-3">
                <div className="flex-1 min-w-0">
                  <p className="text-sm font-medium text-foreground truncate">
                    {session.patient_id}
                  </p>
                  <p className="text-xs text-muted-foreground mt-1">
                    {formatDate(session.date)}
                  </p>
                </div>
                <Badge
                  variant={session.status === "Analyzed" ? "default" : "secondary"}
                  className={cn(
                    "text-xs shrink-0",
                    session.status === "Analyzed"
                      ? "bg-green-500/10 text-green-600 hover:bg-green-500/20"
                      : "bg-muted text-muted-foreground"
                  )}
                >
                  {session.status}
                </Badge>
              </div>
              <div className="mt-2 flex items-center justify-between">
                <div className="flex items-center gap-1.5">
                  <div className="h-1 w-1 rounded-full bg-muted-foreground/50" />
                  {/* We use the time of recording as the secondary info */}
                  <span className="text-xs text-muted-foreground">{formatTime(session.date)}</span>
                </div>
                {session.confidence != null && (
                  <span className={cn(
                    "text-xs font-medium",
                    session.prediction === "Stutter" ? "text-red-500" : "text-green-500"
                  )}>
                    {(session.confidence * 100).toFixed(0)}% {session.prediction}
                  </span>
                )}
              </div>
            </button>
          ))
        )}
      </div>
    </aside>
  );
}