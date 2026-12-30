---
title: zuruはGoでタスクを書くagent-firstなタスクランナー — JSONLイベントで読む実行の形
description: podhmo/zuru をリポジトリ未読の読者向けに紹介する。Taskfile.go に Go の関数でタスクを書き、minigo が interpret し、実行結果を JSONL event stream として読むコンセプトと、init/list/run、依存実行、コマンド出力、dry-run、エラー分類の実例を整理する。
audience: developers
prev: 2026-12-14-consumer-defined-interfaces.md
---

# zuruはGoでタスクを書くagent-firstなタスクランナー — JSONLイベントで読む実行の形

> [!NOTE]
> 執筆: Devin。対象は [podhmo/zuru](https://github.com/podhmo/zuru) の 2026-12-20 時点の main（commit `bdaa084`、[#60](https://github.com/podhmo/zuru/pull/60) まで）と、その local build で実行した examples。zuru は active development で、CLI、event schema、Taskfile API は変わり得る。この記事の出力は実際に実行したものを、読みやすさのため `jq` で必要な field だけに絞った抜粋である。zuru 本体の stdout は常に JSON Lines (JSONL) であり、ここに載せた整形済みの表だけが出力されるわけではない。

## 一言でいうと

[podhmo/zuru](https://github.com/podhmo/zuru) は、タスク定義を YAML ではなく Go source で書くタスクランナーである。`Taskfile.go` に exported function を置くと、それが CLI から呼べる task になる。ただし、Taskfile を `go build` で別バイナリにコンパイルするわけではない。zuru が内蔵する [podhmo/minigo](https://github.com/podhmo/minigo) が Go source を interpret して実行する。

もう一つの中心は、出力が最初から機械向けなことだ。人間向けの色付きログを後から parse するのではなく、task の開始終了、依存関係、コマンド実行、標準出力、ファイル変更、エラーを typed event として stdout に流す。1行1イベントの JSONL なので、agent や `jq` は `type` や `task` で絞り込める。

```svg
<svg xmlns="http://www.w3.org/2000/svg" viewBox="18 43 850.4000000000001 216.4" width="850" height="216" role="img" aria-label="zuru interprets a Go Taskfile with minigo and exposes execution as a JSONL event stream">
<rect x="30" y="55" width="193.7" height="52" rx="8" fill="none" stroke="#3B82C4" stroke-width="1.5"/>
<text x="126.85" y="71.9" font-size="14" text-anchor="middle" dominant-baseline="central" fill="currentColor">Taskfile.go</text>
<text x="126.85" y="90.1" font-size="14" text-anchor="middle" dominant-baseline="central" fill="currentColor">exported Go functions</text>
<rect x="245" y="55" width="170.60000000000002" height="52" rx="8" fill="none" stroke="#E69F00" stroke-width="1.5"/>
<text x="330.3" y="71.9" font-size="14" text-anchor="middle" dominant-baseline="central" fill="currentColor">zuru</text>
<text x="330.3" y="90.1" font-size="14" text-anchor="middle" dominant-baseline="central" fill="currentColor">minigo interpreter</text>
<rect x="470" y="55" width="170.60000000000002" height="52" rx="8" fill="none" stroke="#00A876" stroke-width="1.5"/>
<text x="555.3" y="71.9" font-size="14" text-anchor="middle" dominant-baseline="central" fill="currentColor">stdout</text>
<text x="555.3" y="90.1" font-size="14" text-anchor="middle" dominant-baseline="central" fill="currentColor">JSONL event stream</text>
<rect x="690" y="55" width="166.40000000000003" height="52" rx="8" fill="none" stroke="#D55E00" stroke-width="1.5"/>
<text x="773.2" y="71.9" font-size="14" text-anchor="middle" dominant-baseline="central" fill="currentColor">agent / jq</text>
<text x="773.2" y="90.1" font-size="14" text-anchor="middle" dominant-baseline="central" fill="currentColor">typed eventsを読む</text>
<path d="M226.7 81 L242 81" fill="none" stroke="currentColor" stroke-width="1.5"/><path d="M233 85.05 L242 81 L233 76.95" fill="none" stroke="currentColor" stroke-width="1.5"/>
<path d="M418.6 81 L467 81" fill="none" stroke="currentColor" stroke-width="1.5"/><path d="M458 85.05 L467 81 L458 76.95" fill="none" stroke="currentColor" stroke-width="1.5"/>
<path d="M643.6 81 L687 81" fill="none" stroke="currentColor" stroke-width="1.5"/><path d="M678 85.05 L687 81 L678 76.95" fill="none" stroke="currentColor" stroke-width="1.5"/>
<rect x="220" y="155" width="209.09999999999997" height="58" rx="8" fill="none" stroke="#CC79A7" stroke-width="1.5"/>
<text x="324.54999999999995" y="174.9" font-size="14" text-anchor="middle" dominant-baseline="central" fill="currentColor">task package</text>
<text x="324.54999999999995" y="193.1" font-size="14" text-anchor="middle" dominant-baseline="central" fill="currentColor">stubs / host intrinsics</text>
<path d="M126.03103581863627 109.88605226384472 L105 184 L217 184" fill="none" stroke="currentColor" stroke-width="1.5"/><path d="M208 188.05 L217 184 L208 179.95" fill="none" stroke="currentColor" stroke-width="1.5"/>
<path d="M324.9068239002701 152.02129613687498 L329.94317609972984 109.97870386312503" fill="none" stroke="currentColor" stroke-width="1.5"/><path d="M332.89395461413807 119.39652771786488 L329.94317609972984 109.97870386312503 L324.85145418370047 118.43310318713536" fill="none" stroke="currentColor" stroke-width="1.5"/><path d="M321.9560453858619 142.60347228213513 L324.9068239002701 152.02129613687498 L329.9985458162995 143.56689681286466" fill="none" stroke="currentColor" stroke-width="1.5"/>
<rect x="520" y="155" width="224.49999999999994" height="58" rx="8" fill="none" stroke="#00A876" stroke-width="1.5"/>
<text x="632.25" y="174.9" font-size="14" text-anchor="middle" dominant-baseline="central" fill="currentColor">task.* / cmd.* / effect.*</text>
<text x="632.25" y="193.1" font-size="14" text-anchor="middle" dominant-baseline="central" fill="currentColor">log / error / run.end</text>
<path d="M629.7046123099299 153.4122337995664 L557.8453876900701 108.58776620043362" fill="none" stroke="currentColor" stroke-width="1.5" stroke-dasharray="4 4"/><path d="M567.6250351308659 109.91479142013978 L557.8453876900701 108.58776620043362 L563.3380663896951 116.78733818332915" fill="none" stroke="currentColor" stroke-width="1.5" stroke-dasharray="4 4"/>
<text x="30" y="245" font-size="12" fill="currentColor" opacity="0.75">模式図: Go sourceはgo buildせずinterpretし、観測可能な実行をtyped eventとしてstdoutへ集約する</text>
</svg>
```

図の `task package` は少し特殊である。Taskfile から見える `github.com/podhmo/zuru/task` は、editor や `go doc` のための compile-time stub を持つ。一方、zuru が Taskfile を interpret するときには、同じ import path に host 側の intrinsic を結び付ける。Taskfile 側は普通の Go のつもりで `task.Run` や `task.Deps` を呼び、実際の subprocess 実行や event 化は zuru 側が引き受ける、という形だ。

## 最小の使用感: init、list、run

install は現時点では main branch 指定で行う。

```sh
go install github.com/podhmo/zuru/cmd/zuru@main
```

空 directory で次を実行するのが公式の入口だ。

```sh
zuru init
zuru list
zuru run
zuru doctor
```

`zuru init` が作る `Taskfile.go` の中心部分は次の形だった。実際の生成物にはほかに `Compile` と `All` もあるが、ここでは抜粋する。

```go
//go:build task

package main

import "github.com/podhmo/zuru/task"

// Default runs the example pipeline.
func Default() error {
	task.Deps(Lint, Build)
	task.Log("pipeline done")
	return nil
}

// Lint is an example dependency task.
func Lint() error {
	task.Log("lint")
	return nil
}

// Build is an example dependency task.
func Build() error {
	task.Log("build")
	return nil
}

// Deploy shows typed CLI parameters.
// Try: zuru run 'Deploy:prod,3,true'
// Or:  zuru run --task-json '{"name":"Deploy","params":{"env":"prod","replicas":3,"dryRun":true}}'
func Deploy(env string, replicas int, dryRun bool) error {
	task.Log("deploy", env, replicas, dryRun)
	return nil
}
```

見た目はほぼ普通の Go file である。`//go:build task` が付いているので、通常のアプリケーション build には混ざらない。task として公開されるのは exported top-level function で、引数は `string`、`bool`、`int`、`[]string`、最後の variadic `...string` に限られる。返り値はなし、または `error` 1つ。doc comment の先頭行は一覧表示の説明になる。

`zuru list` の出力を task 情報だけに絞ると、次のようになった。

```sh
zuru list | jq -c 'select(.type == "task.info") | {type, task: .data.name, doc: .data.doc, params: .data.params}'
```

```json
{"type":"task.info","task":"Compile","doc":"Compile shows a dependency invocation with an argument.","params":[{"name":"target","type":"string"}]}
{"type":"task.info","task":"Default","doc":"Default runs the example pipeline.","params":null}
{"type":"task.info","task":"Deploy","doc":"Deploy shows typed CLI parameters.","params":[{"name":"env","type":"string"},{"name":"replicas","type":"int"},{"name":"dryRun","type":"bool"}]}
{"type":"task.info","task":"Lint","doc":"Lint is an example dependency task.","params":null}
```

関数名だけでなく、doc comment と型付き引数まで event に入っている。ここが単なる shell script 集とは違う。agent は「何という task があるか」を文字列 scraping ではなく structured data として読める。

引数なしの `zuru run` は `Default` を実行する。今回の最小例では subprocess を使わないので、`task.Log` の event と終端の `run.end` だけを見れば十分だった。

```sh
zuru run | jq -c 'select(.type == "log" or .type == "run.end") | {type, task, data: .data}'
```

```json
{"type":"log","task":"Lint","data":{"level":"info","message":"lint"}}
{"type":"log","task":"Build","data":{"level":"info","message":"build"}}
{"type":"log","task":"Default","data":{"level":"info","message":"pipeline done"}}
{"type":"run.end","task":null,"data":{"command_count":0,"duration_ms":9,"exit_code":0,"status":"ok","task_info_count":0,"task_started_count":3}}
```

重要なのは最後の `run.end` である。zuru の `run`、`list`、`version`、`help` は同じく `run.start` から `run.end` までの event stream になっている。consumer は出力が途中で途切れたのか、正常に閉じたのかを終端 event で判定できる。

## 引数の渡し方は人間向けと機械向けがある

`Deploy` のような typed parameter には、positional な省略形と JSON 指定の両方がある。

```sh
zuru run 'Deploy:prod,3,true'
zuru run --task-json '{"name":"Deploy","params":{"env":"prod","replicas":3,"dryRun":true}}'
```

今回はどちらも同じ実行になった。

```json
{"type":"task.start","task":"Deploy","data":{"args":["prod",3,true],"name":"Deploy","origin":"explicit"}}
{"type":"log","task":"Deploy","data":{"level":"info","message":"deploy prod 3 true"}}
{"type":"run.end","task":null,"data":{"command_count":0,"duration_ms":9,"exit_code":0,"status":"ok","task_info_count":0,"task_started_count":1}}
```

使用感としては、人間がちょっと試す分には `Deploy:prod,3,true` が速い。一方、空白、カンマ、配列、空文字を確実に渡したい場合や、agent が invocation を生成する場合は `--task-json` の方が自然だ。`[]string` parameter は `--task-json` が必要になる。

## 依存関係はGoコード内で組み立てる

[podhmo/zuru examples/02-dependencies](https://github.com/podhmo/zuru/tree/main/examples/02-dependencies) では、依存実行の形が小さく書かれている。

```go
// Default runs a small parallel fanout.
func Default() error {
	task.Deps(
		task.F(Work, "api"),
		task.F(Work, "worker"),
		task.F(Work, "batch"),
	)
	task.Log("fanout complete")
	return nil
}

// Work is a parameterized dependency task.
func Work(name string) error {
	task.Log("work started", name)
	if err := task.Sh("sleep 0.1"); err != nil {
		return err
	}
	task.Log("work finished", name)
	return nil
}
```

`task.F(Work, "api")` は、その場で `Work` を呼ぶのではなく、引数を束ねた dependency invocation を作る。`task.Deps` はそれらを並列に実行する。直列にしたい場合は `task.SerialDeps` を使う。

実行すると、まず依存 graph の edge が event になり、その後に各 task の lifecycle が流れた。次は `dep.edge`、`task.start`、`log`、`task.end`、`run.end` だけを抜き出したものだ。`span_id` と `parent_span_id` は実際の出力に含まれる相関情報で、並列で行が入れ替わっても因果を辿れる。

```json
{"type":"task.start","task":"Default","span_id":"s1","parent_span_id":null,"data":{"args":[],"name":"Default","origin":"explicit"}}
{"type":"dep.edge","task":"Default","span_id":null,"parent_span_id":"s1","data":{"dependency_task":"Work","key":"0x333bf894a4e0|3:api","mode":"parallel","parent_task":"Default"}}
{"type":"dep.edge","task":"Default","span_id":null,"parent_span_id":"s1","data":{"dependency_task":"Work","key":"0x333bf894a4e0|6:worker","mode":"parallel","parent_task":"Default"}}
{"type":"dep.edge","task":"Default","span_id":null,"parent_span_id":"s1","data":{"dependency_task":"Work","key":"0x333bf894a4e0|5:batch","mode":"parallel","parent_task":"Default"}}
{"type":"task.start","task":"Work","span_id":"s4","parent_span_id":"s1","data":{"args":["batch"],"name":"Work","origin":"dependency"}}
{"type":"log","task":"Work","span_id":"s4","parent_span_id":null,"data":{"level":"info","message":"work started batch"}}
{"type":"task.start","task":"Work","span_id":"s2","parent_span_id":"s1","data":{"args":["api"],"name":"Work","origin":"dependency"}}
{"type":"log","task":"Work","span_id":"s2","parent_span_id":null,"data":{"level":"info","message":"work started api"}}
{"type":"task.start","task":"Work","span_id":"s3","parent_span_id":"s1","data":{"args":["worker"],"name":"Work","origin":"dependency"}}
{"type":"log","task":"Work","span_id":"s3","parent_span_id":null,"data":{"level":"info","message":"work started worker"}}
{"type":"log","task":"Work","span_id":"s4","parent_span_id":null,"data":{"level":"info","message":"work finished batch"}}
{"type":"task.end","task":"Work","span_id":"s4","parent_span_id":"s1","data":{"duration_ms":104,"status":"ok"}}
{"type":"log","task":"Work","span_id":"s2","parent_span_id":null,"data":{"level":"info","message":"work finished api"}}
{"type":"task.end","task":"Work","span_id":"s2","parent_span_id":"s1","data":{"duration_ms":104,"status":"ok"}}
{"type":"log","task":"Work","span_id":"s3","parent_span_id":null,"data":{"level":"info","message":"work finished worker"}}
{"type":"task.end","task":"Work","span_id":"s3","parent_span_id":"s1","data":{"duration_ms":103,"status":"ok"}}
{"type":"run.end","task":null,"span_id":null,"parent_span_id":null,"data":{"command_count":3,"duration_ms":116,"exit_code":0,"status":"ok","task_info_count":0,"task_started_count":4}}
```

ここでは `batch`、`api`、`worker` の順に start が見えたが、この順序には意味がない。並列 scheduling の結果である。意味のある関係は event の出現順ではなく、`dep.edge`、`parent_span_id`、各 `task.end` の status から読む。人間向けには少し読みにくいが、機械向けには必要な情報がそろっている、というのが zuru らしい部分だ。

同じ dependency を2回要求したときの dedup、明示的な直列実行、失敗時の sibling drain、cycle 検出も examples にある。特に失敗 semantics は [podhmo/zuru examples/07-error-taxonomy](https://github.com/podhmo/zuru/tree/main/examples/07-error-taxonomy) に分けられている。

## コマンド実行はイベントとして見える

[podhmo/zuru examples/03-commands-events](https://github.com/podhmo/zuru/tree/main/examples/03-commands-events) では、subprocess の観測方法を見られる。`task.Run` は shell を通さず argv で実行し、`task.Sh` は shell syntax が必要なときに使う。`task.Output` は stdout を event stream に流すのではなく、Taskfile へ返して control flow に使う。

```go
// Capture uses stdout as a control-flow value instead of streaming it.
func Capture() error {
	out, err := task.Output("sh", "-c", "printf captured-value; printf capture-warning >&2")
	if err != nil {
		return err
	}
	task.Log("captured", out, "length", len(out))
	return nil
}
```

実際の event 抜粋は次の通りだった。

```json
{"type":"cmd.start","task":"Capture","span_id":"s2","data":{"argv":["sh","-c","printf captured-value; printf capture-warning >&2"],"capture":"stdout","command_mode":"real","dir":".","dry_run":false}}
{"type":"cmd.stderr","task":"Capture","span_id":"s2","data":{"stream":"stderr","text":"capture-warning"}}
{"type":"cmd.end","task":"Capture","span_id":"s2","data":{"duration_ms":0,"exit_code":0,"status":"ok","stderr_bytes":15,"stdout_bytes":14}}
{"type":"log","task":"Capture","span_id":"s1","data":{"level":"info","message":"captured captured-value length 14"}}
{"type":"run.end","task":null,"span_id":null,"data":{"command_count":1,"duration_ms":10,"exit_code":0,"status":"ok","task_info_count":0,"task_started_count":1}}
```

ここで `capture-warning` は stderr なので `cmd.stderr` として流れている。一方、capture 対象の stdout `captured-value` は `cmd.stdout` には出ず、Taskfile の `out` に入り、`task.Log` の message に反映されている。`cmd.start.data.capture` が `stdout` なので、consumer もこの区別を後から推測せずに済む。

`fmt.Println` のような script 自身の出力は `script.output`、意味のある進行報告は `task.Log` による `log` になる。両者を分けているので、「たまたま表示された文字列」と「machine consumer に読んでほしい事実」が混ざらない。

## dry-runとup-to-dateも同じJSONLで出る

[podhmo/zuru examples/04-files-dry-run](https://github.com/podhmo/zuru/tree/main/examples/04-files-dry-run) はファイル生成と dry-run の例だ。

```go
// Default writes the artifact only when it is older than Taskfile.go.
func Default() error {
	fresh, err := task.Target("out/generated.txt", "Taskfile.go")
	if err != nil {
		return err
	}
	task.Log("up-to-date", fresh)
	if fresh {
		return nil
	}
	return WriteArtifact()
}

// WriteArtifact creates a file through package-level os mutators.
func WriteArtifact() error {
	if err := os.MkdirAll("out", 0755); err != nil {
		return err
	}
	return os.WriteFile("out/generated.txt", []byte("generated by zuru\n"), 0644)
}
```

`task.Target` は target が dependency より新しいかを返す。実際に `zuru run` を2回続けて実行すると、1回目は `up-to-date false`、2回目は `up-to-date true` だった。生成物も `generated by zuru` という期待通りの内容だった。

```json
{"type":"log","task":"Default","data":{"level":"info","message":"up-to-date false"}}
{"type":"run.end","task":null,"data":{"command_count":0,"duration_ms":12,"exit_code":0,"status":"ok","task_info_count":0,"task_started_count":1}}
```

```json
{"type":"log","task":"Default","data":{"level":"info","message":"up-to-date true"}}
{"type":"run.end","task":null,"data":{"command_count":0,"duration_ms":11,"exit_code":0,"status":"ok","task_info_count":0,"task_started_count":1}}
```

`--dry-run --trace-effects` を付けると、ファイルを実際には変更せず、予定された filesystem effect が event になる。

```sh
zuru run --dry-run --trace-effects
```

```json
{"type":"log","task":"Default","data":{"level":"info","message":"up-to-date false"}}
{"type":"effect.start","task":"Default","data":{"coverage":"selected-os-package-mutators","dry_run":true,"op":"mkdirall","path":"out"}}
{"type":"effect.end","task":"Default","data":{"coverage":"selected-os-package-mutators","duration_ms":0,"status":"skipped"}}
{"type":"effect.start","task":"Default","data":{"coverage":"selected-os-package-mutators","dry_run":true,"op":"writefile","path":"out/generated.txt"}}
{"type":"effect.end","task":"Default","data":{"coverage":"selected-os-package-mutators","duration_ms":0,"status":"skipped"}}
{"type":"run.end","task":null,"data":{"command_count":0,"duration_ms":12,"exit_code":0,"status":"ok","task_info_count":0,"task_started_count":1}}
```

ここでも人間向けの `echo mkdir out` のような文字列ではなく、`effect.start` と `effect.end` が出る。`status` は `skipped`、operation と path は structured field に入る。dry-run まで同じ schema なので、agent は通常実行と dry-run を別々の text format として扱わなくてよい。

ただし `coverage` に `selected-os-package-mutators` とあるように、filesystem mutation の全量 capture ではない。現時点では package-level の高優先度 mutator を選んで観測する interim implementation で、返された file handle 経由の mutation や subprocess 内部の変更までは保証しない。zuru は sandbox ではなく、Taskfile は信頼済み code として扱う。JSONL は security boundary ではなく observability contract である。

## 失敗したコマンドはkindで分類できる

同じく [podhmo/zuru examples/03-commands-events](https://github.com/podhmo/zuru/tree/main/examples/03-commands-events) の `FailCommand` は、意図的に exit status 7 で失敗する。

```go
// FailCommand intentionally returns a failing subprocess for diagnostics.
func FailCommand() error {
	return task.Sh("printf 'intentional command failure\n' >&2; exit 7")
}
```

`zuru run FailCommand` の process exit status は 1 だった。一方、JSONL の中には子コマンドの exit status 7 と error kind が残る。

```json
{"type":"cmd.start","task":"FailCommand","data":{"argv":["sh","-c","printf 'intentional command failure\n' >&2; exit 7"],"capture":"","command_mode":"real","dir":".","dry_run":false}}
{"type":"cmd.stderr","task":"FailCommand","data":{"stream":"stderr","text":"intentional command failure"}}
{"type":"cmd.end","task":"FailCommand","data":{"duration_ms":1,"error":{"kind":"command","message":"exit status 7","operation":"sh -c printf 'intentional command failure\n' >&2; exit 7","cause":"exit status 7"},"exit_code":7,"status":"error","stderr_bytes":28,"stdout_bytes":0}}
{"type":"error","task":null,"data":{"error":{"kind":"command","message":"sh -c printf 'intentional command failure\n' >&2; exit 7: exit status 7","cause":"sh -c printf 'intentional command failure\n' >&2; exit 7: exit status 7"}}}
{"type":"run.end","task":null,"data":{"command_count":1,"duration_ms":13,"exit_code":1,"status":"error","task_info_count":0,"task_started_count":1}}
```

人間が一目で見るなら、整ったエラーメッセージの方が読みやすい。しかし agent にとっては、`error.kind` が `command` で、`exit_code` が 7 で、stderr が何だったか、最後に `run.end.status` が `error` で閉じたか、という構造の方が扱いやすい。zuru の process exit status は broad category に揃え、詳細は event に入れる設計だ。

## Goが要るのか要らないのか

この辺りは README を読んだだけでは少し分かりにくい。実際に空 directory で `zuru init` して module を作らずに実行すると、`zuru run` は動いた。一方 `zuru doctor` では `no go.mod found` と `go test named-file smoke check needs a Go module` が warning になった。

これは矛盾ではない。build 済み zuru binary は Taskfile を内部で interpret するので、`zuru list` と `zuru run` 自体に Go compiler は必須ではない。`task` package と host-bound な standard-library operation は module がなくても動く。ただし source-only の standard-library package には readable な GOROOT が要り、external module source には local source か module cache が要る。editor、gopls、`go doc`、`go test` の支援は Go toolchain と module 上の `github.com/podhmo/zuru` dependency が必要である。

つまり、実行だけなら軽い環境で動かせる方向に作られているが、書く環境まで全部 Go 不要という意味ではない。Taskfile の編集体験を ordinary Go に近づけるには module setup がいる。

## 実際に触った印象

最初に感じるのは、人間向けの出力がないことの粗さである。`zuru run` をそのまま実行すると JSONL が流れる。`run.start` にはバージョンや cwd まで入っているので、小さな task でも行数は多い。これを terminal で眺める体験は、既存の task runner より豪華ではない。

一方で、`jq` を通すと急に見通しがよくなる。

```sh
zuru run | jq -r 'select(.type == "log") | .task + ": " + .data.message'
zuru run | jq -r 'select(.type == "error") | .data.error.kind + ": " + .data.error.message'
zuru run | jq -r 'select(.type == "run.end") | .data'
```

つまり zuru は、人間向け renderer を内蔵する前に canonical event stream を固める方向に見える。現時点では人間向け表示は `jq` などの外部 tool に任せる設計だ。この優先順位は、agent に操作させるための runner としては筋がよい。event の意味が安定していれば、後から renderer は作れる。逆に最初から表示文字列だけを作ると、agent はその表示の揺れに依存してしまう。

Taskfile の書き味は、「小さな Go 関数を並べるもの」に近い。条件分岐、文字列処理、helper function、typed parameter を Go のまま書けるので、YAML DSL に入らない処理を無理に expression へ押し込まなくてよい。dependency も `task.Deps` と `task.F` で code 内に書く。補助付きで書ける一方、task として公開される関数 shape には制限があり、何でも exported にすればよいわけではない。

minigo で interpret する点には利点と注意点の両方がある。利点は Taskfile の compile step がなく、zuru が host intrinsic や effect boundary を差し込めることだ。注意点は、実行しているのは Go compiler が作る通常の Go program ではなく、large subset of Go を実行する interpreter だということだ。Taskfile が valid Go でも、minigo が未対応の構文や package を使えば、execution がそこへ到達したときに trap や error になり得る。editor で type-check が通ることと、zuru runtime で全て実行できることは別に考えた方がよい。

## 向いている使い方と、まだ期待しすぎない方がよいもの

現時点で特に向いているのは、agent が task を発見し、引数を組み立て、実行し、失敗を分類する用途だろう。`task.info`、typed parameters、`--task-json`、`run.end`、structured error が同じ流儀で出る。コマンド実行を record/replay して output-dependent な control flow を test する仕組みもあり、[podhmo/zuru examples/05-record-replay-testing](https://github.com/podhmo/zuru/tree/main/examples/05-record-replay-testing) にまとまっている。

一方で、次のものは scope 外か、まだ過剰に期待しない方がよい。

- YAML Taskfile との互換
- daemon や watch mode
- remote execution や distributed cache
- shell の完全な再実装
- untrusted script の sandbox
- go-task や mage の全機能互換

また、filesystem effect の capture は selected coverage であり、返された file handle 経由の操作や subprocess 内部の変更を全て記録するものではない。ログが見えることと、実行環境が隔離されていることは別の話である。

## まとめ

[podhmo/zuru](https://github.com/podhmo/zuru) は、「Go source を Taskfile として書く」ことと「実行 observability を JSONL event stream として提供する」ことを両輪にしたタスクランナーだった。Taskfile の見た目は Go に近く、依存関係や引数も Go の関数として書ける。実行すると、人間向けの整った console UI ではなく、agent がそのまま consume できる event が出る。

使用感はかなり割り切っている。人間が直接使うなら `jq` がほぼ必須で、現時点の見た目は素っ気ない。逆に、agent に build や検証を任せる基盤として見ると、出力を scrape せずに済む設計が一貫している。まだ active development で API も動き得るが、agent-first のタスクランナーとは何かを具体的な event schema に落とした実例として、今の形でも十分に見応えがある。

今回使った [podhmo/zuru examples](https://github.com/podhmo/zuru/tree/main/examples) は、README を読むだけでなく実際に実行して event を見る構成になっている。興味が出たら、まず [examples/01-taskfile-basics](https://github.com/podhmo/zuru/tree/main/examples/01-taskfile-basics) で discovery と引数を見て、[examples/03-commands-events](https://github.com/podhmo/zuru/tree/main/examples/03-commands-events) で subprocess の event 化を見るのが短い入り方だ。
