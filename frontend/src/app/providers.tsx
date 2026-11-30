"use client";

import { SWRConfig } from "swr";

import { Toaster } from "@/components/ui/sonner";
import { TooltipProvider } from "@/components/ui/tooltip";
import { ApiError } from "@/lib/api";

/** App-wide providers: data cache, tooltips, toasts. (Theme: lib/theme.ts.) */
export function Providers({ children }: { children: React.ReactNode }) {
  return (
    <SWRConfig
      value={{
        // a 404 will not fix itself by retrying
        shouldRetryOnError: (error) => !(error instanceof ApiError && error.status === 404),
      }}
    >
      <TooltipProvider delay={300}>
        {children}
        <Toaster position="bottom-right" />
      </TooltipProvider>
    </SWRConfig>
  );
}
