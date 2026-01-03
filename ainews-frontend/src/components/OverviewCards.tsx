import type { OverviewOut } from "../api/types.ts";
import {  fmtWindow,fmtBeijing } from "../utils/time";


function Card(props: { title: string; value: string; sub?: string }) {
  return (
    <div className="rounded-xl border bg-white p-4">
      <div className="text-xs text-gray-500">{props.title}</div>
      <div className="mt-1 text-2xl font-semibold">{props.value}</div>
      {props.sub && <div className="mt-1 text-xs text-gray-500">{props.sub}</div>}
    </div>
  );
}

export function OverviewCards(props: { data: OverviewOut }) {
  const tw = props.data.time_window;

  return (
    <div className="grid gap-3 sm:grid-cols-3">
      <Card
        title="文章总数（当天范围内入库）"
        value={String(props.data.articles_total)}
        sub={`窗口：${fmtWindow(props.data.time_window?.start_local, props.data.time_window?.end_local)}`}
      />
      <Card
        title="来源数"
        value={String(props.data.sources_count)}
        sub="当天涉及的 source 去重计数"
      />
      <Card
        title="最后更新时间"
        value={fmtBeijing(props.data.last_updated)}
        sub="取当天范围内最新 fetched_at"
      />
    </div>
  );
}
