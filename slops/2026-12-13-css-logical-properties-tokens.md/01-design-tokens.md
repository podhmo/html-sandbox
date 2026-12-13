# exact duplicateだけをdesign tokenにする

> [!NOTE]
> 執筆: Devin。これは [CSSのlogical propertiesは「左右の指定」を「方向の意図」へ変える](#cssのlogical-propertiesは左右の指定を方向の意図へ変える) の続きである。対象は [podhmo/go-classic-mpa-sample#187](https://github.com/podhmo/go-classic-mpa-sample/pull/187)。執筆後に merge 済みになった。

## 先に結論

design token の整理は、重複した文字列を見つけて全部 custom property にすることではない。今回は exact duplicate だけを整理した。同じ値で、同じ意味で、複数の利用者がいるものだけである。

追加した token は少ない。

```css
:root {
  --radius-pill: 999px;
  --shadow-overlay: 0 8px 24px rgb(0 0 0 / 0.18);
  --ring-accent: 0 0 0 1px var(--accent);
}
```

あわせて、label badge と category badge の共通する pill base を grouped selector へ寄せた。逆に、dialog scrim、alpha の違う shadow、danger-soft 色、`badge-answered` / `badge-answer` は統合しなかった。

今回の主題は token の追加ではなく、「同じに見えるものを同じ知識とみなすかどうか」の境界である。

## custom propertyは変数ではあるが、ただの文字列入れではない

CSS custom property は、`--name: value` で定義し、`var(--name)` で参照する仕組みである。Sass の変数と違って browser が解釈し、cascade と継承に乗る。`:root` に置けばページ全体へ継承されるし、component や subtree で上書きできる。

そのため custom property は、単なる文字列の別名ではなく、その場所で意味を持つ値の供給点になる。design token と呼ぶときは、さらに「色」「半径」「影」「間隔」などの設計判断を名前で参照する意図が入る。

たとえば `999px` という値だけを見ると、偶然 pill shape に十分大きい radius である。そこへ `--radius-pill` という名前を付けると、「円弧の半径が 999px 必要」ではなく、「pill shape にする」という意図が読める。

ただし、名前を付ける行為にはコストがある。利用者が1つしかない値まで token にすると、読む人は定義と利用者を往復する。値を変えたいのか、意味を変えたいのかも分かりにくい。だから今回は、重複があって意味も同じものだけを token にした。

## 重複は3種類に分けた

事前監査では token 候補を3つに分けた。

| 分類 | 意味 | 今回の扱い |
| --- | --- | --- |
| exact duplicate | 値も意味も同じで、複数の利用者がいる | token または共通 rule へ寄せる |
| semantic duplicate | 意味は近いが、値や用途が完全には同じでない | 統合しない |
| 単独 | 利用者が1つ、または共有する意味がまだない | token にしない |

ここでいう exact は、単に文字列が同じという意味ではない。たとえば同じ `0 8px 24px rgb(0 0 0 / 0.18)` でも、toast と narrow nav menu のように「viewport 上に浮いた overlay」という意味が同じなら token にできる。逆に、たまたま色が近いだけの danger 背景は、用途が違うなら exact duplicate ではない。

modern-web-guidance の `css` guide は design token を tier へ分ける例を示している。literal token、semantic token、general UI token、component tokenである。一方で同じ guide は、小さい scope では tier を増やしすぎないようにとも言っている。この repository は単一の hand-written CSS を持つ小さなアプリなので、大掛かりな tier 設計は不要だった。今回必要だったのは、すでに存在する semantic token の近くへ、少数の general UI token を足すことだけだった。

## exact duplicateとして寄せたもの

今回寄せたのは4系統である。

| 対象 | 変更前 | 変更後 |
| --- | --- | --- |
| pill radius | `border-radius: 999px` が複数箇所 | `border-radius: var(--radius-pill)` |
| overlay shadow | toast と narrow nav menu に同じ `0 8px 24px rgb(0 0 0 / 0.18)` | `box-shadow: var(--shadow-overlay)` |
| accent ring | comment target/new に同じ `0 0 0 1px var(--accent)` | `box-shadow: var(--ring-accent)` |
| hardcoded radius | `6px` が既存 `--radius` と同じ | `var(--radius)` |

これらは値が同じというだけでなく、役割も同じだった。特に `--shadow-overlay` は toast と narrow nav menu で共有していた。dialog や back-to-top の shadow とは別物である。

`--ring-accent` は少し名前が難しい。comment target/new の highlight は、ふつうの box shadow のように影を落とすものではなく、要素の外周へ 1px の accent ring を付けるものだった。`--shadow-accent` ではなく `--ring-accent` にしたのは、その意味を残すためである。

## tokenではなく共通ruleへ寄せたもの

label badge と category badge は、長文省略、pill shape、padding、font-size、font-weight、line-height が同じだった。しかし全部を token にする必要はない。複数の declaration が同じ component family の base を形作っていたので、selector list で共通部を共有した。

簡略化すると、変更前は次のように2回書かれていた。

```css
.label-badge {
  display: inline-block;
  max-inline-size: min(100%, 12rem);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  padding-block: 1px;
  padding-inline: 10px;
  font-size: 0.78rem;
  font-weight: 600;
  line-height: 1.6;
  border-radius: 999px;
}

.category-badge {
  display: inline-block;
  max-inline-size: min(100%, 12rem);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  padding-block: 1px;
  padding-inline: 10px;
  font-size: 0.78rem;
  font-weight: 600;
  line-height: 1.6;
  border-radius: 999px;
}
```

変更後は base だけを共有する。

```css
.label-badge,
.category-badge {
  display: inline-block;
  max-inline-size: min(100%, 12rem);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  padding-block: 1px;
  padding-inline: 10px;
  font-size: 0.78rem;
  font-weight: 600;
  line-height: 1.6;
  border-radius: var(--radius-pill);
}
```

色と interaction は共有していない。label badge は DB が持つ `--label-color` を使い、長い名前を hover/focus で広げる。category badge は fixed accent color で、filter behavior を持つ。共通なのは compact pill の器であって、badge の意味全体ではない。

ここで token にしない判断が重要である。`max-inline-size: min(100%, 12rem)` や `font-size: 0.78rem` まで token にすると、今度は label と category 以外の pill が同じ値を使いたいときに、意味を持たない依存が増える。共通 component base として共有するほうが、今の scope では素直だった。

## semantic duplicateは統合しなかった

shadow は一番誘惑が強かった。`app.css` には、浮いた要素の shadow が複数ある。値だけを見ると近い。

| 利用者 | 値 |
| --- | --- |
| header stuck | `0 4px 12px rgb(0 0 0 / 0.14)` |
| back-to-top | `0 2px 8px rgb(0 0 0 / 0.15)` |
| toast / narrow nav menu | `0 8px 24px rgb(0 0 0 / 0.18)` |
| dialog | `0 8px 24px rgb(0 0 0 / 0.25)` |

toast と narrow nav menu は同じだった。dialog は offset と blur が同じでも alpha が違う。header と back-to-top は blur も alpha も違う。これらを無理に `--shadow-lg` や `--shadow-sm` へ寄せると、今度は token 名だけが増え、実際の意味は薄れる。

ここで必要なのは elevation system の設計であって、重複削除ではない。今の UI に本当に複数の elevation level が必要なのか、level 間の差は何を意味するのか、という設計を先に決める必要がある。今回はそこまでやらなかった。値が近いことを理由に統合すると、後から本当の elevation system を入れにくくなる。

danger-soft も同じだった。merge conflict banner と file deletion badge は、意味としてはどちらも danger に近い。しかし用途と背景の決まり方が違う。同じ danger family だからといって1 token にすると、片方の変更がもう片方へ漏れる。今回は semantic duplicate として残した。

## 単独値はtokenにしなかった

dialog scrim の `rgb(0 0 0 / 0.45)`、header stuck shadow、dialog shadow、back-to-top shadow は token にしなかった。現状では利用者が1つ、または値が違う。

特に scrim は `--scrim` という token を作りたくなる。しかし利用者が dialog だけなら、`--scrim` は値の別名でしかない。将来、drawer や別の modal layer が同じ scrim を使うなら、そのときに token へ昇格させるほうが自然である。

この判断はケチではない。token は、値を共有することより、設計判断を共有することに意味がある。利用者が1つしかない判断は、まだ共有されていない。

## class名まで統合しなかった例

`badge-answered` と `badge-answer` は見た目が同じだった。しかし統合しなかった。

- `badge-answered`: discussion 全体が answered であることの表示
- `badge-answer`: どの comment が answer かの表示

同じ色や形でも、semantic state は違う。class を1つにすると、後で「discussion 全体の表示だけ変えたい」「answer comment の表示だけ変えたい」となったときに分け直す必要がある。CSS token の重複削除と、markup の semantic state の統合は別の問題である。

## 何が変わったか

今回の token PR で変わったのは、色や影の見た目ではない。同じ設計判断がどこに書かれているかである。

変わったもの:

- pill shape は `--radius-pill` で参照できる
- toast と narrow nav menu の overlay shadow は `--shadow-overlay` を共有する
- comment target/new の highlight は `--ring-accent` を共有する
- hardcoded `6px` は既存 `--radius` へ寄せられた
- label/category badge の compact pill base は grouped selector に集まった

変わっていないもの:

- dialog scrim
- alpha の違う shadow 群
- merge conflict banner と file deletion badge の danger-soft 色
- `badge-answered` / `badge-answer` の class 名
- visual design

ここでも、見た目が同じであることは visual-diff で確認した。design token の変更は computed value が同じはずなので、差分が出たら token 化の過程で値を取り違えたことになる。

## 結論

design token は、重複文字列の回収装置ではない。設計判断を共有する名前だった。今回は exact duplicate だけを token または共通 rule に寄せ、semantic duplicate と単独値は残した。

この保守的な整理には意味がある。shadow や danger-soft を浅い分類で統合しなかったので、将来 elevation system や semantic color を本格的に設計するときに、誤った依存をほどく必要がない。まず exact duplicate だけを確実に潰し、設計が必要なものは設計の問題として残す。それが今回の境界だった。

## 確認したもの

- 実装 PR: [podhmo/go-classic-mpa-sample#187](https://github.com/podhmo/go-classic-mpa-sample/pull/187)。merge済み
- 追加 token: [internal/web/static/app.css](https://github.com/podhmo/go-classic-mpa-sample/blob/ab72669/internal/web/static/app.css)
- 分類と判断: [docs/ja/decisions.md](https://github.com/podhmo/go-classic-mpa-sample/blob/ab72669/docs/ja/decisions.md)
- custom property の一次情報: [MDN — Using CSS custom properties](https://developer.mozilla.org/en-US/docs/Web/CSS/Guides/Cascading_variables/Using_custom_properties)
- modern-web-guidance: [GoogleChrome/modern-web-guidance](https://github.com/GoogleChrome/modern-web-guidance) の `css` guide
