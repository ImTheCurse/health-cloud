import { createTheme } from "@mui/material/styles";

// MUI calculates with its palette, so it needs plain colours. They are those of
// the same names in colors.css.
const LIGHT = { ink: "#0f1c23", inkSoft: "#566871", rule: "#c4cfd4", paper: "#e7ecee", card: "#f4f7f8", signal: "#b4690e" };
const DARK = { ink: "#e6edf0", inkSoft: "#9fb0b8", rule: "#30424c", paper: "#0f181d", card: "#17232a", signal: "#e09a45" };

const INK = "var(--ink)";
const INK_SOFT = "var(--ink-soft)";
const RULE = "var(--rule)";
const PAPER = "var(--paper)";
const SIGNAL = "var(--signal)";
const SANS = '"IBM Plex Sans", system-ui, sans-serif';

/**
 * MUI restyled to the page: paper and ink, IBM Plex, square corners, hairline
 * rules instead of shadows, the amber signal colour for focus and selection.
 */
const themeFor = (mode, colors) => createTheme({
  palette: {
    mode,
    primary: { main: colors.ink, contrastText: colors.paper },
    secondary: { main: colors.signal },
    text: { primary: colors.ink, secondary: colors.inkSoft },
    background: { default: colors.paper, paper: colors.card },
    divider: colors.rule,
  },
  shape: { borderRadius: 2 },
  typography: {
    fontFamily: SANS,
    button: { textTransform: "none", fontWeight: 500, letterSpacing: 0 },
  },
  components: {
    MuiButtonBase: { defaultProps: { disableRipple: true } },
    MuiButton: {
      styleOverrides: {
        root: { borderRadius: 0, boxShadow: "none", "&:hover": { boxShadow: "none" } },
        text: { padding: "2px 6px", minWidth: 0 },
      },
    },
    MuiTabs: {
      styleOverrides: {
        root: { minHeight: 40, borderBottom: `1px solid ${RULE}` },
        indicator: { backgroundColor: SIGNAL, height: 2 },
      },
    },
    MuiTab: {
      styleOverrides: {
        root: {
          minHeight: 40,
          padding: "8px 12px",
          fontSize: "0.9375rem",
          color: INK_SOFT,
          "&.Mui-selected": { color: INK },
          "&:hover": { color: INK },
          "&.Mui-focusVisible": { outline: `2px solid ${SIGNAL}`, outlineOffset: -2 },
        },
      },
    },
    MuiToggleButtonGroup: {
      styleOverrides: { root: { borderRadius: 0 } },
    },
    MuiToggleButton: {
      styleOverrides: {
        root: {
          borderRadius: 0,
          borderColor: RULE,
          color: INK_SOFT,
          padding: "4px 12px",
          fontSize: "0.875rem",
          lineHeight: 1.5,
          "&:hover": { color: INK, backgroundColor: "transparent" },
          "&.Mui-selected, &.Mui-selected:hover": { color: PAPER, backgroundColor: INK },
          "&.Mui-focusVisible": { outline: `2px solid ${SIGNAL}`, outlineOffset: 1 },
        },
      },
    },
    MuiIconButton: {
      styleOverrides: {
        root: {
          borderRadius: 0,
          color: INK,
          border: `1px solid ${RULE}`,
          padding: 5,
          "&:hover": { borderColor: INK, backgroundColor: "transparent" },
          "&.Mui-focusVisible": { outline: `2px solid ${SIGNAL}`, outlineOffset: 1 },
        },
      },
    },
    MuiOutlinedInput: {
      styleOverrides: {
        root: {
          borderRadius: 0,
          fontSize: "0.875rem",
          "& .MuiOutlinedInput-notchedOutline": { borderColor: RULE },
          "&:hover .MuiOutlinedInput-notchedOutline": { borderColor: INK },
          "&.Mui-focused .MuiOutlinedInput-notchedOutline": { borderColor: SIGNAL, borderWidth: 1 },
        },
      },
    },
    MuiPaper: {
      styleOverrides: { root: { backgroundImage: "none" } },
    },
    MuiListItemButton: {
      styleOverrides: {
        root: {
          "&.Mui-selected, &.Mui-selected:hover": { backgroundColor: "var(--hover)", boxShadow: `inset 3px 0 ${SIGNAL}` },
          "&.Mui-focusVisible": { outline: `2px solid ${SIGNAL}`, outlineOffset: -2 },
        },
      },
    },
    MuiListItemIcon: {
      styleOverrides: { root: { minWidth: 36, color: INK_SOFT } },
    },
    MuiAvatar: {
      styleOverrides: { colorDefault: { backgroundColor: INK, color: PAPER, fontWeight: 600 } },
    },
    MuiBadge: {
      styleOverrides: { colorWarning: { backgroundColor: "var(--personal-watch)", boxShadow: `0 0 0 2px ${PAPER}` } },
    },
    MuiDialog: {
      styleOverrides: {
        paper: { borderRadius: 0, border: `1px solid ${RULE}`, boxShadow: "0 12px 40px var(--shadow)" },
      },
    },
    MuiDialogTitle: {
      styleOverrides: {
        root: { fontFamily: "Newsreader, Georgia, serif", fontWeight: 400, fontSize: "1.75rem", paddingBottom: 4 },
      },
    },
    MuiTooltip: {
      styleOverrides: {
        tooltip: {
          backgroundColor: "var(--plate)",
          color: INK,
          fontSize: "0.8125rem",
          borderRadius: 2,
          boxShadow: "0 2px 10px var(--shadow)",
          padding: "7px 10px",
        },
        arrow: { color: "var(--plate)" },
      },
    },
    MuiPickersDay: {
      styleOverrides: {
        root: {
          "&.Mui-selected, &.Mui-selected:hover, &.Mui-selected:focus": { backgroundColor: INK },
        },
      },
    },
    MuiPopover: {
      styleOverrides: { paper: { borderRadius: 0, border: `1px solid ${RULE}` } },
    },
  },
});

export const lightTheme = themeFor("light", LIGHT);
export const darkTheme = themeFor("dark", DARK);
