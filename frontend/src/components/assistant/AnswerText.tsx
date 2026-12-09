import type { ReactNode } from "react";

/**
 * Renders the small Markdown subset the assistant is asked to use: paragraphs, "- " bullets
 * and **bold**. Builds React elements only (never innerHTML), so model output can't inject markup.
 */

const BULLET = /^\s*[-*•]\s+/;

function inline(text: string, keyPrefix: string): ReactNode[] {
  // Split on **bold** spans; odd indexes are the bold contents.
  return text.split(/\*\*(.+?)\*\*/g).map((part, i) =>
    i % 2 === 1 ? (
      <strong key={`${keyPrefix}-${i}`} className="font-semibold text-zinc-900">
        {part}
      </strong>
    ) : (
      part
    ),
  );
}

type Block = { kind: "p"; lines: string[] } | { kind: "ul"; items: string[] };

function toBlocks(text: string): Block[] {
  const blocks: Block[] = [];
  for (const raw of text.replace(/\r\n/g, "\n").split("\n")) {
    const line = raw.trimEnd();
    const last = blocks[blocks.length - 1];
    if (!line.trim()) {
      blocks.push({ kind: "p", lines: [] }); // paragraph break
    } else if (BULLET.test(line)) {
      const item = line.replace(BULLET, "");
      if (last?.kind === "ul") last.items.push(item);
      else blocks.push({ kind: "ul", items: [item] });
    } else if (last?.kind === "p") {
      last.lines.push(line.trim());
    } else {
      blocks.push({ kind: "p", lines: [line.trim()] });
    }
  }
  return blocks.filter((b) => (b.kind === "p" ? b.lines.length > 0 : b.items.length > 0));
}

export function AnswerText({ text }: { text: string }) {
  return (
    <div className="space-y-2">
      {toBlocks(text).map((block, b) =>
        block.kind === "ul" ? (
          <ul key={b} className="list-disc space-y-1 pl-5 marker:text-zinc-400">
            {block.items.map((item, i) => (
              <li key={i}>{inline(item, `${b}-${i}`)}</li>
            ))}
          </ul>
        ) : (
          <p key={b}>
            {block.lines.map((line, i) => (
              <span key={i}>
                {i > 0 && <br />}
                {inline(line, `${b}-${i}`)}
              </span>
            ))}
          </p>
        ),
      )}
    </div>
  );
}
