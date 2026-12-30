---
title: Markdown 用に軽量化した Zed を、iTerm2 + herdr 経由の Cmd+クリックで開く
description: Zed の軽量化設定から始まり、herdr を挟んだ iTerm2 で相対パスが https:// に飛ぶ原因と、Smart Selection と herdr-open、macOS の open 関連付けで解決するまでの記録。
audience: self,developers,niche
---

# Markdown 用に軽量化した Zed を、iTerm2 + herdr 経由の Cmd+クリックで開く

Markdown を読む・書くためのエディタとして Zed を使いたい。まずは重い機能を切った設定を用意したところで、ターミナル上の相対パスを Cmd+クリックするとブラウザで `https://_sandbox/...` に飛んでしまう問題に当たった。

やりたいことは単純で、次の2つだけだった。

- 普通の `https://...` の URL は、これまでどおりブラウザで開く
- `_sandbox/...` のようなローカルのファイルパスは、`open` 経由で Zed で開く

途中の回り道も含め、最終的な設定とスクリプトをまとめておく。

## 起点: Markdown エディタとしての Zed 軽量化設定

プログラミング用の重い機能はいったん切り、Markdown を軽く開けることを優先した `settings.json` を用意していた。`--- 軽量化 ---` のブロックで、テレメトリー・LSP・Git 連携・direnv・Jupyter・拡張機能の提案・点滅やアニメーション・使わないステータスバーのボタンをまとめて無効にしている。

```json
// Zed settings
//
// For information on how to configure Zed, see the Zed
// documentation: https://zed.dev/docs/configuring-zed
//
// To see all of Zed's default settings without changing your
// custom settings, run `zed: open default settings` from the
// command palette (cmd-shift-p / ctrl-shift-p)
{
  "proxy": "",
  "disable_ai": true,

  // --- 軽量化 ---
  // テレメトリー(クラッシュレポート・利用統計)を送信しない
  "telemetry": {
    "diagnostics": false,
    "metrics": false
  },
  // 言語サーバーを起動しない。
  // 特定の言語だけ使う場合の例: "languages": { "Go": { "enable_language_server": true } }
  "enable_language_server": false,
  // git連携(status・差分・blame)をすべて無効にする
  "git": {
    "disable_git": true
  },
  // プロジェクトを開いたときに direnv を実行しない
  "load_direnv": "disabled",
  // Jupyterカーネル連携を使わない
  "jupyter": {
    "enabled": false
  },
  // 拡張機能のインストールを提案しない
  "suggest_extensions": false,
  // 点滅やスピナーなどによる再描画を減らす
  "cursor_blink": false,
  "reduce_motion": "on",
  // 使わない機能のボタンをステータスバーに出さない
  "diagnostics": {
    "button": false
  },
  "debugger": {
    "button": false
  },
  "global_lsp_settings": {
    "button": false
  },

  "project_panel": {
    "dock": "left"
  },
  "outline_panel": {
    "dock": "left"
  },
  "collaboration_panel": {
    "button": false,
    "dock": "left"
  },
  "agent": {
    "dock": "right",
    "favorite_models": [],
    "model_parameters": []
  },
  "git_panel": {
    "button": false,
    "dock": "left"
  },
  "base_keymap": "Emacs",
  "ui_font_size": 16,
  "buffer_font_size": 15,
  "theme": {
    "mode": "system",
    "light": "Gruvbox Dark",
    "dark": "One Dark"
  }
}
```

（これらの設定でどれだけ軽くなったかの実測は取っていない。）

macOS 側でも `.md` の関連付けを Zed にしておくと（Finder で `.md` を選び、Cmd+I →「このアプリケーションで開く」で Zed を指定して「すべてを変更」）、`open foo.md` だけで Zed が開く。

## 回り道: ブラウザに飛ぶのでローカルサーバーを作ってしまった

エージェントの返信に出てくる `_sandbox/draft.md` のような相対パスを iTerm2 でクリックすると、`https://_sandbox/draft.md` として Firefox が開いてしまっていた。

