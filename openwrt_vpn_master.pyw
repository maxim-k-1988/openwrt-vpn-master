# -*- coding: utf-8 -*-
"""
OpenWrt VPN Master — безопасный установщик и менеджер VPN (Xray VLESS) для роутеров OpenWrt 22.03+.
"""

try:
    import pyi_splash
except Exception:
    pyi_splash = None


def _splash_status(msg: str):
    if pyi_splash is not None:
        try:
            pyi_splash.update_text(msg)
        except Exception:
            pass


_splash_status("Загрузка библиотек интерфейса...")
import json
import os
import re
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import webbrowser

_splash_status("Загрузка модулей сети и SSH...")
import router_core as core

APP_VERSION = "1.2.2"

WELCOME_TEXT = """Добро пожаловать в OpenWrt VPN Master!

Что делает эта программа:
• Безопасно настраивает быстрый VPN (Xray / VLESS) прямо на роутере с прошивкой OpenWrt 22.03+.
• Позволяет гибко управлять списком доменов (YouTube, соцсети, нейросети), вручную выбирать страну
  из вашей подписки и переключать 3 режима маршрутизации (Выборочно / Весь зарубежный / 100% весь трафик).

Это безопасно — вот как проходит процесс:
1. Сначала нажмите «1. Проверить роутер» — программа только прочитает информацию о роутере.
   Если вы не знаете, какая у вас прошивка, не переживайте: если там заводская прошивка (TP-Link,
   Xiaomi, Keenetic и др.), программа сама определит это, ничего не изменит и подскажет, что делать.
2. Прошивка, загрузчик и ядро роутера НЕ трогаются — «окирпичить» роутер невозможно.
3. Перед установкой программа автоматически сохранит резервную копию настроек в папку backups/.
4. В любой момент можно нажать «Откатить всё / Удалить VPN» и вернуть роутер в исходное состояние.

Примечание: ваша ссылка подписки VPN вводится локально и никуда не передаётся.

Создано:
• Идея, тестирование и публикация: Максим
• Архитектура и разработка: Antigravity (Google DeepMind AI Assistant)
• Открытый исходный код (MIT License), без телеметрии и рекламы."""

ABOUT_TEXT = f"""OpenWrt VPN Master v{APP_VERSION}

Универсальный безопасный установщик и менеджер выборочного / полного VPN
(Xray-core VLESS + FakeDNS + nftables) для роутеров на базе OpenWrt 22.03+.

Основные возможности:
• Pre-flight диагностика роутера и определение типа прошивки (только чтение)
• Автоподбор и установка официального Xray-core под процессор роутера
• Полный автобэкап настроек и безопасный откат в 1 клик
• Умный менеджер доменов (очистка ссылок, проверка маршрута, сброс DNS)
• Загрузка подписок Hiddify / v2rayN / vless:// и ручной выбор локации
• 3 режима маршрутизации: Выборочно / Весь зарубежный / 100% весь трафик

Авторы:
• Идея, тестирование и публикация: Максим
• Архитектура, код и отладка: Antigravity (Google DeepMind AI Assistant)

Лицензия: MIT (Open Source, без телеметрии и сбора личных данных)."""


GUIDE_TEXT = """ИНСТРУКЦИЯ ПО УСТАНОВКЕ И РАБОТЕ С OPENWRT VPN MASTER

══════════════════════════════════════════════════════════════
ЧАСТЬ 1. ПЕРВИЧНАЯ НАСТРОЙКА РОУТЕРА (ВКЛАДКА «МАСТЕР УСТАНОВКИ»)
══════════════════════════════════════════════════════════════

Что требуется:
• Роутер с уже установленной прошивкой OpenWrt 22.03 / 23.05 / 24.10+ (firewall4).
• Минимум 20 МБ свободной флеш-памяти и 128 МБ оперативной памяти.
• Компьютер, подключённый к этому роутеру (по кабелю или Wi-Fi) + интернет на ПК
  (чтобы программа могла один раз скачать официальный Xray под процессор роутера).
• Ваша ссылка подписки VPN (Hiddify SUB / v2rayN) или ссылки vless://.

Порядок действий:
1. Сверху введите IP роутера (обычно 192.168.1.1), логин (root) и пароль
   (если на новом OpenWrt пароль ещё не задавался — оставьте поле пустым).
2. Нажмите «1. Проверить роутер» — программа проверит совместимость, память и
   процессор, ничего не меняя на роутере.
3. Вставьте свою ссылку подписки VPN и нажмите «Проверить подписку» — убедитесь,
   что серверы/локации определились.
4. Выберите режим подключения роутера:
   • «Основной роутер» — IP и Wi-Fi не трогаются.
   • «Второй роутер каскадом» — IP сменится на 192.168.2.1 (чтобы не конфликтовать
     с основным 192.168.1.1) и настроится отдельная Wi-Fi сеть.
5. Нажмите «Установить и настроить VPN». Перед установкой программа автоматически
   сохранит бэкап настроек роутера в папку backups/ рядом с этой программой.
6. Если что-то не понравилось — кнопка «Откатить всё / Удалить VPN» за 5 секунд
   удалит Xray и все правила маршрутизации, вернув роутер в исходное состояние.

══════════════════════════════════════════════════════════════
ЧАСТЬ 2. ДОБАВЛЕНИЕ ДОМЕНОВ (ВКЛАДКА «СПИСОК ДОМЕНОВ VPN»)
══════════════════════════════════════════════════════════════

• Пишите основной домен без https:// и пути: например,  2ip.io  или  openai.com.
  (Если вставите целую ссылку из браузера — программа очистит её сама.)
• Основной домен покрывает все поддомены (openai.com → api.openai.com, auth.openai.com).
• Если сайт открылся, но не грузятся картинки/видео — откройте в Chrome F12 → Сеть,
  найдите домен красных строк (CDN) и добавьте его в список.
• Российские сайты (.ru, банки, Госуслуги) добавлять не нужно — они работают напрямую
  быстрее и не расходуют лимит VPN.
• После сохранения кэш DNS Windows очищается автоматически. В Chrome для уже открытых
  вкладок закройте и снова откройте браузер (или очистите chrome://net-internals/#dns).

══════════════════════════════════════════════════════════════
ЧАСТЬ 3. ЛОКАЦИИ И 3 РЕЖИМА МАРШРУТИЗАЦИИ (ВКЛАДКА «ПРОФИЛЬ И ЛОКАЦИЯ»)
══════════════════════════════════════════════════════════════

• Можно загрузить обновлённую подписку по ссылке, выбрать конкретную страну вручную
  или оставить «Автовыбор (самый быстрый + резерв)».
• Режим XHTTP: «auto» — быстрее для прямых серверов; «packet-up» — если сервер
  работает за Cloudflare CDN.
• Три режима маршрутизации роутера:
  1) «Выборочно» — в VPN только домены из списка (максимум скорости и экономия трафика).
  2) «Весь зарубежный трафик» — всё зарубежное в VPN, а .ru / .рф / .su / .by напрямую.
  3) «100% весь трафик» — вообще весь интернет роутера через VPN (кроме локальной сети).
"""


class OpenWrtVpnMasterApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("OpenWrt VPN Master — Установщик и Менеджер роутера")
        self.geometry("1020x750")
        self.minsize(920, 660)
        self.configure(bg="#F5F7FA")

        self.preflight = None
        self.wizard_nodes = []
        self.selected_preset_keys = core.default_preset_keys()

        self.domains = []
        self.domains_dirty = False

        self.xray_cfg = {}
        self.profile_meta = {}
        self.nodes = []
        self.node_pings = {}
        self.selected_location = "auto"
        self.routing_mode = "selective"
        self.router_health = {"xray_installed": False, "xray_running": False, "mem_avail_mb": 0, "mem_total_mb": 0, "model": ""}
        self._pass_visible = False

        self._setup_style()
        _splash_status("Построение интерфейса...")
        self._build_ui()
        self._load_saved_credentials()
        self._bind_clipboard_shortcuts()
        if not self.remember_var.get():
            self.after(50, lambda: self.on_detect_gateway(silent=True))
        self.after(150, self._startup_sequence)

    def _prefs_path(self):
        return os.path.join(core.app_base_dir(), "ui_prefs.json")

    def _read_prefs(self):
        try:
            if os.path.exists(self._prefs_path()):
                with open(self._prefs_path(), encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, dict):
                        return data
        except Exception:
            pass
        return {}

    def _write_prefs(self, updates: dict):
        data = self._read_prefs()
        data.update(updates)
        try:
            with open(self._prefs_path(), "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
        except Exception:
            pass

    def _load_saved_credentials(self):
        prefs = self._read_prefs()
        if prefs.get("remember_creds"):
            self.remember_var.set(True)
            if prefs.get("saved_host"):
                self.host_var.set(prefs["saved_host"])
            if prefs.get("saved_user"):
                self.user_var.set(prefs["saved_user"])
            enc = prefs.get("saved_pass_dpapi", "")
            if enc:
                try:
                    self.pass_var.set(core.dpapi_decrypt_str(enc))
                except Exception:
                    pass

    def _save_credentials_if_enabled(self):
        if self.remember_var.get():
            enc = ""
            try:
                enc = core.dpapi_encrypt_str(self.pass_var.get())
            except Exception:
                enc = ""
            self._write_prefs(
                {
                    "remember_creds": True,
                    "saved_host": self.host_var.get().strip(),
                    "saved_user": self.user_var.get().strip() or "root",
                    "saved_pass_dpapi": enc,
                }
            )
        else:
            self._write_prefs(
                {
                    "remember_creds": False,
                    "saved_host": "",
                    "saved_user": "",
                    "saved_pass_dpapi": "",
                }
            )

    def on_remember_toggle(self):
        if not self.remember_var.get():
            self._save_credentials_if_enabled()
            self.status_var.set("Сохранённый пароль удалён с этого ПК.")

    def _startup_sequence(self):
        prefs = self._read_prefs()
        if not prefs.get("hide_welcome"):
            self.show_welcome_dialog(first_run=True, after_close=self._maybe_auto_connect)
        else:
            self._maybe_auto_connect()

    def _maybe_auto_connect(self):
        prefs = self._read_prefs()
        if prefs.get("remember_creds") and self.host_var.get().strip():
            self.on_load_all(auto_switch_tab=True)

    def show_welcome_dialog(self, first_run=False, after_close=None):
        dlg = tk.Toplevel(self)
        dlg.title("Перед началом — OpenWrt VPN Master")
        dlg.geometry("700x540")
        dlg.minsize(600, 440)
        dlg.resizable(True, True)
        dlg.configure(bg="#F5F7FA")
        dlg.transient(self)
        dlg.grab_set()

        # Сначала упаковываем нижнюю панель, чтобы она НИКОГДА не обрезалась при любом DPI
        foot = ttk.Frame(dlg, padding=(14, 6, 14, 14))
        foot.pack(side="bottom", fill="x")

        dont_show = tk.BooleanVar(value=False)
        if first_run:
            ttk.Checkbutton(foot, text="Больше не показывать это окно при запуске", variable=dont_show).pack(side="left")

        def on_close():
            if first_run and dont_show.get():
                self._write_prefs({"hide_welcome": True})
            dlg.destroy()
            if after_close:
                self.after(100, after_close)

        ttk.Button(foot, text="Понятно, начать работу", style="Accent.TButton", command=on_close).pack(side="right", ipadx=10, ipady=4)

        body = ttk.Frame(dlg, padding=(14, 14, 14, 6))
        body.pack(side="top", fill="both", expand=True)
        txt = tk.Text(
            body, wrap="word", font=("Segoe UI", 9), bg="#FFFFFF", fg="#1E293B",
            relief="solid", bd=1, padx=14, pady=12
        )
        sb = ttk.Scrollbar(body, orient="vertical", command=txt.yview)
        txt.configure(yscrollcommand=sb.set)
        txt.insert("1.0", WELCOME_TEXT.strip())
        txt.configure(state="disabled")
        txt.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

        dlg.protocol("WM_DELETE_WINDOW", on_close)

    def show_about_dialog(self):
        messagebox.showinfo("О программе — OpenWrt VPN Master", ABOUT_TEXT)

    def on_create_shortcut(self):
        try:
            lnk = core.create_desktop_shortcut()
            self.status_var.set(f"Ярлык создан на Рабочем столе: {lnk}")
            messagebox.showinfo(
                "Ярлык создан",
                f"Ярлык «OpenWrt VPN Master» создан на Рабочем столе:\n{lnk}\n\n"
                "Теперь программу удобно запускать в 1 клик как обычное приложение.",
            )
        except Exception as exc:
            messagebox.showerror("Не удалось создать ярлык", str(exc))

    def on_check_updates(self):
        self.status_var.set("Проверяю наличие обновлений на GitHub...")

        def worker():
            try:
                info = core.check_github_update(APP_VERSION)
                self.after(0, lambda i=info: self._on_update_checked(i))
            except Exception as exc:
                err_msg = str(exc)
                self.after(0, lambda m=err_msg: self._on_update_error(m))

        threading.Thread(target=worker, daemon=True).start()

    def _on_update_checked(self, info):
        if info["has_update"]:
            self.status_var.set(f"Доступна новая версия v{info['latest_version']} (у вас v{APP_VERSION}).")
            notes = info["notes"][:500] + ("..." if len(info["notes"]) > 500 else "")
            ok = messagebox.askyesno(
                f"Доступно обновление v{info['latest_version']}",
                f"Вышла новая версия OpenWrt VPN Master: v{info['latest_version']} (у вас v{APP_VERSION}).\n\n"
                f"{notes}\n\nОткрыть страницу скачивания на GitHub?",
            )
            if ok:
                webbrowser.open(info["release_url"])
        else:
            self.status_var.set(f"Установлена самая свежая версия: v{APP_VERSION}.")
            messagebox.showinfo(
                "Обновлений нет",
                f"У вас установлена актуальная версия OpenWrt VPN Master (v{APP_VERSION}).",
            )

    def _on_update_error(self, err_msg):
        self.status_var.set("Не удалось проверить обновления на GitHub.")
        messagebox.showwarning(
            "Проверка обновлений",
            f"Не удалось связаться с GitHub:\n{err_msg}\n\nПроверьте доступ в интернет.",
        )

    def _toggle_pass_visibility(self):
        self._pass_visible = not self._pass_visible
        self.pass_entry.configure(show="" if self._pass_visible else "•")
        self.btn_eye.configure(text="🙈" if self._pass_visible else "👁")

    def on_detect_gateway(self, silent=False):
        if not silent:
            self.status_var.set("Определяю IP текущего роутера...")

        def worker():
            gw = core.detect_default_gateway()
            self.after(0, lambda g=gw, s=silent: self._on_gw_detected(g, s))

        threading.Thread(target=worker, daemon=True).start()

    def _on_gw_detected(self, gw, silent=False):
        self.host_var.set(gw)
        if not silent:
            self.status_var.set(f"Определён IP текущего шлюза (роутера): {gw}. Нажмите «1. Проверить роутер».")

    def _setup_style(self):
        style = ttk.Style(self)
        try:
            style.theme_use("vista")
        except Exception:
            pass
        style.configure("TFrame", background="#F5F7FA")
        style.configure("TLabel", background="#F5F7FA", foreground="#1E293B", font=("Segoe UI", 9))
        style.configure("Title.TLabel", background="#F5F7FA", foreground="#0F172A", font=("Segoe UI", 12, "bold"))
        style.configure("Section.TLabel", background="#F5F7FA", foreground="#0F172A", font=("Segoe UI", 9, "bold"))
        style.configure("Hint.TLabel", background="#F5F7FA", foreground="#475569", font=("Segoe UI", 9))
        style.configure("Accent.TButton", font=("Segoe UI", 9, "bold"))

    def _bind_clipboard_shortcuts(self):
        def on_ctrl_key(event):
            w = event.widget
            if not isinstance(w, (tk.Entry, ttk.Entry, tk.Text)):
                return
            kc = event.keycode
            if kc == 86:
                w.event_generate("<<Paste>>")
                return "break"
            if kc == 67:
                w.event_generate("<<Copy>>")
                return "break"
            if kc == 88:
                w.event_generate("<<Cut>>")
                return "break"
            if kc == 65:
                if isinstance(w, tk.Text):
                    w.tag_add("sel", "1.0", "end-1c")
                else:
                    w.selection_range(0, "end")
                    w.icursor("end")
                return "break"

        self.bind_all("<Control-KeyPress>", on_ctrl_key)

        ctx_menu = tk.Menu(self, tearoff=0)
        ctx_menu.add_command(label="Вставить", command=lambda: self.focus_get().event_generate("<<Paste>>"))
        ctx_menu.add_command(label="Копировать", command=lambda: self.focus_get().event_generate("<<Copy>>"))
        ctx_menu.add_command(label="Вырезать", command=lambda: self.focus_get().event_generate("<<Cut>>"))
        ctx_menu.add_separator()
        ctx_menu.add_command(label="Выделить всё", command=self._select_all_focused)

        def show_menu(event):
            w = event.widget
            if isinstance(w, (tk.Entry, ttk.Entry, tk.Text)):
                w.focus_set()
                ctx_menu.tk_popup(event.x_root, event.y_root)

        self.bind_all("<Button-3>", show_menu)

    def _select_all_focused(self):
        w = self.focus_get()
        if isinstance(w, tk.Text):
            w.tag_add("sel", "1.0", "end-1c")
        elif isinstance(w, (tk.Entry, ttk.Entry)):
            w.selection_range(0, "end")
            w.icursor("end")

    def _build_ui(self):
        top = ttk.Frame(self, padding=(14, 10, 14, 4))
        top.pack(fill="x")
        ttk.Label(top, text="OpenWrt VPN Master — Установщик и Менеджер роутера", style="Title.TLabel").pack(side="left")
        ttk.Button(top, text="О программе", command=self.show_about_dialog).pack(side="right")
        ttk.Button(top, text="Как это работает?", command=lambda: self.show_welcome_dialog(first_run=False)).pack(side="right", padx=(0, 5))
        ttk.Button(top, text="Обновления", command=self.on_check_updates).pack(side="right", padx=(0, 5))
        ttk.Button(top, text="Ярлык на рабочий стол", command=self.on_create_shortcut).pack(side="right", padx=(0, 5))

        conn_bar = ttk.Frame(self, padding=(14, 0, 14, 6))
        conn_bar.pack(fill="x")
        ttk.Label(conn_bar, text="IP:").pack(side="left")
        self.host_var = tk.StringVar(value="192.168.1.1")
        ttk.Entry(conn_bar, textvariable=self.host_var, width=15).pack(side="left", padx=(4, 4))
        ttk.Button(conn_bar, text="Найти IP", command=self.on_detect_gateway).pack(side="left", padx=(0, 10))
        ttk.Label(conn_bar, text="Логин:").pack(side="left")
        self.user_var = tk.StringVar(value="root")
        ttk.Entry(conn_bar, textvariable=self.user_var, width=8).pack(side="left", padx=(4, 10))
        ttk.Label(conn_bar, text="Пароль:").pack(side="left")
        self.pass_var = tk.StringVar(value="")
        self.pass_entry = ttk.Entry(conn_bar, textvariable=self.pass_var, width=14, show="•")
        self.pass_entry.pack(side="left", padx=(4, 2))
        self.pass_entry.bind("<Return>", lambda _e: self.on_load_all())
        self.btn_eye = ttk.Button(conn_bar, text="👁", width=3, command=self._toggle_pass_visibility)
        self.btn_eye.pack(side="left", padx=(0, 8))
        self.remember_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            conn_bar,
            text="Запомнить",
            variable=self.remember_var,
            command=self.on_remember_toggle,
        ).pack(side="left", padx=(0, 10))
        self.btn_connect_all = ttk.Button(conn_bar, text="Подключиться / Обновить", style="Accent.TButton", command=self.on_load_all)
        self.btn_connect_all.pack(side="left")

        # Живая плашка статуса VPN и быстрой паузы/включения
        health_wrap = tk.Frame(self, bg="#FFFFFF", highlightbackground="#CBD5E1", highlightthickness=1)
        health_wrap.pack(fill="x", padx=14, pady=(0, 8))
        self.health_lbl = tk.Label(
            health_wrap,
            text="⚪ Не подключено к роутеру — введите пароль и нажмите «Подключиться / Обновить» или «1. Проверить роутер»",
            bg="#FFFFFF",
            fg="#334155",
            font=("Segoe UI", 9, "bold"),
            anchor="w",
            padx=10,
            pady=6,
        )
        self.health_lbl.pack(side="left", fill="x", expand=True)
        self.btn_toggle_vpn = ttk.Button(
            health_wrap,
            text="⏸ Пауза VPN",
            command=self.on_toggle_vpn,
            state="disabled",
        )
        self.btn_toggle_vpn.pack(side="right", padx=(4, 8), pady=4)
        self.btn_diag_dns = ttk.Button(
            health_wrap,
            text="🛠 Диагностика и починка DNS",
            command=self.on_open_diagnostics,
        )
        self.btn_diag_dns.pack(side="right", padx=(4, 0), pady=4)

        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True, padx=14, pady=(0, 8))

        self._build_tab_wizard()
        self._build_tab_domains()
        self._build_tab_profile()
        self._build_tab_guide()

        self.status_var = tk.StringVar(value="Введите IP и пароль роутера, затем нажмите «1. Проверить роутер» или «Подключиться / Обновить».")
        ttk.Label(self, textvariable=self.status_var, padding=(14, 4, 14, 8), style="Hint.TLabel").pack(fill="x")

    # ---------------- TAB 1: INSTALL WIZARD ----------------
    def _build_tab_wizard(self):
        tab = ttk.Frame(self.nb, padding=10)
        self.nb.add(tab, text="  Мастер установки  ")

        left = ttk.Frame(tab)
        left.pack(side="left", fill="both", expand=True, padx=(0, 12))

        # Step 1: Pre-flight
        s1_row = ttk.Frame(left)
        s1_row.pack(fill="x", pady=(0, 4))
        ttk.Label(s1_row, text="Шаг 1. Проверка совместимости роутера (только чтение):", style="Section.TLabel").pack(side="left")
        self.btn_preflight = ttk.Button(s1_row, text="1. Проверить роутер", style="Accent.TButton", command=self.on_preflight)
        self.btn_preflight.pack(side="right")

        self.preflight_box = tk.Text(left, height=7, font=("Segoe UI", 9), bg="#FFFFFF", fg="#0F172A", relief="solid", bd=1, padx=8, pady=6)
        self.preflight_box.insert("1.0", "Нажмите «1. Проверить роутер», чтобы безопасно проверить модель, OpenWrt, процессор, флеш-память и RAM.")
        self.preflight_box.configure(state="disabled")
        self.preflight_box.pack(fill="x", pady=(0, 10))

        # Step 2: VPN subscription
        ttk.Label(left, text="Шаг 2. Ваша подписка VPN (Hiddify SUB / v2rayN) или vless://:", style="Section.TLabel").pack(anchor="w")
        sub_row = ttk.Frame(left)
        sub_row.pack(fill="x", pady=(4, 4))
        self.wiz_sub_var = tk.StringVar(value="")
        ttk.Entry(sub_row, textvariable=self.wiz_sub_var).pack(side="left", fill="x", expand=True, padx=(0, 6))
        self.btn_wiz_check_sub = ttk.Button(sub_row, text="Проверить подписку", command=self.on_wiz_check_sub)
        self.btn_wiz_check_sub.pack(side="left", padx=(0, 4))
        ttk.Button(sub_row, text="Вставить vless://", command=self.on_wiz_paste_vless).pack(side="left")
        self.wiz_sub_lbl = ttk.Label(left, text="Подписка пока не загружена.", style="Hint.TLabel")
        self.wiz_sub_lbl.pack(anchor="w", pady=(0, 10))

        # Step 3: Network & Wi-Fi mode
        ttk.Label(left, text="Шаг 3. Режим подключения роутера и сеть:", style="Section.TLabel").pack(anchor="w")
        self.wiz_topo_var = tk.StringVar(value="main")
        ttk.Radiobutton(
            left,
            text="Основной роутер — оставить текущие IP и Wi-Fi без изменений (самый простой вариант)",
            variable=self.wiz_topo_var,
            value="main",
            command=self._toggle_cascade_fields,
        ).pack(anchor="w", pady=(2, 1))
        ttk.Radiobutton(
            left,
            text="Второй роутер каскадом — сменить LAN IP (например 192.168.2.1) и настроить Wi-Fi",
            variable=self.wiz_topo_var,
            value="cascade",
            command=self._toggle_cascade_fields,
        ).pack(anchor="w", pady=(1, 4))

        self.cascade_frame = ttk.Frame(left, padding=(18, 4, 0, 8))
        self.cascade_frame.pack(fill="x")
        ttk.Label(self.cascade_frame, text="Новый IP:").grid(row=0, column=0, sticky="w")
        self.wiz_lan_ip_var = tk.StringVar(value="192.168.2.1")
        self.e_wiz_ip = ttk.Entry(self.cascade_frame, textvariable=self.wiz_lan_ip_var, width=14)
        self.e_wiz_ip.grid(row=0, column=1, sticky="w", padx=(4, 12))

        ttk.Label(self.cascade_frame, text="Имя Wi-Fi:").grid(row=0, column=2, sticky="w")
        self.wiz_ssid_var = tk.StringVar(value="Home_VPN")
        self.e_wiz_ssid = ttk.Entry(self.cascade_frame, textvariable=self.wiz_ssid_var, width=16)
        self.e_wiz_ssid.grid(row=0, column=3, sticky="w", padx=(4, 12))

        ttk.Label(self.cascade_frame, text="Пароль Wi-Fi:").grid(row=0, column=4, sticky="w")
        self.wiz_wkey_var = tk.StringVar(value="")
        self.e_wiz_wkey = ttk.Entry(self.cascade_frame, textvariable=self.wiz_wkey_var, width=14)
        self.e_wiz_wkey.grid(row=0, column=5, sticky="w", padx=(4, 0))
        self._toggle_cascade_fields()

        # Step 4: Routing mode & XHTTP mode
        opt_row = ttk.Frame(left)
        opt_row.pack(fill="x", pady=(4, 8))
        ttk.Label(opt_row, text="Маршрутизация:").pack(side="left")
        self.wiz_mode_combo = ttk.Combobox(
            opt_row,
            state="readonly",
            width=36,
            values=[
                "Выборочно (заблокированные + AI)",
                "Весь зарубежный трафик (кроме .ru / .рф)",
                "Весь трафик (100% всё через VPN)",
            ],
        )
        self.wiz_mode_combo.current(0)
        self.wiz_mode_combo.pack(side="left", padx=(6, 14))

        ttk.Label(opt_row, text="XHTTP:").pack(side="left")
        self.wiz_xhttp_combo = ttk.Combobox(
            opt_row,
            state="readonly",
            width=18,
            values=["auto (быстрее)", "packet-up (CDN)"],
        )
        self.wiz_xhttp_combo.current(0)
        self.wiz_xhttp_combo.pack(side="left", padx=(6, 0))

        # Step 4b: Thematic domain preset groups for fresh install
        preset_row = ttk.Frame(left)
        preset_row.pack(fill="x", pady=(0, 8))
        ttk.Label(preset_row, text="Стартовый список сайтов:").pack(side="left")
        ttk.Button(
            preset_row,
            text="Выбрать группы сервисов...",
            command=lambda: self._open_preset_groups_dialog(mode="wizard"),
        ).pack(side="left", padx=(6, 8))
        self.wiz_presets_lbl = ttk.Label(preset_row, text="", style="Hint.TLabel")
        self.wiz_presets_lbl.pack(side="left")
        self._update_wiz_presets_label()

        # Action buttons
        act_row = ttk.Frame(left)
        act_row.pack(fill="x", pady=(6, 0))
        self.btn_install = ttk.Button(
            act_row,
            text="Установить и настроить VPN на роутере",
            style="Accent.TButton",
            command=self.on_install_vpn,
        )
        self.btn_install.pack(side="left", ipady=6, ipadx=10)

        self.btn_uninstall = ttk.Button(
            act_row,
            text="Откатить всё / Удалить VPN",
            command=self.on_uninstall_vpn,
        )
        self.btn_uninstall.pack(side="right", ipady=6, ipadx=6)

        # Right column: live installation log
        right = ttk.Frame(tab, width=300)
        right.pack(side="right", fill="both")
        right.pack_propagate(False)
        ttk.Label(right, text="Журнал выполнения:", style="Section.TLabel").pack(anchor="w", pady=(0, 4))
        self.log_box = tk.Text(right, font=("Consolas", 8), bg="#0F172A", fg="#E2E8F0", relief="solid", bd=1, padx=8, pady=6, wrap="word")
        lsb = ttk.Scrollbar(right, orient="vertical", command=self.log_box.yview)
        self.log_box.configure(yscrollcommand=lsb.set, state="disabled")
        self.log_box.pack(side="left", fill="both", expand=True)
        lsb.pack(side="right", fill="y")

    def _toggle_cascade_fields(self):
        st = "normal" if self.wiz_topo_var.get() == "cascade" else "disabled"
        for e in (self.e_wiz_ip, self.e_wiz_ssid, self.e_wiz_wkey):
            e.configure(state=st)

    def _append_log(self, msg: str):
        self.log_box.configure(state="normal")
        self.log_box.insert("end", msg + "\n")
        self.log_box.see("end")
        self.log_box.configure(state="disabled")

    # ---------------- TAB 2: DOMAINS ----------------
    def _build_tab_domains(self):
        tab_main = ttk.Frame(self.nb, padding=10)
        self.nb.add(tab_main, text="  Список доменов VPN  ")

        left = ttk.Frame(tab_main)
        left.pack(side="left", fill="both", expand=True, padx=(0, 10))

        search_row = ttk.Frame(left)
        search_row.pack(fill="x", pady=(0, 6))
        ttk.Label(search_row, text="Поиск:").pack(side="left")
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *_: self._refresh_domains_listbox())
        ttk.Entry(search_row, textvariable=self.search_var).pack(side="left", fill="x", expand=True, padx=(6, 8))
        self.count_lbl = ttk.Label(search_row, text="Всего: 0", style="Hint.TLabel")
        self.count_lbl.pack(side="right")

        list_frame = ttk.Frame(left)
        list_frame.pack(fill="both", expand=True)
        self.listbox = tk.Listbox(
            list_frame,
            selectmode="extended",
            font=("Consolas", 10),
            bg="#FFFFFF",
            fg="#0F172A",
            selectbackground="#2563EB",
            selectforeground="#FFFFFF",
            relief="solid",
            bd=1,
        )
        sb = ttk.Scrollbar(list_frame, orient="vertical", command=self.listbox.yview)
        self.listbox.configure(yscrollcommand=sb.set)
        self.listbox.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

        left_btns = ttk.Frame(left)
        left_btns.pack(fill="x", pady=(6, 0))
        ttk.Button(left_btns, text="Удалить выбранные", command=self.on_delete_domains).pack(side="left")
        ttk.Button(left_btns, text="Проверить выбранный", command=self.on_check_selected).pack(side="left", padx=(6, 0))
        ttk.Button(left_btns, text="Экспорт (.txt)", command=self.on_export_domains).pack(side="right")
        ttk.Button(left_btns, text="Импорт (.txt)", command=self.on_import_domains).pack(side="right", padx=(0, 6))

        right = ttk.Frame(tab_main, width=340)
        right.pack(side="right", fill="y")
        right.pack_propagate(False)

        ttk.Label(right, text="Добавить домены (по одному на строку):", style="Section.TLabel").pack(anchor="w")
        ttk.Label(
            right,
            text="Можно вставлять целые ссылки из браузера\n(например: https://2ip.io/ru/ — очистится само).",
            style="Hint.TLabel",
            justify="left",
        ).pack(anchor="w", pady=(2, 6))

        self.add_text = tk.Text(right, height=8, font=("Consolas", 10), bg="#FFFFFF", fg="#0F172A", relief="solid", bd=1)
        self.add_text.pack(fill="x")

        add_btn_row = ttk.Frame(right)
        add_btn_row.pack(fill="x", pady=(6, 6))
        ttk.Button(add_btn_row, text="Вставить из буфера", command=self.on_paste_domains).pack(
            side="left", fill="x", expand=True, padx=(0, 4)
        )
        ttk.Button(add_btn_row, text="+ Добавить в список", command=self.on_add_domains).pack(
            side="right", fill="x", expand=True, padx=(4, 0)
        )
        ttk.Button(
            right,
            text="+ Выбрать из готовых наборов (YouTube, AI, соцсети...)",
            command=lambda: self._open_preset_groups_dialog(mode="domains_tab"),
        ).pack(fill="x", pady=(0, 10))

        ttk.Separator(right, orient="horizontal").pack(fill="x", pady=4)

        ttk.Label(right, text="Быстрая проверка сайта на роутере:", style="Section.TLabel").pack(anchor="w", pady=(6, 2))
        chk_row = ttk.Frame(right)
        chk_row.pack(fill="x")
        self.check_var = tk.StringVar(value="2ip.io")
        ttk.Entry(chk_row, textvariable=self.check_var).pack(side="left", fill="x", expand=True, padx=(0, 6))
        ttk.Button(chk_row, text="Проверить", command=self.on_check_input).pack(side="right")
        self.check_res_lbl = ttk.Label(right, text="", style="Hint.TLabel", wraplength=320, justify="left")
        self.check_res_lbl.pack(anchor="w", pady=(4, 12))

        ttk.Separator(right, orient="horizontal").pack(fill="x", pady=4)

        self.btn_save_domains = ttk.Button(
            right,
            text="Сохранить и применить домены на роутере",
            style="Accent.TButton",
            command=self.on_save_domains,
        )
        self.btn_save_domains.pack(fill="x", pady=(10, 4), ipady=5)

    # ---------------- TAB 3: PROFILE, LOCATIONS & MODE ----------------
    def _build_tab_profile(self):
        tab_prof = ttk.Frame(self.nb, padding=10)
        self.nb.add(tab_prof, text="  Профиль, локация и режим  ")

        ttk.Label(tab_prof, text="1. Обновление профиля VPN (подписка Hiddify / v2rayN или vless://):", style="Section.TLabel").pack(anchor="w")

        url_row = ttk.Frame(tab_prof)
        url_row.pack(fill="x", pady=(4, 6))
        ttk.Label(url_row, text="Ссылка подписки:").pack(side="left")
        self.sub_url_var = tk.StringVar(value="")
        ttk.Entry(url_row, textvariable=self.sub_url_var).pack(side="left", fill="x", expand=True, padx=(6, 6))
        self.btn_fetch_sub = ttk.Button(url_row, text="Загрузить по ссылке", command=self.on_fetch_subscription)
        self.btn_fetch_sub.pack(side="left", padx=(0, 4))
        ttk.Button(url_row, text="Из файла...", command=self.on_load_profile_file).pack(side="left", padx=(0, 4))
        ttk.Button(url_row, text="Вставить vless://", command=self.on_paste_vless_dialog).pack(side="left")

        ttk.Separator(tab_prof, orient="horizontal").pack(fill="x", pady=6)

        mid = ttk.Frame(tab_prof)
        mid.pack(fill="both", expand=True)

        left_loc = ttk.Frame(mid)
        left_loc.pack(side="left", fill="both", expand=True, padx=(0, 12))
        loc_head = ttk.Frame(left_loc)
        loc_head.pack(fill="x", pady=(0, 4))
        ttk.Label(loc_head, text="2. Выбор локации VPN (выделите нужную строку):", style="Section.TLabel").pack(side="left")
        self.btn_ping_nodes = ttk.Button(loc_head, text="Замерить пинг всех стран", command=self.on_ping_nodes)
        self.btn_ping_nodes.pack(side="right")

        tree_wrap = ttk.Frame(left_loc)
        tree_wrap.pack(fill="both", expand=True)
        cols = ("mode", "name", "server", "transport", "ping")
        self.loc_tree = ttk.Treeview(tree_wrap, columns=cols, show="headings", selectmode="browse", height=9)
        self.loc_tree.heading("mode", text="Режим / ID")
        self.loc_tree.heading("name", text="Локация / Название")
        self.loc_tree.heading("server", text="Сервер")
        self.loc_tree.heading("transport", text="Протокол")
        self.loc_tree.heading("ping", text="Пинг")
        self.loc_tree.column("mode", width=85, anchor="w")
        self.loc_tree.column("name", width=185, anchor="w")
        self.loc_tree.column("server", width=155, anchor="w")
        self.loc_tree.column("transport", width=115, anchor="w")
        self.loc_tree.column("ping", width=80, anchor="center")

        tsb = ttk.Scrollbar(tree_wrap, orient="vertical", command=self.loc_tree.yview)
        self.loc_tree.configure(yscrollcommand=tsb.set)
        self.loc_tree.pack(side="left", fill="both", expand=True)
        tsb.pack(side="right", fill="y")

        right_loc = ttk.Frame(mid, width=250)
        right_loc.pack(side="right", fill="y")
        right_loc.pack_propagate(False)

        ttk.Label(right_loc, text="3. Применение локации:", style="Section.TLabel").pack(anchor="w", pady=(0, 6))
        ttk.Label(right_loc, text="Режим XHTTP:").pack(anchor="w")
        self.xhttp_combo = ttk.Combobox(
            right_loc,
            state="readonly",
            values=["auto (быстрее, прямой сервер)", "packet-up (если за Cloudflare)", "как в профиле"],
        )
        self.xhttp_combo.current(0)
        self.xhttp_combo.pack(fill="x", pady=(2, 10))

        self.btn_apply_profile = ttk.Button(
            right_loc, text="Применить профиль и локацию", style="Accent.TButton", command=self.on_apply_profile
        )
        self.btn_apply_profile.pack(fill="x", ipady=5, pady=(0, 6))

        self.current_loc_lbl = ttk.Label(right_loc, text="Выбрано: —", style="Hint.TLabel", wraplength=240, justify="left")
        self.current_loc_lbl.pack(anchor="w", pady=(0, 10))

        ttk.Separator(right_loc, orient="horizontal").pack(fill="x", pady=4)

        self.btn_check_exit = ttk.Button(right_loc, text="Проверить текущий IP / страну", command=self.on_check_exit_ip)
        self.btn_check_exit.pack(fill="x", pady=(6, 6))
        self.exit_ip_lbl = ttk.Label(right_loc, text="", style="Hint.TLabel", wraplength=240, justify="left")
        self.exit_ip_lbl.pack(anchor="w")

        ttk.Separator(tab_prof, orient="horizontal").pack(fill="x", pady=(8, 6))
        mode_box = ttk.Frame(tab_prof)
        mode_box.pack(fill="x")
        ttk.Label(mode_box, text="4. Режим маршрутизации всего роутера:", style="Section.TLabel").pack(anchor="w", pady=(0, 4))

        mode_row = ttk.Frame(mode_box)
        mode_row.pack(fill="x")
        radios = ttk.Frame(mode_row)
        radios.pack(side="left", fill="x", expand=True)

        self.mode_var = tk.StringVar(value="selective")
        ttk.Radiobutton(
            radios,
            text="Выборочно (только домены из вкладки «Список доменов» — максимум скорости и экономия трафика)",
            variable=self.mode_var,
            value="selective",
        ).pack(anchor="w", pady=1)
        ttk.Radiobutton(
            radios,
            text="Весь зарубежный трафик через VPN (всё .ru / .рф / .su / .by — напрямую)",
            variable=self.mode_var,
            value="all_except_ru",
        ).pack(anchor="w", pady=1)
        ttk.Radiobutton(
            radios,
            text="Весь трафик через VPN (100% всё, включая .ru и прямые IP)",
            variable=self.mode_var,
            value="all",
        ).pack(anchor="w", pady=1)

        self.btn_apply_mode = ttk.Button(mode_row, text="Применить режим", style="Accent.TButton", command=self.on_apply_routing_mode)
        self.btn_apply_mode.pack(side="right", padx=(10, 0), ipady=6)

    # ---------------- TAB 4: GUIDE ----------------
    def _build_tab_guide(self):
        tab_guide = ttk.Frame(self.nb, padding=10)
        self.nb.add(tab_guide, text="  Инструкция и памятка  ")

        guide_box = tk.Text(
            tab_guide, wrap="word", font=("Segoe UI", 10), bg="#FFFFFF", fg="#1E293B", relief="solid", bd=1, padx=12, pady=10
        )
        gsb = ttk.Scrollbar(tab_guide, orient="vertical", command=guide_box.yview)
        guide_box.configure(yscrollcommand=gsb.set)
        guide_box.insert("1.0", GUIDE_TEXT.strip())
        guide_box.configure(state="disabled")
        guide_box.pack(side="left", fill="both", expand=True)
        gsb.pack(side="right", fill="y")

    # ---------------- SHARED HELPERS ----------------
    def _client(self):
        return core.RouterClient(self.host_var.get(), self.user_var.get(), self.pass_var.get())

    def _set_busy(self, busy: bool, msg: str):
        state = "disabled" if busy else "normal"
        for btn in (
            self.btn_connect_all,
            self.btn_preflight,
            self.btn_wiz_check_sub,
            self.btn_install,
            self.btn_uninstall,
            self.btn_save_domains,
            self.btn_fetch_sub,
            self.btn_apply_profile,
            self.btn_check_exit,
            self.btn_apply_mode,
            self.btn_ping_nodes,
        ):
            btn.configure(state=state)
        if busy:
            self.btn_toggle_vpn.configure(state="disabled")
        else:
            self.btn_toggle_vpn.configure(
                state="normal" if self.router_health.get("xray_installed") else "disabled"
            )
        self.status_var.set(msg)

    def _update_health_banner(self):
        h = self.router_health or {}
        mode_labels = {"selective": "Выборочно", "all_except_ru": "Весь зарубежный", "all": "100% весь трафик"}
        mem_txt = f"  |  Свободно ОЗУ: {h.get('mem_avail_mb')} МБ" if h.get("mem_avail_mb") else ""
        if not h.get("xray_installed"):
            self.health_lbl.configure(
                text=f"🔵 Подключено ({self.host_var.get()} — {h.get('model', 'OpenWrt')}): VPN ещё не установлен{mem_txt}",
                fg="#1D4ED8",
            )
            self.btn_toggle_vpn.configure(text="⏸ Пауза VPN", state="disabled")
        elif h.get("xray_running"):
            self.health_lbl.configure(
                text=(
                    f"🟢 VPN работает ({self.host_var.get()})  |  "
                    f"Режим: {mode_labels.get(self.routing_mode, self.routing_mode)} ({len(self.domains)} доменов){mem_txt}"
                ),
                fg="#15803D",
            )
            self.btn_toggle_vpn.configure(text="⏸ Пауза VPN", state="normal")
        else:
            self.health_lbl.configure(
                text=f"🟠 VPN на паузе ({self.host_var.get()}): весь трафик идёт напрямую{mem_txt}",
                fg="#B45309",
            )
            self.btn_toggle_vpn.configure(text="▶ Включить VPN", state="normal")

    def on_toggle_vpn(self):
        if not self.router_health.get("xray_installed"):
            return
        want_enable = not self.router_health.get("xray_running", False)
        act_txt = "Включаю VPN и восстанавливаю правила маршрутизации..." if want_enable else "Ставлю VPN на паузу (весь трафик напрямую)..."
        self._set_busy(True, act_txt)

        def worker():
            try:
                health = self._client().set_vpn_enabled(want_enable)
                self.after(0, lambda h=health, en=want_enable: self._on_vpn_toggled(h, en))
            except Exception as exc:
                err_msg = str(exc)
                self.after(0, lambda m=err_msg: self._on_error("Не удалось переключить состояние VPN", m))

        threading.Thread(target=worker, daemon=True).start()

    def _on_vpn_toggled(self, health, enabled):
        self.router_health = health
        self._update_health_banner()
        msg = (
            "VPN снова включён! Кэш DNS Windows очищен."
            if enabled
            else "VPN поставлен на паузу (все настройки сохранены, трафик идёт напрямую)."
        )
        self._set_busy(False, msg)

    # ---------------- DNS & VPN DIAGNOSTICS + AUTO-REPAIR ----------------
    def on_open_diagnostics(self):
        dlg = tk.Toplevel(self)
        dlg.title("Диагностика и починка DNS / VPN (ПК + Роутер)")
        dlg.geometry("760x560")
        dlg.minsize(660, 460)
        dlg.resizable(True, True)
        dlg.configure(bg="#F5F7FA")
        dlg.transient(self)
        dlg.grab_set()

        state = {"adapter": "", "if_index": 0, "busy": False}

        # Нижняя панель кнопок — упаковывается первой, чтобы никогда не обрезалась
        foot = ttk.Frame(dlg, padding=(14, 8, 14, 14))
        foot.pack(side="bottom", fill="x")

        btn_repair_router = ttk.Button(
            foot,
            text="Починить на роутере + очистить кэш ПК",
            style="Accent.TButton",
        )
        btn_repair_router.pack(side="left", ipadx=6, ipady=3)

        btn_reset_win_dns = ttk.Button(
            foot,
            text="Сбросить DNS Windows на авто",
            state="disabled",
        )
        btn_reset_win_dns.pack(side="left", padx=(8, 0), ipady=3)

        btn_chrome_help = ttk.Button(
            foot,
            text="Памятка Chrome / Edge",
        )
        btn_chrome_help.pack(side="left", padx=(8, 0), ipady=3)

        ttk.Button(foot, text="Закрыть", command=dlg.destroy).pack(side="right", ipady=3, ipadx=8)

        # Верхняя панель
        head = ttk.Frame(dlg, padding=(14, 12, 14, 6))
        head.pack(side="top", fill="x")
        ttk.Label(
            head,
            text="Если VPN на роутере включён, но сайты на компьютере открываются напрямую или не грузятся — запустите проверку:",
            style="Section.TLabel",
            wraplength=720,
        ).pack(anchor="w")

        ctrl = ttk.Frame(head)
        ctrl.pack(fill="x", pady=(8, 0))
        ttk.Label(ctrl, text="Тестовый домен из списка VPN:").pack(side="left")
        dom_var = tk.StringVar(value="youtube.com")
        ttk.Entry(ctrl, textvariable=dom_var, width=24).pack(side="left", padx=(6, 8))
        btn_run = ttk.Button(ctrl, text="Проверить снова", style="Accent.TButton")
        btn_run.pack(side="left")
        diag_status = tk.StringVar(value="Выполняю диагностику...")
        ttk.Label(head, textvariable=diag_status, style="Hint.TLabel", wraplength=710).pack(anchor="w", pady=(6, 0))

        # Поле отчёта со скроллбаром и цветовыми тегами
        body = ttk.Frame(dlg, padding=(14, 4, 14, 4))
        body.pack(side="top", fill="both", expand=True)
        out_box = tk.Text(
            body, wrap="word", font=("Segoe UI", 9), bg="#FFFFFF", fg="#0F172A",
            relief="solid", bd=1, padx=12, pady=10
        )
        sb = ttk.Scrollbar(body, orient="vertical", command=out_box.yview)
        out_box.configure(yscrollcommand=sb.set)
        out_box.tag_configure("hdr", font=("Segoe UI", 10, "bold"), foreground="#0F172A")
        out_box.tag_configure("ok", font=("Segoe UI", 9, "bold"), foreground="#15803D")
        out_box.tag_configure("warn", font=("Segoe UI", 9, "bold"), foreground="#B45309")
        out_box.tag_configure("err", font=("Segoe UI", 9, "bold"), foreground="#B91C1C")
        out_box.tag_configure("det", font=("Segoe UI", 9), foreground="#475569")
        out_box.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

        def set_diag_busy(busy: bool, msg: str):
            state["busy"] = busy
            st = "disabled" if busy else "normal"
            btn_run.configure(state=st)
            btn_repair_router.configure(state=st)
            if busy:
                btn_reset_win_dns.configure(state="disabled")
            else:
                btn_reset_win_dns.configure(
                    state="normal" if (state["adapter"] or state["if_index"] > 0) else "disabled"
                )
            diag_status.set(msg)

        def write_report(pc_res, router_res, router_err):
            if not dlg.winfo_exists():
                return
            out_box.configure(state="normal")
            out_box.delete("1.0", "end")

            icons = {"ok": "✅", "warn": "⚠", "err": "❌"}

            out_box.insert("end", "1. Проверка компьютера (Windows)\n", "hdr")
            for level, title, detail in pc_res.get("checks", []):
                out_box.insert("end", f"  {icons.get(level, '•')} {title}\n", level)
                if detail:
                    out_box.insert("end", f"      {detail}\n", "det")

            out_box.insert("end", "\n2. Проверка роутера (OpenWrt)\n", "hdr")
            if router_err:
                out_box.insert("end", f"  ❌ Не удалось подключиться к роутеру по SSH\n", "err")
                out_box.insert("end", f"      {router_err}\n", "det")
            elif router_res:
                for level, title, detail in router_res.get("checks", []):
                    out_box.insert("end", f"  {icons.get(level, '•')} {title}\n", level)
                    if detail:
                        out_box.insert("end", f"      {detail}\n", "det")

            out_box.insert("end", "\n3. Если выше всё зелёное, но в Chrome/Edge старый IP:\n", "hdr")
            out_box.insert(
                "end",
                "      Откройте в браузере chrome://settings/security → отключите «Безопасный DNS (DoH)» "
                "(или выберите «Использовать текущего поставщика услуг»), затем перезапустите браузер.\n",
                "det",
            )
            out_box.configure(state="disabled")

            state["adapter"] = pc_res.get("adapter_name", "")
            state["if_index"] = int(pc_res.get("adapter_index") or 0)
            has_issues = any(
                lvl in ("err", "warn")
                for lvl, _, _ in (pc_res.get("checks", []) + (router_res.get("checks", []) if router_res else []))
            )
            if router_err:
                set_diag_busy(False, "ПК проверен, но к роутеру подключиться не удалось (проверьте пароль).")
            elif has_issues:
                set_diag_busy(False, "Найдены замечания — воспользуйтесь кнопками починки ниже.")
            else:
                set_diag_busy(False, "Всё отлично! И компьютер, и роутер настроены правильно.")

        def run_diag():
            dom, err = core.normalize_domain(dom_var.get())
            if err:
                dom = "youtube.com"
                dom_var.set(dom)
            host = self.host_var.get().strip()
            set_diag_busy(True, "Проверяю ПК и роутер...")

            def worker():
                pc_res = core.diagnose_pc_dns_vpn(host, test_domain=dom)
                router_res, router_err = None, None
                try:
                    router_res = self._client().diagnose_router_dns_vpn(test_domain=dom)
                except Exception as exc:
                    router_err = str(exc)
                self.after(0, lambda p=pc_res, r=router_res, e=router_err: write_report(p, r, e))

            threading.Thread(target=worker, daemon=True).start()

        def do_repair_router():
            set_diag_busy(True, "Чиню время, dnsmasq, nftables и Xray на роутере + чищу кэш ПК...")

            def worker():
                try:
                    out = self._client().repair_router_dns_vpn()
                    self.after(0, lambda o=out: on_repair_ok(o))
                except Exception as exc:
                    err_msg = str(exc)
                    self.after(0, lambda m=err_msg: on_repair_err(m))

            threading.Thread(target=worker, daemon=True).start()

        def on_repair_ok(out):
            if not dlg.winfo_exists():
                return
            messagebox.showinfo(
                "Починка выполнена",
                f"Настройки DNS, часов, файрвола (перехват 53 + блок QUIC/DoH) и Xray на роутере восстановлены!\n"
                f"Кэш DNS Windows очищен.\n\n{out}\n\nСейчас запущу повторную проверку.",
                parent=dlg,
            )
            run_diag()

        def on_repair_err(err_msg):
            if not dlg.winfo_exists():
                return
            set_diag_busy(False, "Ошибка починки на роутере.")
            messagebox.showerror("Ошибка починки", err_msg, parent=dlg)

        def do_reset_win_dns():
            adapter = state.get("adapter", "")
            if_idx = int(state.get("if_index") or 0)
            if not adapter and if_idx <= 0:
                return
            disp = adapter or f"Интерфейс #{if_idx}"
            ok = messagebox.askyesno(
                "Сбросить DNS Windows на авто?",
                f"Сбросить вручную заданные IPv4/IPv6 DNS на адаптере «{disp}»,\n"
                f"чтобы Windows автоматически получала DNS от роутера ({self.host_var.get().strip()})?\n\n"
                "Windows запросит подтверждение прав администратора (UAC).",
                parent=dlg,
            )
            if not ok:
                return
            set_diag_busy(True, f"Сбрасываю DNS адаптера «{disp}» на авто...")

            def worker():
                try:
                    core.reset_windows_adapter_dns_dhcp(adapter, if_idx)
                    self.after(0, on_win_dns_ok)
                except Exception as exc:
                    err_msg = str(exc)
                    self.after(0, lambda m=err_msg: on_win_dns_err(m))

            threading.Thread(target=worker, daemon=True).start()

        def on_win_dns_ok():
            if not dlg.winfo_exists():
                return
            messagebox.showinfo(
                "DNS Windows сброшен",
                f"DNS адаптера «{state['adapter']}» переведён в режим автоматического получения от роутера.\n"
                "Кэш DNS Windows очищен. Запускаю повторную проверку.",
                parent=dlg,
            )
            run_diag()

        def on_win_dns_err(err_msg):
            if not dlg.winfo_exists():
                return
            set_diag_busy(False, "Сброс DNS Windows отменён или не удался.")
            messagebox.showwarning("Сброс DNS Windows", err_msg, parent=dlg)

        def show_chrome_help():
            msg = (
                "Почему браузер (Chrome / Edge / Яндекс) иногда показывает старый IP, "
                "даже когда VPN на роутере работает:\n\n"
                "1. Встроенный «Безопасный DNS (DoH)» шифрует DNS-запросы браузера мимо роутера.\n"
                "   • Откройте в адресной строке: chrome://settings/security\n"
                "   • В пункте «Использовать безопасный DNS» выберите «С текущим поставщиком услуг» "
                "или временно выключите этот переключатель.\n\n"
                "2. Внутренний DNS-кэш браузера держит старый IP до перезапуска.\n"
                "   • Откройте: chrome://net-internals/#dns → нажмите «Clear host cache»\n"
                "   • Либо просто полностью закройте и заново откройте браузер.\n\n"
                "Скопировать «chrome://settings/security» в буфер обмена?"
            )
            if messagebox.askyesno("Памятка для Chrome / Edge", msg, parent=dlg):
                self.clipboard_clear()
                self.clipboard_append("chrome://settings/security")
                diag_status.set("Скопировано в буфер: chrome://settings/security")

        btn_run.configure(command=run_diag)
        btn_repair_router.configure(command=do_repair_router)
        btn_reset_win_dns.configure(command=do_reset_win_dns)
        btn_chrome_help.configure(command=show_chrome_help)

        dlg.after(100, run_diag)

    def _on_error(self, title, detail):
        self._set_busy(False, f"Ошибка: {title}")
        messagebox.showerror(
            title,
            f"{detail}\n\nПроверьте IP роутера, пароль и подключение ПК к сети роутера.",
        )

    def _protected_hosts(self):
        hosts = set()
        for n in self.nodes + self.wizard_nodes:
            for h in (n.get("host", ""), n.get("sni", "")):
                if h and not core.is_ipv4(h):
                    hosts.add(h.lower())
        return hosts

    # ---------------- WIZARD ACTIONS ----------------
    def on_preflight(self):
        host = self.host_var.get().strip()
        self._set_busy(True, f"Проверяю роутер {host} (только чтение)...")
        self._append_log(f"--- Проверка {host} ---")

        def worker():
            try:
                res = self._client().preflight_check()
                self.after(0, lambda r=res: self._on_preflight_done(r))
            except Exception as exc:
                err_str = str(exc)
                err_name = type(exc).__name__
                self._dispatch_ssh_error(host, err_name, err_str)

        threading.Thread(target=worker, daemon=True).start()

    def _dispatch_ssh_error(self, host, err_name, err_str):
        low = err_str.lower()
        if "Authentication" in err_name or "Authentication" in err_str:
            self.after(0, lambda m=err_str: self._on_preflight_auth_error(host, m))
        elif "banner" in low or "eof" in low or "reset" in low or "closed by remote" in low:
            self.after(0, lambda m=err_str: self._on_preflight_ssh_busy(host, m))
        else:
            probe = core.probe_router_web(host)
            self.after(0, lambda m=err_str, p=probe: self._on_preflight_no_ssh(host, m, p))

    def _on_preflight_ssh_busy(self, host, err_str):
        self._set_busy(False, f"SSH-сервер на {host} временно сбросил соединение.")
        self._append_log(f"SSH reset/banner error: {err_str}")
        msg = (
            f"Порт SSH (22) на роутере {host} ОТКРЫТ, но SSH-сервер роутера (Dropbear) сбросил соединение.\n\n"
            "Обычно это происходит, если:\n"
            "• На компьютере открыто ещё одно окно этой программы или другой SSH-клиент.\n"
            "• Сработал встроенный лимит одновременных попыток входа на роутере (5 подключений).\n\n"
            "Что сделать:\n"
            "1. Закройте лишние копии программы / SSH-окна и подождите 10–15 секунд.\n"
            "2. Нажмите «1. Проверить роутер» или «Подключиться / Обновить» ещё раз.\n\n"
            f"Техническая деталь: {err_str}"
        )
        self.preflight_box.configure(state="normal")
        self.preflight_box.delete("1.0", "end")
        self.preflight_box.insert("1.0", "⚠ " + msg)
        self.preflight_box.configure(state="disabled")
        messagebox.showwarning("SSH-сервер временно занят", msg)

    def _on_preflight_auth_error(self, host, err_str):
        self._set_busy(False, "Неверный логин или пароль SSH.")
        self._append_log(f"SSH auth error: {err_str}")
        msg = (
            f"Роутер {host} отвечает по SSH (вероятно, это OpenWrt!), но пароль не подошёл.\n\n"
            "• Введите пароль от веб-интерфейса OpenWrt (LuCI) в поле «Пароль» сверху.\n"
            "• Если вы ещё не задавали пароль на новом OpenWrt — оставьте поле «Пароль» пустым."
        )
        self.preflight_box.configure(state="normal")
        self.preflight_box.delete("1.0", "end")
        self.preflight_box.insert("1.0", "⚠ " + msg)
        self.preflight_box.configure(state="disabled")
        messagebox.showwarning("Неверный пароль", msg)

    def _on_preflight_no_ssh(self, host, err_str, probe):
        self.preflight = None
        self._set_busy(False, probe["title"])
        self._append_log(f"SSH недоступен ({err_str}). Веб-диагностика: {probe['kind']} — {probe['title']}")
        full_text = f"ℹ {probe['title']}\n\n{probe['advice']}"
        self.preflight_box.configure(state="normal")
        self.preflight_box.delete("1.0", "end")
        self.preflight_box.insert("1.0", full_text)
        self.preflight_box.configure(state="disabled")
        self._show_advice_dialog(probe)

    def _show_advice_dialog(self, probe):
        dlg = tk.Toplevel(self)
        dlg.title("Результат проверки роутера")
        dlg.geometry("660x420")
        dlg.minsize(560, 340)
        dlg.resizable(True, True)
        dlg.configure(bg="#F5F7FA")
        dlg.transient(self)
        dlg.grab_set()

        btns = ttk.Frame(dlg, padding=(14, 6, 14, 14))
        btns.pack(side="bottom", fill="x")
        if probe["kind"] in ("stock_xiaomi", "stock_other"):
            ttk.Button(
                btns,
                text="Открыть список роутеров OpenWrt (toh.openwrt.org)",
                command=lambda: webbrowser.open("https://toh.openwrt.org"),
            ).pack(side="left")
        elif probe["kind"] == "openwrt_no_ssh":
            host = self.host_var.get().strip()
            ttk.Button(
                btns,
                text=f"Открыть веб-панель роутера (http://{host})",
                command=lambda: webbrowser.open(f"http://{host}"),
            ).pack(side="left")
        ttk.Button(btns, text="Закрыть", style="Accent.TButton", command=dlg.destroy).pack(side="right", ipadx=10)

        ttk.Label(dlg, text=probe["title"], style="Section.TLabel", wraplength=620, padding=(14, 12, 14, 4)).pack(side="top", anchor="w")

        body = ttk.Frame(dlg, padding=(14, 4, 14, 6))
        body.pack(side="top", fill="both", expand=True)
        box = tk.Text(
            body, wrap="word", font=("Segoe UI", 9), bg="#FFFFFF", fg="#1E293B",
            relief="solid", bd=1, padx=12, pady=10
        )
        sb = ttk.Scrollbar(body, orient="vertical", command=box.yview)
        box.configure(yscrollcommand=sb.set)
        box.insert("1.0", probe["advice"])
        box.configure(state="disabled")
        box.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

    def _on_preflight_done(self, res):
        self.preflight = res
        lines = []
        for ok, txt in res["checks"]:
            lines.append(f"{'✅' if ok else '❌'} {txt}")
        if res["ok"]:
            lines.append("\nИТОГ: Роутер полностью готов к безопасной установке VPN!")
            self._append_log("Pre-flight OK: " + res["info"].get("MODEL", ""))
            self._set_busy(False, "Проверка пройдена! Можно загружать подписку и устанавливать VPN.")
        else:
            lines.append("\n⛔ УСТАНОВКА ЗАБЛОКИРОВАНА:\n• " + "\n• ".join(res["blockers"]))
            self._append_log("Pre-flight FAILED: " + "; ".join(res["blockers"]))
            self._set_busy(False, "Роутер не прошёл проверку совместимости (см. список выше).")

        self.preflight_box.configure(state="normal")
        self.preflight_box.delete("1.0", "end")
        self.preflight_box.insert("1.0", "\n".join(lines))
        self.preflight_box.configure(state="disabled")

    def on_wiz_check_sub(self):
        url = self.wiz_sub_var.get().strip()
        if not url.startswith(("http://", "https://")):
            messagebox.showwarning("Ссылка", "Вставьте ссылку подписки, начинающуюся с https:// (или нажмите «Вставить vless://»).")
            return
        self._set_busy(True, "Загружаю и проверяю подписку...")

        def worker():
            try:
                nodes = core.fetch_subscription_url(url)
                if not nodes:
                    raise RuntimeError("В подписке не найдено ни одного узла vless://")
                self.after(0, lambda n=nodes, u=url: self._on_wiz_nodes_ready(n, u))
            except Exception as exc:
                err_msg = str(exc)
                self.after(0, lambda m=err_msg: self._on_error("Не удалось загрузить подписку", m))

        threading.Thread(target=worker, daemon=True).start()

    def on_wiz_paste_vless(self):
        self._open_vless_paste_dialog(target="wizard")

    def _on_wiz_nodes_ready(self, nodes, url=""):
        self.wizard_nodes = nodes
        names = ", ".join(n["name"] for n in nodes[:5])
        if len(nodes) > 5:
            names += f" и ещё {len(nodes) - 5}"
        self.wiz_sub_lbl.configure(text=f"✅ Найдено локаций ({len(nodes)}): {names}")
        self._append_log(f"Подписка OK: {len(nodes)} локаций ({names})")
        if url:
            self.sub_url_var.set(url)
        self._set_busy(False, f"Подписка проверена: найдено локаций — {len(nodes)}.")

    def on_install_vpn(self):
        if not self.preflight:
            messagebox.showwarning("Сначала проверка", "Сначала нажмите «1. Проверить роутер», чтобы убедиться в совместимости.")
            return
        if not self.preflight["ok"]:
            messagebox.showerror("Несовместимый роутер", "Роутер не прошёл проверку:\n• " + "\n• ".join(self.preflight["blockers"]))
            return
        if not self.wizard_nodes:
            messagebox.showwarning("Нет подписки", "Вставьте ссылку подписки VPN и нажмите «Проверить подписку» (или вставьте vless://).")
            return

        cascade_cfg = {"enabled": False}
        if self.wiz_topo_var.get() == "cascade":
            lan_ip = self.wiz_lan_ip_var.get().strip()
            ssid = self.wiz_ssid_var.get().strip()
            wkey = self.wiz_wkey_var.get()
            if not core.is_private_ipv4(lan_ip):
                messagebox.showwarning("Неверный IP", "Введите корректный локальный IP (например, 192.168.2.1).")
                return
            if not ssid:
                messagebox.showwarning("Имя Wi-Fi", "Укажите имя новой Wi-Fi сети (например, Home_VPN).")
                return
            if len(wkey) < 8:
                messagebox.showwarning("Пароль Wi-Fi", "Пароль Wi-Fi должен быть длиной не менее 8 символов.")
                return
            cascade_cfg = {"enabled": True, "lan_ip": lan_ip, "ssid": ssid, "wifi_key": wkey}

        mode_map = {0: "selective", 1: "all_except_ru", 2: "all"}
        routing_mode = mode_map.get(self.wiz_mode_combo.current(), "selective")
        xhttp_override = "auto" if self.wiz_xhttp_combo.current() == 0 else "packet-up"

        confirm_msg = (
            f"Роутер: {self.preflight['info'].get('MODEL')} ({self.host_var.get()})\n"
            f"Локаций VPN: {len(self.wizard_nodes)}\n"
            f"Режим: {self.wiz_mode_combo.get()}\n"
        )
        if cascade_cfg["enabled"]:
            confirm_msg += f"Каскад: новый IP {cascade_cfg['lan_ip']}, Wi-Fi «{cascade_cfg['ssid']}» (потребуется перезагрузка)\n"
        confirm_msg += "\nПеред установкой будет создан бэкап настроек. Начать?"

        if not messagebox.askyesno("Подтверждение установки", confirm_msg):
            return

        self._set_busy(True, "Выполняю установку VPN на роутер...")
        self._append_log("=== НАЧАЛО УСТАНОВКИ ===")

        def log_cb(msg):
            self.after(0, lambda m=msg: self._append_log(m))

        chosen_domains = core.domains_for_preset_keys(self.selected_preset_keys)

        def worker():
            try:
                res = self._client().install_full(
                    preflight=self.preflight,
                    nodes=self.wizard_nodes,
                    sub_url=self.wiz_sub_var.get(),
                    routing_mode=routing_mode,
                    xhttp_override=xhttp_override,
                    cascade_cfg=cascade_cfg,
                    custom_domains=chosen_domains,
                    log_cb=log_cb,
                )
                self.after(0, lambda r=res: self._on_install_done(r, cascade_cfg))
            except Exception as exc:
                err_msg = str(exc)
                self.after(0, lambda m=err_msg: self._on_install_error(m))

        threading.Thread(target=worker, daemon=True).start()

    def _on_install_done(self, res, cascade_cfg):
        self._append_log("=== УСТАНОВКА ЗАВЕРШЕНА УСПЕШНО ===")
        self._set_busy(False, "Установка завершена успешно!")
        if res.get("reboot_needed"):
            new_ip = cascade_cfg["lan_ip"]
            self.host_var.set(new_ip)
            messagebox.showinfo(
                "Готово! Роутер перезагружается",
                f"VPN успешно установлен и настроен!\n\n"
                f"• Бэкап исходных настроек: {res['backup_dir']}\n"
                f"• Роутер перезагружается на новый адрес: {new_ip}\n"
                f"• Через ~1 минуту подключите WAN-порт (синий) к основному роутеру\n"
                f"  и подключайтесь к Wi-Fi «{cascade_cfg['ssid']}».",
            )
        else:
            messagebox.showinfo(
                "Готово!",
                f"VPN успешно установлен и запущен на роутере!\n\n"
                f"• Бэкап исходных настроек: {res['backup_dir']}\n"
                f"• Кэш DNS Windows очищен.\n"
                f"• Перейдите во вкладку «Профиль, локация и режим» для проверки IP и выбора страны.",
            )
            self._offer_desktop_shortcut_once()
            self.on_load_all(auto_switch_tab=True)

    def _offer_desktop_shortcut_once(self):
        try:
            if not os.path.exists(core.desktop_shortcut_path()):
                if messagebox.askyesno(
                    "Создать ярлык на Рабочем столе?",
                    "Создать ярлык «OpenWrt VPN Master» на Рабочем столе, чтобы в будущем "
                    "в 1 клик менять страны, режимы и список доменов?",
                ):
                    core.create_desktop_shortcut()
        except Exception:
            pass

    def _on_install_error(self, detail):
        self._append_log(f"ОШИБКА: {detail}")
        self._on_error("Ошибка установки", detail)

    def on_uninstall_vpn(self):
        if not messagebox.askyesno(
            "Откатить и удалить VPN?",
            f"Удалить Xray, список доменов и все правила VPN с роутера {self.host_var.get()}?\n\n"
            "Настройки IP-адреса и Wi-Fi роутера при этом НЕ изменятся — роутер просто вернётся "
            "к обычной работе без VPN.",
        ):
            return
        self._set_busy(True, "Удаляю VPN и восстанавливаю исходные настройки dnsmasq/firewall...")
        self._append_log("=== ОТКАТ / УДАЛЕНИЕ VPN ===")

        def log_cb(msg):
            self.after(0, lambda m=msg: self._append_log(m))

        def worker():
            try:
                self._client().uninstall_vpn(log_cb=log_cb)
                self.after(0, self._on_uninstall_done)
            except Exception as exc:
                err_msg = str(exc)
                self.after(0, lambda m=err_msg: self._on_error("Ошибка отката", m))

        threading.Thread(target=worker, daemon=True).start()

    def _on_uninstall_done(self):
        self._append_log("=== VPN УДАЛЁН, РОУТЕР ВОССТАНОВЛЕН ===")
        self.router_health["xray_installed"] = False
        self.router_health["xray_running"] = False
        self._update_health_banner()
        self._set_busy(False, "VPN полностью удалён с роутера.")
        messagebox.showinfo("Откат выполнен", "Xray и все правила VPN удалены с роутера.\nРоутер снова работает в обычном режиме.")

    # ---------------- PRESET DOMAIN GROUPS DIALOG ----------------
    def _update_wiz_presets_label(self):
        doms = core.domains_for_preset_keys(self.selected_preset_keys)
        total_groups = len(core.DOMAIN_PRESET_GROUPS)
        self.wiz_presets_lbl.configure(
            text=f"Выбрано групп: {len(self.selected_preset_keys)} из {total_groups} ({len(doms)} доменов)"
        )

    def _open_preset_groups_dialog(self, mode="wizard"):
        """Окно выбора тематических групп доменов (для Мастера установки или вкладки доменов)."""
        dlg = tk.Toplevel(self)
        dlg.title("Выбор тематических групп сервисов (VPN)")
        dlg.geometry("680x500")
        dlg.minsize(580, 420)
        dlg.resizable(True, True)
        dlg.configure(bg="#F5F7FA")
        dlg.transient(self)
        dlg.grab_set()

        # Нижняя панель кнопок — упаковывается первой, чтобы никогда не обрезалась
        foot = ttk.Frame(dlg, padding=(14, 8, 14, 14))
        foot.pack(side="bottom", fill="x")

        summary_var = tk.StringVar(value="")
        ttk.Label(foot, textvariable=summary_var, style="Section.TLabel").pack(side="left")

        group_vars = {}
        init_keys = set(self.selected_preset_keys if mode == "wizard" else core.default_preset_keys())

        def refresh_summary():
            sel_keys = [k for k, v in group_vars.items() if v.get()]
            doms = core.domains_for_preset_keys(sel_keys)
            summary_var.set(f"Выбрано групп: {len(sel_keys)} ({len(doms)} доменов)")

        def set_all(flag):
            for v in group_vars.values():
                v.set(flag)
            refresh_summary()

        def set_default():
            defs = set(core.default_preset_keys())
            for k, v in group_vars.items():
                v.set(k in defs)
            refresh_summary()

        def apply_choice():
            sel_keys = [k for k, v in group_vars.items() if v.get()]
            if mode == "wizard":
                if not sel_keys:
                    messagebox.showwarning("Ничего не выбрано", "Выберите хотя бы одну группу сервисов.", parent=dlg)
                    return
                self.selected_preset_keys = sel_keys
                self._update_wiz_presets_label()
                dlg.destroy()
            else:
                if not sel_keys:
                    messagebox.showwarning("Ничего не выбрано", "Отметьте хотя бы одну группу сервисов.", parent=dlg)
                    return
                chosen = core.domains_for_preset_keys(sel_keys)
                prot = self._protected_hosts()
                existing = set(self.domains)
                added = 0
                for d in chosen:
                    nd, err = core.normalize_domain(d, protected_hosts=prot)
                    if not err and nd not in existing:
                        existing.add(nd)
                        added += 1
                self.domains = sorted(existing)
                if added > 0:
                    self.domains_dirty = True
                self._refresh_domains_listbox()
                dlg.destroy()
                self.status_var.set(
                    f"Добавлено из наборов: {added} новых доменов (всего {len(self.domains)}). "
                    "Нажмите «Сохранить и применить домены на роутере»."
                )

        btn_txt = "Сохранить выбор" if mode == "wizard" else "Добавить выбранные в список"
        ttk.Button(foot, text="Отмена", command=dlg.destroy).pack(side="right", padx=(6, 0))
        ttk.Button(foot, text=btn_txt, style="Accent.TButton", command=apply_choice).pack(side="right", ipadx=8, ipady=3)

        # Заголовок и быстрые кнопки
        head = ttk.Frame(dlg, padding=(14, 12, 14, 6))
        head.pack(side="top", fill="x")
        intro = (
            "Отметьте категории сервисов, которые должны открываться через VPN в режиме «Выборочно»:"
            if mode == "wizard"
            else "Отметьте категории сервисов для добавления в ваш список доменов (дубликаты пропустятся автоматически):"
        )
        ttk.Label(head, text=intro, style="Section.TLabel", wraplength=640).pack(anchor="w")
        qbar = ttk.Frame(head)
        qbar.pack(fill="x", pady=(6, 0))
        ttk.Button(qbar, text="Выбрать все", command=lambda: set_all(True)).pack(side="left", padx=(0, 6))
        ttk.Button(qbar, text="Рекомендуемые", command=set_default).pack(side="left", padx=(0, 6))
        ttk.Button(qbar, text="Снять все", command=lambda: set_all(False)).pack(side="left")

        # Прокручиваемый список карточек-групп
        outer = ttk.Frame(dlg, padding=(14, 4, 14, 4))
        outer.pack(side="top", fill="both", expand=True)
        canvas = tk.Canvas(outer, bg="#FFFFFF", highlightthickness=1, highlightbackground="#CBD5E1")
        vsb = ttk.Scrollbar(outer, orient="vertical", command=canvas.yview)
        inner = ttk.Frame(canvas, padding=10)
        inner.bind("<Configure>", lambda _e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas_win = canvas.create_window((0, 0), window=inner, anchor="nw")
        canvas.bind("<Configure>", lambda e: canvas.itemconfigure(canvas_win, width=e.width))
        canvas.configure(yscrollcommand=vsb.set)
        canvas.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")

        for g in core.DOMAIN_PRESET_GROUPS:
            var = tk.BooleanVar(value=(g["key"] in init_keys))
            group_vars[g["key"]] = var
            card = ttk.Frame(inner, padding=(6, 6, 6, 8))
            card.pack(fill="x", anchor="w")
            ttk.Checkbutton(
                card,
                text=f"{g['title']} ({len(g['domains'])} доменов)",
                variable=var,
                command=refresh_summary,
            ).pack(anchor="w")
            ttk.Label(
                card,
                text=f"    {g['desc']}",
                style="Hint.TLabel",
                wraplength=600,
                justify="left",
            ).pack(anchor="w")
            ttk.Separator(inner, orient="horizontal").pack(fill="x", pady=(2, 2))

        refresh_summary()

    # ---------------- LOAD ALL (MANAGER TABS) ----------------
    def on_load_all(self, auto_switch_tab=False):
        host = self.host_var.get().strip()
        self._set_busy(True, f"Подключаюсь к {host} и загружаю домены/профиль VPN...")

        def worker():
            try:
                domains, cfg, meta, mode, health = self._client().load_all()
                self.after(
                    0,
                    lambda d=domains, c=cfg, mt=meta, md=mode, hl=health, sw=auto_switch_tab: self._on_loaded_all(
                        d, c, mt, md, hl, sw
                    ),
                )
            except Exception as exc:
                self._dispatch_ssh_error(host, type(exc).__name__, str(exc))

        threading.Thread(target=worker, daemon=True).start()

    def _on_loaded_all(self, domains, cfg, meta, mode, health, auto_switch_tab=False):
        self._save_credentials_if_enabled()
        self.domains = domains
        self.domains_dirty = False
        self.xray_cfg = cfg
        self.profile_meta = meta
        self.routing_mode = mode
        self.router_health = health or {}
        self.mode_var.set(mode)
        if meta.get("sub_url"):
            self.sub_url_var.set(meta["sub_url"])

        nodes, sel_tag = core.extract_nodes_from_xray_cfg(cfg, meta)
        self.nodes = nodes
        self.node_pings = {}
        self.selected_location = sel_tag

        if nodes and nodes[0].get("type") == "xhttp":
            self.xhttp_combo.current(1 if nodes[0].get("mode") == "packet-up" else 0)

        self._refresh_domains_listbox()
        self._refresh_locations_tree()
        self._update_health_banner()

        if auto_switch_tab and (self.router_health.get("xray_installed") or nodes):
            self.nb.select(2)  # Сразу открываем «Профиль, локация и режим»

        mode_labels = {"selective": "Выборочно", "all_except_ru": "Весь зарубежный", "all": "100% весь трафик"}
        if not domains and not nodes:
            status_txt = (
                f"Подключено к {self.host_var.get()}: VPN ещё не установлен. "
                "Перейдите в «Мастер установки» или нажмите «+ Выбрать из готовых наборов»."
            )
        elif not domains:
            status_txt = (
                f"Подключено к {self.host_var.get()}: список доменов пуст — "
                "нажмите «+ Выбрать из готовых наборов» на вкладке доменов."
            )
        else:
            status_txt = (
                f"Подключено к {self.host_var.get()}: доменов — {len(domains)}, "
                f"локаций — {len(nodes)}, режим — {mode_labels.get(mode, mode)}."
            )
        self._set_busy(False, status_txt)

    # ---------------- DOMAINS TAB ----------------
    def _refresh_domains_listbox(self):
        q = self.search_var.get().strip().lower()
        self.listbox.delete(0, "end")
        shown = 0
        for d in self.domains:
            if not q or q in d:
                self.listbox.insert("end", d)
                shown += 1
        mark = " *" if self.domains_dirty else ""
        self.count_lbl.configure(text=f"Показано: {shown} / Всего: {len(self.domains)}{mark}")

    def on_paste_domains(self):
        try:
            clip = self.clipboard_get()
        except Exception:
            messagebox.showinfo("Буфер пуст", "В буфере обмена нет текста.")
            return
        if clip.strip():
            cur = self.add_text.get("1.0", "end").strip()
            self.add_text.insert("end", ("\n" if cur else "") + clip.strip())
            self.add_text.focus_set()

    def on_add_domains(self):
        raw = self.add_text.get("1.0", "end").strip()
        if not raw:
            messagebox.showinfo("Пусто", "Введите хотя бы один домен или ссылку.")
            return
        tokens = re.split(r"[\s,;]+", raw)
        added, skipped, errors = [], [], []
        existing = set(self.domains)
        prot = self._protected_hosts()
        for tok in tokens:
            if not tok.strip():
                continue
            dom, err = core.normalize_domain(tok, protected_hosts=prot)
            if err:
                errors.append(err)
            elif dom in existing:
                skipped.append(dom)
            else:
                existing.add(dom)
                added.append(dom)

        if added:
            self.domains = sorted(existing)
            self.domains_dirty = True
            self._refresh_domains_listbox()
            self.add_text.delete("1.0", "end")

        parts = []
        if added:
            parts.append(f"Добавлено ({len(added)}): {', '.join(added)}")
        if skipped:
            parts.append(f"Уже в списке ({len(skipped)}): {', '.join(skipped)}")
        if errors:
            parts.append("Пропущено:\n• " + "\n• ".join(errors))

        if errors:
            messagebox.showwarning("Результат добавления", "\n\n".join(parts))
        elif added:
            self.status_var.set(f"Добавлено: {', '.join(added)}. Нажмите «Сохранить и применить домены на роутере».")
        elif skipped:
            messagebox.showinfo("Уже в списке", "\n\n".join(parts))

    def on_delete_domains(self):
        sel = self.listbox.curselection()
        if not sel:
            messagebox.showinfo("Удаление", "Выделите один или несколько доменов слева.")
            return
        to_remove = {self.listbox.get(i) for i in sel}
        if not messagebox.askyesno("Подтверждение", f"Удалить выбранные домены ({len(to_remove)} шт.)?"):
            return
        self.domains = [d for d in self.domains if d not in to_remove]
        self.domains_dirty = True
        self._refresh_domains_listbox()
        self.status_var.set(f"Удалено: {len(to_remove)}. Нажмите «Сохранить и применить домены на роутере».")

    def on_save_domains(self):
        self._set_busy(True, "Сохраняю список доменов на роутер...")

        def worker():
            try:
                out = self._client().save_domains_and_apply(self.domains)
                self.after(0, lambda: self._on_saved_domains(out))
            except Exception as exc:
                err_msg = str(exc)
                self.after(0, lambda m=err_msg: self._on_error("Ошибка сохранения доменов", m))

        threading.Thread(target=worker, daemon=True).start()

    def _on_saved_domains(self, out):
        self.domains_dirty = False
        self._refresh_domains_listbox()
        self._update_health_banner()
        self._set_busy(False, f"Готово! {out} Кэш DNS на ПК очищен.")
        messagebox.showinfo(
            "Применено",
            f"Список доменов сохранён!\n{out}\n\nКэш DNS Windows очищен.\n"
            "Для уже открытых сайтов в Chrome перезапустите браузер.",
        )

    def on_export_domains(self):
        if not self.domains:
            messagebox.showinfo("Список пуст", "Сначала загрузите или добавьте домены.")
            return
        path = filedialog.asksaveasfilename(
            title="Сохранить список доменов VPN",
            defaultextension=".txt",
            initialfile="vpn_domains.txt",
            filetypes=[("Текстовый файл", "*.txt"), ("Все файлы", "*.*")],
        )
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write("# Список доменов OpenWrt VPN Master\n")
                for d in sorted(set(self.domains)):
                    f.write(d + "\n")
            self.status_var.set(f"Экспортировано доменов ({len(self.domains)}) в {path}")
            messagebox.showinfo("Экспорт выполнен", f"Сохранено {len(self.domains)} доменов в файл:\n{path}")
        except Exception as exc:
            messagebox.showerror("Ошибка экспорта", str(exc))

    def on_import_domains(self):
        path = filedialog.askopenfilename(
            title="Выберите файл со списком доменов (.txt)",
            filetypes=[("Текстовые файлы", "*.txt"), ("Все файлы", "*.*")],
        )
        if not path:
            return
        try:
            raw = open(path, encoding="utf-8", errors="ignore").read()
        except Exception as exc:
            messagebox.showerror("Ошибка чтения", str(exc))
            return
        existing = set(self.domains)
        prot = self._protected_hosts()
        added = 0
        for line in raw.splitlines():
            s = line.strip()
            if not s or s.startswith("#"):
                continue
            for tok in re.split(r"[\s,;]+", s):
                if not tok:
                    continue
                dom, err = core.normalize_domain(tok, protected_hosts=prot)
                if not err and dom not in existing:
                    existing.add(dom)
                    added += 1
        self.domains = sorted(existing)
        if added > 0:
            self.domains_dirty = True
        self._refresh_domains_listbox()
        self.status_var.set(
            f"Импортировано новых доменов: {added} (всего {len(self.domains)}). "
            "Нажмите «Сохранить и применить домены на роутере»."
        )
        messagebox.showinfo(
            "Импорт завершён",
            f"Добавлено новых доменов: {added}\nВсего в списке: {len(self.domains)}\n\n"
            "Не забудьте нажать «Сохранить и применить домены на роутере».",
        )

    def on_check_selected(self):
        sel = self.listbox.curselection()
        if not sel:
            messagebox.showinfo("Проверка", "Выделите домен в списке слева.")
            return
        self.check_var.set(self.listbox.get(sel[0]))
        self.on_check_input()

    def on_check_input(self):
        dom, err = core.normalize_domain(self.check_var.get())
        if err:
            self.check_res_lbl.configure(text=f"Ошибка: {err}")
            return
        self.check_res_lbl.configure(text=f"Проверяю {dom}...")

        def worker():
            try:
                ip = self._client().check_domain(dom)
                if ip.startswith(("198.18.", "198.19.")):
                    res = f"✅ {dom} → ЧЕРЕЗ VPN ({ip})"
                elif ip:
                    res = f"➡ {dom} → НАПРЯМУЮ ({ip})"
                else:
                    res = f"⚠ {dom} → нет ответа DNS"
                self.after(0, lambda r=res: self.check_res_lbl.configure(text=r))
            except Exception as exc:
                err_msg = str(exc)
                self.after(0, lambda m=err_msg: self.check_res_lbl.configure(text=f"Ошибка: {m}"))

        threading.Thread(target=worker, daemon=True).start()

    # ---------------- PROFILE & MODE TAB ----------------
    def _refresh_locations_tree(self):
        for item in self.loc_tree.get_children():
            self.loc_tree.delete(item)
        best_ms = None
        valid_pings = [v for v in self.node_pings.values() if isinstance(v, (int, float))]
        if valid_pings:
            best_ms = min(valid_pings)
        auto_ping = f"от {int(round(best_ms))} мс" if best_ms is not None else "—"
        self.loc_tree.insert(
            "",
            "end",
            iid="auto",
            values=("АВТО", "Автовыбор (самый быстрый + резерв)", f"Все узлы ({len(self.nodes)})", "leastPing", auto_ping),
        )
        for n in self.nodes:
            proto_desc = f"{n.get('type', 'xhttp')}/{n.get('security', 'tls')}"
            if n.get("type") == "xhttp":
                proto_desc += f" ({n.get('mode', 'auto')})"
            p = self.node_pings.get(n["tag"])
            if isinstance(p, (int, float)):
                mark = "⚡ " if best_ms is not None and p == best_ms else ""
                ping_txt = f"{mark}{int(round(p))} мс"
            elif n["tag"] in self.node_pings:
                ping_txt = "нет ответа"
            else:
                ping_txt = "—"
            self.loc_tree.insert(
                "",
                "end",
                iid=n["tag"],
                values=(n["tag"], n["name"], f"{n['host']}:{n['port']}", proto_desc, ping_txt),
            )

        target_iid = self.selected_location if self.loc_tree.exists(self.selected_location) else "auto"
        self.loc_tree.selection_set(target_iid)
        self.loc_tree.focus(target_iid)
        loc_desc = (
            f"Автовыбор ({len(self.nodes)} локаций)"
            if target_iid == "auto"
            else "Вручную: " + next((n["name"] for n in self.nodes if n["tag"] == target_iid), target_iid)
        )
        self.current_loc_lbl.configure(text=f"Выбрано: {loc_desc}")

    def on_ping_nodes(self):
        if not self.nodes:
            messagebox.showinfo("Нет локаций", "Сначала подключитесь к роутеру или загрузите подписку.")
            return
        self._set_busy(True, f"Измеряю реальный пинг с роутера до {len(self.nodes)} локаций...")

        def worker():
            try:
                res = self._client().ping_nodes(self.nodes)
                self.after(0, lambda r=res: self._on_ping_done(r))
            except Exception as exc:
                err_msg = str(exc)
                self.after(0, lambda m=err_msg: self._on_error("Не удалось замерить пинг", m))

        threading.Thread(target=worker, daemon=True).start()

    def _on_ping_done(self, res):
        self.node_pings = res
        self._refresh_locations_tree()
        valid = [(tag, ms) for tag, ms in res.items() if isinstance(ms, (int, float))]
        if valid:
            best_tag, best_ms = min(valid, key=lambda x: x[1])
            best_name = next((n["name"] for n in self.nodes if n["tag"] == best_tag), best_tag)
            self._set_busy(False, f"Пинг измерен! Самая быстрая локация: {best_name} ({int(round(best_ms))} мс).")
        else:
            self._set_busy(False, "Пинг измерен (серверы не отвечают на ICMP-пинг — это не мешает работе VLESS).")

    def on_fetch_subscription(self):
        url = self.sub_url_var.get().strip()
        if not url.startswith(("http://", "https://")):
            messagebox.showwarning("Ссылка", "Введите корректную ссылку подписки, начинающуюся с https://")
            return
        self._set_busy(True, "Скачиваю профиль подписки...")

        def worker():
            try:
                nodes = core.fetch_subscription_url(url)
                if not nodes:
                    raise RuntimeError("В подписке не найдено ни одного узла vless://")
                self.after(0, lambda n=nodes: self._on_profile_loaded(n, f"Загружено локаций: {len(n)}"))
            except Exception as exc:
                err_msg = str(exc)
                self.after(0, lambda m=err_msg: self._on_error("Не удалось загрузить подписку", m))

        threading.Thread(target=worker, daemon=True).start()

    def on_load_profile_file(self):
        path = filedialog.askopenfilename(title="Выберите файл подписки (vless:// / base64)", filetypes=[("Все файлы", "*.*")])
        if not path:
            return
        try:
            raw = open(path, encoding="utf-8", errors="ignore").read()
            if "[Interface]" in raw and "PrivateKey" in raw:
                messagebox.showwarning(
                    "Это файл WireGuard / AmneziaWG (.conf)",
                    "Программа работает с подписками VLESS (Hiddify / v2rayN).\n"
                    "Вставьте ссылку подписки в поле «Ссылка подписки» или vless:// ссылки.",
                )
                return
            nodes = core.parse_profile_text(raw)
            if not nodes:
                messagebox.showwarning("Не найдено", "В файле не найдено ссылок vless://")
                return
            self._on_profile_loaded(nodes, f"Загружено из файла локаций: {len(nodes)}")
        except Exception as exc:
            messagebox.showerror("Ошибка чтения", str(exc))

    def on_paste_vless_dialog(self):
        self._open_vless_paste_dialog(target="profile")

    def _open_vless_paste_dialog(self, target="profile"):
        dlg = tk.Toplevel(self)
        dlg.title("Вставить vless:// ссылки или base64-подписку")
        dlg.geometry("560x300")
        dlg.transient(self)
        dlg.grab_set()
        ttk.Label(dlg, text="Вставьте одну или несколько ссылок vless:// (или base64-строку):", padding=10).pack(anchor="w")
        txt = tk.Text(dlg, height=10, font=("Consolas", 9), bg="#FFFFFF", fg="#0F172A", relief="solid", bd=1)
        txt.pack(fill="both", expand=True, padx=10)

        def paste_clip():
            try:
                txt.insert("end", self.clipboard_get())
            except Exception:
                pass

        def ok_click():
            nodes = core.parse_profile_text(txt.get("1.0", "end"))
            if not nodes:
                messagebox.showwarning("Не найдено", "Не удалось распознать ни одной ссылки vless://", parent=dlg)
                return
            dlg.destroy()
            if target == "wizard":
                self._on_wiz_nodes_ready(nodes)
            else:
                self._on_profile_loaded(nodes, f"Распознано локаций: {len(nodes)}")

        btns = ttk.Frame(dlg, padding=10)
        btns.pack(fill="x")
        ttk.Button(btns, text="Вставить из буфера", command=paste_clip).pack(side="left")
        ttk.Button(btns, text="Отмена", command=dlg.destroy).pack(side="right", padx=(6, 0))
        ttk.Button(btns, text="Загрузить узлы", style="Accent.TButton", command=ok_click).pack(side="right")

    def _on_profile_loaded(self, nodes, msg):
        self.nodes = nodes
        self.node_pings = {}
        if self.selected_location != "auto" and not any(n["tag"] == self.selected_location for n in nodes):
            self.selected_location = "auto"
        self._refresh_locations_tree()
        self._set_busy(False, f"{msg}. Выберите локацию и нажмите «Применить профиль и локацию».")

    def on_apply_profile(self):
        if not self.nodes:
            messagebox.showwarning("Нет узлов", "Сначала загрузите профиль (с роутера или по ссылке подписки).")
            return
        sel = self.loc_tree.selection()
        chosen_tag = sel[0] if sel else "auto"
        self.selected_location = chosen_tag
        mode_idx = self.xhttp_combo.current()
        xhttp_override = "auto" if mode_idx == 0 else ("packet-up" if mode_idx == 1 else "profile")

        try:
            new_cfg = core.build_xray_config(self.xray_cfg, self.nodes, chosen_tag, xhttp_override)
        except Exception as exc:
            messagebox.showerror("Ошибка конфига", str(exc))
            return

        new_meta = {
            "sub_url": self.sub_url_var.get().strip(),
            "selected": chosen_tag,
            "nodes": [{"tag": n["tag"], "name": n["name"], "host": n["host"]} for n in self.nodes],
        }
        loc_name = "Автовыбор" if chosen_tag == "auto" else next((n["name"] for n in self.nodes if n["tag"] == chosen_tag), chosen_tag)
        self._set_busy(True, f"Проверяю и применяю локацию «{loc_name}»...")

        def worker():
            try:
                self._client().apply_xray_profile(new_cfg, new_meta)
                self.xray_cfg = new_cfg
                self.profile_meta = new_meta
                self.after(0, lambda ln=loc_name: self._on_profile_applied(ln))
            except Exception as exc:
                err_msg = str(exc)
                self.after(0, lambda m=err_msg: self._on_error("Не удалось применить профиль", m))

        threading.Thread(target=worker, daemon=True).start()

    def _on_profile_applied(self, loc_name):
        self._refresh_locations_tree()
        self._set_busy(False, f"Применено! Локация: {loc_name}. Проверяю выходной IP...")
        self.after(2500, self.on_check_exit_ip)

    def on_check_exit_ip(self):
        self._set_busy(True, "Проверяю выходной IP и страну через роутер...")
        self.exit_ip_lbl.configure(text="Запрашиваю ipinfo.io...")

        def worker():
            try:
                info = self._client().check_vpn_exit_ip()
                txt = f"✅ IP: {info.get('ip', '?')}\nСтрана: {info.get('country', '?')} ({info.get('city', '?')})\nПровайдер: {info.get('org', '?')}"
                st_txt = f"Выход VPN: {info.get('ip')} ({info.get('city')}, {info.get('country')})"
                self.after(0, lambda t=txt, s=st_txt: self._on_exit_checked(t, s))
            except Exception as exc:
                err_msg = str(exc)
                self.after(0, lambda m=err_msg: self._on_exit_checked(f"⚠ Ошибка:\n{m}", "Не удалось проверить выходной IP"))

        threading.Thread(target=worker, daemon=True).start()

    def _on_exit_checked(self, label_txt, status_txt):
        self.exit_ip_lbl.configure(text=label_txt)
        self._set_busy(False, status_txt)

    def on_apply_routing_mode(self):
        chosen = self.mode_var.get()
        labels = {
            "selective": "Выборочно (только список доменов)",
            "all_except_ru": "Весь зарубежный трафик (кроме .ru / .рф)",
            "all": "Весь трафик (100% всё через VPN)",
        }
        if chosen == "all":
            ok = messagebox.askyesno(
                "Включить «100% весь трафик через VPN»?",
                "Весь интернет через этот роутер (включая российские сайты и обновления)\n"
                "пойдёт через VPN.\n\nВключить этот режим?",
            )
            if not ok:
                self.mode_var.set(self.routing_mode)
                return

        self._set_busy(True, f"Переключаю режим на «{labels.get(chosen, chosen)}»...")

        def worker():
            try:
                out = self._client().save_routing_mode(chosen)
                lbl = labels.get(chosen, chosen)
                self.after(0, lambda c=chosen, l=lbl, o=out: self._on_mode_applied(c, l, o))
            except Exception as exc:
                err_msg = str(exc)
                self.after(0, lambda m=err_msg: self._on_error("Не удалось переключить режим", m))

        threading.Thread(target=worker, daemon=True).start()

    def _on_mode_applied(self, chosen, label, out):
        self.routing_mode = chosen
        self._update_health_banner()
        self._set_busy(False, f"Режим переключён: {label}. Кэш DNS Windows очищен.")
        messagebox.showinfo("Режим применён", f"Режим: {label}\n\n{out}\n\nПерезапустите Chrome для старых вкладок.")


if __name__ == "__main__":
    _splash_status("Запуск главного окна...")
    app = OpenWrtVpnMasterApp()
    app.update_idletasks()
    if pyi_splash is not None:
        try:
            pyi_splash.close()
        except Exception:
            pass
    app.lift()
    app.mainloop()
