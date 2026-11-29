import { useState } from "react";

import { Eye, EyeOff } from "lucide-react";

interface PasswordFieldProps {
  id: string;
  name?: string;
  label: string;
  autoComplete: "current-password" | "new-password";
}

export default function PasswordField({
  id,
  name = "password",
  label,
  autoComplete,
}: PasswordFieldProps) {
  const [visible, setVisible] = useState(false);
  return (
    <div className="form-group">
      <label className="form-label" htmlFor={id}>
        {label}
      </label>
      <div className="password-input">
        <input
          id={id}
          name={name}
          type={visible ? "text" : "password"}
          autoComplete={autoComplete}
          className="input-field"
          minLength={autoComplete === "new-password" ? 8 : undefined}
          maxLength={100}
          required
        />
        <button
          type="button"
          className="password-toggle"
          aria-controls={id}
          aria-label={visible ? `Hide ${label.toLowerCase()}` : `Show ${label.toLowerCase()}`}
          onClick={() => setVisible(!visible)}
        >
          {visible ? <EyeOff size={19} aria-hidden="true" /> : <Eye size={19} aria-hidden="true" />}
        </button>
      </div>
    </div>
  );
}
