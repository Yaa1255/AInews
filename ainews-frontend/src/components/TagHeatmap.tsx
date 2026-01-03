import type { TagCount } from "../api/types.ts";

function clamp01(x: number) {
  return Math.max(0, Math.min(1, x));
}

function heatColor(alpha: number) {
  // 用透明度做“热度”，颜色固定蓝灰系（不依赖 Tailwind 色板也行）
  const a = clamp01(alpha);
  return `rgba(37, 99, 235, ${0.12 + 0.55 * a})`; // blue-ish
}

export function TagHeatmap(props: {
  items: TagCount[];
  maxItems?: number;
  onSelectTag: (tag: string) => void;
}) {
  const maxItems = props.maxItems ?? 30;
  const items = props.items.slice(0, maxItems);
  const max = items.reduce((m, x) => Math.max(m, x.count), 1);

  return (
    <div className="rounded-xl border bg-white p-4">
      <div className="flex items-center justify-between">
        <div className="text-sm font-semibold">主标签 Top（热力图）</div>
        <div className="text-xs text-gray-500">点击标签筛选列表</div>
      </div>

      <div className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-5">
        {items.map((x) => {
          const a = x.count / max;
          return (
            <button
              key={x.tag}
              className="flex items-center justify-between rounded-lg border px-3 py-2 text-left text-sm hover:opacity-90"
              style={{ background: heatColor(a) }}
              onClick={() => props.onSelectTag(x.tag)}
              title={`count=${x.count}`}
            >
              <span className="truncate font-medium text-gray-900">{x.tag}</span>
              <span className="ml-2 text-xs text-gray-800">{x.count}</span>
            </button>
          );
        })}
      </div>
    </div>
  );
}
