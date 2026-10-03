"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { listJournals, createSession } from "@/lib/api";
import { JournalSummary } from "@/types/formatting";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { FileText, ArrowRight } from "lucide-react";
import { appConfig } from "@/config/app.config";

export default function LandingPage() {
  const router = useRouter();
  const [journals, setJournals] = useState<JournalSummary[]>([]);
  const [selectedJournal, setSelectedJournal] = useState<string | undefined>();
  const [isLoading, setIsLoading] = useState(false);

  useEffect(() => {
    listJournals().then(setJournals).catch(console.error);
  }, []);

  const handleCreateSession = async () => {
    setIsLoading(true);
    try {
      const session = await createSession(selectedJournal, undefined, "New Document");
      router.push(`/workspace?sessionId=${session.session_id}`);
    } catch (err) {
      console.error(err);
      setIsLoading(false);
    }
  };

  return (
    <div className="flex h-screen w-full flex-col items-center justify-center bg-background p-4">
      <div className="max-w-2xl text-center space-y-4 mb-12 animate-in fade-in slide-in-from-bottom-4 duration-700">
        <h1 className="text-5xl font-bold tracking-tight">
          {appConfig.app.name} <span className="text-primary">{appConfig.app.tagline}</span>
        </h1>
        <p className="text-xl text-muted-foreground">
          Drop your raw manuscript text and let the autonomous agent build, format, 
          and compile a publisher-compliant LaTeX document.
        </p>
      </div>

      <Card className="w-full max-w-md animate-in fade-in zoom-in-95 duration-500 delay-150">
        <CardHeader>
          <CardTitle>Start a New Workspace</CardTitle>
          <CardDescription>Select a target venue for your paper</CardDescription>
        </CardHeader>
        <CardContent className="space-y-6">
          <div className="grid grid-cols-2 gap-3">
            {journals.map((pub) => (
              <div
                key={pub.id}
                onClick={() => setSelectedJournal(pub.id)}
                className={`cursor-pointer rounded-md border p-4 flex flex-col items-center justify-center text-center transition-all ${
                  selectedJournal === pub.id
                    ? "border-primary bg-primary/10 text-primary"
                    : "border-border hover:border-primary/50 text-muted-foreground"
                }`}
              >
                <FileText className="mb-2 h-6 w-6" />
                <span className="text-sm font-medium">{pub.name}</span>
              </div>
            ))}
          </div>

          <Button 
            className="w-full" 
            size="lg" 
            onClick={handleCreateSession}
            disabled={isLoading}
          >
            {isLoading ? "Initializing..." : "Launch Workspace"}
            {!isLoading && <ArrowRight className="ml-2 h-4 w-4" />}
          </Button>
        </CardContent>
      </Card>
    </div>
  );
}
