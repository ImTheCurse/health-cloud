import { ThemeProvider } from "@mui/material/styles";
import { AdapterDayjs } from "@mui/x-date-pickers/AdapterDayjs";
import { LocalizationProvider } from "@mui/x-date-pickers/LocalizationProvider";

import App from "./App.jsx";
import { darkTheme, lightTheme } from "./dashboard/muiTheme.js";
import { useDarkMode } from "./themeMode.js";

/** The app in the light or the dark theme. */
export default function Root() {
  return (
    <ThemeProvider theme={useDarkMode() ? darkTheme : lightTheme}>
      <LocalizationProvider dateAdapter={AdapterDayjs}>
        <App />
      </LocalizationProvider>
    </ThemeProvider>
  );
}
