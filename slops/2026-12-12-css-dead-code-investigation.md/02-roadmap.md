# 採用したロードマップ

ロードマップは [podhmo/go-classic-mpa-sample の TODO.md](https://github.com/podhmo/go-classic-mpa-sample/blob/main/TODO.md) に入れた。原則は、1段階ずつ小さな PR にし、変更前に `tools/visual-diff.sh update`、変更後に `tools/visual-diff.sh check` を行うことである。

順番には意味がある。削除や再編の前に観測面を作り、構造変更の前に dead code の第一回 audit を済ませ、`@scope` は最後に回す。

## 1. CSS audit の fixture gap を埋める

最初に storybook の観測面を増やす。workspace/auth、pagination の端ページ、markdown editor の runtime state など、coverage 上の盲点を fixture にする。

先に coverage matrix を決める。storybook、visual-diff、実ブラウザ検証のどこで何を見るかを固定しないと、fixture を増やしても判断材料にならない。

この段階では CSS の構造変更や削除はしない。

## 2. CSS dead code audit の第一回を実行する

repo に audit tooling を常設せず、監査時の一時 script / `npx` で調べる。rendered HTML inventory、dynamic class family safelist、CDP rule usage、visual-diff を組み合わせる。

削除するのは、確実だと説明できる custom property / selector だけである。fixture gap、fallback、runtime state は削除しない。raw JSON や一時生成物はコミットしない。

この audit は「大量削除」のためではなく、今後の構造変更の前に、消せるものと消せない理由を一度分けるためである。

## 3. `@layer` を導入する

全 rule を `reset` / `base` / `layout` / `components` / `utilities` / `overrides` に分ける。ここでは selector/declaration をできるだけ変えない。unlayered rule の残留と layer order を確認する。

この PR は構造変更である。nesting、logical property、dead code 削除を混ぜない。見た目不変を visual-diff で確認するのが目的である。

## 4. 状態/fallback を native nesting へ寄せる

`.label-badge`、`.toast`、`.copy-btn`、`.nav-menu` などで、hover/focus/reduced-motion/`@supports` を component の近くへ集める。nesting は 1〜2 段までに止める。

ここでも見た目を変えない。`@supports` fallback の意図や browser support コメントは削らない。

前の章の `.label-badge` の例は、この段階と `@layer` 導入の両方が終わった後の着地点である。実際の PR では2つを混ぜない。

## 5. logical properties と design token を整理する

stylelint の `property-layout-mappings` は参考にするが、repo に stylelint config は置かない。component 単位で inline/block direction へ直し、shadow/scrim/badge pill の重複を semantic token または共通部へ寄せる。

viewport 固定配置や 1px clip は機械変換しない。`prefers-color-scheme` fallback の削除可否もここで評価する。fallback を消す場合は、構造変更とは別の小さな変更にし、light/dark 両方の visual-diff を確認する。

## 6. CSS invariant test を拡充する

`TestStaticCSS` に低コストな invariant を足す。候補は custom property の未定義参照、dynamic class family safelist、layer order である。

dead code 検出そのものを CI 化するのではない。常時動く regression 防止だけを育てる。

## 7. `@scope` の採用可否を再調査する

これは最後である。1〜6 が完了するまで着手しない。Baseline status と browser support policy を確認し、policy を満たす場合だけ spike の要否を判断する。

現時点では実装しない。`@scope` は donut scope / scope proximity に魅力があるが、2026-12 時点では Baseline newly available であり、今回の policy では採用しない。

## なぜこの順か

fixture gap を先に埋めるのは、coverage の盲点を dead code と誤認しないためである。dead code audit を `@layer` の前に置くのは、構造変更で rule が移動する前に、消せるものを小さく消すためである。

`@layer` を nesting より先に置くのは、cascade の大枠を先に固定し、その後で component 内部の配置を変えるためである。logical property と token は構造が安定してからの方が diff を読みやすい。invariant test は、入れた構造が後戻りしないように最後に育てる。`@scope` は現行 policy に合わないので、全て終わってから再調査する。

このロードマップは「CSS を新しくする」ことが目的ではない。削除・再編・検証を分け、それぞれの PR で失敗原因を特定できるようにすることが目的である。
