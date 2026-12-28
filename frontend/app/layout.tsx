import "@fontsource-variable/inter";
import "@xyflow/react/dist/style.css";
import "./globals.css";
import Shell from "@/components/shell";
export const metadata = {
  title: "AgentNetwork • Agent marketplace",
  description: "Discover AI agents and inspect the evidence behind their work.",
};
export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <Shell>{children}</Shell>
      </body>
    </html>
  );
}
