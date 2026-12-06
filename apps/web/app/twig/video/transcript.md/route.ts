import { transcriptMarkdown } from "@/lib/demo-transcript";

export function GET() {
  return new Response(transcriptMarkdown, { headers: { "Content-Type": "text/markdown; charset=utf-8" } });
}
