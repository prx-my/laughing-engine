import { evaluation } from "@/lib/evaluation";

export function GET() {
  return new Response(JSON.stringify(evaluation, null, 2), {
    headers: { "Content-Type": "application/json; charset=utf-8", "Access-Control-Allow-Origin": "*" },
  });
}
