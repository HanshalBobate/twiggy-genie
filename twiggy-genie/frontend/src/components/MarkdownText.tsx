"use client";

import React from "react";

function renderInline(text: string): React.ReactNode[] {
  // Tokenize links, **bold**, __bold__, ~~strike~~, `code`, *italic*, and _italic_
  // safely into React JSX elements (zero dangerouslySetInnerHTML).
  const nodes: React.ReactNode[] = [];
  const rx =
    /(\[[^\]]+\]\(https?:\/\/[^\s)]+\)|\*\*[^*\n]+\*\*|__[^_\n]+__|~~[^~\n]+~~|`[^`\n]+`|\*[^*\n]+\*|(?<!\w)_[^_\n]+_(?!\w))/g;
  let lastIdx = 0;
  let match: RegExpExecArray | null;
  let key = 0;

  while ((match = rx.exec(text)) !== null) {
    if (match.index > lastIdx) {
      nodes.push(text.slice(lastIdx, match.index));
    }
    const token = match[0];

    if (token.startsWith("[")) {
      const linkMatch = /^\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)$/.exec(token);
      if (linkMatch) {
        nodes.push(
          <a
            key={key++}
            href={linkMatch[2]}
            target="_blank"
            rel="noopener noreferrer"
            className="text-orange-300 underline underline-offset-2 hover:text-orange-200"
          >
            {renderInline(linkMatch[1])}
          </a>
        );
      } else {
        nodes.push(token);
      }
    } else if (
      (token.startsWith("**") && token.endsWith("**")) ||
      (token.startsWith("__") && token.endsWith("__"))
    ) {
      nodes.push(
        <strong key={key++} className="font-semibold text-white">
          {renderInline(token.slice(2, -2))}
        </strong>
      );
    } else if (token.startsWith("~~") && token.endsWith("~~")) {
      nodes.push(
        <span key={key++} className="line-through text-zinc-400">
          {renderInline(token.slice(2, -2))}
        </span>
      );
    } else if (token.startsWith("`") && token.endsWith("`")) {
      nodes.push(
        <code
          key={key++}
          className="px-1.5 py-0.5 rounded bg-white/10 text-orange-200 font-mono text-[0.85em]"
        >
          {token.slice(1, -1)}
        </code>
      );
    } else if (
      (token.startsWith("*") && token.endsWith("*")) ||
      (token.startsWith("_") && token.endsWith("_"))
    ) {
      nodes.push(
        <em key={key++} className="italic text-zinc-200">
          {renderInline(token.slice(1, -1))}
        </em>
      );
    } else {
      nodes.push(token);
    }

    lastIdx = rx.lastIndex;
  }

  if (lastIdx < text.length) {
    nodes.push(text.slice(lastIdx));
  }
  return nodes;
}

function splitTableRow(row: string): string[] {
  return row
    .trim()
    .replace(/^\|/, "")
    .replace(/\|$/, "")
    .split("|")
    .map((c) => c.trim());
}

function isTableDivider(row: string): boolean {
  const trimmed = row.trim();
  if (!trimmed.includes("-")) return false;
  return /^\|?(\s*:?-{2,}:?\s*\|)+\s*:?-{2,}:?\s*\|?$/.test(trimmed);
}

export function MarkdownText({ content }: { content: string }) {
  const lines = content.replace(/\r\n/g, "\n").split("\n");
  const blocks: React.ReactNode[] = [];
  let listItems: string[] = [];
  let listOrdered = false;
  let codeLines: string[] | null = null;
  let key = 0;

  function flushList() {
    if (!listItems.length) return;
    if (listOrdered) {
      blocks.push(
        <ol key={key++} className="list-decimal list-inside space-y-1 my-1.5 text-zinc-100">
          {listItems.map((item, idx) => (
            <li key={idx}>{renderInline(item)}</li>
          ))}
        </ol>
      );
    } else {
      blocks.push(
        <ul key={key++} className="list-disc list-inside space-y-1 my-1.5 text-zinc-100">
          {listItems.map((item, idx) => (
            <li key={idx}>{renderInline(item)}</li>
          ))}
        </ul>
      );
    }
    listItems = [];
  }

  for (let i = 0; i < lines.length; i += 1) {
    const rawLine = lines[i];
    const line = rawLine.trimEnd();

    // Fenced code blocks
    if (line.trim().startsWith("```")) {
      flushList();
      if (codeLines !== null) {
        blocks.push(
          <pre
            key={key++}
            className="my-2 p-3 rounded-xl bg-black/35 border border-white/10 text-xs font-mono text-orange-100 overflow-x-auto"
          >
            {codeLines.join("\n")}
          </pre>
        );
        codeLines = null;
      } else {
        codeLines = [];
      }
      continue;
    }
    if (codeLines !== null) {
      codeLines.push(rawLine);
      continue;
    }

    // Markdown tables
    if (
      line.includes("|") &&
      i + 1 < lines.length &&
      isTableDivider(lines[i + 1])
    ) {
      flushList();
      const header = splitTableRow(line);
      const bodyRows: string[][] = [];
      let j = i + 2;
      while (j < lines.length && lines[j].includes("|") && lines[j].trim() !== "") {
        bodyRows.push(splitTableRow(lines[j]));
        j += 1;
      }
      blocks.push(
        <div key={key++} className="my-2 overflow-x-auto rounded-xl border border-white/10 bg-night/50">
          <table className="w-full text-left text-xs border-collapse">
            <thead className="bg-white/5 text-orange-200">
              <tr>
                {header.map((cell, cIdx) => (
                  <th key={cIdx} className="px-3 py-2 font-semibold border-b border-white/10">
                    {renderInline(cell)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {bodyRows.map((row, rIdx) => (
                <tr key={rIdx} className="border-b border-white/5 last:border-b-0">
                  {row.map((cell, cIdx) => (
                    <td key={cIdx} className="px-3 py-2 text-zinc-200">
                      {renderInline(cell)}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      );
      i = j - 1;
      continue;
    }

    const ulMatch = /^\s*[-*•]\s+(.+)$/.exec(line);
    const olMatch = /^\s*\d+[.)]\s+(.+)$/.exec(line);
    const hMatch = /^\s*(#{1,4})\s+(.+)$/.exec(line);
    const quoteMatch = /^\s*>\s?(.*)$/.exec(line);
    const hrMatch = /^\s*([-*_]){3,}\s*$/.test(line);

    if (ulMatch) {
      if (listOrdered && listItems.length) flushList();
      listOrdered = false;
      listItems.push(ulMatch[1]);
      continue;
    }
    if (olMatch) {
      if (!listOrdered && listItems.length) flushList();
      listOrdered = true;
      listItems.push(olMatch[1]);
      continue;
    }

    flushList();

    if (!line.trim()) {
      blocks.push(<div key={key++} className="h-1.5" />);
      continue;
    }
    if (hrMatch) {
      blocks.push(<hr key={key++} className="my-2 border-white/10" />);
      continue;
    }
    if (quoteMatch) {
      blocks.push(
        <blockquote
          key={key++}
          className="border-l-2 border-orange-400/60 pl-3 py-0.5 text-zinc-300 italic"
        >
          {renderInline(quoteMatch[1])}
        </blockquote>
      );
      continue;
    }
    if (hMatch) {
      blocks.push(
        <p key={key++} className="font-semibold text-white mt-2 mb-0.5">
          {renderInline(hMatch[2])}
        </p>
      );
      continue;
    }
    blocks.push(
      <p key={key++} className="leading-relaxed">
        {renderInline(line)}
      </p>
    );
  }
  flushList();

  if (codeLines !== null && codeLines.length) {
    blocks.push(
      <pre
        key={key++}
        className="my-2 p-3 rounded-xl bg-black/35 border border-white/10 text-xs font-mono text-orange-100 overflow-x-auto"
      >
        {codeLines.join("\n")}
      </pre>
    );
  }

  return <div className="space-y-1">{blocks}</div>;
}
