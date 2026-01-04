import { useMemo, useRef, useState } from "react";
import { api } from "../api/client";

export function TopBar(props: {
  day: string;
  onDayChange: (day: string) => void;

  q: string;
  onQChange: (q: string) => void;

  source: string;
  onSourceChange: (s: string) => void;

  primaryTag: string;
  onClearPrimaryTag: () => void;

  onRefresh: () => void;
  windowText: string;
}) {
  const dayLabel = useMemo(() => props.day, [props.day]);
  const dateRef = useRef<HTMLInputElement>(null);
  const [refreshing, setRefreshing] = useState(false);

  async function handleRefresh() {
    if (refreshing) return;
    setRefreshing(true);
    try {
      await api.pipelineRun({
        day: props.day,
        max_articles_per_source: 200,
      });

      props.onRefresh();
    } catch (e: any) {
      alert(e?.message || "刷新失败");
    } finally {
      setRefreshing(false);
    }
  }

  return (
    <div className="flex flex-col gap-3 rounded-xl border bg-white p-4 sm:flex-row sm:items-center sm:justify-between">
      <div className="flex items-center gap-3">
        <div className="text-lg font-semibold">AI 资讯</div>
        {/*<div className="text-xs text-gray-500">按天窗口：08:00～次日08:00（北京时间）</div>*/}
      </div>

      <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
        <div className="flex items-center gap-2">
          <span className="text-sm text-gray-600">日期</span>

          {/* 显示用：展示时间段 */}
          <input
            type="text"
            readOnly
            value={props.windowText ? props.windowText : props.day}
            onClick={() => {
              const el = dateRef.current;
              if (!el) return;
              // @ts-ignore
              if (typeof el.showPicker === "function") el.showPicker();
              else {
                el.focus();
                el.click();
              }
            }}
            className="cursor-pointer rounded-md border px-3 py-2 text-sm sm:w-72"
            title="点击选择日期"
          />

          {/* 真正的日期选择器：隐藏但可被 showPicker()/click 打开 */}
          <input
            ref={dateRef}
            type="date"
            value={dayLabel}
            onChange={(e) => props.onDayChange(e.target.value)}
            className="absolute h-0 w-0 opacity-0"
            aria-hidden="true"
            tabIndex={-1}
          />
        </div>

        <input
          value={props.q}
          onChange={(e) => props.onQChange(e.target.value)}
          placeholder="搜索标题/摘要…"
          className="w-full rounded-md border px-3 py-2 text-sm sm:w-56"
        />

        {/*<input*/}
        {/*  value={props.source}*/}
        {/*  onChange={(e) => props.onSourceChange(e.target.value)}*/}
        {/*  placeholder="来源（可选）"*/}
        {/*  className="w-full rounded-md border px-3 py-2 text-sm sm:w-40"*/}
        {/*/>*/}

        <button
          type="button"
          onClick={handleRefresh}
          disabled={refreshing}
          className="rounded-md border bg-white px-3 py-2 text-sm hover:bg-gray-50 disabled:opacity-50"
          title="触发后端采集入库，并刷新页面数据"
        >
          {refreshing ? "刷新中..." : "刷新"}
        </button>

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
