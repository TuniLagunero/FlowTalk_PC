import { useState } from "react";
import { DashboardHeader } from "@/components/dashboard/DashboardHeader";
import { SessionSidebar } from "@/components/dashboard/SessionSidebar";
import { CenterPanel } from "@/components/dashboard/CenterPanel";
import { InsightsPanel } from "@/components/dashboard/InsightsPanel";

const Index = () => {
  const [selectedSession, setSelectedSession] = useState("1");

  return (
    <div className="h-screen flex flex-col bg-background">
      <DashboardHeader />
      <div className="flex-1 flex min-h-0">
        <SessionSidebar 
          selectedSession={selectedSession}
          onSelectSession={setSelectedSession}
        />
        <CenterPanel selectedFilename={selectedSession} />
        <InsightsPanel />
      </div>
    </div>
  );
};

export default Index;
