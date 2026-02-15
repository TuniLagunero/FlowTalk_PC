import { useState, useEffect } from "react";
import { DashboardHeader } from "@/components/dashboard/DashboardHeader";
import { SessionSidebar } from "@/components/dashboard/SessionSidebar";
import { CenterPanel } from "@/components/dashboard/CenterPanel";
import { InsightsPanel } from "@/components/dashboard/InsightsPanel";

const Index = () => {
  // State now holds the FILENAME, not just an ID
  const [selectedFilename, setSelectedFilename] = useState<string>("");
  const [analysisData, setAnalysisData] = useState(null);
  const [therapistNotes, setTherapistNotes] = useState<string>("");

  // Fetch therapist notes when session changes
  useEffect(() => {
    if (!selectedFilename) {
      setTherapistNotes("");
      return;
    }

    fetch(`http://127.0.0.1:5000/api/session/${selectedFilename}`)
      .then((res) => res.json())
      .then((data) => {
        if (data.therapist_notes) {
          setTherapistNotes(data.therapist_notes);
        } else {
          setTherapistNotes("");
        }
      })
      .catch((err) => {
        console.error("Failed to fetch session details:", err);
        setTherapistNotes("");
      });
  }, [selectedFilename]);

  return (
    <div className="h-screen flex flex-col bg-background">
      <DashboardHeader />
      <div className="flex-1 flex min-h-0">
        {/* Sidebar sets the filename */}
        <SessionSidebar
          selectedSession={selectedFilename}
          onSelectSession={setSelectedFilename}
        />

        {/* Center Panel uses that filename to analyze */}
        <CenterPanel
          selectedFilename={selectedFilename}
          onAnalysisComplete={(data) => setAnalysisData(data)}
        />

        <InsightsPanel
          data={analysisData}
          filename={selectedFilename}
          therapistNotes={therapistNotes}
          onNoteSaved={(note) => setTherapistNotes(note)}
        />
      </div>
    </div>
  );
};

export default Index;