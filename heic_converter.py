"""HEIC をドラッグ＆ドロップで JPEG / PNG にまとめて変換するアプリ。

準備:  pip install pillow pillow-heif tkinterdnd2
起動:  python heic_converter.py
変換後のファイルは元の HEIC と同じフォルダに保存します（元ファイルは残ります）。
同じ名前の変換後ファイルがすでにあれば、変換済みと見なして飛ばします。
変換先は最初は PNG で、最後に選んだ形式を次回も使います。
ウィンドウは最初は画面の中央に、次回からは前回閉じた位置と大きさで開きます。
"""
import errno
import json
import os
import queue
import re
import sys
import threading
import time
import tkinter as tk
from collections.abc import Iterable, Iterator, Sequence
from contextlib import suppress
from pathlib import Path
from tkinter import messagebox, ttk

from PIL import Image, UnidentifiedImageError
from pillow_heif import register_heif_opener
from tkinterdnd2 import COPY, DND_FILES, TkinterDnD

register_heif_opener()
EXTS = {".heic", ".heif"}
EXT_OF = {"JPEG": ".jpg", "PNG": ".png"}
DEFAULT_FMT = "PNG"
ICON = Path(__file__).with_name("icon.ico")
SETTINGS = Path(os.environ.get("APPDATA") or Path.home() / ".config") / "heic-converter" / "settings.json"


