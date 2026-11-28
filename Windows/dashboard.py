"""Windows views for the simple launcher and the expert dashboard."""

import tkinter as tk
from tkinter import ttk

from diagnostics import Event


THEMES = {
    "light": dict(bg="#F4F5F7", sidebar="#EAECEF", card="#FFFFFF", border="#DADFE4",
                  text="#17212B", muted="#4E5F6C", accent="#0D7A6B", tint="#DEF1EB",
                  ring="#ADD9CD", warning="#8C4B0E"),
    "dark": dict(bg="#1E2227", sidebar="#252A30", card="#292F36", border="#414951",
                 text="#F1F4F6", muted="#B8C5CE", accent="#6ED6C2", tint="#26443F",
                 ring="#3F6960", warning="#F3B883"),
}
PAGES = ("Главная", "Приложения", "Маршруты", "Диагностика", "Журнал", "Настройки")
ROUTE_STEPS = {
    "Claude": "TunnelGuard защищает сетевые соединения выбранного Claude.exe.",
    "WFP": "Windows Filtering Platform блокирует прямые соединения. Для сеанса разрешается только локальный TCP-порт прокси.",
    "VPN": "Прокси проверяет системный маршрут и привязывает IPv4-соединение к выбранному интерфейсу.",
    "Интернет": "Два независимых источника должны подтвердить разрешённый публичный IPv4 выхода.",
}


def system_theme():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as key:
            return "light" if winreg.QueryValueEx(key, "AppsUseLightTheme")[0] else "dark"
    except (ImportError, OSError):
        return "light"


