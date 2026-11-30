import { WorkspaceShell } from "@/app/(workspace)/_components/workspace-shell";

/** Every workspace route shares the shell, so the sidebar and document pane persist across navigation. */
export default function WorkspaceLayout({ children }: { children: React.ReactNode }) {
  return <WorkspaceShell>{children}</WorkspaceShell>;
}
