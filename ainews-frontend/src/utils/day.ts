import dayjs from "dayjs";
import utc from "dayjs/plugin/utc";
import timezone from "dayjs/plugin/timezone";

dayjs.extend(utc);
dayjs.extend(timezone);

export function todayStr(): string {
  return dayjs().tz("Asia/Shanghai").format("YYYY-MM-DD");
}
