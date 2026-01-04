import dayjs from "dayjs";
import utc from "dayjs/plugin/utc";
import timezone from "dayjs/plugin/timezone";

dayjs.extend(utc);
dayjs.extend(timezone);

const BJ_TZ = "Asia/Shanghai";

/** ISO -> 北京时间 "YYYY-MM-DD HH:mm:ss" */
export function fmtBeijing(iso?: string | null): string {
  if (!iso) return "-";
  // 兼容 start_local(+08:00) / fetched_at(Z) / run_time_utc(Z)
  return dayjs(iso).tz(BJ_TZ).format("YYYY-MM-DD HH:mm:ss");
}

/** ISO -> 北京时间 "YYYY-MM-DD HH:mm"（更简洁） */
export function fmtBeijingMinute(iso?: string | null): string {
  if (!iso) return "-";
  return dayjs(iso).tz(BJ_TZ).format("YYYY-MM-DD HH:mm");
}

/** 窗口展示：只显示日期+时间，不要 T/Z/秒 */
export function fmtWindow(startIso?: string | null, endIso?: string | null): string {
  if (!startIso || !endIso) return "-";
  const s = dayjs(startIso).tz(BJ_TZ).format("YYYY-MM-DD HH:mm");
  const e = dayjs(endIso).tz(BJ_TZ).format("YYYY-MM-DD HH:mm");
  return `${s} ～ ${e}（北京时间）`;
}

export function fmtArticleTime(a: {
  time?: string | null;
}): string {
  const iso =  a.time;
  return fmtBeijingMinute(iso); // 卡片上建议到分钟即可
}

export function fmtWindowRange(startIso?: string | null, endIso?: string | null): string {
  if (!startIso || !endIso) return "-";
  const s = dayjs(startIso).tz(BJ_TZ).format("YYYY/MM/DD HH:mm");
  const e = dayjs(endIso).tz(BJ_TZ).format("YYYY/MM/DD HH:mm");
  return `${s} - ${e}`;
}