最初は「URL としてブラウザまで届いているなら、ブラウザ側で受ければよい」と考えた。Deno の小さなローカル Markdown サーバー（`127.0.0.1:8765`）を立て、Firefox の拡張 Redirector で `^https?://_sandbox/(.*)$` を `http://localhost:8765/$1` へ転送する構成だ。実際にサーバーを作って `localhost` での HTML 変換表示と、複数リポジトリに同名パスがあるときの選択画面までは確認した。

ただ、原因はブラウザ側ではなく iTerm2 の Semantic History / Smart Selection 側だった。方針を「ブラウザで見るのではなく、`open` でエディタを開けばよい」と変えた。結局、ローカルサーバーは停止・削除し、launchd への登録や Redirector も不要になった。

## 原因: iTerm2 とシェルの間にいる herdr

iTerm2 の Semantic History は既定の「Open with default app」のままだった。iTerm2　単体で開いたときにはうまくエディタが機能する。それでも `https://_sandbox/...` に飛んでいたのは、iTerm2 と zsh の間にターミナルマルチプレクサの `herdr` が挟まっていたためだ。

iTerm2 から見えている前面プロセスは `herdr` で、その作業ディレクトリはホーム（`~`）だった。そのため iTerm2 は `~/_sandbox/draft.md` を探しに行き、見つからないので URL とみなして `https://` を付けていたと考えられる。iTerm2 の Shell Integration も、間に `herdr` がいるため効かない可能性が高く、導入は見送った。

```svg
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 -11.5 560 349.3" width="560" height="349" role="img" aria-label="Schematic diagram comparing Smart Selection calling herdr-open to query the focused pane foreground_cwd across the herdr boundary versus default Semantic History checking only ~ and falling back to https://">
<text x="12" y="14" font-size="13.5" fill="currentColor">herdr を挟んだときの cwd の境界（模式図）</text>
<text x="12" y="32" font-size="10" fill="currentColor" opacity="0.75">iTerm2 が見ているのは前面の herdr の cwd（~）だけで、ペイン内の cwd は見えない</text>
<rect x="12" y="50" width="536" height="122" rx="8" fill="none" stroke="currentColor" stroke-width="1.2" opacity="0.45"/>
<text x="24" y="68" font-size="10.5" fill="currentColor" opacity="0.85">iTerm2（端末）</text>
<rect x="170" y="62" width="362" height="98" rx="6" fill="#D55E00" fill-opacity="0.05" stroke="#D55E00" stroke-width="1.5" stroke-dasharray="5 3"/>
<text x="182" y="80" font-size="10.5" fill="currentColor">herdr（前面プロセス）  cwd = ~</text>
<rect x="318" y="90" width="200" height="60" rx="6" fill="#3B82C4" fill-opacity="0.07" stroke="#3B82C4" stroke-width="1.8"/>
<text x="330" y="110" font-size="10.5" fill="currentColor">フォーカス中のペイン</text>
<text x="330" y="127" font-size="9.5" fill="currentColor" opacity="0.75">foreground_cwd:</text>
<text x="330" y="141" font-size="9.5" fill="currentColor" opacity="0.9">.../repo-b/sub</text>
<rect x="26" y="96" width="122" height="40" rx="8" fill="none" stroke="currentColor" stroke-width="1.4"/>
<text x="87" y="109.825" font-size="9.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">Cmd+クリック</text>
<text x="87" y="122.175" font-size="9.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">_sandbox/draft.md</text>
<text x="12" y="220" font-size="10" fill="currentColor" opacity="0.85">対処後:</text>
<rect x="106" y="208" width="166" height="38" rx="8" fill="none" stroke="#3B82C4" stroke-width="2"/>
<text x="189" y="220.825" font-size="9.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">Smart Selection</text>
<text x="189" y="233.175" font-size="9.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">herdr-open を呼ぶ</text>
<rect x="318" y="208" width="230" height="38" rx="8" fill="none" stroke="#00A876" stroke-width="2"/>
<text x="433" y="220.825" font-size="9.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">repo-b/_sandbox/draft.md 検出</text>
<text x="433" y="233.175" font-size="9.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">/usr/bin/open → Zed</text>
<path d="M88.18637505064002 138.75545173051876 L116.81362494935998 205.24454826948124" fill="none" stroke="#3B82C4" stroke-width="1.6"/><path d="M109.53463996123956 198.57979939628896 L116.81362494935998 205.24454826948124 L116.97435963364025 195.37658675956092" fill="none" stroke="#3B82C4" stroke-width="1.6"/>
<path d="M254 205 L254 189 L388 189 L388 153" fill="none" stroke="#3B82C4" stroke-width="1.8"/><path d="M392.05 162 L388 153 L383.95 162" fill="none" stroke="#3B82C4" stroke-width="1.8"/>
<path d="M275 227 L315 227" fill="none" stroke="#00A876" stroke-width="2"/><path d="M306 231.05 L315 227 L306 222.95" fill="none" stroke="#00A876" stroke-width="2"/>
<text x="320" y="184" font-size="8.8" text-anchor="middle" fill="currentColor" opacity="0.85">pane list</text>
<text x="12" y="276" font-size="10" fill="currentColor" opacity="0.85">従来（既定）:</text>
<rect x="106" y="266" width="166" height="36" rx="8" fill="none" stroke="#D55E00" stroke-width="1.5" stroke-dasharray="4 3"/>
<text x="189" y="277.825" font-size="9.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">~/_sandbox/draft.md を探索</text>
<text x="189" y="290.175" font-size="9.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">→ 見つからない</text>
<rect x="318" y="266" width="230" height="36" rx="8" fill="none" stroke="#D55E00" stroke-width="1.5" stroke-dasharray="4 3"/>
<text x="433" y="277.825" font-size="9.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">URL とみなして https:// を付与</text>
<text x="433" y="290.175" font-size="9.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">ブラウザで開く</text>
<path d="M54 139 L54 284 L103 284" fill="none" stroke="#D55E00" stroke-width="1.5" stroke-dasharray="4 3"/><path d="M94 288.05 L103 284 L94 279.95" fill="none" stroke="#D55E00" stroke-width="1.5" stroke-dasharray="4 3"/>
<path d="M275 284 L315 284" fill="none" stroke="#D55E00" stroke-width="1.5" stroke-dasharray="4 3"/><path d="M306 288.05 L315 284 L306 279.95" fill="none" stroke="#D55E00" stroke-width="1.5" stroke-dasharray="4 3"/>
<text x="12" y="324" font-size="9" fill="currentColor" opacity="0.75">太実線（青）= pane list で境界越え / 実線（緑）= open で起動 / 破線（朱）= 境界外で失敗し URL へ</text>
</svg>
```

