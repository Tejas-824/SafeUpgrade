"use client";
import ReactMarkdown, { type Components } from "react-markdown";
import remarkGfm from "remark-gfm";

interface Props {
  children: string;
  onCite?: (id: number) => void;
  validIds?: Set<number>;
}

export default function Markdown({ children, onCite, validIds }: Props) {
  const components: Components = {
    a({ href, children: kids }) {
      if (href?.startsWith("#cite-")) {
        const id = Number(href.slice(6));
        if (!onCite || (validIds && !validIds.has(id))) return <span className="text-muted">[{id}]</span>;
        return (
          <button
            type="button"
            onClick={() => onCite(id)}
            aria-label={`Open source ${id}`}
            className="mx-0.5 inline-flex h-5 min-w-5 items-center justify-center rounded border border-ink bg-mustard px-1 align-baseline font-mono text-[11px] font-bold transition hover:bg-tomato hover:text-white"
          >
            {id}
          </button>
        );
      }
      return (
        <a
          href={href}
          target="_blank"
          rel="noopener noreferrer"
          className="font-medium underline decoration-mustard decoration-2 underline-offset-2 hover:bg-mustard/40"
        >
          {kids}
        </a>
      );
    },
    h1: ({ children: k }) => <h3 className="mb-2 mt-6 font-display text-xl font-bold first:mt-0">{k}</h3>,
    h2: ({ children: k }) => <h3 className="mb-2 mt-6 font-display text-lg font-bold first:mt-0">{k}</h3>,
    h3: ({ children: k }) => <h4 className="mb-1 mt-4 font-display text-base font-bold">{k}</h4>,
    p: ({ children: k }) => <p className="my-3 leading-relaxed">{k}</p>,
    ul: ({ children: k }) => <ul className="my-3 list-disc space-y-3 pl-5 marker:text-tomato">{k}</ul>,
    ol: ({ children: k }) => <ol className="my-3 list-decimal space-y-3 pl-5 marker:font-bold">{k}</ol>,
    li: ({ children: k }) => <li className="pl-1 leading-relaxed [&>p]:my-0">{k}</li>,
    strong: ({ children: k }) => <strong className="font-semibold">{k}</strong>,
    blockquote: ({ children: k }) => <blockquote className="my-3 border-l-4 border-mustard pl-4 text-muted">{k}</blockquote>,
    code: ({ children: k }) => <code className="rounded bg-line/70 px-1 py-0.5 font-mono text-[0.85em]">{k}</code>,
    pre: ({ children: k }) => (
      <pre className="my-3 overflow-x-auto rounded-lg border-2 border-ink bg-paper p-3 font-mono text-sm [&_code]:bg-transparent [&_code]:p-0">
        {k}
      </pre>
    ),
    table: ({ children: k }) => (
      <div className="my-3 overflow-x-auto">
        <table className="w-full border-collapse text-left text-sm">{k}</table>
      </div>
    ),
    th: ({ children: k }) => <th className="border-b-2 border-ink px-2 py-1 font-semibold">{k}</th>,
    td: ({ children: k }) => <td className="border-b border-line px-2 py-1 align-top">{k}</td>,
  };

  return (
    <div className="text-[15px] text-ink">
      <ReactMarkdown remarkPlugins={[remarkGfm]} components={components}>
        {children}
      </ReactMarkdown>
    </div>
  );
}