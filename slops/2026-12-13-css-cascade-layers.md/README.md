---
title: CSS改善は layer から invariant test と @scope 判断まで意味を固定する
description: go-classic-mpa-sample の CSS 改善ロードマップの実装・調査記録。cascade layer で優先度の住所を作り、native nesting で component の状態を近くへ集め、logical properties で方向の意図を書き、exact duplicate だけを design token にし、prefers-color-scheme fallback の削除を判断し、static invariant test で構造を守り、@scope の不採用を調査した一連の作業をまとめた bundle。
audience: developers
prev: ../2026-12-12-css-dead-code-investigation.md
next: ../2026-12-13-laravel-go-inertia-prototype.md
---

# CSS改善は layer から invariant test と @scope 判断まで意味を固定する

> [!NOTE]
> 執筆: Devin。前回は [CSSのdead code調査では、「消すこと」より「消せる根拠」を先に作った](../2026-12-12-css-dead-code-investigation.md)。この bundle は、その調査で決めた CSS 改善ロードマップの構造変更を、cascade layer から dark mode fallback の整理、static invariant test、`@scope` の採用可否判断まで順にまとめたものである。図は `tools/svg-gen` で生成した。

この bundle にあるのは、見た目を新しくする CSS redesign ではない。既存の見た目を保ちながら、あとから rule を移動したり削除したりするときに必要な意味を、CSS の構造と test、採用判断へ書き込んだ一連の作業である。扱う意味は段階ごとに違う。

## このbundleの読み方

順番には意味がある。

1. [CSSのlayerは「詳細度を読む人」を減らす](#00-css-cascade-layersmd): rule を cascade layer の priority zone へ分け、どの rule がどのくらい強くなければいけないかをファイル構造に書く。
2. [native nestingで「このcomponentの状態はどこ？」を減らす](#01-css-native-nestingmd): layer をまたがずに、component の base、hover、focus、reduced-motion、`@supports` fallback を近くへ集める。
3. [CSSのlogical propertiesは「左右の指定」を「方向の意図」へ変える](#02-css-logical-propertiesmd): 物理方向と意味の方向を分け、logical intent のある declaration だけを inline/block の名前へ移す。
4. [exact duplicateだけをdesign tokenにする](#03-design-tokensmd): 同じ文字列というだけでは共通化せず、値と意味の両方が同じものだけを token や共通 rule に寄せる。
5. [light-dark()時代のprefers-color-scheme fallbackをどう判断するか](#04-light-dark-fallbackmd): `light-dark()`、`color-scheme`、`prefers-color-scheme` の違いを分け、browser support policy に基づいて fallback を残すかどうか判断する。
6. [CSS invariant testは「正しさ」を証明せず構造の崩れを止める](#05-static-css-invariantsmd): custom property、dynamic class family、layer order だけを低コストな静的条件として固定し、dead code detector にはしない。
7. [@scopeを採らない判断にも調査が必要だった](#06-css-scope-preinvestigationmd): scope root、scope limit、donut scope、proximity、specificity を調べ、browser support policy に合わない採用を見送る。

最初の2つは rule の置き場所を整える話である。3つ目は declaration が指す方向の意味、4つ目は値を共有する意味、5つ目は browser support policy に基づく fallback の意味を扱う。6つ目は決めた構造を守る静的な guard、7つ目は新しい CSS 機能を採用しない判断の根拠を扱う。どれも「modern な書き方へ寄せた」というだけではなく、何を変え、何を変えなかったかを分けることを主眼にしている。

## 共通している判断

この一連の作業では、次の境界を繰り返し使った。

- visual design は変えない。各段階で visual-diff を使い、操作して初めて見える状態や unsupported browser の degraded mode は個別に確認した。
- dead code 削除そのものはまだ進めない。coverage だけでは消せないことは前回の調査で確認した。invariant test も dead code detector にはしない。
- modern-web-guidance は参照するが自動適用しない。`@scope` は browser support policy に合わず採用しなかった一方、native nesting と `light-dark()` は support floor を確認して使った。
- 機械変換は境界を作って使う。selector/declaration の保存確認、physical/logical property の例外分類、exact duplicate だけの token 化は、その例である。

最初の [cascade layer](#00-css-cascade-layersmd) から順に読むのが一番自然である。CSS を rule engine として見る最小モデルと unlayered rule の罠はそこで説明している。native nesting 以降は、その前提の上で component の近さ、方向、値、fallback を扱う。
