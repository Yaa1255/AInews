import type { OverviewOut, PrimaryTagsTopOut, ArticleListOut } from "./types.ts";

const API_BASE = import.meta.env.VITE_API_BASE as string;

async function httpGet<T>(
  path: string,
  params?: Record<string, string | number | undefined>
) {
  const url = new URL(API_BASE + path);
  if (params) {
    Object.entries(params).forEach(([k, v]) => {
      if (v === undefined || v === null || v === "") return;
      url.searchParams.set(k, String(v));
    });
  }

  const res = await fetch(url.toString(), { method: "GET" });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`GET ${path} 失败：${res.status} ${text}`);
  }
  return (await res.json()) as T;
}

async function httpPost<T>(path: string, body?: unknown) {
  const url = new URL(API_BASE + path);

  const init: RequestInit = {
    method: "POST",
    headers: { "Content-Type": "application/json" },
  };

  if (body !== undefined) {
    init.body = JSON.stringify(body);
  }

  const res = await fetch(url.toString(), init);

  if (!res.ok) {
    const text = await res.text();
    throw new Error(`POST ${path} 失败：${res.status} ${text}`);
  }

  return (await res.json()) as T;
}


export const api = {
  health: () => httpGet<{ status: string }>("/health"),

  overview: (day: string) => httpGet<OverviewOut>("/dashboard/overview", { day }),

  primaryTags: (day: string) => httpGet<PrimaryTagsTopOut>("/dashboard/tags/primary", { day }),

  articles: (args: {
    day: string;
    page: number;
    page_size: number;
    primary_tag?: string;
    source?: string;
    q?: string;
  }) => httpGet<ArticleListOut>("/articles", args),

  // ✅ 新增：触发后端跑一次 pipeline 并入库（北京时间窗口由后端决定）
  pipelineRun: (args: { day?: string; max_articles_per_source?: number }) =>
    httpPost<{
      run_id: string;
      run_time_utc: string;
      time_window: {
        start_local: string;
        end_local: string;
        timezone: string;
        start_utc: string;
        end_utc: string;
      };
      stats: {
        articles_in: number;
        articles_out: number;
        filtered_by_keywords: number;
        filtered_by_llm: number;
        failed_sources: unknown[];
        upserted: number;
      };
      status: string;
    }>("/pipeline/run", args),
};
