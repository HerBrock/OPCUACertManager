"""Overview screen: CA status, certificate counts, what expires soon, and recent activity."""

from __future__ import annotations

from functools import partial
from tkinter import ttk

from opcuacertmanager.core import inventory
from opcuacertmanager.core.project_manager import get_certificate_log
from opcuacertmanager.ui import theme
from opcuacertmanager.ui.context import CA_CHANGED, CA_CREATED, LOG_CHANGED, THEME_CHANGED
from opcuacertmanager.ui.views.base import View
from opcuacertmanager.ui.widgets import make_table
from opcuacertmanager.utils.i18n import tr

RECENT_ROWS = 8
STATE_STYLES = {"valid": theme.SUCCESS, "expiring": theme.WARNING, "expired": theme.ERROR, "missing": theme.ERROR}


class OverviewView(View):
    key = "overview"
    title_key = "nav.overview"
    help_anchor = "the-main-window"

    def build(self) -> None:
        for event in (LOG_CHANGED, CA_CREATED, CA_CHANGED, THEME_CHANGED):
            self.context.subscribe(event, self.refresh)
        self._build_content()

    def on_show(self) -> None:
        self.refresh()

    def refresh(self) -> None:
        self.clear()
        self._build_content()

    def _build_content(self) -> None:
        self.page_title(tr("overview.title"), tr("overview.subtitle"))
        status = inventory.ca_status(self.context.project_path)
        records = inventory.certificates(self.context.project_path)
        counts = inventory.counts(records)

        # CA and counts
        summary = ttk.Frame(self.body)
        summary.pack(fill="x")
        ca_box = ttk.Frame(summary)
        ca_box.pack(side="left", anchor="n", padx=(0, 48))
        ttk.Label(ca_box, text=tr("overview.ca"), style=theme.MUTED).pack(anchor="w")
        if status.state in ("missing", "unreadable"):
            ttk.Label(ca_box, text=tr(f"ca_state.{status.state}"), style=theme.SUBHEADING).pack(anchor="w")
            self.ca_text = ttk.Label(ca_box, text=tr("overview.no_ca"), style=theme.ERROR)
            self.ca_text.pack(anchor="w")
            ttk.Button(
                ca_box,
                text=tr("buttons.create_ca"),
                style=theme.ACCENT_BUTTON,
                command=lambda: self.context.navigate("ca"),
            ).pack(anchor="w", pady=(theme.PAD, 0))
        else:
            ttk.Label(ca_box, text=status.common_name, style=theme.SUBHEADING).pack(anchor="w")
            date = f"{status.not_after:%Y-%m-%d}" if status.not_after else ""
            self.ca_text = ttk.Label(
                ca_box,
                text="● "
                + tr(f"ca_state.{status.state}_until", date=date)
                + "  "
                + tr("overview.days", days=status.days_left),
                style=STATE_STYLES.get(status.state, theme.MUTED),
            )
            self.ca_text.pack(anchor="w")
        for kind in ("server", "client", "user", "revoked"):
            box = ttk.Frame(summary)
            box.pack(side="left", anchor="n", padx=(0, 40))
            ttk.Label(box, text=tr(f"overview.count.{kind}"), style=theme.MUTED).pack(anchor="w")
            ttk.Label(box, text=str(counts[kind]), style=theme.TITLE).pack(anchor="w")

        # Quick actions
        actions = ttk.Frame(self.body)
        actions.pack(fill="x", pady=(theme.PAD_LARGE, 0))
        has_ca = status.state not in ("missing", "unreadable")
        for text, key in (
            (tr("buttons.new_server"), "server"),
            (tr("buttons.new_client"), "client"),
            (tr("buttons.new_user"), "user"),
            (tr("buttons.new_batch"), "batch"),
        ):
            ttk.Button(
                actions,
                text=text,
                state="normal" if has_ca else "disabled",
                command=partial(self.context.navigate, key),
            ).pack(side="left", padx=(0, theme.PAD))

        # Expiring soon
        soon = inventory.expiring(records)
        ttk.Label(
            self.body, text=tr("overview.expiring", days=inventory.CERT_WARNING_DAYS), style=theme.SUBHEADING
        ).pack(anchor="w", pady=(theme.PAD_LARGE + theme.PAD, theme.PAD_SMALL))
        if soon:
            holder = ttk.Frame(self.body)
            holder.pack(fill="x")
            self.expiring_table = make_table(
                holder,
                {
                    "name": (tr("log.col.name"), 200),
                    "type": (tr("log.col.type"), 80),
                    "expiry": (tr("log.col.expiry"), 110),
                    "left": (tr("overview.col.left"), 110),
                },
                height=min(len(soon), 6),
            )
            self.expiring_table.tag_configure("expired", foreground=theme.color("error"))
            self.expiring_table.tag_configure("soon", foreground=theme.color("warning"))
            for record in soon:
                left = record.days_left() or 0
                self.expiring_table.insert(
                    "",
                    "end",
                    values=(
                        record.name,
                        tr(f"kind.{record.kind}"),
                        f"{record.expires_at:%Y-%m-%d}" if record.expires_at else "",
                        tr("overview.expired") if left < 0 else tr("overview.days", days=left),
                    ),
                    tags=("expired" if left < 0 else "soon",),
                )
        else:
            ttk.Label(self.body, text=tr("overview.nothing_expiring"), style=theme.MUTED).pack(anchor="w")

        # Recent activity
        ttk.Label(self.body, text=tr("overview.recent"), style=theme.SUBHEADING).pack(
            anchor="w", pady=(theme.PAD_LARGE + theme.PAD, theme.PAD_SMALL)
        )
        rows = get_certificate_log(self.context.project_path)[-RECENT_ROWS:][::-1]
        if not rows:
            ttk.Label(self.body, text=tr("overview.no_activity"), style=theme.MUTED).pack(anchor="w")
            return
        holder = ttk.Frame(self.body)
        holder.pack(fill="x")
        table = make_table(
            holder,
            {
                "timestamp": (tr("log.col.timestamp"), 160),
                "name": (tr("log.col.name"), 200),
                "type": (tr("log.col.type"), 80),
                "status": (tr("log.col.status"), 90),
            },
            height=len(rows),
        )
        for row in rows:
            table.insert(
                "",
                "end",
                values=(
                    row.get("timestamp", "")[:19].replace("T", " "),
                    row.get("certificate_name", ""),
                    row.get("certificate_type", ""),
                    row.get("status", ""),
                ),
            )
