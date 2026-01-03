import type { ArticleCardOut } from "../api/types.ts";
import { fmtArticleTime } from "../utils/time";

function Badge(props: { text: string }) {
  return (
    <span className="inline-flex items-center rounded-full bg-blue-600 px-2 py-0.5 text-xs text-white">
      {props.text}
    </span>
  );
}

function Chip(props: { text: string }) {
  return (
    <span className="inline-flex items-center rounded-full border bg-gray-50 px-2 py-0.5 text-xs text-gray-700">
      {props.text}
    </span>
  );
}

export function ArticleCard(props: { item: ArticleCardOut }) {
  const a = props.item;
  const primary = (a.primary_tags || []).slice(0, 2);
  const secondary = (a.secondary_tags || []).slice(0, 8);

  return (
    <a
      href={a.url}
      target="_blank"
      rel="noreferrer"
      className="block rounded-xl border bg-white p-4 hover:bg-gray-50"
    >
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <div className="truncate text-base font-semibold text-gray-900">
            {a.zh_title || "（无标题）"}
          </div>
          <div className="mt-1 line-clamp-3 text-sm text-gray-700">
            {a.zh_summary || "（无摘要）"}
          </div>
        </div>
        <div className="shrink-0 text-right text-xs text-gray-500">
          <div>{a.source}</div>
          <div className="mt-1">{fmtArticleTime(a)}</div>
        </div>
      </div>

      <div className="mt-3 flex flex-wrap gap-2">
        {primary.map((t) => (
          <Badge key={`p-${t}`} text={t} />
        ))}
        {secondary.map((t) => (
          <Chip key={`s-${t}`} text={t} />
        ))}
      </div>
    </a>
  );
}
