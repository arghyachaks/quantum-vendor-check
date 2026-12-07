import { alpha, createTheme } from "@mui/material/styles";

/** Bright builder style in orange and grey (light only). Mirrors the CSS tokens in index.css. */
const t = {
  bg: "#f3f4f6", surface: "#ffffff", muted: "#f1f2f4", border: "#e4e6ea", borderStrong: "#cfd3d9",
  text: "#2b2f36", text2: "#5b616b", text3: "#8a9099",
  primary: "#f26a1b", primaryHover: "#db5a0f",
  success: "#1f8a4c", warning: "#a86400", error: "#d23c26",
};
const sans = '"DM Sans", "Segoe UI", Arial, sans-serif';

export function createAppTheme() {
  return createTheme({
    palette: {
      mode: "light",
      primary: { main: t.primary, contrastText: "#ffffff" },
      secondary: { main: t.text2 },
      background: { default: t.bg, paper: t.surface },
      text: { primary: t.text, secondary: t.text2, disabled: t.text3 },
      success: { main: t.success }, warning: { main: t.warning }, error: { main: t.error },
      divider: t.border,
      action: { hover: alpha(t.text, 0.04), selected: alpha(t.primary, 0.1) },
    },
    typography: {
      fontFamily: sans,
      fontSize: 14,
      h3: { fontWeight: 700, fontSize: 52, letterSpacing: "-0.035em", lineHeight: 1.06 },
      h6: { fontWeight: 700, fontSize: 18, letterSpacing: "-0.01em" },
      subtitle2: { fontWeight: 600 },
      body2: { fontSize: 14, lineHeight: 1.55 },
      button: { textTransform: "none", fontWeight: 600, letterSpacing: "-0.005em" },
    },
    shape: { borderRadius: 12 },
    components: {
      MuiPaper: { defaultProps: { elevation: 0 }, styleOverrides: { root: { backgroundImage: "none", borderRadius: 16 } } },
      MuiButton: {
        defaultProps: { disableElevation: true },
        styleOverrides: {
          root: { borderRadius: 12, paddingInline: 18, minHeight: 40, fontSize: 14 },
          containedPrimary: { "&:hover": { backgroundColor: t.primaryHover } },
          outlined: { borderColor: t.borderStrong, color: t.text, backgroundColor: t.surface, "&:hover": { borderColor: t.text2, backgroundColor: t.muted } },
          text: { color: t.text, "&:hover": { backgroundColor: t.muted } },
          sizeSmall: { minHeight: 32, fontSize: 13, paddingInline: 12, borderRadius: 10 },
        },
      },
      MuiIconButton: { styleOverrides: { root: { borderRadius: 10, color: t.text2, "&:hover": { color: t.text, backgroundColor: t.muted } } } },
      MuiChip: { styleOverrides: { root: { borderRadius: 9999, fontWeight: 500, fontSize: 12.5 } } },
      MuiOutlinedInput: {
        styleOverrides: {
          root: {
            borderRadius: 12, backgroundColor: t.surface,
            "& .MuiOutlinedInput-notchedOutline": { borderColor: t.border },
            "&:hover .MuiOutlinedInput-notchedOutline": { borderColor: t.borderStrong },
            "&.Mui-focused .MuiOutlinedInput-notchedOutline": { borderColor: t.primary, borderWidth: 2 },
          },
        },
      },
      MuiDialog: { styleOverrides: { paper: { borderRadius: 20, boxShadow: "0 24px 64px rgba(31,35,41,.18)" } } },
      MuiTooltip: { styleOverrides: { tooltip: { backgroundColor: t.text, fontSize: 12, borderRadius: 8 } } },
      MuiTableCell: {
        styleOverrides: {
          root: { fontSize: 13, paddingTop: 10, paddingBottom: 10, borderColor: t.border },
          head: { fontWeight: 600, fontSize: 12.5, color: t.text2, backgroundColor: t.muted },
        },
      },
    },
  });
}
