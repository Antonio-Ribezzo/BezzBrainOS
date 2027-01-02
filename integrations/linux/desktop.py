"""BezzBrainOS Linux session and offline workspace."""
import argparse
import os
from pathlib import Path
import sqlite3
import subprocess
import sys

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("Vte", "2.91")
from gi.repository import Gdk, GLib, Gtk, Pango, Vte

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from bezzbrainos.storage.personal_memory import CATEGORIES, DOMAINS
from local import DEFAULT_DATA, THEME_FILE, Store, load_theme, save_theme

PALETTES = {
    "light": ("#f0efea", "#e7e9e2", "#fcfbf7", "#252c28", "#535e56", "#34614e", "#dce9df", "#c5cdc5"),
    "dark": ("#202625", "#1a1f1e", "#2a3230", "#e2e8e4", "#b3c1b9", "#a9d2be", "#354d42", "#52655a"),
}
VIEWS = ("Memoria", "Agenda", "Documenti", "Terminale")
DOMAINS_IT = dict(general="Generale", life="Vita", study="Studio", work="Lavoro", business="Impresa")
CATEGORIES_IT = dict(identity="Identità", goals="Obiettivi", projects="Progetti",
                     preferences="Preferenze", ideas="Idee")


def box(vertical=True, spacing=12):
    return Gtk.Box(orientation=Gtk.Orientation.VERTICAL if vertical else Gtk.Orientation.HORIZONTAL,
                   spacing=spacing)


def label(text="", name=None):
    item = Gtk.Label(label=text, xalign=0)
    if name:
        item.set_name(name)
    return item


def button(text, callback, style=None):
    item = Gtk.Button(label=text)
    item.connect("clicked", lambda _: callback())
    if style:
        item.get_style_context().add_class(style)
    return item


def scrolled(child):
    item = Gtk.ScrolledWindow()
    item.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    item.add(child)
    return item


def rgba(value):
    color = Gdk.RGBA()
    color.parse(value)
    return color


