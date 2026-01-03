export type TimeWindowOut = {
  start_local: string;
  end_local: string;
  timezone: string;
  start_utc: string;
  end_utc: string;
};

export type OverviewOut = {
  day: string;
  time_window: TimeWindowOut;
  articles_total: number;
  sources_count: number;
  last_updated: string;
};

export type TagCount = {
  tag: string;
  count: number;
};

export type PrimaryTagsTopOut = {
  day: string;
  time_window: TimeWindowOut;
  items: TagCount[];
};

export type ArticleCardOut = {
  zh_title: string;
  zh_summary: string;
  primary_tags: string[];
  secondary_tags: string[];
  source: string;
  time: string;
  url: string;
};

export type ArticleListOut = {
  day: string;
  total: number;
  page: number;
  page_size: number;
  items: ArticleCardOut[];
};
