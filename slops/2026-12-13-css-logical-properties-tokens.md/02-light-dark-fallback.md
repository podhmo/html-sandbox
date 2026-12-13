# light-dark()時代のprefers-color-scheme fallbackをどう判断するか

> [!NOTE]
> 執筆: Devin。これは [CSSのlogical propertiesは「左右の指定」を「方向の意図」へ変える](#cssのlogical-propertiesは左右の指定を方向の意図へ変える) の続きである。対象は [podhmo/go-classic-mpa-sample#188](https://github.com/podhmo/go-classic-mpa-sample/pull/188)。執筆後に merge 済みになった。

## 先に結論

今回は `@media (prefers-color-scheme: dark)` による fallback を削除した。ただし、これは「`light-dark()` があるので media query は古い書き方」という意味ではない。

正確には次の判断だった。

1. `light-dark()` は、この repository の browser support policy では前提にできるまで普及した
2. fallback は duplicate になっていたが、unsupported browser の挙動は dark theme を失って light theme へ落ちる
3. その degraded mode は致命傷ではなく、supported browser の visual-diff は変わらない
4. だから `@media` fallback だけを消し、`@supports` と light token の初期値は残す

modern-web-guidance の `dark-mode` guide は、`color-scheme` に対応しつつ `light-dark()` に未対応の browser 向けには `prefers-color-scheme` fallback を使う案内をしている。今回の削除は、一般向けの推奨を否定するものではない。この repository が明示した Baseline widely available 前提の custom policy の中で、fallback のコストと degradation を比較した結果である。

## 3つの仕組みを分ける

dark mode まわりには、似た名前の仕組みが3つある。

| 仕組み | 何をするものか |
| --- | --- |
| `color-scheme` | element がどの配色体系を扱えるか browser へ伝える。form control や scrollbar などの native UI にも影響する |
| `light-dark()` | computed な `color-scheme` に応じて、CSS 値を light/dark から選ぶ |
| `prefers-color-scheme` | user の OS/browser 設定を media query として読む |

このうち `light-dark()` と `prefers-color-scheme` は、単一の global theme だけなら似た結果になる。しかし同じものではない。`light-dark()` は element に適用された `color-scheme` を見る。一方、`prefers-color-scheme` は環境設定を見る。subtree で `color-scheme` を変えた場合に追随するのは `light-dark()` のほうである。

今回の CSS でも、先頭で raw value を light/dark に分けていた。

```css
:root {
  color-scheme: light dark;

  --bg-light: #f6f8fa;
  --bg-dark: #0d1117;

  --bg: var(--bg-light);
}
```

対応 browser では、`@supports` の中で `light-dark()` へ差し替える。

```css
@supports (color: light-dark(#000, #fff)) {
  :root {
    --bg: light-dark(var(--bg-light), var(--bg-dark));
  }
}
```

ここで raw value を `--bg-light` / `--bg-dark` として残しているのは、fallback だけのためではない。modern-web-guidance の `dark-mode` guide も、raw color values を separate custom properties に残すと組み合わせやすいと案内している。theme 切替だけでなく、別の派生色を作るときにも使える。

## 変更前のfallbackは何をしていたか

変更前は、`@supports` に加えて `@media (prefers-color-scheme: dark)` の block があった。簡略化すると次の形である。

```css
:root {
  --bg: var(--bg-light);
}

@media (prefers-color-scheme: dark) {
  :root {
    --bg: var(--bg-dark);
  }
}

@supports (color: light-dark(#000, #fff)) {
  :root {
    --bg: light-dark(var(--bg-light), var(--bg-dark));
  }
}
```

supported browser では最後の `light-dark()` が効く。したがって media fallback は、ほぼ duplicate だった。それでも残っていたのには理由がある。`light-dark()` に未対応で、`color-scheme` や `prefers-color-scheme` には対応している少し古い browser でも dark theme を出せるからである。

この「少し古い browser」をどこまで支援するかが問題だった。

## support floorを確認する

今回確認した数字は次のとおりである。

| 機能 | Chrome/Edge | Firefox | Safari | 状態 |
| --- | --- | --- | --- | --- |
| `light-dark()` | 123 | 120 | 17.5 | 2024-05-13 に newly available、2026-11-13 に widely available |
| selector nesting | 120 | 117 | 17.2 | 既にこの stylesheet が使っている |
| `color-scheme` | 98 | 96 | 13 | widely available |

Baseline では、主要 browser へ揃って入った時点が newly available、そこから一定期間が経ったものが widely available になる。`light-dark()` は 2024-05-13 に揃い、2026-11-13 に widely available の条件へ入った。つまり今回の判断は、機能が出た直後に採用したという話ではない。

少し奇妙に見えるのは、native nesting のほうが低い browser version から使えることだ。つまり Chrome/Edge 120〜122 のように、nesting は使えるが `light-dark()` は使えない browser が理論上はある。しかしこの repository の policy は、個別 version の完全網羅ではなく、Baseline newly available の機能は使わない、widely available なら使ってよい、というものだった。

そのため問題は、「Chrome/Edge 120〜122 を個別に助けるか」ではなく、「widely available になった `light-dark()` を前提にしてよいか」だった。2026-12 時点では前提にできると判断した。

## fallbackを残すコスト

fallback は無害なので残してもよい、という考え方もある。実際、見た目が変わらないなら残すほうが安全に見える。それでも消したい理由は、knowledge duplication だった。

media fallback は token ごとに同じ対応を2回書く。

```css
--bg: var(--bg-light);

@media (prefers-color-scheme: dark) {
  --bg: var(--bg-dark);
}

@supports (color: light-dark(#000, #fff)) {
  --bg: light-dark(var(--bg-light), var(--bg-dark));
}
```

新しい token を足したとき、`--x-light` / `--x-dark`、light 初期値、media fallback、`light-dark()` の4箇所をそろえる必要がある。1つ漏れると、対応 browser では正しくても unsupported browser でだけ違う色になる。fallback を残すということは、古い browser 用の並行実装を今後も保守するということである。

今回は、その並行実装の価値が support policy より小さいと判断した。

## なぜ@supportsは残すのか

`light-dark()` が前提にできるなら、`@supports` も消せばよいように見える。しかし今回は残した。

```css
:root {
  --bg: var(--bg-light);
}

@supports (color: light-dark(#000, #fff)) {
  :root {
    --bg: light-dark(var(--bg-light), var(--bg-dark));
  }
}
```

理由は、custom property の invalid value の扱いが分かりにくいからだ。custom property は宣言時に具体的な色として解釈されず、raw token のように保持される。未知の関数 `light-dark()` が入っていても、custom property 自体はその時点では捨てられないことがある。後で `var(--bg)` が実際の `color` や `background` に代入されたときに invalid になり、expected な light fallback を失う危険がある。

`@supports` 内に置けば、未対応 browser は `light-dark()` の代入自体を行わない。結果として、最初に書いた light token がそのまま残る。今回残したい degraded mode は、「色が落ちる」ではなく「常時 light theme になる」だった。だから `@supports` と light 初期値は残した。

## unsupported simulationで何を見たか

実際の古い browser を用意しなくても、Playwright route で CSS レスポンスを書き換えれば近い状態を作れる。今回は `light-dark(` を未知の関数名 `unsupported-light-dark(` へ置き換え、dark scheme を emulate した。

結果は次のとおりだった。

| 状態 | body background | body text |
| --- | --- | --- |
| 削除前 | `rgb(13, 17, 23)` | `rgb(240, 246, 252)` |
| 削除後 | `rgb(246, 248, 250)` | `rgb(31, 35, 40)` |

削除前は media fallback により dark theme が残った。削除後は light token 初期値が残り、常時 light theme になった。つまり失う影響は明確で、unsupported browser では dark theme を失う。ただし、真っ黒な画面や transparent background になるのではなく、通常の light theme として読める。

この挙動は意図的な degradation として受け入れた。supported browser 側の light/dark visual-diff では差が出ていない。fallback 削除で変わるのは unsupported browser だけである。

## media queryを全部否定しない

ここで重要なのは、`prefers-color-scheme` 自体が不要になったわけではないことだ。

modern-web-guidance の `dark-mode` guide には、OS/browser chrome の色に合わせて light/dark の色ペアを微調整したい場合に `prefers-color-scheme` を使う案内がある。また、`light-dark()` に未対応な browser を支援対象に含めるなら、media fallback は依然として有効である。

今回消したのは、この repository のこの token 切替における duplicate である。manual theme toggle を作る場合や、component ごとに `color-scheme` を変える場合、画像を切り替える場合には、また別の設計になる。`light-dark()` が使えるからといって、すべての media query を機械的に削除できるわけではない。

## 何が変わったか

変わったもの:

- `@media (prefers-color-scheme: dark)` にあった token 上書きが消えた
- token 追加時にそろえる場所が1つ減った
- `light-dark()` 未対応 browser の degraded mode は dark theme ではなく常時 light theme になった

変わっていないもの:

- `color-scheme: light dark`
- raw `--*-light` / `--*-dark` token
- light token の初期値
- `light-dark()` を `@supports` の中に置く構造
- supported browser の light/dark visual

この変更は、新しい機能の導入ではなく、support policy に合わせた fallback の整理だった。ただし fallback の削除は feature removal と似た側面があるため、通常の visual-diff だけでは不十分だった。unsupported simulation で「何を失うか」を先に確認したことが、削除判断の中心である。

## 結論

`light-dark()` は redundant media query を減らせる。しかし fallback を消せるかどうかは、機能の新しさだけでは決まらない。browser support policy、unsupported browser での degradation、fallback の保守コストを一緒に見る必要がある。

今回は `light-dark()` が widely available の条件へ入り、unsupported browser でも常時 light theme という許容できる degraded mode になることを確認した。だから media fallback を消し、`@supports` と light 初期値は残した。これは「古い fallback は要らない」という話ではなく、「支援する対象を決めたら、fallback もその対象に合わせて設計できる」という話である。

## 確認したもの

- 実装 PR: [podhmo/go-classic-mpa-sample#188](https://github.com/podhmo/go-classic-mpa-sample/pull/188)。merge済み
- 削除後の token 構造: [internal/web/static/app.css](https://github.com/podhmo/go-classic-mpa-sample/blob/ab72669/internal/web/static/app.css)
- support floor と unsupported simulation の記録: [docs/ja/decisions.md](https://github.com/podhmo/go-classic-mpa-sample/blob/ab72669/docs/ja/decisions.md)
- `light-dark()` の一次情報: [MDN — light-dark()](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Values/color_value/light-dark)
- `color-scheme` の一次情報: [MDN — color-scheme](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties/color-scheme)
- modern-web-guidance: [GoogleChrome/modern-web-guidance](https://github.com/GoogleChrome/modern-web-guidance) の `dark-mode` guide