class Desktop(Gtk.Window):
    def __init__(self, store, system_session):
        super().__init__(title="BezzBrainOS")
        self.store = store
        self.system_session = system_session
        self.mode = load_theme(THEME_FILE)
        self.css = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_screen(self.get_screen(), self.css,
                                                 Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.pages = {}
        self.nav = {}
        self.editing = None
        self.terminal_started = False

        self.set_name("shell")
        self.set_default_size(1100, 680)
        self.connect("key-press-event", self.shortcuts)
        self.connect("destroy", Gtk.main_quit)
        if system_session:
            self.set_decorated(False)
            self.connect("delete-event", lambda *_: True)

        outer = box(False, 0)
        self.add(outer)
        rail = box(spacing=8)
        rail.set_name("rail")
        rail.set_size_request(178, -1)
        outer.pack_start(rail, False, False, 0)
        brand = label("BezzBrainOS", "brand")
        rail.pack_start(brand, False, False, 16)

        for name in VIEWS:
            self.nav[name] = button(name, lambda view=name: self.open(view), "navigation")
            rail.pack_start(self.nav[name], False, False, 0)

        self.theme_button = button("", self.toggle_theme)
        rail.pack_end(self.theme_button, False, False, 0)
        if system_session:
            mapping = Gtk.ComboBoxText()
            mapping.get_accessible().set_name("Layout tastiera")
            mapping.append("it", "Tastiera italiana")
            mapping.append("us", "Tastiera USA")
            mapping.set_active_id("it")
            mapping.connect("changed", self.change_layout)
            rail.pack_end(mapping, False, False, 0)
            rail.pack_end(button("Spegni", self.shutdown), False, False, 0)

        main = box(spacing=16)
        main.set_name("workspace")
        outer.pack_start(main, True, True, 0)
        self.heading = label("", "heading")
        main.pack_start(self.heading, False, False, 0)
        self.stack = Gtk.Stack()
        main.pack_start(self.stack, True, True, 0)
        self.status = label("", "status")
        self.status.set_line_wrap(True)
        main.pack_start(self.status, False, False, 0)

        self.memory_page()
        self.agenda_page()
        self.documents_page()
        self.terminal_page()
        self.apply_theme()

    def page(self, name):
        page = box()
        self.pages[name] = page
        self.stack.add_named(page, name)
        return page

    def open(self, name):
        self.stack.set_visible_child_name(name)
        self.heading.set_text(name)
        for key, nav in self.nav.items():
            context = nav.get_style_context()
            if key == name:
                context.add_class("current")
            else:
                context.remove_class("current")
        self.status.set_text("")
        if name == "Memoria":
            self.refresh_memory()
            self.memory_search.grab_focus()
        elif name == "Agenda":
            self.agenda("today")
        elif name == "Documenti":
            self.document_query.grab_focus()
        elif name == "Terminale":
            self.start_terminal()
            self.terminal.grab_focus()

    def shortcuts(self, _widget, event):
        modifiers = event.state & Gtk.accelerator_get_default_mod_mask()
        if modifiers == Gdk.ModifierType.MOD1_MASK and Gdk.KEY_1 <= event.keyval <= Gdk.KEY_4:
            self.open(VIEWS[event.keyval - Gdk.KEY_1])
            return True
        if modifiers == Gdk.ModifierType.MOD1_MASK | Gdk.ModifierType.CONTROL_MASK:
            if event.keyval in (Gdk.KEY_t, Gdk.KEY_T):
                self.open("Terminale")
                return True
        return False

    def change_layout(self, mapping):
        layout = mapping.get_active_id()
        if layout not in {"it", "us"}:
            return
        try:
            subprocess.run(["setxkbmap", "-layout", layout], timeout=3, check=True,
                           stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        except (OSError, subprocess.SubprocessError):
            self.status.set_text("Non è stato possibile cambiare la tastiera nella sessione.")

    def shutdown(self):
        if self.confirm("Spegnere il sistema live? I dati della sessione saranno persi."):
            try:
                subprocess.run(["systemctl", "poweroff"], check=True, timeout=5)
            except (OSError, subprocess.SubprocessError):
                self.status.set_text("Spegnimento non riuscito.")

    def call(self, operation, **fields):
        try:
            return self.store.call(operation, **fields)
        except (OSError, sqlite3.Error, ValueError, RuntimeError) as error:
            self.status.set_text(str(error))
            return None

    def confirm(self, message):
        dialog = Gtk.MessageDialog(transient_for=self, modal=True, message_type=Gtk.MessageType.QUESTION,
                                   buttons=Gtk.ButtonsType.YES_NO, text=message)
        dialog.set_default_response(Gtk.ResponseType.NO)
        answer = dialog.run()
        dialog.destroy()
        return answer == Gtk.ResponseType.YES

    def text_area(self, editable=False):
        text = Gtk.TextView(editable=editable, cursor_visible=editable, wrap_mode=Gtk.WrapMode.WORD_CHAR,
                            left_margin=14, right_margin=14, top_margin=12, bottom_margin=12)
        text.set_accepts_tab(False)
        return text

    def memory_page(self):
        page = self.page("Memoria")
        bar = box(False)
        page.pack_start(bar, False, False, 0)
        self.memory_search = Gtk.SearchEntry(placeholder_text="Cerca nella memoria")
        self.memory_search.get_accessible().set_name("Cerca nella memoria")
        self.memory_search.connect("search-changed", lambda _: self.refresh_memory())
        bar.pack_start(self.memory_search, True, True, 0)
        bar.pack_end(button("Nuova voce", self.new_memory, "primary"), False, False, 0)

        self.memory_list = Gtk.ListBox()
        self.memory_list.set_activate_on_single_click(True)
        self.memory_list.connect("row-activated", lambda _, row: self.open_memory(row))
        page.pack_start(scrolled(self.memory_list), True, True, 0)
        editor = box(spacing=8)
        page.pack_start(editor, False, False, 0)
        self.editor_label = label("Nuova memoria", "section-title")
        editor.pack_start(self.editor_label, False, False, 0)
        self.editor = self.text_area(editable=True)
        self.editor.get_accessible().set_name("Testo della memoria")
        editor_scroll = scrolled(self.editor)
        editor_scroll.set_size_request(-1, 104)
        editor.pack_start(editor_scroll, False, False, 0)
        controls = box(False, 8)
        editor.pack_start(controls, False, False, 0)
        self.domain = self.choose(controls, "Ambito", DOMAINS, DOMAINS_IT, "general")
        self.category = self.choose(controls, "Categoria", CATEGORIES, CATEGORIES_IT, "preferences")
        controls.pack_end(button("Salva", self.save_memory, "primary"), False, False, 0)
        self.delete_button = button("Elimina", self.delete_memory)
        self.delete_button.set_sensitive(False)
        controls.pack_end(self.delete_button, False, False, 0)

    @staticmethod
    def choose(parent, title, allowed, names, current):
        widget = Gtk.ComboBoxText()
        widget.get_accessible().set_name(title)
        for value in sorted(allowed, key=names.get):
            widget.append(value, names[value])
        widget.set_active_id(current)
        parent.pack_start(label(title), False, False, 0)
        parent.pack_start(widget, False, False, 0)
        return widget

    def refresh_memory(self):
        result = self.call("memory_catalog")
        if result is None:
            return
        self.memory_list.foreach(lambda row: self.memory_list.remove(row))
        needle = self.memory_search.get_text().strip().casefold()
        for record in result["rows"]:
            if needle not in record["content"].casefold():
                continue
            row = Gtk.ListBoxRow()
            row.record = record
            detail = box(spacing=4)
            detail.set_border_width(12)
            summary = label(" ".join(record["content"].split()))
            summary.set_line_wrap(True)
            detail.pack_start(summary, False, False, 0)
            detail.pack_start(label(f'{DOMAINS_IT[record["domain"]]} · {CATEGORIES_IT[record["category"]]}',
                                    "metadata"), False, False, 0)
            row.add(detail)
            self.memory_list.add(row)
        self.memory_list.show_all()
        total = len(self.memory_list.get_children())
        self.status.set_text(f"Voci trovate: {total}" if total else "Nessuna memoria trovata.")

    def editor_fields(self):
        buffer = self.editor.get_buffer()
        return dict(content=buffer.get_text(buffer.get_start_iter(), buffer.get_end_iter(), True).strip(),
                    domain=self.domain.get_active_id(), category=self.category.get_active_id())

    def discard_edits(self):
        now = self.editor_fields()
        if self.editing:
            changed = any(now[key] != self.editing[key] for key in now)
        else:
            changed = bool(now["content"])
        return not changed or self.confirm("Abbandonare le modifiche non salvate?")

    def clear_editor(self):
        self.editing = None
        self.editor.get_buffer().set_text("")
        self.editor_label.set_text("Nuova memoria")
        self.delete_button.set_sensitive(False)

    def new_memory(self):
        if self.discard_edits():
            self.clear_editor()
            self.editor.grab_focus()

    def open_memory(self, row):
        if self.discard_edits():
            self.editing = row.record
            self.editor_label.set_text("Modifica memoria")
            self.domain.set_active_id(self.editing["domain"])
            self.category.set_active_id(self.editing["category"])
            self.editor.get_buffer().set_text(self.editing["content"])
            self.delete_button.set_sensitive(True)
            self.editor.grab_focus()

    def save_memory(self):
        fields = self.editor_fields()
        if not fields["content"] or len(fields["content"]) > 400:
            self.status.set_text("Inserisci da 1 a 400 caratteri.")
            return
        if self.editing:
            fields.update(id=self.editing["id"], snapshot=self.editing["snapshot"])
        if self.call("memory_edit" if self.editing else "memory_add", confirmed=True, **fields) is not None:
            self.clear_editor()
            self.refresh_memory()
            self.status.set_text("Memoria salvata.")

    def delete_memory(self):
        row = self.editing
        if row and self.confirm("Eliminare questa voce dall'archivio?"):
            if self.call("memory_delete", id=row["id"], snapshot=row["snapshot"], confirmed=True):
                self.clear_editor()
                self.refresh_memory()
                self.status.set_text("Memoria eliminata.")

    def agenda_page(self):
        page = self.page("Agenda")
        bar = box(False)
        page.pack_start(bar, False, False, 0)
        bar.pack_start(button("Oggi", lambda: self.agenda("today")), False, False, 0)
        bar.pack_start(button("Prossimi 7 giorni", lambda: self.agenda("agenda 7")), False, False, 0)
        self.agenda_output = self.text_area()
        page.pack_start(scrolled(self.agenda_output), True, True, 0)

    def agenda(self, command):
        result = self.call("planner_preview", command=command)
        if result is not None:
            self.agenda_output.get_buffer().set_text(result["report"])

    def documents_page(self):
        page = self.page("Documenti")
        bar = box(False)
        page.pack_start(bar, False, False, 0)
        self.document_query = Gtk.SearchEntry(placeholder_text="Cerca nei documenti")
        self.document_query.get_accessible().set_name("Cerca nei documenti")
        self.document_query.connect("activate", lambda _: self.search_documents())
        bar.pack_start(self.document_query, True, True, 0)
        bar.pack_start(button("Cerca", self.search_documents), False, False, 0)
        bar.pack_start(button("Importa", self.import_document, "primary"), False, False, 0)
        self.document_output = self.text_area()
        page.pack_start(scrolled(self.document_output), True, True, 0)

    def search_documents(self):
        query = self.document_query.get_text().strip()
        if not query:
            self.status.set_text("Scrivi un termine da cercare.")
            return
        result = self.call("document_search", query=query, document_id=None, category=None)
        if result is not None:
            parts = [f'{row["title"]} · {row["location"]}\n{row["content"]}' for row in result["rows"]]
            self.document_output.get_buffer().set_text("\n\n".join(parts) or "Nessun passaggio trovato.")

    def import_document(self):
        dialog = Gtk.FileChooserDialog(title="Importa appunti", transient_for=self,
                                       action=Gtk.FileChooserAction.OPEN)
        dialog.add_button("Annulla", Gtk.ResponseType.CANCEL)
        dialog.add_button("Importa", Gtk.ResponseType.ACCEPT)
        response = dialog.run()
        path = dialog.get_filename() if response == Gtk.ResponseType.ACCEPT else None
        dialog.destroy()
        if path and self.call("document_import", path=path, confirmed=True):
            self.status.set_text("Documento importato.")

    def terminal_page(self):
        page = self.page("Terminale")
        self.terminal = Vte.Terminal()
        self.terminal.set_font(Pango.FontDescription("DejaVu Sans Mono 11"))
        self.terminal.set_scrollback_lines(2000)
        self.terminal.connect("child-exited", self.shell_exited)
        self.terminal.connect("key-press-event", self.terminal_keys)
        page.pack_start(self.terminal, True, True, 0)
        self.restart_button = button("Nuova sessione", self.start_terminal)
        self.restart_button.set_no_show_all(True)
        page.pack_start(self.restart_button, False, False, 0)

    def start_terminal(self):
        if self.terminal_started:
            return
        self.terminal_started = True
        self.restart_button.hide()
        env = dict(os.environ, LANG="C.UTF-8", LC_ALL="C.UTF-8",
                   BEZZ_DATA=str(self.store.path), BEZZ_ROOT=str(ROOT))
        shell = ["/bin/bash", "--rcfile", str(Path(__file__).with_name("terminal.bashrc")), "-i"]
        self.terminal.spawn_async(Vte.PtyFlags.DEFAULT, str(Path.home()), shell,
                                  [f"{key}={value}" for key, value in env.items()],
                                  GLib.SpawnFlags.DEFAULT, None, None, -1, None,
                                  self.shell_ready, None)

    def shell_ready(self, _terminal, _pid, error, _data):
        if error is not None:
            self.terminal_started = False
            self.status.set_text(f"Terminale non disponibile: {error.message}")
            self.restart_button.show()

    def shell_exited(self, _terminal, _status):
        self.terminal_started = False
        self.restart_button.show()

    def terminal_keys(self, terminal, event):
        modifiers = event.state & Gtk.accelerator_get_default_mod_mask()
        if modifiers == Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.SHIFT_MASK:
            if event.keyval == Gdk.KEY_C:
                terminal.copy_clipboard_format(Vte.Format.TEXT)
                return True
            if event.keyval == Gdk.KEY_V:
                terminal.paste_clipboard()
                return True
        return False

    def toggle_theme(self):
        mode = "dark" if self.mode == "light" else "light"
        try:
            save_theme(THEME_FILE, mode)
        except OSError as error:
            self.status.set_text(str(error))
            return
        self.mode = mode
        self.apply_theme()

    def apply_theme(self):
        base, rail, panel, text, muted, accent, selected, border = PALETTES[self.mode]
        self.css.load_from_data(f"""
            window#shell {{ background: {base}; color: {text}; }}
            #rail {{ padding: 18px 12px; background: {rail}; border-right: 1px solid {border}; }}
            #workspace {{ padding: 26px; }}
            #brand {{ font-size: 15px; font-weight: 700; padding-left: 8px; }}
            #heading {{ font-size: 28px; font-weight: 700; }}
            #section-title {{ font-size: 14px; font-weight: 700; }}
            #status, #metadata {{ color: {muted}; }}
            #shell label {{ color: {text}; }}
            #shell #metadata, #shell #status {{ color: {muted}; }}
            #shell button, #shell entry {{ border-radius: 9px; padding: 6px 12px; }}
            #shell button {{ background-image: none; background-color: {panel}; color: {text};
                              border: 1px solid {border}; box-shadow: none; text-shadow: none; }}
            #shell button:hover, #shell button.current, #shell button.primary {{
                background: {selected}; color: {text}; }}
            #shell button:disabled {{ color: {muted}; }}
            #shell button.navigation {{ background: transparent; border-color: transparent; }}
            #shell button.navigation.current, #shell button.navigation:hover {{ background: {selected}; }}
            #shell button:focus, #shell entry:focus, #shell row:focus {{
                outline: 2px solid {accent}; outline-offset: -2px; }}
            #shell button.navigation label {{ margin-left: 3px; }}
            #shell list, #shell entry, #shell textview, #shell textview text {{
                background: {panel}; color: {text}; caret-color: {text}; }}
            #shell row:selected, #shell entry selection, #shell textview text selection {{
                background: {selected}; color: {text}; }}
            #shell scrolledwindow, #shell vte-terminal {{
                border: 1px solid {border}; border-radius: 10px; }}
            #shell vte-terminal {{ padding: 14px; }}
        """.encode("utf-8"))
        self.terminal.set_color_background(rgba(panel))
        self.terminal.set_color_foreground(rgba(text))
        self.theme_button.set_label("Tema scuro" if self.mode == "light" else "Tema chiaro")
        Gtk.Settings.get_default().set_property("gtk-application-prefer-dark-theme", self.mode == "dark")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA)
    parser.add_argument("--system-session", action="store_true")
    args = parser.parse_args()
    try:
        desktop = Desktop(Store(args.data), args.system_session)
    except (OSError, ValueError) as error:
        parser.exit(1, f"BezzBrainOS: {error}\n")
    desktop.show_all()
    if args.system_session:
        desktop.fullscreen()
    desktop.open("Memoria")
    Gtk.main()


if __name__ == "__main__":
    main()