（図は処理の関係を示す模式図で、実際の内部実装の座標や時間を測ったものではない。）

## herdr 側の仕様確認

手元と同じ v0.7.4 と、当時の最新 master（2026-12-05 時点）のソースを確認した。結論として、`herdr` の設定だけでは解決できない。

| 確認したところ | 分かったこと |
| --- | --- |
| `herdr` のリンク処理 | 扱うのは `http://` と `https://` のみ |
| ペインの作業ディレクトリ | `herdr` 自体は把握しているが、iTerm2 に伝える処理はない |
| `ui.mouse_capture = false` | クリックを端末に流すだけで、作業ディレクトリは渡らない |
| `new_cwd` | 新しいペインの開始場所の設定であり別物 |
| プラグインの `link_handlers` | v0.7.4 では Web の URL のみ（新しい版では仕様が違う） |

一方で、`herdr pane list` の JSON 出力から、各ペインの `focused` と `foreground_cwd`（および `cwd`）を取れることが分かった。本体側で直すならフォーカス中のペインの作業ディレクトリを iTerm2 へ中継する機能（OSC 7）が筋だが、検索した範囲では同じ要望の issue は見当たらなかった。

## 採った方法と、途中で削ったもの

試したアプローチと残った構成を並べておく。

| 段階 | 仕組み | どうなったか |
| --- | --- | --- |
| 最初の案 | Firefox + Redirector → Deno サーバー → 複数リポジトリ探索 | 原因が端末側と分かり、停止・削除 |
| 暫定案 | Smart Selection で `_sandbox/` だけ拾い、複数リポジトリをワイルドカードで `open` | `_sandbox/` 以外に効かず、同名ファイルが複数あると全部開く |
| 試作の `herdr-open` | `herdr pane list` で cwd を取り、Zed のパスと拡張子リストで分岐（行番号も渡す） | 動作したが、OS の関連付けと二重管理になる |
| 最終の `herdr-open` | `herdr pane list` で cwd を取り、`/usr/bin/open` に任せるだけ | Zed をスクリプトに書かずに済む |

