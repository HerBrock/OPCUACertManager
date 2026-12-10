"""Settings dialog: theme, language, and default certificate export format."""

from __future__ import annotations

import contextlib
import tkinter as tk
from collections.abc import Callable
from tkinter import messagebox, ttk

from opcuacertmanager.ui import theme
from opcuacertmanager.utils.config import load_config, save_config
from opcuacertmanager.utils.i18n import get_translator, set_language

EXPORT_FORMATS = ("PEM", "DER")


class SettingsDialog:
    """The application's only settings window (Options → Settings...)."""

    def __init__(self, parent: tk.Misc, on_settings_changed: Callable[[dict], None] | None = None) -> None:
        self.parent = parent
        self.on_settings_changed = on_settings_changed
        self.config = load_config()
        self.translator = get_translator(self.config.get("language", "en"))
        t = self.translator.get

        self.dialog = tk.Toplevel(parent)
        self.dialog.title(t("settings.dialog.title", "Settings"))
        self.dialog.resizable(False, False)
        self.dialog.transient(parent.winfo_toplevel())

        frame = ttk.Frame(self.dialog, padding=theme.PAD_LARGE)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text=t("settings.dialog.title", "Settings"), style=theme.HEADING).pack(
            anchor="w", pady=(0, theme.PAD_LARGE)
        )

        # Appearance
        self.theme_names = {
            mode: t(f"theme.{mode}", default)
            for mode, default in (("system", "Same as Windows"), ("light", "Light Mode"), ("dark", "Dark Mode"))
        }
        current_theme = self.config.get("theme", theme.DEFAULT_MODE)
        self.theme_var = tk.StringVar(value=self.theme_names.get(current_theme, self.theme_names["system"]))
        self._combo(
            frame,
            t("settings.appearance", "Appearance"),
            t("settings.theme", "Theme") + ":",
            self.theme_var,
            tuple(self.theme_names.values()),
        )

        # Language
        languages = self.translator.get_available_languages()
        self.language_names = {item["code"]: f"{item['code']} - {item['name']}" for item in languages}
        current_language = self.config.get("language", "en")
        self.language_var = tk.StringVar(value=self.language_names.get(current_language, current_language))
        self._combo(
            frame,
            t("settings.language", "Language"),
            t("settings.language_select", "Language:"),
            self.language_var,
            tuple(self.language_names.values()),
        )

        # Export
        self.export_format_var = tk.StringVar(value=self.config.get("default_export_format", "PEM"))
        self._combo(
            frame,
            t("settings.export", "Certificate Export"),
            t("settings.export_format", "Default Format:"),
            self.export_format_var,
            EXPORT_FORMATS,
        )

        buttons = ttk.Frame(frame)
        buttons.pack(fill="x", pady=(theme.PAD_LARGE, 0))
        ttk.Button(buttons, text=t("settings.save", "Save"), command=self._on_save, style=theme.ACCENT_BUTTON).pack(
            side="right", padx=theme.PAD_SMALL
        )
        ttk.Button(buttons, text=t("settings.cancel", "Cancel"), command=self.dialog.destroy).pack(
            side="right", padx=theme.PAD_SMALL
        )
        self.dialog.bind("<Escape>", lambda _event: self.dialog.destroy())
        self.dialog.update_idletasks()
        # The window may not be viewable yet (for example in tests).
        with contextlib.suppress(tk.TclError):
            self.dialog.grab_set()

    @staticmethod
    def _combo(parent: ttk.Frame, section: str, label: str, variable: tk.StringVar, values: tuple[str, ...]) -> None:
        box = ttk.LabelFrame(parent, text=section, padding=theme.PAD)
        box.pack(fill="x", pady=(0, theme.PAD))
        ttk.Label(box, text=label, width=18).grid(
            row=0, column=0, sticky="w", padx=theme.PAD_SMALL, pady=theme.PAD_SMALL
        )
        ttk.Combobox(box, textvariable=variable, values=values, state="readonly", width=28).grid(
            row=0, column=1, sticky="w", padx=theme.PAD_SMALL
        )

    def selected(self) -> dict[str, str]:
        """Return the chosen settings as stored in config.json."""
        theme_mode = next(
            (mode for mode, name in self.theme_names.items() if name == self.theme_var.get()), theme.DEFAULT_MODE
        )
        language = next((code for code, name in self.language_names.items() if name == self.language_var.get()), "en")
        return {"theme": theme_mode, "language": language, "default_export_format": self.export_format_var.get()}

    def _on_save(self) -> None:
        t = self.translator.get
        try:
            settings = self.selected()
            self.config.update(settings)
            save_config(self.config)
            set_language(settings["language"])
        except Exception as error:  # noqa: BLE001 - report any problem writing the file
            messagebox.showerror(
                t("settings.error", "Error"),
                f"{t('settings.error_save', 'Error saving settings:')}\n\n{error}",
                parent=self.dialog,
            )
            return
        self.dialog.destroy()
        if self.on_settings_changed:
            self.on_settings_changed(settings)


def show_settings_dialog(parent: tk.Misc, on_settings_changed: Callable[[dict], None] | None = None) -> SettingsDialog:
    """Open the settings dialog."""
    return SettingsDialog(parent, on_settings_changed)
