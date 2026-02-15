import { User } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";

export function DashboardHeader() {
  return (
    <header className="h-16 border-b border-border bg-card px-6 flex items-center justify-between shrink-0">
      {/* Logo */}
      <div className="flex items-center gap-3">
        <img src="/logo.png" alt="FlowTalk Logo" className="h-9 w-9 rounded-lg object-cover" />
        <div>
          <h1 className="text-lg font-semibold text-foreground tracking-tight">FlowTalk</h1>
          <p className="text-xs text-muted-foreground -mt-0.5">Speech Therapy Dashboard</p>
        </div>
      </div>

      {/* Right side */}
      <div className="flex items-center gap-2">


        <Avatar className="h-9 w-9">
          <AvatarFallback className="bg-primary/10 text-primary text-sm font-medium">
            DM
          </AvatarFallback>
        </Avatar>
      </div>
    </header>
  );
}
