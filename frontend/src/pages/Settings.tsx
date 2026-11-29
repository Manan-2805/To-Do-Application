import {
  DATE_FORMATS,
  TIME_FORMATS,
  createDateTimeFormatter,
  timeZones,
} from "../utils/displayTime";
import type { DisplaySettings } from "../utils/displayTime";

interface SettingsProps {
  display: DisplaySettings;
  onChange: (settings: DisplaySettings) => void;
}

export default function Settings({ display, onChange }: SettingsProps) {
  return (
    <section className="glass-card card settings-panel" aria-labelledby="display-heading">
      <h1 id="display-heading">Settings</h1>
      <p>Choose how dates and times appear on this device and in exports.</p>
      <div className="settings-fields">
        <div className="form-group">
          <label className="form-label" htmlFor="time-zone">
            Time zone
          </label>
          <select
            id="time-zone"
            className="input-field"
            value={display.timeZone}
            onChange={(event) => onChange({ ...display, timeZone: event.target.value })}
          >
            {timeZones.map((zone) => (
              <option key={zone} value={zone}>
                {zone.replaceAll("_", " ")}
              </option>
            ))}
          </select>
        </div>
        <div className="form-group">
          <label className="form-label" htmlFor="date-format">
            Date format
          </label>
          <select
            id="date-format"
            className="input-field"
            value={display.dateFormat}
            onChange={(event) =>
              onChange({
                ...display,
                dateFormat: event.target.value as DisplaySettings["dateFormat"],
              })
            }
          >
            {Object.entries(DATE_FORMATS).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </div>
        <div className="form-group">
          <label className="form-label" htmlFor="time-format">
            Time format
          </label>
          <select
            id="time-format"
            className="input-field"
            value={display.timeFormat}
            onChange={(event) =>
              onChange({
                ...display,
                timeFormat: event.target.value as DisplaySettings["timeFormat"],
              })
            }
          >
            {Object.entries(TIME_FORMATS).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </div>
      </div>
      <p className="settings-preview">
        <span>Preview</span>
        <output htmlFor="time-zone date-format time-format">
          {createDateTimeFormatter(display)(new Date())}
        </output>
      </p>
    </section>
  );
}