最初に `herdr` 経由で動かしたときは、スクリプトの先頭に Zed のパスと対象拡張子（`OPEN_EXTS`）を書いていた。ただ、macOS 側で `.md` を `open`（Zed）に紐づけているので、スクリプトから Zed を直接指定する必要はない。ファイルなら `/usr/bin/open`、ディレクトリなら `/usr/bin/open -R`（Finder で表示）に任せるだけで済むようになった。

## iTerm2 の Smart Selection 設定

Settings → Profiles → Advanced → Smart Selection → Edit で、既定のルールは残したまま 1 件追加する。「Use interpolated strings for parameters」はオフのままにしておく（オンにすると `\0` の展開記法が変わる）。

| 項目 | 値 |
| --- | --- |
| Title | `herdr path` |
| Regular Expression | `[A-Za-z0-9_.~@+-]*(?:/[A-Za-z0-9_.@+-]+)+(?::[0-9]+)*` |
| Precision | `Very High` |
| Actions | `Run Command…` |
| Parameter | `~/.local/bin/herdr-open '\0'` |

もし通常の URL まで `herdr path` に拾われて「見つかりません」の通知が出たら、Precision を `High` に下げる。今回の環境では `Very High` のまま、通常の URL はブラウザで開けた。

## 最終の `herdr-open` スクリプト

`~/.local/bin/herdr-open` に置いているスクリプトの全文。Smart Selection から呼ばれるときは `PATH` が短いため、`herdr`・`open`・`osascript` とも絶対パスで書いている。

```python
#!/opt/homebrew/bin/python3
"""クリックされたパスを、herdr でフォーカス中のペインの作業ディレクトリから探して開く。

iTerm2 の Smart Selection (Run Command) から呼ぶ。PATH が短いので絶対パスで書く。
  herdr-open [-n] PATH[:LINE[:COL]]     -n は開かずに結果だけ出す


iTerm2 の設定
Settings → Profiles → Advanced → Smart Selection → Edit で、既定のルールは残したまま 1 件追加します。

┌────────────────────┬───────────────────────────────────────────────────────┐
│        項目        │                          値                           │
├────────────────────┼───────────────────────────────────────────────────────┤
│ Title              │ herdr path                                            │
├────────────────────┼───────────────────────────────────────────────────────┤
│ Regular Expression │ [A-Za-z0-9_.~@+-]*(?:/[A-Za-z0-9_.@+-]+)+(?::[0-9]+)* │
├────────────────────┼───────────────────────────────────────────────────────┤
│ Precision          │ Very High                                             │
├────────────────────┼───────────────────────────────────────────────────────┤
│ Actions            │ Run Command…                                          │
├────────────────────┼───────────────────────────────────────────────────────┤
│ Parameter          │ ~/.local/bin/herdr-open '\0'                          │
└────────────────────┴───────────────────────────────────────────────────────┘
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

HERDR = os.path.expanduser("~/.local/bin/herdr")


def fail(message):
    print(f"herdr-open: {message}", file=sys.stderr)
    if not sys.stderr.isatty():
        script = 'on run argv\ndisplay notification (item 1 of argv) with title "herdr-open"\nend run'
        subprocess.run(["/usr/bin/osascript", "-e", script, message], check=False)
    sys.exit(1)


def focused_cwd():
    try:
        out = subprocess.run([HERDR, "pane", "list"], capture_output=True, text=True, timeout=5, check=True).stdout
        data = json.loads(out)
        panes = data.get("result", data)["panes"]
    except (OSError, subprocess.SubprocessError, ValueError, KeyError) as e:
        fail(f"herdr からペインの一覧を取れません: {type(e).__name__}")
    for p in panes:
        if p.get("focused"):
            cwd = p.get("foreground_cwd") or p.get("cwd")
            if cwd:
                return Path(cwd)
    fail("フォーカス中のペインが見つかりません")


def bases(cwd):
    """cwd から git のルートまで。git の外なら cwd だけ。"""
    chain = [cwd, *cwd.parents]
    for i, d in enumerate(chain):
        if (d / ".git").exists():
            return chain[: i + 1]
    return [cwd]


def resolve(name):
    path = Path(os.path.expanduser(name))
    if path.is_absolute():
        return path if path.exists() else None
    return next((b / path for b in bases(focused_cwd()) if (b / path).exists()), None)


def main():
    args = sys.argv[1:]
    dry = args[:1] == ["-n"]
    if dry:
        args = args[1:]
    if len(args) != 1 or not args[0]:
        fail("使い方: herdr-open [-n] PATH[:LINE[:COL]]")
    text = args[0].rstrip(".,:;)")
    name, pos = re.fullmatch(r"(.+?)((?::\d+){0,2})", text, re.S).groups() if text else ("", "")
    found = resolve(name) if name else None
    if found is None:
        fail(f"見つかりません: {args[0]}")
    found = found.resolve()
    if found.is_dir():
        cmd = ["/usr/bin/open", "-R", str(found)]
    else:
        cmd = ["/usr/bin/open", str(found)]
    if dry:
        print(" ".join(cmd))
        return
    if subprocess.run(cmd, check=False).returncode != 0:
        fail(f"開けませんでした: {found}")


main()
```

