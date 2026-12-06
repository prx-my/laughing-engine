import { evaluateMarkdown } from "@/lib/evaluate-markdown";

export function GET() {
  return new Response(evaluateMarkdown(), { headers: { "Content-Type": "text/markdown; charset=utf-8" } });
}
