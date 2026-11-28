import js from "@eslint/js";
import globals from "globals";

// Geteilte Globals: index.html laedt i18n.js und app.js als klassische Scripts (gemeinsamer globaler Scope).
const sharedGlobals = {
  I18N: "readonly",
  LANGS: "readonly",
  currentLang: "readonly",
  t: "readonly",
  applyI18n: "readonly",
};

export default [
  {
    files: ["app/static/**/*.js"],
    ...js.configs.recommended,
    languageOptions: {
      sourceType: "script",
      globals: { ...globals.browser, ...sharedGlobals },
    },
    rules: {
      "no-unused-vars": ["warn", { caughtErrors: "none" }],
    },
  },
  {
    files: ["tests/**/*.mjs", "eslint.config.mjs"],
    ...js.configs.recommended,
    languageOptions: {
      sourceType: "module",
      globals: { ...globals.node },
    },
    rules: {
      "no-unused-vars": ["warn", { caughtErrors: "none" }],
    },
  },
];
