# 必ず役に立つ部分と、そうではない部分

「必ず」という言葉は強い。少なくとも zatudan のように、feature が増えた flat package を持つ Go application では、役に立つ部分と条件付きの部分はかなり分かれた。

## 役に立った部分

| 部分 | なぜ役に立ったか |
| --- | --- |
| boundary を catalog として見る | 件数ではなく、どの namespace がどこから使われているかで構造の重心が分かった |
| composition root の direct reference を疑う | API/Web では registration を移すだけで boundary が大きく減った。原因の順序を間違えにくい |
| shared infrastructure file を作る | `transport.go` / `runtime.go` / `render.go` / `scope.go` のように、file 自体の役目が読みやすくなった |
| test fixture の位置を考えさせる | 同じ package の test でも別 file namespace からの利用は crossing になる。fixture は暗黙の共有物ではなく明示的な所有者になった |
| file rename で namespace を直す | `contract_story_test.go` → `story_pages_test.go` のように、注釈を増やさず所有権を直せた |
| `shrink` で exported を狭める | exported は boundary 解析を免れるため、不要な exported が残ると lint 全体の感度が下がる。ここを掃除できた |
| build configuration ごとの検査 | story tag 側で 15 件見つかった。通常 build だけでは見えない ownership がある |

特に大きいのは、boundary を「違反」ではなく「依存の写像」として読むことだった。385 件という数だけ見ると絶望的だが、API 84 → 31、Web 195 → 107 という途中の数を見ると、少数の構造原因が大量の warning を生んでいたことが分かる。

## 盲信してはいけない部分

| 部分 | 信じすぎると何が起きるか |
| --- | --- |
| `declscope -fix` | shared 注釈を足して現状の coupling を承認する。所有権違いを直さずに警告だけ消える |
| boundary の個別報告 | 1件ずつ shared にすると、composition root が何でも知っている構造を温存する |
| `shrink` の exported 判定 | reflection、template、interpreter、build tag の利用を見落とすことがある |
| automatic fix | nested module uncertainty で出ないことがある。出ても rename 後の architecture までは分からない |
| 同じ package の test だから安全という感覚 | declscope では test file も namespace を持つ。white-box test が他 namespace の実装へ踏み込むことは普通に起きる |
| type の exported という事実 | exported type だからといって、その unexported field まで自動的に shared 意図になるわけではない。必要なら type に明示する |
| 0 件という状態 | 動的経路を ignore で明示した後の 0 件は「何もない」ではなく「例外の理由も書いた」という意味になる |

## `-fix` が特に危険だった理由

`-fix` は間違ったツールではない。導入初期に既存コードを baseline 的に扱う用途では意味がある。しかし今回の目的は構造整理だった。警告を shared で消すと、次の2つが同じ見た目になる。

1. 本当に共有基盤であるもの
2. たまたま別 file から使われてしまった implementation detail

この2つを分けることが今回の主題だったので、全件 `-fix` は目的と逆だった。実際には file move と registration 抽出でかなり減り、shared 注釈は transport/render/runtime、cross-feature lookup、test fixture などに限られた。

## `shrink` は正しかったが、正しさの種類が違う

`shrink` の報告はかなり正確だった。CLI の `Options` や Web renderer、gitrepo error は、実際に外から必要ない exported だった。ここは役に立つ。

一方で、exported field が必要な理由は static call graph に書いていないことがある。`encoding/json` と `text/template` は exported field を reflection で読む。storybook は exported `Story*` を interpreter で発掘する。つまり `shrink` は「static に見える外側の利用」では正しいが、「実行時に必要な名前」の全てを知っているわけではない。

ここは lint の欠陥というより、Go プログラムが持つ動的経路の cost である。理由つき ignore は、lint を黙らせるためではなく、その cost をコード側に明記するためにある。

## 意外と役に立った部分

test 込みの解析である。最初は noise に見えたが、test は本当の所有権を炙り出した。

- production では private に見える helper を、別 file の white-box test が触っていた
- fixture が小さい helper ではなく、Store contract の大きな in-memory implementation だった
- storybook は build tag で production から隠れているが、実際には renderer と page model の内部契約に強く依存していた

つまり test 込みの warning は、「test が実装詳細に入りすぎ」という意味だけではない。test が暗黙に仮定している internal contract を見せる。その contract を残すなら shared seam として明示し、test 対象が違うなら file を移す。

## あまり役に立たなかった部分

件数そのものである。385 件や 438 件は初見のインパクトにはなるが、作業の単位にはならなかった。registration 1か所で数十件消える。逆に残り1件が reflection のような重要な例外を示すこともある。

また、明示的な `//declscope:namespace` や `//declscope:core` がない限り、file 名から機械的に namespace が決まる。命名が悪いと warning は増えるが、その意味は「名前を直せ」だけではない。file の位置、型の所有者、test の対象、shared infrastructure、namespace/core 指定のどれが間違っているかは人間が読む必要がある。この点は [04-namespace-and-maintenance.md](04-namespace-and-maintenance.md) で追加検証した。