def load_settings() -> dict:
    """設定ファイルの中身を返す。ない、または読めないときは空の dict。"""
    with suppress(OSError, ValueError):
        data = json.loads(SETTINGS.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            return data
    return {}


def save_settings(**changes: str) -> None:
    """指定した項目だけを書き換えて保存する。"""
    with suppress(OSError):  # 保存できなくても変換には影響しない
        SETTINGS.parent.mkdir(parents=True, exist_ok=True)
        SETTINGS.write_text(json.dumps(load_settings() | changes), encoding="utf-8")


def load_fmt() -> str:
    """前回選んだ変換先を返す。なければ DEFAULT_FMT。"""
    fmt = load_settings().get("format")
    return fmt if isinstance(fmt, str) and fmt in EXT_OF else DEFAULT_FMT


def start_geometry(root: tk.Tk) -> str:
    """前回の位置と大きさを返す。なければ、または画面の外になるなら、最初の大きさで中央。"""
    m = re.fullmatch(r"(\d{1,5})x(\d{1,5})\+(-?\d{1,5})\+(-?\d{1,5})", str(load_settings().get("window")))
    if m:
        w, h, x, y = map(int, m.groups())
        # vroot は全モニターを合わせた範囲。つかんで動かせるよう、タイトルバーの中央が入るかを見る
        left, top = root.winfo_vrootx(), root.winfo_vrooty()
        if (left <= x + w // 2 < left + root.winfo_vrootwidth()
                and top <= y < top + root.winfo_vrootheight() - 50):
            return m[0]
    w, h = 480, 380
    return f"{w}x{h}+{(root.winfo_screenwidth() - w) // 2}+{(root.winfo_screenheight() - h) // 2}"


def collect(paths: Iterable[str]) -> Iterator[Path]:
    """ドロップされたファイルとフォルダから HEIC だけを集める（サブフォルダも含む）。"""
    for p in map(Path, paths):
        files = sorted(p.rglob("*")) if p.is_dir() else [p]
        yield from (f for f in files if f.suffix.lower() in EXTS and f.is_file())


def convert(src: Path, fmt: str) -> Path | None:
    """変換して保存先を返す。同じ名前の変換後ファイルがすでにあれば、何もせず None を返す。"""
    dst = src.with_suffix(EXT_OF[fmt])
    if dst.exists():
        return None
    # 途中で終了しても書きかけを変換済みと見なさないよう、仮の名前で書き、完成後に改名する
    tmp = dst.with_name(dst.name + ".converting")
    try:
        with Image.open(src) as im:
            # 撮影日時などの Exif と色の情報を引き継ぐ
            keep = {k: im.info[k] for k in ("exif", "icc_profile") if im.info.get(k)}
            if fmt == "JPEG":
                im.convert("RGB").save(tmp, "JPEG", quality=92, **keep)
            else:
                im.save(tmp, "PNG", **keep)
        # 更新日時順に並べても元の写真と同じ順になるよう揃える（できない保存先なら諦める）
        with suppress(OSError):
            mtime = src.stat().st_mtime_ns
            os.utime(tmp, ns=(mtime, mtime))
        tmp.rename(dst)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise
    return dst


def reason(e: Exception) -> str:
    """例外を、画面に出す短い説明に変える。"""
    if isinstance(e, UnidentifiedImageError):
        return "壊れているか、HEIC ではありません"
    if isinstance(e, FileNotFoundError):
        return "ファイルが見つかりません"
    if isinstance(e, PermissionError):
        return "読み書きが許可されていません"
    if isinstance(e, OSError) and e.errno == errno.ENOSPC:
        return "ディスクの空きが足りません"
    if isinstance(e, ValueError):  # 転送が途中で切れたファイルなど
        return "画像データを読み取れません"
    return f"変換できませんでした（{type(e).__name__}）"


class App:
    def __init__(self, root: TkinterDnD.Tk) -> None:
        self.root = root
        self.jobs: queue.Queue[tuple[list[Path], str]] = queue.Queue()  # (HEIC の一覧, 変換先)
        self.results: queue.Queue[tuple] = queue.Queue()  # (画面側で呼ぶ関数, 引数…)
        self.running = 0  # 変換待ちと変換中の件数（ドロップ 1 回で 1 件）
        root.title("HEIC Converter")
        with suppress(tk.TclError):  # アイコンがなくても、標準のアイコンで動く
            root.iconbitmap(default=str(ICON))
        root.geometry(start_geometry(root))
        root.protocol("WM_DELETE_WINDOW", self.on_close)

        self.fmt = tk.StringVar(value=load_fmt())
        bar = ttk.Frame(root, padding=8)
        bar.pack(fill="x")
        ttk.Label(bar, text="変換先:").pack(side="left")
        for f in ("JPEG", "PNG"):
            ttk.Radiobutton(bar, text=f, value=f, variable=self.fmt,
                            command=lambda: save_settings(format=self.fmt.get())).pack(side="left", padx=6)

        drop = tk.Label(root, text="ここに HEIC ファイルやフォルダをドロップ",
                        relief="ridge", bd=2, height=7)
        drop.pack(fill="x", padx=8)
        self.status = tk.StringVar()
        ttk.Label(root, textvariable=self.status, padding=(8, 0, 8, 8)).pack(side="bottom", fill="x")
        box = ttk.Frame(root)
        box.pack(fill="both", expand=True, padx=8, pady=8)
        scroll = ttk.Scrollbar(box)
        scroll.pack(side="right", fill="y")
        self.log = tk.Listbox(box, yscrollcommand=scroll.set)
        self.log.pack(side="left", fill="both", expand=True)
        scroll.config(command=self.log.yview)

        for widget in (drop, self.log):
            widget.drop_target_register(DND_FILES)
            widget.dnd_bind("<<Drop>>", self.on_drop)

        # 探す処理と変換は別スレッドで行い、画面が固まらないようにする。
        # 別スレッドからは画面を触らず、results に (関数, 引数…) を入れて poll に任せる
        threading.Thread(target=self.worker, daemon=True).start()
        self.poll()

    def on_drop(self, event: TkinterDnD.DnDEvent) -> str:
        self.add(self.root.tk.splitlist(event.data))
        return COPY  # 「移動」を返すと元ファイルを消されるおそれがあるため固定

    def on_close(self) -> None:
        if not self.running or messagebox.askyesno(
                "HEIC Converter", "変換中です。終了しますか？\n（残りの写真は変換されません）", parent=self.root):
            if self.root.state() == "normal":  # 最大化や最小化のまま閉じたときは、前の記録を残す
                save_settings(window=self.root.geometry())
            self.root.destroy()

    def add(self, paths: Sequence[str]) -> None:
        self.status.set("HEIC を探しています…")
        threading.Thread(target=self.search, args=(paths, self.fmt.get()), daemon=True).start()

    def search(self, paths: Sequence[str], fmt: str) -> None:
        """別スレッド: HEIC を探し、結果を画面側へ渡す。"""
        try:
            files = list(collect(paths))
            has_folder = any(Path(p).is_dir() for p in paths)
        except Exception as e:
            self.results.put((self.finish, f"HEIC を探せませんでした: {reason(e)}"))
        else:
            self.results.put((self.found, files, fmt, has_folder))

    def found(self, files: list[Path], fmt: str, has_folder: bool) -> None:
        if not files:
            self.finish("HEIC ファイルがありません")
            return
        if has_folder:
            self.root.focus_force()  # 確認画面がエクスプローラーの後ろに隠れないように
            if not messagebox.askyesno("HEIC Converter", f"{len(files)} 枚の HEIC が見つかりました"
                                       f"（サブフォルダを含む）。\n{fmt} に変換しますか？", parent=self.root):
                self.finish("変換をやめました")
                return
        self.status.set(f"{len(files)} 枚を変換します…")
        self.running += 1
        self.jobs.put((files, fmt))

    def worker(self) -> None:
        """別スレッド: 受け取った順に変換する。"""
        while True:
            files, fmt = self.jobs.get()
            total, skipped, failed = len(files), 0, 0
            for n, src in enumerate(files, 1):
                self.results.put((self.status.set, f"変換中 {n}/{total}"))
                try:
                    dst = convert(src, fmt)
                    if dst:
                        text = f"OK  {src.name} → {dst.name}"
                    else:
                        skipped += 1
                        text = f"飛ばしました  {src.name}（同名の {EXT_OF[fmt][1:]} あり）"
                except Exception as e:
                    failed += 1
                    text = f"失敗  {src.name}: {reason(e)}"
                self.results.put((self.show, text))
            ok = total - skipped - failed
            now = time.strftime("%Y/%m/%d %H:%M")
            self.results.put((self.done, f"完了 {now}: 成功 {ok} 枚、飛ばした {skipped} 枚、失敗 {failed} 枚"))

    def done(self, text: str) -> None:
        self.running -= 1
        self.finish(text)

    def show(self, text: str) -> None:
        at_bottom = self.log.yview()[1] >= 1.0
        self.log.insert("end", text)
        if at_bottom:  # 上の行を見ている間は、引き戻さない
            self.log.see("end")

    def finish(self, text: str) -> None:
        self.show(text)
        self.status.set(text)

    def poll(self) -> None:
        while not self.results.empty():
            func, *args = self.results.get()
            func(*args)
        self.root.after(100, self.poll)


if __name__ == "__main__":
    root = TkinterDnD.Tk()
    app = App(root)
    if sys.argv[1:]:  # アイコンにドロップして起動した場合
        app.add(sys.argv[1:])
    root.mainloop()
