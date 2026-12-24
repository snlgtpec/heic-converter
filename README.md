# HEIC Converter

HEIC / HEIF 形式の写真を、ドラッグ＆ドロップで PNG か JPEG にまとめて変換する Windows 用アプリです。

- ファイルを複数まとめて、またはフォルダごとドロップできます（サブフォルダの中も対象）
- 元の写真はそのまま残ります
- 撮影日時などの情報（Exif）と色の情報（ICC プロファイル）を引き継ぎます
- 変換はすべて PC の中で行い、写真を外部に送信しません

## 使い方

### 1. ダウンロードする

[Releases](../../releases/latest) から `HEIC-Converter.exe` をダウンロードします。インストールは不要です。

### 2. 起動する

`HEIC-Converter.exe` をダブルクリックします。ウィンドウが出るまで数秒かかることがあります。

「Windows によって PC が保護されました」と表示されたら、このページの Releases からダウンロードしたものであることを確かめ、「詳細情報」→「実行」を選んでください。個人が作った、署名のないアプリで表示される警告です。

### 3. 変換する

1. 変換先（PNG か JPEG）を選びます。
2. HEIC ファイルかフォルダを、ウィンドウにドロップします。

フォルダをドロップしたときは、見つかった枚数を表示し、変換してよいか確認します。

## 変換後のファイル

- 元の写真と同じフォルダに、同じ名前で保存します（例: `IMG_0001.HEIC` → `IMG_0001.png`）。
- 同じ名前の png / jpg がすでにあれば、変換済みと見なして飛ばします。変換し直すときは、先にそのファイルを消すか移動してください。
- 更新日時は、元の写真に合わせます。
- **撮影場所が記録された写真は、変換後のファイルにも位置情報が残ります。** 人に渡したり公開したりするときは注意してください。

PNG は画質を落とさずに保存しますが、ファイルが大きくなります。容量を抑えたいときは JPEG（品質 92）を選んでください。

## 設定

最後に選んだ変換先と、ウィンドウの位置と大きさを次回も使います。保存先は `%APPDATA%\heic-converter\settings.json` で、このファイルを消すと最初の状態に戻ります。

## 困ったとき

| 症状 | 対処 |
|---|---|
| 「壊れているか、HEIC ではありません」 | 拡張子だけが `.heic` の別形式か、壊れたファイルです。元の端末からコピーし直してみてください |
| 「画像データを読み取れません」 | 転送が途中で切れた可能性があります。コピーし直してみてください |
| `.converting` で終わるファイルが残った | 変換中に終了したときの書きかけです。消して問題ありません |

## 動作環境

Windows 11（64 ビット）で動作を確認しています。

## ソースコードから動かす

[uv](https://docs.astral.sh/uv/) を使います。Python 3.15 と必要なパッケージは、uv が自動で用意します。

```powershell
winget install --id astral-sh.uv -e   # uv がない場合。終わったらターミナルを開き直す
uv run heic_converter.py              # 起動する
uv run pyinstaller HEIC-Converter.spec  # exe を作る（dist フォルダにできる）
```

## ライセンス

Copyright (C) 2026 kokoyo (snlgtpec)

[GNU General Public License v3.0](LICENSE) です。無保証で提供します。

使用しているソフトウェア: [Pillow](https://python-pillow.org/)、[pillow-heif](https://github.com/bigcat88/pillow_heif)、[tkinterdnd2](https://github.com/Eliav2/tkinterdnd2) など。exe に含まれるもののライセンスとソースコードの入手先は、[THIRD-PARTY-LICENSES.txt](THIRD-PARTY-LICENSES.txt) にまとめています。