（`name, pos = ...` で `:LINE[:COL]` を分離している箇所は残っているが、現在の `/usr/bin/open` に渡すのは `str(found)` だけで、`pos` は使っていない。）

## 探索範囲と運用の注意点

```svg
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 -11 564 350.8" width="564" height="351" role="img" aria-label="Schematic comparing herdr-open upward lookup stopping at .git and three dispatch outcomes on the left, with launching herdr from home versus from another repo on the right">
<text x="12" y="14" font-size="13" fill="currentColor">探索範囲（git ルートまで）と起動ディレクトリの注意（模式図）</text>
<text x="12" y="40" font-size="10.5" fill="currentColor" opacity="0.9">1. herdr-open の上向き探索</text>
<rect x="12" y="50" width="260" height="144" rx="6" fill="none" stroke="currentColor" stroke-width="1.1" stroke-dasharray="3 3" opacity="0.45"/>
<text x="22" y="66" font-size="9.5" fill="currentColor" opacity="0.7">~（探索対象外）</text>
<rect x="24" y="78" width="236" height="102" rx="6" fill="#3B82C4" fill-opacity="0.06" stroke="#3B82C4" stroke-width="1.8"/>
<text x="34" y="96" font-size="9.5" fill="currentColor">repo-b/（.git あり → ここで停止）</text>
<rect x="38" y="110" width="208" height="56" rx="5" fill="#3B82C4" fill-opacity="0.05" stroke="#3B82C4" stroke-width="1.3" stroke-dasharray="4 2"/>
<text x="48" y="129" font-size="9.5" fill="currentColor">repo-b/sub/（foreground_cwd）</text>
<text x="48" y="149" font-size="9" fill="currentColor" opacity="0.8">↑ ここから親をたどる</text>
<rect x="12" y="212" width="260" height="26" rx="5" fill="none" stroke="#00A876" stroke-width="1.8"/>
<text x="142" y="225" font-size="9.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">ファイル → /usr/bin/open（例: Zed）</text>
<rect x="12" y="246" width="260" height="26" rx="5" fill="none" stroke="#E69F00" stroke-width="1.5"/>
<text x="142" y="259" font-size="9.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">フォルダ → /usr/bin/open -R（Finder）</text>
<rect x="12" y="280" width="260" height="26" rx="5" fill="none" stroke="#D55E00" stroke-width="1.5" stroke-dasharray="4 3"/>
<text x="142" y="293" font-size="9.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">未検出 → macOS 通知（osascript）</text>
<path d="M288 34 L288 306" fill="none" stroke="currentColor" stroke-width="1.5" stroke-dasharray="3 3" opacity="0.2"/>
<text x="302" y="40" font-size="10.5" fill="currentColor" opacity="0.9">2. herdr を起動する場所の違い</text>
<rect x="302" y="50" width="250" height="118" rx="6" fill="#00A876" fill-opacity="0.05" stroke="#00A876" stroke-width="1.6"/>
<text x="312" y="68" font-size="10" fill="currentColor">~ から起動（推奨）</text>
<rect x="314" y="78" width="226" height="28" rx="4" fill="none" stroke="currentColor" stroke-width="1.1"/>
<text x="427" y="92" font-size="9" text-anchor="middle" dominant-baseline="central" fill="currentColor">iTerm2: ~/_sandbox/draft.md なし</text>
<rect x="314" y="128" width="226" height="28" rx="4" fill="none" stroke="#00A876" stroke-width="1.8"/>
<text x="427" y="142" font-size="9" text-anchor="middle" dominant-baseline="central" fill="currentColor">herdr-open → repo-b を正しく開く</text>
<path d="M427 109 L427 125" fill="none" stroke="#00A876" stroke-width="1.6"/><path d="M422.95 116 L427 125 L431.05 116" fill="none" stroke="#00A876" stroke-width="1.6"/>
<rect x="302" y="182" width="250" height="124" rx="6" fill="#D55E00" fill-opacity="0.05" stroke="#D55E00" stroke-width="1.6" stroke-dasharray="4 3"/>
<text x="312" y="200" font-size="10" fill="currentColor">repo-a から起動（取り違えの恐れ）</text>
<rect x="314" y="210" width="226" height="28" rx="4" fill="none" stroke="#D55E00" stroke-width="1.3" stroke-dasharray="4 3"/>
<text x="427" y="224" font-size="9" text-anchor="middle" dominant-baseline="central" fill="currentColor">iTerm2: repo-a/... が先に実在</text>
<rect x="314" y="260" width="226" height="34" rx="4" fill="none" stroke="#D55E00" stroke-width="1.5" stroke-dasharray="4 3"/>
<text x="427" y="271.15" font-size="9" text-anchor="middle" dominant-baseline="central" fill="currentColor">herdr-open が呼ばれる前に</text>
<text x="427" y="282.85" font-size="9" text-anchor="middle" dominant-baseline="central" fill="currentColor">別 repo の同名ファイルを開く</text>
<path d="M427 241 L427 257" fill="none" stroke="#D55E00" stroke-width="1.5" stroke-dasharray="4 3"/><path d="M422.95 248 L427 257 L431.05 248" fill="none" stroke="#D55E00" stroke-width="1.5" stroke-dasharray="4 3"/>
<text x="12" y="326" font-size="9" fill="currentColor" opacity="0.75">青=探索範囲(.git停止) / 緑=open・推奨 / 橙=Finder / 朱破線=未検出・取り違え</text>
</svg>
```

