import type { OverviewOut, PrimaryTagsTopOut, ArticleListOut } from "./types.ts";

const API_BASE = import.meta.env.VITE_API_BASE as string;

async function httpGet<T>(path: string, params?: Record<string, string | number | undefined>) {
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
};
