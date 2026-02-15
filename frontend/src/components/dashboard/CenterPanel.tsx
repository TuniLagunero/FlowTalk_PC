import { useState, useEffect } from "react";
import { Download, Sparkles, Loader2, ChevronDown } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { AudioWaveform } from "./AudioWaveform";

interface CenterPanelProps {
  selectedFilename: string | null; // Allow null for safety
  onAnalysisComplete?: (data: any) => void;
}

export function CenterPanel({ selectedFilename, onAnalysisComplete }: CenterPanelProps) {
  const [isAnalyzing, setIsAnalyzing] = useState(false);

  // --- NEW: State to hold Gemini data for the Red Markers ---
  const [analysisData, setAnalysisData] = useState<any>(null);

  // --- NEW: Reset markers when user switches files ---
  // --- NEW: Reset markers when user switches files AND FETCH existing data ---
  useEffect(() => {
    setAnalysisData(null); // Clear old data first
    if (!selectedFilename) return;

    // Fetch session status and potential analysis data
    fetch(`http://127.0.0.1:5000/api/session/${selectedFilename}`)
      .then((res) => res.json())
      .then((data) => {
        if (data.analysis_data) {
          console.log("Restoring Saved Analysis:", data.analysis_data);
          setAnalysisData(data.analysis_data);
          // Also update the sidebar/stats if needed
          if (onAnalysisComplete) {
            onAnalysisComplete(data.analysis_data);
          }
        }
      })
      .catch((err) => console.error("Failed to restore session:", err));
  }, [selectedFilename]);

  // Handle Export (Download)
  // Handle Export (Download) with Format Selection
  const handleExport = async (format: 'json' | 'csv' = 'json') => {
    if (!selectedFilename) return;

    try {
      const response = await fetch(`http://127.0.0.1:5000/api/export/${selectedFilename}?format=${format}`);
      if (!response.ok) {
        alert("No analysis data found to export. Please analyze the recording first.");
        return;
      }

      const blob = await response.blob();
      const url = window.URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;

      // Determine filename extension
      const extension = format === 'csv' ? 'csv' : 'json';
      const downloadFilename = selectedFilename.replace(/\.[^/.]+$/, "") + `_analysis.${extension}`;

      link.download = downloadFilename;
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
      window.URL.revokeObjectURL(url);
    } catch (error) {
      console.error("Export failed:", error);
      alert("Failed to export data.");
    }
  };

  const handleAnalyzeClick = async () => {
    if (!selectedFilename) {
      alert("Please select a session from the sidebar first.");
      return;
    }

    setIsAnalyzing(true);

    try {
      const response = await fetch("http://127.0.0.1:5000/api/analyze", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ filename: selectedFilename }),
      });

      const result = await response.json();

      if (response.ok) {
        console.log("✅ Analysis Received:", result.data);

        // 1. Save data LOCALLY so AudioWaveform knows where to draw red boxes
        setAnalysisData(result.data);

        // 2. Send data UP so Right Panel can show the score
        if (onAnalysisComplete) {
          onAnalysisComplete(result.data);
        }
      } else {
        alert("Backend Error: " + (result.error || "Unknown error"));
      }

    } catch (error: any) {
      console.error("Full Error Details:", error);
      alert(`Connection Failed: ${error.message}`);
    } finally {
      setIsAnalyzing(false);
    }
  };

  return (
    // --- KEEPING YOUR ORIGINAL LAYOUT ---
    <main className="flex-1 flex flex-col h-full overflow-hidden bg-background">
      <header className="p-6 border-b border-border bg-card/50">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-xl font-semibold text-foreground">
              {selectedFilename ? `Session: ${selectedFilename}` : "Select a Session"}
            </h1>
          </div>

          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <Button variant="outline" className="gap-2" disabled={!selectedFilename}>
                <Download className="h-4 w-4" />
                Export Data
                <ChevronDown className="h-3 w-3 opacity-50" />
              </Button>
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end">
              <DropdownMenuItem onClick={() => handleExport('json')}>
                Export as JSON
              </DropdownMenuItem>
              <DropdownMenuItem onClick={() => handleExport('csv')}>
                Export as CSV (Excel)
              </DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
        </div>
      </header>

      <div className="flex-1 overflow-y-auto p-6 space-y-6">
        <Button
          size="lg"
          onClick={handleAnalyzeClick}
          disabled={isAnalyzing || !selectedFilename}
          className="w-full gap-3 h-14 text-base font-medium bg-gradient-to-r from-primary to-primary/80 hover:from-primary/90 hover:to-primary/70 shadow-elevated transition-all"
        >
          {isAnalyzing ? (
            <>
              <Loader2 className="h-5 w-5 animate-spin" />
              Analyzing with Gemini...
            </>
          ) : (
            <>
              <Sparkles className="h-5 w-5" />
              Analyze Selected Recording
            </>
          )}
        </Button>

        {/* --- PASSING THE DATA TO THE PLAYER --- */}
        {selectedFilename && (
          <AudioWaveform
            filename={selectedFilename}
            analysisData={analysisData} // <--- The Critical Addition
          />
        )}
      </div>
    </main>
  );
}