（図は動作の模式図。`repo-a` と `repo-b` は説明用の仮名。）

- サブディレクトリにいても、`bases(cwd)` が `.git` のあるルートまで上にたどるので、リポジトリルート基準の相対パスも開ける。git の外では `cwd` だけを見る。
- 基準になるのは「クリックしたペイン」ではなく「フォーカス中のペイン」。分割した別のペインにあるパスを開くときは、先にそのペインへフォーカスを移してからクリックする。
- `herdr` はホーム（`~`）から起動するほうが安全だ。あるリポジトリから起動していると、別リポジトリのペインで同名パスをクリックしたとき、`herdr-open` が呼ばれる前に iTerm2 が起動元リポジトリの別ファイルを先に見つけて開くことがある。
- 見つからない場合は何も開かず、macOS の通知でどのパスが見つからなかったかだけ出す。

## 確認できたこと

- `herdr-open -n` を使い、`/` から実行してもフォーカス中のペインのリポジトリ配下のファイルが検出された。
- `herdr` 経由で `_sandbox/` 配下の Markdown ファイルを Cmd+クリックして、Zed で開けた。
- 通常の `https://...` の URL（例: `https://example.com/...`）を Cmd+クリックして、これまでどおりブラウザで開けた。

手元に残したものは、`~/.local/bin/herdr-open`、iTerm2 の Smart Selection ルール `herdr path`、軽量化した Zed の設定、そして `.md` の関連付けだけになった。ちなみに時折正規表現から漏れて全体をクリックできないものが残っている。
