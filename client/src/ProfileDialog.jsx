import Button from "@mui/material/Button";
import Dialog from "@mui/material/Dialog";
import DialogActions from "@mui/material/DialogActions";
import DialogContent from "@mui/material/DialogContent";
import DialogTitle from "@mui/material/DialogTitle";
import TextField from "@mui/material/TextField";
import ToggleButton from "@mui/material/ToggleButton";
import ToggleButtonGroup from "@mui/material/ToggleButtonGroup";
import { useState } from "react";

import { deleteProfile, saveProfile } from "./api.js";

const EARLIEST_YEAR = 1900;
const SEXES = [
  { value: "female", label: "Female" },
  { value: "male", label: "Male" },
  { value: "unspecified", label: "Prefer not to say" },
];

function validYear(text) {
  return /^\d{4}$/.test(text) && Number(text) >= EARLIEST_YEAR && Number(text) <= new Date().getFullYear();
}

/**
 * Asks for the birth year and sex the normal ranges depend on. Mount it to open
 * it. `onChange` gets the stored profile, or null once deleted.
 */
export default function ProfileDialog({ profile, onChange, onClose }) {
  const [year, setYear] = useState(profile ? String(profile.birth_year) : "");
  const [sex, setSex] = useState(profile?.sex ?? null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  const send = async (request, failure) => {
    setBusy(true);
    setError(null);
    try {
      const answer = await request();
      if (!answer) throw new Error("signed out");
      onChange(answer.profile);
      onClose();
    } catch {
      setError(failure);
      setBusy(false);
    }
  };

  const submit = (event) => {
    event.preventDefault();
    send(() => saveProfile({ birth_year: Number(year), sex }), "Your details were not saved. Try again.");
  };

  const wrongYear = year.length >= 4 && !validYear(year);

  return (
    <Dialog open onClose={busy ? undefined : onClose} maxWidth="xs" fullWidth>
      <form onSubmit={submit}>
        <DialogTitle>Your details</DialogTitle>
        <DialogContent className="profile">
          <p>
            Normal ranges for heart rate, HRV and sleep depend on age and sex. With yours, the
            dashboard can compare each day with the right people.
          </p>
          <TextField
            label="Birth year"
            value={year}
            onChange={(event) => setYear(event.target.value.trim())}
            error={wrongYear}
            helperText={wrongYear ? `A year from ${EARLIEST_YEAR} to now` : " "}
            slotProps={{ htmlInput: { inputMode: "numeric", maxLength: 4 } }}
            size="small"
            autoFocus
            fullWidth
          />
          <ToggleButtonGroup exclusive value={sex} onChange={(_, value) => value && setSex(value)} aria-label="Sex" fullWidth>
            {SEXES.map((option) => (
              <ToggleButton key={option.value} value={option.value}>
                {option.label}
              </ToggleButton>
            ))}
          </ToggleButtonGroup>
          <p className="aside">Stored on this server with your account, and sent nowhere else.</p>
          {error && <p className="alert" role="alert">{error}</p>}
        </DialogContent>
        <DialogActions sx={{ padding: "0 24px 20px" }}>
          {profile && (
            <Button
              onClick={() => send(deleteProfile, "Your details were not deleted. Try again.")}
              disabled={busy}
              sx={{ marginRight: "auto" }}
            >
              Delete
            </Button>
          )}
          <Button onClick={onClose} disabled={busy}>
            {profile ? "Cancel" : "Not now"}
          </Button>
          <Button type="submit" variant="contained" disabled={busy || !sex || !validYear(year)}>
            Save
          </Button>
        </DialogActions>
      </form>
    </Dialog>
  );
}