class Dashboard:
    def __init__(self, app, mode, appearance):
        self.app = app
        self.mode = mode
        self.appearance = appearance
        self.page = "Главная"
        self.style = ttk.Style(app)
        self.style.theme_use("clam")
        self.window = None
        width = min(1110, max(850, app.winfo_screenwidth() - 60))
        height = min(770, max(550, app.winfo_screenheight() - 95))
        self.expert_geometry = f"{width}x{height}"
        self.buttons = []
        self.entries = []
        self.journals = []
        self.view()
        app.bind("<MouseWheel>", self.scroll)

    def apply_theme(self):
        scheme = system_theme() if self.appearance == "system" else self.appearance
        p = self.palette = THEMES[scheme]
        self.app.configure(bg=p["bg"])
        self.style.configure("TButton", font=("Segoe UI", 10), padding=(11, 6),
                             background=p["card"], foreground=p["text"], bordercolor=p["border"],
                             lightcolor=p["border"], darkcolor=p["border"], focuscolor=p["accent"])
        self.style.map("TButton", background=[("active", p["tint"])],
                       foreground=[("disabled", p["muted"])])
        self.style.configure("Accent.TButton", background=p["tint"], foreground=p["accent"],
                             bordercolor=p["ring"], font=("Segoe UI", 10, "bold"))
        self.style.configure("Warning.TButton", foreground=p["warning"])
        self.style.configure("Side.TButton", anchor="w", background=p["sidebar"], bordercolor=p["sidebar"],
                             lightcolor=p["sidebar"], darkcolor=p["sidebar"], padding=(12, 9))
        self.style.configure("Selected.Side.TButton", background=p["tint"], foreground=p["accent"],
                             font=("Segoe UI", 10, "bold"))
        self.style.configure("TEntry", fieldbackground=p["card"], foreground=p["text"],
                             insertcolor=p["text"], bordercolor=p["border"], padding=5)
        self.style.map("TEntry", fieldbackground=[("disabled", p["bg"])])
        self.style.configure("Vertical.TScrollbar", background=p["sidebar"], troughcolor=p["bg"],
                             bordercolor=p["bg"], arrowcolor=p["muted"])

    def view(self, page=None):
        if page is not None:
            self.page = page
        if self.window is not None:
            self.window.destroy()
        self.buttons.clear()
        self.entries.clear()
        self.journals.clear()
        self.apply_theme()
        self.canvas = None
        self.window = self.frame(self.app)
        self.window.pack(fill="both", expand=True)
        if self.mode == "simple":
            self.simple()
        else:
            self.expert()
        self.refresh()
        self.refresh_journal()

    def frame(self, parent, color="bg", **kwargs):
        return tk.Frame(parent, bg=self.palette[color], **kwargs)

    def label(self, parent, text="", *, variable=None, size=10, bold=False, color="text", wrap=0):
        label = tk.Label(parent, text=text, textvariable=variable, font=("Segoe UI", size, "bold" if bold else "normal"),
                         bg=parent.cget("bg"), fg=self.palette[color], anchor="w", justify="left", wraplength=wrap)
        if wrap:
            label.bind("<Configure>", lambda event: label.configure(wraplength=max(1, event.width - 4)))
        return label

    def button(self, parent, text, action, *, style="TButton", enabled="always"):
        widget = ttk.Button(parent, text=text, command=action, style=style)
        self.buttons.append((widget, enabled))
        return widget

    def pack_button(self, parent, text, action, **kwargs):
        self.button(parent, text, action, **kwargs).pack(side="left", padx=(0, 8))

    def shield(self, parent, size):
        p = self.palette
        canvas = tk.Canvas(parent, width=size, height=size, bg=parent.cget("bg"), highlightthickness=0)
        for radius, fill, outline in ((0.46, "tint", "tint"), (0.38, "tint", "ring"), (0.30, "card", "card")):
            lo, hi = size * (0.5 - radius), size * (0.5 + radius)
            canvas.create_oval(lo, lo, hi, hi, fill=p[fill], outline=p[outline])
        canvas.create_polygon(*(size * point for point in (0.5, 0.29, 0.68, 0.36, 0.66, 0.55,
                                                           0.60, 0.63, 0.50, 0.70, 0.40, 0.63,
                                                           0.34, 0.55, 0.32, 0.36)),
                              fill=p["accent"], smooth=True)
        canvas.create_line(*(size * point for point in (0.42, 0.49, 0.48, 0.55, 0.58, 0.43)),
                           fill=p["card"], width=max(2, int(size * 0.03)), capstyle="round", joinstyle="round")
        return canvas

    def simple(self):
        self.app.minsize(420, 330)
        self.app.geometry("440x345")
        body = self.frame(self.window, padx=18, pady=10)
        body.pack(fill="both", expand=True)
        self.shield(body, 72).pack(pady=(6, 2))
        self.label(body, "Claude Desktop", size=20, bold=True).pack()
        self.button(body, "Проверить и запустить", self.app.start, style="Accent.TButton", enabled="idle").pack(pady=10)
        self.label(body, variable=self.app.status, color="muted", wrap=360).pack(fill="x", pady=(3, 12))
        row = self.frame(body)
        row.pack()
        self.pack_button(row, "Экспертный режим", self.app.toggle_mode)
        self.pack_button(row, "Остановить сеанс", self.app.request_stop, enabled="busy")

    def expert(self):
        self.app.minsize(850, 550)
        if self.app.winfo_width() < 850:
            self.app.geometry(self.expert_geometry)
        sidebar = self.frame(self.window, "sidebar", padx=13, pady=16)
        sidebar.pack(side="left", fill="y")
        brand = self.frame(sidebar, "sidebar")
        brand.pack(fill="x", pady=(0, 18))
        self.shield(brand, 39).pack(side="left", padx=(0, 4))
        names = self.frame(brand, "sidebar")
        names.pack(side="left")
        self.label(names, "TunnelGuard", size=15, bold=True).pack(anchor="w")
        self.label(names, "Сетевая защита Windows", size=9, color="muted").pack(anchor="w")
        for page in PAGES:
            style = "Selected.Side.TButton" if page == self.page else "Side.TButton"
            self.button(sidebar, page, lambda name=page: self.view(name), style=style).pack(fill="x", pady=2)
        self.button(sidebar, "Простой режим", self.app.toggle_mode, style="Side.TButton").pack(side="bottom", fill="x")
        self.label(sidebar, variable=self.app.filter_state, size=9, color="muted", wrap=165).pack(side="bottom", fill="x", pady=10)

        detail = self.frame(self.window)
        detail.pack(side="left", fill="both", expand=True)
        toolbar = self.frame(detail, padx=18, pady=10)
        toolbar.pack(fill="x")
        self.button(toolbar, "Остановить сеанс", self.app.request_stop, style="Warning.TButton", enabled="busy").pack(side="right")
        self.button(toolbar, "Проверить сеть", self.app.check_network, enabled="idle").pack(side="right", padx=8)
        self.canvas = tk.Canvas(detail, bg=self.palette["bg"], highlightthickness=0, yscrollincrement=20)
        scrollbar = ttk.Scrollbar(detail, orient="vertical", command=self.canvas.yview)
        scrollbar.pack(side="right", fill="y")
        self.canvas.configure(yscrollcommand=scrollbar.set)
        self.canvas.pack(fill="both", expand=True)
        body = self.frame(self.canvas, padx=22, pady=8)
        container = self.canvas.create_window((0, 0), window=body, anchor="nw")
        body.bind("<Configure>", lambda _: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda event: self.canvas.itemconfigure(container, width=event.width))
        self.label(body, self.page, size=26, bold=True).pack(fill="x", pady=(0, 14))
        pages = {"Главная": self.overview, "Приложения": self.apps, "Маршруты": self.routes,
                 "Диагностика": self.doctor, "Журнал": self.journal_page, "Настройки": self.settings}
        pages[self.page](body)
        if self.page != "Главная":
            self.label(body, variable=self.app.status, color="muted", wrap=400).pack(fill="x", pady=(0, 12))

    def scroll(self, event):
        if self.canvas is not None and not isinstance(event.widget, tk.Listbox):
            self.canvas.yview_scroll(-int(event.delta / 120) or (-1 if event.delta > 0 else 1), "units")

    def card(self, parent, title=None, color="card"):
        edge = "ring" if color == "tint" else "border"
        card = self.frame(parent, color, padx=15, pady=12, highlightthickness=1, highlightbackground=self.palette[edge])
        card.pack(fill="x", pady=(0, 14))
        if title:
            self.label(card, title, size=12, bold=True).pack(fill="x", pady=(0, 9))
        return card

    def overview(self, body):
        hero = self.card(body, color="tint")
        self.shield(hero, 92).pack(side="left", padx=(0, 14))
        content = self.frame(hero, "tint")
        content.pack(side="left", fill="x", expand=True, pady=7)
        self.label(content, variable=self.app.heading, size=19, bold=True, wrap=410).pack(fill="x")
        self.label(content, variable=self.app.status, color="muted", wrap=410).pack(fill="x", pady=(5, 0))
        grid = self.frame(body)
        grid.pack(fill="x")
        grid.columnconfigure(0, weight=3, minsize=350)
        grid.columnconfigure(1, weight=2, minsize=200)
        left, right = self.frame(grid), self.frame(grid)
        left.grid(row=0, column=0, sticky="new", padx=(0, 14))
        right.grid(row=0, column=1, sticky="new")
        self.route_map(left)
        self.apps(left)
        self.route_facts(right)
        recent = self.card(right, "Последние события")
        self.journal_list(recent, 4)
        self.button(recent, "Весь журнал", lambda: self.view("Журнал")).pack(anchor="w", pady=(8, 0))

    def route_map(self, parent):
        card = self.card(parent, "Путь подключения")
        choices = self.frame(card, "card")
        choices.pack(fill="x")
        detail = tk.StringVar(card, ROUTE_STEPS["WFP"])
        for index, (step, description) in enumerate(ROUTE_STEPS.items()):
            if index:
                self.label(choices, "›", color="accent").pack(side="left", padx=3)
            self.button(choices, step, lambda value=description: detail.set(value)).pack(side="left", expand=True, fill="x")
        self.label(card, variable=detail, color="muted", wrap=330).pack(fill="x", pady=(9, 0))

    def route_facts(self, parent):
        card = self.card(parent, "VPN и системный фильтр")
        for title, variable in (("Текущий маршрут IPv4", self.app.route_state), ("Проверка выхода", self.app.network_state),
                                ("Windows Filtering Platform", self.app.filter_state)):
            self.label(card, title, size=9, color="muted").pack(fill="x")
            self.label(card, variable=variable, wrap=185).pack(fill="x", pady=(0, 7))

    def routes(self, body):
        self.route_map(body)
        self.route_facts(body)
        row = self.frame(body)
        row.pack(fill="x")
        self.pack_button(row, "Найти маршрут", self.app.detect_route, enabled="idle")
        self.pack_button(row, "Настройки VPN", lambda: self.view("Настройки"))

    def apps(self, parent):
        card = self.card(parent, "Защищаемые приложения")
        self.label(card, "Claude Desktop", size=11, bold=True).pack(fill="x")
        self.label(card, variable=self.app.filter_state, color="muted", wrap=330).pack(fill="x", pady=(3, 7))
        row = self.frame(card, "card")
        row.pack(fill="x")
        self.pack_button(row, "Проверить и запустить", self.app.start, style="Accent.TButton", enabled="idle")
        self.pack_button(row, "Настроить", lambda: self.view("Настройки"))

    def doctor(self, body):
        self.route_facts(body)
        card = self.card(body, "Проверка подключения")
        self.label(card, "Сверяет выбранный интерфейс и IPv4 выхода без запуска Claude.", color="muted", wrap=450).pack(fill="x")
        row = self.frame(card, "card")
        row.pack(fill="x", pady=(8, 0))
        self.pack_button(row, "Проверить маршрут и выход", self.app.check_network, style="Accent.TButton", enabled="idle")
        self.pack_button(row, "Журнал", lambda: self.view("Журнал"))

    def journal_page(self, body):
        card = self.card(body, "События TunnelGuard")
        self.label(card, "В журнал входят этапы работы и коды ошибок.", color="muted", wrap=420).pack(fill="x")
        self.journal_list(card, 150)
        self.label(card, variable=self.app.journal_state, size=9, color="warning", wrap=390).pack(fill="x")
        row = self.frame(card, "card")
        row.pack(fill="x", pady=(9, 0))
        self.pack_button(row, "Сохранить журнал…", self.app.export_journal, style="Accent.TButton")

    def journal_list(self, parent, limit):
        p = self.palette
        row = self.frame(parent, "card")
        row.pack(fill="x", pady=(5, 0))
        listing = tk.Listbox(row, height=4 if limit == 4 else 13, bg=p["card"], fg=p["text"],
                             font=("Segoe UI", 9), selectbackground=p["tint"], selectforeground=p["text"],
                             highlightthickness=1, highlightbackground=p["border"], highlightcolor=p["accent"],
                             activestyle="none", relief="flat", exportselection=False)
        if limit != 4:
            vertical = ttk.Scrollbar(row, orient="vertical", command=listing.yview)
            vertical.pack(side="right", fill="y")
            horizontal = ttk.Scrollbar(row, orient="horizontal", command=listing.xview)
            horizontal.pack(side="bottom", fill="x")
            listing.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        listing.pack(side="left", fill="x", expand=True)
        self.journals.append((listing, limit))

    def refresh_journal(self):
        for listing, limit in self.journals:
            top = listing.yview()[0]
            listing.delete(0, "end")
            for entry in self.app.journal.recent(limit):
                event = Event[entry["event"].upper()]
                time = entry["utc"][11:19] + " UTC"
                code = f" · {entry['code']:#010x}" if "code" in entry else ""
                listing.insert("end", f"{time}  {event.value}{code}")
            listing.yview_moveto(top)

    def settings(self, body):
        vpn = self.card(body, "VPN")
        self.field(vpn, "Индекс VPN-интерфейса", self.app.index)
        self.field(vpn, "Разрешённый публичный IPv4 выхода", self.app.expected)
        self.label(vpn, variable=self.app.route_state, color="muted", wrap=440).pack(fill="x", pady=(3, 7))
        actions = self.frame(vpn, "card")
        actions.pack(fill="x")
        self.pack_button(actions, "Найти маршрут", self.app.detect_route, enabled="idle")
        self.pack_button(actions, "Использовать найденный индекс", self.app.use_route, enabled="route")
        self.pack_button(actions, "Сохранить VPN", self.app.save_vpn, enabled="idle")

        desktop = self.card(body, "Claude Desktop")
        self.field(desktop, "Локальный Claude.exe", self.app.executable)
        row = self.frame(desktop, "card")
        row.pack(fill="x", pady=(3, 5))
        self.pack_button(row, "Выбрать…", self.app.browse, enabled="idle")
        self.pack_button(row, "Блокировать сеть", self.app.block, enabled="idle")
        self.pack_button(row, "Снять блокировку…", self.app.unblock, enabled="idle")

        appearance = self.card(body, "Оформление")
        row = self.frame(appearance, "card")
        row.pack(fill="x")
        for value, title in (("system", "Системная"), ("light", "Светлая"), ("dark", "Тёмная")):
            style = "Accent.TButton" if value == self.appearance else "TButton"
            self.pack_button(row, title, lambda theme=value: self.app.set_appearance(theme), style=style)

    def field(self, parent, title, variable):
        self.label(parent, title).pack(fill="x")
        field = ttk.Entry(parent, textvariable=variable, font=("Segoe UI", 10))
        field.pack(fill="x", pady=(3, 7))
        self.entries.append(field)

    def refresh(self):
        for widget, mode in self.buttons:
            enabled = {"always": True, "idle": not self.app.busy, "busy": self.app.busy,
                       "route": not self.app.busy and self.app.detected_index is not None}[mode]
            widget.state(["!disabled" if enabled and not self.app.closing else "disabled"])
        for entry in self.entries:
            entry.state(["disabled" if self.app.busy or self.app.closing else "!disabled"])
