import type { ArticleListOut } from "../api/types.ts";
import { ArticleCard } from "./ArticleCard.tsx";

export function ArticleList(props: {
  data: ArticleListOut;
  onPageChange: (p: number) => void;
}) {
  const { data } = props;
  const totalPages = Math.max(1, Math.ceil(data.total / data.page_size));

  return (
    <div className="rounded-xl border bg-white p-4">
      <div className="flex items-center justify-between">
        <div className="text-sm font-semibold">资讯列表</div>
        <div className="text-xs text-gray-500">
          共 {data.total} 条｜第 {data.page}/{totalPages} 页
        </div>
      </div>

      <div className="mt-3 space-y-3">
        {data.items.map((x) => (
          <ArticleCard key={x.url} item={x} />
        ))}
        {data.items.length === 0 && (
          <div className="py-10 text-center text-sm text-gray-500">暂无数据</div>
        )}
      </div>

      <div className="mt-4 flex items-center justify-center gap-2">
        <button
          className="rounded-md border px-3 py-1.5 text-sm disabled:opacity-40"
          disabled={data.page <= 1}
          onClick={() => props.onPageChange(data.page - 1)}
        >
          上一页
        </button>
        <button
          className="rounded-md border px-3 py-1.5 text-sm disabled:opacity-40"
          disabled={data.page >= totalPages}
          onClick={() => props.onPageChange(data.page + 1)}
        >
          下一页
        </button>
      </div>
    </div>
  );
}
