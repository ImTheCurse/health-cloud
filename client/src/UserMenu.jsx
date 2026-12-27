import Avatar from "@mui/material/Avatar";
import Badge from "@mui/material/Badge";
import Button from "@mui/material/Button";
import ButtonBase from "@mui/material/ButtonBase";
import Popover from "@mui/material/Popover";
import ToggleButton from "@mui/material/ToggleButton";
import ToggleButtonGroup from "@mui/material/ToggleButtonGroup";
import { useState } from "react";

import { avatarUrl } from "./api.js";
import BackfillButton from "./BackfillButton.jsx";
import { setThemeChoice, THEME_CHOICES, useThemeChoice } from "./themeMode.js";

// Days left at which the avatar starts to say so.
const EXPIRING_DAYS = 2;

const THEME_LABELS = { light: "Light", dark: "Dark", system: "System" };
const SEX_LABELS = { female: "Female", male: "Male", unspecified: "Sex not given" };

/** Up to two initials, from the name or else the email. */
function initials(account) {
  const words = (account.display_name ?? "").split(/\s+/).filter(Boolean);
  const letters = words.length > 1 ? [words[0], words.at(-1)].map((word) => [...word][0]).join("") : [...(words[0] ?? account.email ?? "?")][0];
  return letters.toUpperCase();
}

/**
 * The signed-in user's picture, which opens everything about their account:
 * who they are, the Google connection, their details, the theme and signing out.
 *
 * `profile` is undefined where it could not be read, which leaves its row out.
 */
export default function UserMenu({ account, profile, onConnect, onProfile, onSignOut }) {
  const [anchor, setAnchor] = useState(null);
  const theme = useThemeChoice();
  const close = () => setAnchor(null);

  const stopped = account.needs_reconsent;
  const expiring = stopped || account.days_until_reconsent < EXPIRING_DAYS;
  const name = account.display_name ?? account.email ?? account.health_user_id;
  const picture = (size) => (
    <Avatar src={avatarUrl(account)} alt="" sx={{ width: size, height: size, fontSize: size * 0.42 }}>
      {initials(account)}
    </Avatar>
  );

  return (
    <div className="account">
      {stopped && (
        <>
          <span className="expiring">Recording stopped</span>
          <Button variant="outlined" size="small" onClick={onConnect}>
            Reconnect
          </Button>
        </>
      )}
      <ButtonBase
        className="avatar-button"
        aria-label={expiring && !stopped ? "Account, connection expires soon" : "Account"}
        aria-haspopup="dialog"
        aria-expanded={Boolean(anchor)}
        onClick={(event) => setAnchor(event.currentTarget)}
      >
        <Badge variant="dot" overlap="circular" color="warning" invisible={!expiring}>
          {picture(36)}
        </Badge>
      </ButtonBase>

      {/* Kept mounted, so closing it does not stop a backfill being followed. */}
      <Popover
        open={Boolean(anchor)}
        anchorEl={anchor}
        onClose={close}
        keepMounted
        anchorOrigin={{ vertical: "bottom", horizontal: "right" }}
        transformOrigin={{ vertical: "top", horizontal: "right" }}
        slotProps={{ paper: { className: "user-menu", role: "dialog", "aria-label": "Account" } }}
      >
        <header className="user-menu-head">
          {picture(52)}
          <div>
            <b>{name}</b>
            {account.email && account.email !== name && <span>{account.email}</span>}
          </div>
        </header>

        <dl className="user-menu-facts">
          <Fact
            label="Google connection"
            value={
              <span className={expiring ? "expiring" : undefined}>
                {stopped ? "Expired, recording stopped" : `Expires in ${Math.max(account.days_until_reconsent, 0).toFixed(1)} days`}
              </span>
            }
            detail={`${healthScopeCount(account)} read-only permissions`}
            action={
              <Button variant="outlined" size="small" onClick={onConnect}>
                {stopped ? "Reconnect" : "Renew"}
              </Button>
            }
          />
          {profile !== undefined && (
            <Fact
              label="Your details"
              value={profile ? `Born ${profile.birth_year}` : "Not given"}
              detail={profile ? SEX_LABELS[profile.sex] : "Used for normal ranges"}
              action={
                <Button
                  variant="outlined"
                  size="small"
                  onClick={() => {
                    close();
                    onProfile();
                  }}
                >
                  {profile ? "Change" : "Add"}
                </Button>
              }
            />
          )}
          {!stopped && (
            <Fact label="Data" value="Fetched every hour" action={<BackfillButton />} />
          )}
        </dl>

        <div className="user-menu-theme">
          <span id="theme-label">Theme</span>
          <ToggleButtonGroup
            exclusive
            fullWidth
            size="small"
            value={theme}
            onChange={(_, next) => next && setThemeChoice(next)}
            aria-labelledby="theme-label"
          >
            {THEME_CHOICES.map((choice) => (
              <ToggleButton key={choice} value={choice}>
                {THEME_LABELS[choice]}
              </ToggleButton>
            ))}
          </ToggleButtonGroup>
        </div>

        <Button variant="outlined" fullWidth onClick={onSignOut}>
          Sign out
        </Button>
      </Popover>
    </div>
  );
}

function Fact({ label, value, detail, action }) {
  return (
    <div>
      <dt>{label}</dt>
      <dd>
        <b>{value}</b>
        {detail && <span>{detail}</span>}
      </dd>
      {action}
    </div>
  );
}

// Google grants openid, email and profile alongside the health scopes, so the
// raw list is longer than the data access actually granted.
function healthScopeCount(account) {
  return account.granted_scopes.filter((scope) => scope.includes("googlehealth")).length;
}
