export const DATE_FORMATS = {
  iso: "YYYY-MM-DD",
  dmy: "DD/MM/YYYY",
  mdy: "MM/DD/YYYY",
  dot: "DD.MM.YYYY",
  short: "DD MMM YYYY",
  long: "MMMM DD, YYYY",
} as const;

export const TIME_FORMATS = {
  "24h": "24-hour (14:30)",
  "24h-seconds": "24-hour with seconds (14:30:00)",
  "12h": "12-hour (02:30 PM)",
  "12h-seconds": "12-hour with seconds (02:30:00 PM)",
} as const;

export interface DisplaySettings {
  timeZone: string;
  dateFormat: keyof typeof DATE_FORMATS;
  timeFormat: keyof typeof TIME_FORMATS;
}

const storageKey = "todosphere:display-settings:v1";
export const deviceTimeZone = Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";
export const timeZones = [
  ...new Set(["UTC", deviceTimeZone, ...(Intl.supportedValuesOf?.("timeZone") ?? [])]),
].sort();
const months = [
  "January",
  "February",
  "March",
  "April",
  "May",
  "June",
  "July",
  "August",
  "September",
  "October",
  "November",
  "December",
];

export function loadDisplaySettings(): DisplaySettings {
  const defaults: DisplaySettings = {
    timeZone: deviceTimeZone,
    dateFormat: "iso",
    timeFormat: "24h",
  };
  try {
    const stored = JSON.parse(
      localStorage.getItem(storageKey) ?? "null"
    ) as Partial<DisplaySettings> | null;
    return {
      timeZone:
        stored?.timeZone && timeZones.includes(stored.timeZone)
          ? stored.timeZone
          : defaults.timeZone,
      dateFormat:
        stored?.dateFormat && Object.hasOwn(DATE_FORMATS, stored.dateFormat)
          ? stored.dateFormat
          : defaults.dateFormat,
      timeFormat:
        stored?.timeFormat && Object.hasOwn(TIME_FORMATS, stored.timeFormat)
          ? stored.timeFormat
          : defaults.timeFormat,
    };
  } catch {
    return defaults;
  }
}

export function saveDisplaySettings(settings: DisplaySettings) {
  try {
    localStorage.setItem(storageKey, JSON.stringify(settings));
  } catch {
    // The settings still apply for this session when browser storage is unavailable.
  }
}

export function createDateTimeFormatter({ timeZone, dateFormat, timeFormat }: DisplaySettings) {
  const formatter = new Intl.DateTimeFormat("en-US", {
    timeZone,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    second: timeFormat.endsWith("-seconds") ? "2-digit" : undefined,
    hourCycle: timeFormat.startsWith("12h") ? "h12" : "h23",
  });
  return (value: string | Date | null | undefined) => {
    if (!value) return "—";
    const instant = new Date(value);
    if (Number.isNaN(instant.getTime())) return "—";
    const { year, month, day, hour, minute, second, dayPeriod } = Object.fromEntries(
      formatter.formatToParts(instant).map(({ type, value }) => [type, value])
    );
    const monthName = months[Number(month) - 1];
    const dates = {
      iso: `${year}-${month}-${day}`,
      dmy: `${day}/${month}/${year}`,
      mdy: `${month}/${day}/${year}`,
      dot: `${day}.${month}.${year}`,
      short: `${day} ${monthName.slice(0, 3)} ${year}`,
      long: `${monthName} ${day}, ${year}`,
    };
    return `${dates[dateFormat]} ${hour}:${minute}${second ? `:${second}` : ""}${dayPeriod ? ` ${dayPeriod}` : ""}`;
  };
}

export function toLocalDateTimeInput(instant: Date): string {
  return new Date(instant.getTime() - instant.getTimezoneOffset() * 60_000)
    .toISOString()
    .slice(0, 16);
}

export function minimumDeadline(now: number): string {
  return toLocalDateTimeInput(new Date((Math.floor(now / 60_000) + 1) * 60_000));
}
