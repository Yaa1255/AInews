import { useMemo } from "react";

export function TopBar(props: {
  day: string;
  onDayChange: (day: string) => void;

  q: string;
  onQChange: (q: string) => void;

  source: string;
  onSourceChange: (s: string) => void;

  primaryTag: string;
  onClearPrimaryTag: () => void;
}) {
  const dayLabel = useMemo(() => props.day, [props.day]);

  return (
    <div className="flex flex-col gap-3 rounded-xl border bg-white p-4 sm:flex-row sm:items-center sm:justify-between">
      <div className="flex items-center gap-3">
        <div className="text-lg font-semibold">AI 资讯</div>
        <div className="text-xs text-gray-500">按天窗口：08:00～次日08:00</div>
      </div>

      <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
        <div className="flex items-center gap-2">
          <span className="text-sm text-gray-600">日期</span>
          <input
            type="date"
            value={dayLabel}
            onChange={(e) => props.onDayChange(e.target.value)}
            className="rounded-md border px-2 py-1 text-sm"
          />
        </div>

        <input
          value={props.q}
          onChange={(e) => props.onQChange(e.target.value)}
          placeholder="搜索标题/摘要…"
          className="w-full rounded-md border px-3 py-2 text-sm sm:w-56"
        />

        <input
          value={props.source}
          onChange={(e) => props.onSourceChange(e.target.value)}
          placeholder="来源（可选）"
          className="w-full rounded-md border px-3 py-2 text-sm sm:w-40"
        />

        {props.primaryTag && (
          <button
            className="rounded-md border bg-gray-50 px-3 py-2 text-sm hover:bg-gray-100"
            onClick={props.onClearPrimaryTag}
            title="清除主标签过滤"
          >
            已选主标签：{props.primaryTag} ×
          </button>
        )}
      </div>
    </div>
  );
}
