import { useEffect, useMemo, useState } from "react";
import { api } from "../api/client.ts";
import type { OverviewOut, PrimaryTagsTopOut, ArticleListOut } from "../api/types.ts";
import { todayStr } from "../utils/day.ts";
import { TopBar } from "../components/TopBar.tsx";
import { OverviewCards } from "../components/OverviewCards.tsx";
import { TagHeatmap } from "../components/TagHeatmap.tsx";
import { ArticleList } from "../components/ArticleList";
import { Loading } from "../components/Loading.tsx";
import { ErrorState } from "../components/ErrorState.tsx";
import { fmtWindowRange } from "../utils/time";

async function promiseAllTuple<T extends readonly unknown[]>(
  values: T
): Promise<{ [K in keyof T]: Awaited<T[K]> }> {
  // 兼容没有 Promise.all 元组重载的 TS/lib
  return Promise.all(values as unknown as any) as any;
}


type LoadState<T> =
  | { status: "idle" | "loading" }
  | { status: "ok"; data: T }
  | { status: "error"; error: string };

export default function DashboardPage() {
  const [day, setDay] = useState<string>(todayStr());

  const [q, setQ] = useState("");
  const [source, setSource] = useState("");
  const [primaryTag, setPrimaryTag] = useState("");

  const [page, setPage] = useState(1);
  const pageSize = 20;

  const [overview, setOverview] = useState<LoadState<OverviewOut>>({ status: "idle" });
  const [tags, setTags] = useState<LoadState<PrimaryTagsTopOut>>({ status: "idle" });
  const [articles, setArticles] = useState<LoadState<ArticleListOut>>({ status: "idle" });

  const queryKey = useMemo(() => {
    return JSON.stringify({ day, q, source, primaryTag, page, pageSize });
  }, [day, q, source, primaryTag, page, pageSize]);

  useEffect(() => {
    setPage(1);
  }, [day, q, source, primaryTag]);

  async function loadAll() {
    try {
      setOverview({ status: "loading" });
      setTags({ status: "loading" });
      setArticles({ status: "loading" });

      const [ov, tg, art] = await promiseAllTuple([
        api.overview(day),
        api.primaryTags(day),
        api.articles({
          day,
          page,
          page_size: pageSize,
          q: q.trim() || undefined,
          source: source.trim() || undefined,
          primary_tag: primaryTag.trim() || undefined,
        }),
      ] as const);


      setOverview({ status: "ok", data: ov });
      setTags({ status: "ok", data: tg });
      setArticles({ status: "ok", data: art });
    } catch (e: any) {
      const msg = e?.message ? String(e.message) : "未知错误";
      setOverview({ status: "error", error: msg });
      setTags({ status: "error", error: msg });
      setArticles({ status: "error", error: msg });
    }
  }

  useEffect(() => {
    loadAll();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [queryKey]);

  const windowText =
  overview.status === "ok"
    ? fmtWindowRange(overview.data.time_window?.start_local, overview.data.time_window?.end_local)
    : "";


  return (
    <div className="min-h-screen bg-gray-100">
      <div className="mx-auto max-w-6xl space-y-4 p-4">
        <TopBar
          day={day}
          onDayChange={(d) => setDay(d)}
          q={q}
          onQChange={setQ}
          source={source}
          onSourceChange={setSource}
          primaryTag={primaryTag}
          onClearPrimaryTag={() => setPrimaryTag("")}
          onRefresh={loadAll}
          windowText={windowText}
        />

        {overview.status === "loading" && <Loading />}
        {overview.status === "error" && <ErrorState error={overview.error} onRetry={loadAll} />}
        {overview.status === "ok" && <OverviewCards data={overview.data} />}

        {tags.status === "loading" && <Loading />}
        {tags.status === "error" && <ErrorState error={tags.error} onRetry={loadAll} />}
        {tags.status === "ok" && (
          <TagHeatmap
            items={tags.data.items}
            onSelectTag={(t) => {
              setPrimaryTag(t);
              setTimeout(() => {
                document.getElementById("article-list")?.scrollIntoView({ behavior: "smooth" });
              }, 50);
            }}
          />
        )}

        <div id="article-list" />

        {articles.status === "loading" && <Loading />}
        {articles.status === "error" && <ErrorState error={articles.error} onRetry={loadAll} />}
        {articles.status === "ok" && <ArticleList data={articles.data} onPageChange={(p) => setPage(p)} />}
      </div>
    </div>
  );
}
