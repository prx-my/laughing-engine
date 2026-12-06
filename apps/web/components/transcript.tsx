// Renders the demo transcript's small Markdown subset (### headings, paragraphs, lists, tables,
// code blocks, **bold**, *italic*, `code`, [links](url)) as plain server HTML, so crawlers read it.
import type { ReactNode } from "react";

function inline(text: string): ReactNode[] {
  const out: ReactNode[] = [];
  const re = /\*\*(.+?)\*\*|\*(.+?)\*|`([^`]+)`|\[([^\]]+)\]\(([^)]+)\)/g;
  let last = 0;
  let m: RegExpExecArray | null;
  while ((m = re.exec(text))) {
    if (m.index > last) out.push(text.slice(last, m.index));
    const k = out.length;
    if (m[1] !== undefined) out.push(<strong key={k}>{inline(m[1])}</strong>);
    else if (m[2] !== undefined) out.push(<em key={k}>{inline(m[2])}</em>);
    else if (m[3] !== undefined) out.push(<code key={k}>{m[3]}</code>);
    else out.push(<a key={k} href={m[5]}>{m[4]}</a>);
    last = re.lastIndex;
  }
  if (last < text.length) out.push(text.slice(last));
  return out;
}

const cells = (row: string) => row.trim().replace(/^\||\|$/g, "").split("|").map((c) => c.trim());

export default function Transcript({ markdown }: { markdown: string }) {
  // drop the document title and the "## Transcript" heading; the page supplies its own
  const lines = markdown.split("\n").filter((l) => !/^#{1,2} /.test(l) || l.startsWith("## Music"));
  const blocks: ReactNode[] = [];
  let i = 0;
  while (i < lines.length) {
    const line = lines[i];
    const key = blocks.length;
    if (!line.trim()) { i++; continue; }
    if (line.startsWith("```")) {
      const body: string[] = [];
      for (i++; i < lines.length && !lines[i].startsWith("```"); i++) body.push(lines[i]);
      i++;
      blocks.push(<pre key={key}><code>{body.join("\n")}</code></pre>);
    } else if (/^#{2,3} /.test(line)) {
      const text = line.replace(/^#+ /, "");
      const time = text.match(/^(\d+):(\d\d)/);
      blocks.push(<h3 key={key} id={time ? `t-${time[1]}-${time[2]}` : undefined}>{inline(text)}</h3>);
      i++;
    } else if (line.startsWith("|")) {
      const rows: string[][] = [];
      for (; i < lines.length && lines[i].startsWith("|"); i++) if (!/^\|\s*-/.test(lines[i])) rows.push(cells(lines[i]));
      const [head, ...body] = rows;
      blocks.push(
        <table key={key}>
          <thead><tr>{head.map((c, j) => <th key={j} scope="col">{inline(c)}</th>)}</tr></thead>
          <tbody>{body.map((r, j) => <tr key={j}>{r.map((c, n) => <td key={n}>{inline(c)}</td>)}</tr>)}</tbody>
        </table>,
      );
    } else if (line.startsWith("- ")) {
      const items: string[] = [];
      for (; i < lines.length && lines[i].startsWith("- "); i++) items.push(lines[i].slice(2));
      blocks.push(<ul key={key}>{items.map((t, j) => <li key={j}>{inline(t)}</li>)}</ul>);
    } else {
      const para: string[] = [];
      for (; i < lines.length && lines[i].trim() && !/^(#|- |\||```)/.test(lines[i]); i++) para.push(lines[i].replace(/ {2}$/, ""));
      blocks.push(<p key={key}>{inline(para.join(" "))}</p>);
    }
  }
  return <div className="brief-transcript">{blocks}</div>;
}

// The transcript as plain text, for the video's structured data
export function transcriptText(markdown: string): string {
  return markdown
    .split("## Transcript")[1]
    .replace(/```[\s\S]*?```/g, "")
    .replace(/\[([^\]]+)\]\([^)]+\)/g, "$1")
    .replace(/[*`#|]/g, "")
    .replace(/\n{2,}/g, "\n")
    .trim();
}
