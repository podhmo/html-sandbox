# 書き方の一例: `.label-badge` はどう変わるか

この章は実装済みコードの報告ではなく、調査で採用した方向を具体的に見せるための例である。対象は [podhmo/go-classic-mpa-sample](https://github.com/podhmo/go-classic-mpa-sample) の現行 `internal/web/static/app.css` にある `.label-badge` 周辺。コメントと一部の長い色計算は読みやすさのために整形しているが、rule の並びは現行コードに沿っている。

重要なのは、この例で主に変わるのは property 名ではないことだ。`.label-badge` は現行コードでも既に `max-inline-size` を使っている。変わる中心は、base style、focus/hover、reduced-motion、`@supports` fallback がバラバラの場所に書かれる形から、component の近くに集まる形である。

## 現状: component から状態と fallback が離れる

現状は `.label-badge` の base rule があり、その後ろに `@supports`、focus、hover、reduced-motion が別ブロックとして続く。

```css
.label-badge {
  display: inline-block;
  max-inline-size: min(100%, 12rem);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  vertical-align: bottom;
  padding: 1px 10px;
  font-size: 0.78rem;
  font-weight: 600;
  line-height: 1.6;
  border-radius: 999px;
  --label-bg: var(--label-color, var(--border-muted));
  background-color: var(--label-bg);
  color: #1f2328;
  border: 1px solid var(--label-border);
}

@supports (color: color(from red xyz-d65 calc(sign(0.5 - y)) y z)) {
  .label-badge {
    --label-y: max(0, sign(0.17913 - y));
    color: color(from var(--label-bg) xyz-d65 calc(var(--label-y) * 0.9505)
        var(--label-y) calc(var(--label-y) * 1.089));
  }
}

@supports (color: contrast-color(red)) {
  .label-badge {
    color: contrast-color(var(--label-bg));
  }
}

.label-badge:focus-visible {
  max-inline-size: 100%;
}

@media (hover: hover) {
  .label-badge:hover {
    max-inline-size: 100%;
  }

  a.label-badge:hover {
    text-decoration: none;
    filter: brightness(0.95);
  }
}

@media (prefers-reduced-motion: no-preference) {
  .label-badge {
    transition: max-inline-size 0.3s;
  }
}
```

この形でも動く。問題は、`.label-badge` を触る人が base rule だけ見ればよい状態ではないことだ。hover/focus の挙動、reduced-motion、色の fallback が別々のブロックに分かれている。さらに全体では 21 個の `@media (hover: hover)` があるため、component ごとの状態がファイル全体へ散りやすい。

## 目指す形: layer の中で component に集める

最終的な方向としては、layer を宣言し、component の base/state/fallback を近くへ集める。

```css
@layer reset, base, layout, components, utilities, overrides;

@layer components {
  .label-badge {
    display: inline-block;
    max-inline-size: min(100%, 12rem);
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    vertical-align: bottom;
    padding: 1px 10px;
    font-size: 0.78rem;
    font-weight: 600;
    line-height: 1.6;
    border-radius: 999px;
    --label-bg: var(--label-color, var(--border-muted));
    background-color: var(--label-bg);
    color: #1f2328;
    border: 1px solid var(--label-border);

    &:focus-visible {
      max-inline-size: 100%;
    }

    @media (hover: hover) {
      &:hover {
        max-inline-size: 100%;
      }

      &:is(a):hover {
        text-decoration: none;
        filter: brightness(0.95);
      }
    }

    @media (prefers-reduced-motion: no-preference) {
      transition: max-inline-size 0.3s;
    }

    @supports (color: color(from red xyz-d65 calc(sign(0.5 - y)) y z)) {
      --label-y: max(0, sign(0.17913 - y));
      color: color(from var(--label-bg) xyz-d65 calc(var(--label-y) * 0.9505)
          var(--label-y) calc(var(--label-y) * 1.089));
    }

    @supports (color: contrast-color(red)) {
      color: contrast-color(var(--label-bg));
    }
  }
}
```

これは実装時にこのまま機械変換するという意味ではない。特に `a.label-badge:hover` を `&:is(a):hover` に書き換えるかは、specificity と可読性を見て判断する。ここでは `a` の type specificity を `:is(a)` 経由で残し、元の `a.label-badge:hover` に近い specificity を保つ意図の例である。ただし、この種の書き換えは visual-diff とレビューで個別に見るべき場所である。

`@supports` の順序も重要だ。`color(...)` による計算と `contrast-color(...)` の両方に対応する browser では、後に書かれた `contrast-color(...)` が勝つ。nested rule に集めるときも、この順序を意味なく並べ替えてはいけない。

## この例で変わらないもの

この例は「新しい CSS 機能を全部入れる」話ではない。次は変わらない、または別の判断である。

- `@scope` は使わない。他の CSS 改善が終わった後に採用可否を再調査する
- ファイルは分割しない。単一 `app.css` の中で layer を作る
- logical property の全面変換は別タスク。`.label-badge` は既に一部 logical property を使っている
- dead code 削除は別タスク。ここでは rule を減らしていない
- `@layer` 導入と nesting 移行は別 PR。上の例は両方が終わった後の着地点を示している

つまり書き方の方向は、「selector ごとにファイル末尾へ足す」から、「layer の中で component 単位に base/state/fallback をまとめる」へ変わる。削除量やファイル分割ではなく、次に触る人が関連 rule を見落とさないことを目指している。
