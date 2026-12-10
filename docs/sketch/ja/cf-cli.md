# 調査メモ: Cloudflare CLI `cf` で wrangler を置き換える

2026-12-10。`https://developers.cloudflare.com/cf/` と、実際に `cf@1.0.0` を `/tmp` のコピーで動かした結果をまとめる。対象は、いま本番にデプロイしている `moonbit/examples/blog/cloudflare` の Worker。

## 結論

- **コマンドの面では、`wrangler dev` / `wrangler deploy` は `cf dev` / `cf deploy` に置き換えられる。** ただし、plain な Worker を `cf migrate` すると、既定ではビルドの実行系として Wrangler が残る。「wrangler というコマンドを直接使わない」だけならすぐ移行できるが、「wrangler 依存を消す」は別の移行になる。
- **このリポジトリの MoonBit 版ブログは、Wrangler ベースのままでも Vite ベースでも、`cf deploy --dry-run` が通ることを確かめた。** 実用上の移行は 2 段階に分けるのがよい。
  1. まず `cf migrate` で `cloudflare.config.ts` に移し、Wrangler ベースのまま `cf` を使う。
  2. wrangler 依存まで消したくなったら、Cloudflare Vite plugin 2.0 に移す。
- **Wrangler ベースのままなら、記事や MoonBit のソースを watch する今の仕組みをほぼ保てる。** ただし `cf deploy` / `cf build` では、Static Assets のディレクトリが無いと custom build を始める前に失敗する。`mkdir -p build/content` を先に入れる必要がある。
- **Vite ベースなら wrangler を消せるが、MoonBit と記事のビルドは Vite の外で自分で回す。** 小さな Vite plugin に寄せる形は可能そうだが、dev server の restart loop を避けるため、出力を変わったときだけ書き換える incremental な作りが必要になる。

## `cf` で何が変わるか

| 領域 | wrangler | cf |
| --- | --- | --- |
| 対象 | Workers と一部の Cloudflare リソース | 公開 Cloudflare API 全体。2,900 以上のコマンド |
| 設定ファイル | `wrangler.jsonc` / `wrangler.toml` | `cloudflare.config.ts` |
| ログイン | `wrangler login` | `cf auth login`。認証情報は共有しない |
| CI の認証 | `CLOUDFLARE_API_TOKEN` / `CLOUDFLARE_ACCOUNT_ID` | 同じ環境変数 |
| 環境 | `env` と `--env` | mode と `--mode` |
| ビルド結果 | wrangler の内部形式 | `.cloudflare/output/v1/` の Build Output |
| 出力 | 表形式が多い | API コマンドは JSON が中心 |
| リソース指定 | 名前を受け取ることが多い | API と同じく ID を要求することが多い |
| ローカルデータ | コマンドによってはローカルが既定 | 基本は remote。対応コマンドだけ `--local` |

プロジェクト用のコマンドの対応は次のとおり。

```sh
wrangler dev --port 8787
cf dev -- --port 8787

wrangler deploy
cf deploy

wrangler deploy --dry-run
cf deploy --dry-run

wrangler tail blog
cf observability tail --worker blog

wrangler secret put SECRET_NAME
cf workers secrets update SECRET_NAME --worker blog
```

`cf dev` に渡す `--port` などの開発サーバー側の引数は、`--` の後ろに置くのが確実。`cf deploy --dry-run` は API を呼ばず、認証情報なしでビルドと検証だけできる。

`cf` の利点は、Workers 以外の操作も同じ CLI でできること、`cloudflare.config.ts` が型付きであること、`cf build` しておいた同じ Build Output を `cf deploy --prebuilt` でデプロイできること。CI では、ビルドとデプロイを分けられる。

```sh
npx cf build
npx cf deploy --prebuilt --dry-run   # PR でも credentials なしで検査できる
npx cf deploy --prebuilt             # 同じ Build Output をデプロイする
```

## このリポジトリで試したこと

`/tmp` にリポジトリをコピーし、`moonbit/examples/blog/cloudflare` で試した。2026-12-10 時点の npm の latest は `cf@1.0.0`。必要な Node.js は `^22.23.0 || ^24.22.0 || ^26.12.0` と package に書いてある。この VM の Node.js v24.20.0 では `EBADENGINE` の警告が出たが、動作はした。

最初に `npx cf migrate --dry-run` を実行すると、次の結果だった。

```text
Using the Wrangler bundler because @cloudflare/vite-plugin is not declared.
Would update 2 file(s):
├─ cloudflare.config.ts
└─ wrangler.config.ts

Follow-up work:
├─ [required] No package.json was found. Create or locate the package that owns this Worker, then install `cf@latest` as dev dependencies before using the generated configuration.
└─ [required] The generated wrangler.config.ts requires Wrangler 4.136.0 or newer. Add `wrangler@latest` to the package that owns this Worker and update its lockfile.
```

このディレクトリには `package.json` がなく、今は `npx wrangler@4` に都度落とさせている。`cf` は `cloudflare.config.ts` が `cf/config` を import するので、プロジェクト側の dev dependency として必要になる。Worker を持つパッケージとして `moonbit/examples/blog/cloudflare/package.json` を作るのが素直。

試しに次の `package.json` を置き、`cf@1.0.0` と `wrangler@4.172.1` を入れてから `cf migrate --force` すると、警告なしで完了した。

```json
{"name":"html-sandbox-blog-worker","private":true,"type":"module","devDependencies":{}}
```

生成された `cloudflare.config.ts` は次のとおり。`vars.BASE_URL` は `bindings.text()`、`assets.binding` は `bindings.assets()`、`run_worker_first` は `worker.assets.runWorkerFirst` になった。

```ts
import { bindings, defineConfig } from "cf/config";

export default defineConfig({
	worker: {
		name: "blog",
		compatibilityDate: "2026-10-01",
		entrypoint: "./worker.mjs",
		assets: {
			runWorkerFirst: true,
		},
		env: {
			BASE_URL: bindings.text("https://blog.podhmo.workers.dev"),
			ASSETS: bindings.assets(),
		},
	},
});
```

同時に生成された `wrangler.config.ts` は次のとおり。`assets.directory` と custom build は `cloudflare.config.ts` ではなくこちらに残る。`wrangler.config.ts` は experimental とドキュメントに書いてある。

```ts
import { defineWranglerConfig } from "wrangler/experimental-config";

export default defineWranglerConfig({
	build: {
		command: "cd ../../.. && make build",
		watchDir: [
			"../../../pkg",
			"../site",
			"../worker",
			"../scripts",
			"../../../../posts",
			"../../../../slops",
			"../../../../TODO.md",
			"../../../../go/examples/blog/internal/site/assets",
			"../../../../docs",
		],
	},
	assetsDirectory: "./build/content",
});
```

`cf migrate` は元の `wrangler.jsonc` を変更しない。移行後も wrangler を直接使う間は残し、`cf` だけに切り替えたら消せる。

### Wrangler ベースの `cf` で動いたこと

依存を入れて移行したあと、`npx cf deploy --dry-run` は Wrangler に委譲され、custom build として `cd ../../.. && make build` が走った。結果は次のとおり。

```text
Read 2 files from the assets directory .../.cloudflare/output/v1/workers/default/assets
Total Upload: 272.05 KiB / gzip: 92.34 KiB
env.ASSETS      Assets
env.BASE_URL    Environment Variable
```

`npx cf dev -- --port 8788` でも custom build が走り、`Ready on http://localhost:8788` になった。`wrangler dev` の代わりとしては使える。

### 見つかった問題: deploy/build では assets ディレクトリが先に必要

`make clean` 相当の状態、つまり `build/content` が無い状態で `npx cf deploy --dry-run` を実行すると、custom build を始める前に次で失敗した。

```text
Error: The directory specified by the "assets.directory" field in your configuration file does not exist:
.../cloudflare/build/content
```

空でもよいので先に `mkdir -p build/content` すると、custom build が走り、デプロイの dry-run は成功した。`cf dev` では、ディレクトリが無い状態でも custom build が先に走った。この差は deploy/build の側だけに見えた。

したがって、Wrangler ベースで移行するなら、Makefile は少なくとも次の形が必要。

```make
CF ?= npx cf

dev:
	cd $(BLOG)/cloudflare && $(CF) dev -- --port $(PORT)

deploy: clean
	mkdir -p $(CONTENT)
	cd $(BLOG)/cloudflare && $(CF) deploy
```

今の `make deploy` は `clean` のあと wrangler の custom build に `make build` をさせている。`cf` でも同じ考え方は残るが、deploy/build の入口で空ディレクトリだけ先に作る必要がある。

## wrangler 依存まで消す場合: Vite ベース

`cf migrate` は、`@cloudflare/vite-plugin` が無い plain Worker では Wrangler をビルド実行系に選ぶ。wrangler を dependency ごと消すには、Vite と Cloudflare Vite plugin 2.0 を使う。

```sh
npm install --save-dev cf@latest vite @cloudflare/vite-plugin@2
npm uninstall wrangler
```

`vite.config.ts` は次の形。`assets.directory` に相当するものは `cloudflare.config.ts` には無く、Vite では `publicDir` から client build の assets に入る。

```ts
import { cloudflare } from "@cloudflare/vite-plugin";
import { defineConfig } from "vite";

export default defineConfig({
	plugins: [cloudflare()],
	publicDir: "./build/content",
});
```

この形でも、`make build` で `build/app.wasm` と `build/content` を作ったあとなら `npx cf deploy --dry-run` は通った。`.wasm` の import は Vite で束ねられた。

```text
vite v8.4.2 building ssr environment for production...
.cloudflare/output/v1/workers/default/bundle/assets/app-*.wasm  271.89 kB
.cloudflare/output/v1/workers/default/bundle/index.js            5.91 kB
Read 2 files from the assets directory .../workers/default/assets
Total Upload: 271.29 KiB / gzip: 92.16 KiB
```

ただし、次の違いがある。

1. **ビルドの順序が変わる。** `build/app.wasm` が無い状態で `cf deploy --dry-run` すると、Vite が `./build/app.wasm` を解決できずに失敗する。custom build は走らないので、`make build && cf deploy` のように、先に MoonBit 側をビルドする必要がある。
2. **開発中の再ビルドが弱くなる。** wrangler の `build.command` と `watch_dir` に相当するものは Vite 側に自動では残らない。最初の `make build` は Makefile から実行できるが、MoonBit や記事を編集したときの再生成は自分で仕組みを作る必要がある。
3. **assets binding に渡す URL で差が出た。** いまの `worker.mjs` は `env.ASSETS.fetch(new URL("/content.bin", "https://assets.local"))` を使っている。Wrangler ではホスト名を無視して動くが、Vite plugin の dev server ではこれが `403 Forbidden` になった。`http://localhost:8789` に変えたところ `/` が正しく返ったので、原因はホスト名の扱い。実装するなら、固定ホストではなく、受け取った `request.url` の origin を使って `new URL("/content.bin", request.url)` を渡す形にし、Wrangler 側でも同じ応答になることを確かめる。

Vite ベースは「wrangler を完全に消す」には正しい方向だが、このリポジトリの価値である「記事や MoonBit を編集すると `make dev` が再ビルドする」をそのままでは保てない。完全移行は、開発用の watch をどうするか決めてからにしたい。

## Vite plugin にビルドを寄せられるか

「make ではなく」やるなら、MoonBit 側のビルドを呼ぶ小さな Vite plugin を `vite.config.ts` に inline で書く形が自然そう。Cloudflare Vite plugin に、外部コマンドをビルドへ組み込む専用の hook は見つからなかった。ただし Vite 標準の plugin API でかなり埋められる。

Vite のドキュメントで関係するのは次の点。

- plugin は `vite.config.ts` に inline で書ける。
- Rolldown の build hook は dev でも呼ばれ、`buildStart` はサーバー開始時に 1 回呼ばれる。
- hook は environment ごとに呼ばれ、`this.environment` から `name` と `mode` が取れる。
- `configureServer` では `server.watcher` にアクセスできる。root の外にあるディレクトリは `server.watcher.add(path)` で監視に足せる。
- 変更通知は `watchChange` か `hotUpdate` で受けられる。`hotUpdate` は environment ごとに複数回呼ばれるので、重複実行を抑える必要がある。Vite 8 の型には後方互換の `handleHotUpdate` も残っている。

実際に小さな plugin を `/tmp` のコピーへ入れて確かめた。`enforce: "pre"` の plugin の `buildStart` で environment を表示すると、呼ばれ方は次のとおりだった。

| 実行 | 呼ばれた environment |
| --- | --- |
| `cf deploy --dry-run`（`vite build`） | `ssr` / `mode=build`、`client` / `mode=build` |
| `cf dev` | `client` / `mode=dev` |

そこで build 時は `ssr` の `buildStart` だけで外部ビルドを実行する形にし、`build/` を消してから `cf deploy --dry-run` を実行した。`build/app.wasm` と `build/content` が無い状態でもビルドが先に走り、dry-run は成功した。Cloudflare Vite plugin 2.0 と Vite 8.4.2 のこの構成では、Worker の `ssr` build が先で、assets を作る `client` build が後なので、`publicDir` のコピーにも間に合う。環境の順番に依存したくなければ、最初のビルドを表す Promise を共有し、どちらの environment から呼ばれても同じ 1 回だけを待つ形にするとよい。

dev でも、`buildStart` で無条件に外部ビルドする版なら、`build/` を消した状態から `cf dev` が起動した。dev では `client` environment だけに呼ばれるので、environment ごとの分岐は次のようになる。

```ts
const shouldBuild =
	this.environment.mode === "build"
		? this.environment.name === "ssr"
		: this.environment.name === "client";
```

ただし、最初に `configureServer` で無条件に `make build` する版を試したところ、`[vite] server restarted.` のあとにビルドが繰り返された。いまの `make build` は入力が変わっていなくても `content.bin` と `app.wasm` を毎回書き換えるので、「出力が書き換わる → server restart → またビルド」という循環に入ったように見える。ここが plugin 実装のいちばんの注意点。

実装の形は、おおよそ次のようになる。これは動作確認済みのコードではなく設計のたたき台。

```ts
import { cloudflare } from "@cloudflare/vite-plugin";
import { spawn } from "node:child_process";
import { defineConfig } from "vite";

function moonbitBuild() {
	let running: Promise<void> | undefined;

	const run = () => {
		// 変更が重なっても直列化する。出力の書き換えは、buildMoonbitAndContent 側で
		// 内容を比較し、変わったときだけ行うのが肝心。
		running ??= buildMoonbitAndContent().finally(() => {
			running = undefined;
		});
		return running;
	};

	return {
		name: "vite-plugin-moonbit-build",
		enforce: "pre",
		buildStart() {
			const shouldBuild =
				this.environment.mode === "build"
					? this.environment.name === "ssr"
					: this.environment.name === "client";
			if (shouldBuild) return run();
		},
		configureServer(server) {
			// wrangler の watch_dir に相当するもの。root の外も足せる。
			for (const path of inputPaths) server.watcher.add(path);
		},
		async watchChange(id) {
			if (isInputFile(id)) await run();
		},
	};
}

export default defineConfig({
	plugins: [moonbitBuild(), cloudflare()],
	publicDir: "./build/content",
});
```

`buildMoonbitAndContent()` は、必ずしも処理を TypeScript に書き直す必要はない。Makefile を orchestration から外しつつ、いまある部品を直接呼べばよい。

- `sh examples/blog/scripts/embed-assets.sh ...`
- `sh examples/blog/scripts/content.sh ...`
- `moon build --target wasm-gc --release examples/blog/worker`
- `moon-wasm-opt ...`

この場合でも、loop を避ける工夫は必要。

- 入力ファイル（`pkg/`、`examples/blog/{site,worker,scripts}`、`posts/`、`slops/`、`TODO.md`、`docs/`、Go 側の assets）と出力ファイル（`cloudflare/build/`）を分ける。出力の変更では外部ビルドを再実行しない。
- `content.bin` と `app.wasm` は、いったん別ファイルに書き、byte 比較して変わったときだけ置き換える。mtime だけの更新を避ける。
- 連続したファイル変更を debounce し、ビルドは直列化する。
- `watchChange` ではなく `hotUpdate` を使う場合は、environment ごとの多重呼び出しを捨てる。

この形にすると、Makefile は `test` や `compare` の入口として残せるが、Workers のビルド順序は Vite plugin が持つ。`cf dev` / `cf build` / `cf deploy` のどれでも同じ経路になる。一方で、いま Makefile が暗にやっている冪等性の低い部分（毎回の `wasm-opt` と `content.bin` 書き換え）を直さないと、dev server の restart loop に入りうることが分かった。

## 実際の移行手順の案

### 案 A: まずコマンドだけ `cf` にする（低リスク）

1. `moonbit/examples/blog/cloudflare/package.json` を作る。
2. 同じディレクトリで `npm install --save-dev cf@1.0.0 wrangler@4` を実行し、`package-lock.json` を commit する。
3. `npx cf migrate --dry-run` で変更を見て、`npx cf migrate` を実行する。
4. `moonbit/Makefile` の `dev` / `deploy` / `dev-echo` を `cf` に変える。blog の `deploy` では `mkdir -p $(CONTENT)` を挟む。
5. `.gitignore` に `node_modules/` と `.cloudflare/` を足す。`.cloudflare/` には Build Output、生成された型、ローカルの状態が入る。`cf init` が作る `.gitignore` も `.cloudflare/` を外している。
6. `.github/workflows/deploy.yml` で `npm ci` を実行する。Node.js は cf の engine を満たす 24.22 以降にする。
7. `npx cf deploy --dry-run` と `make dev` を確認し、問題なければ `wrangler.jsonc` を消す。

この案でも `wrangler` は dev dependency として残る。ただし直接使うコマンドは `cf` に統一できる。

### 案 B: wrangler 依存まで消す（あとで）

1. 案 A のあと、`vite` と `@cloudflare/vite-plugin@2` を入れ、`wrangler` を外す。
2. `vite.config.ts` に `publicDir: "./build/content"` を書く。
3. `worker.mjs` の assets fetch を、固定の `https://assets.local` ではなく request の origin から作る。
4. 最初は Makefile の deploy を `make build` → `cf deploy` にしてもよいが、最終的には「Vite plugin にビルドを寄せられるか」の形にして、`buildStart` から MoonBit 側のビルドを呼ぶ。
5. dev 用の再ビルドは、`server.watcher.add()` と `watchChange` で入力ファイルだけを見て実行する。出力は内容が変わったときだけ置き換え、restart loop を避ける。
6. `cf dev` と Go 版との `make compare` が通ることを確認する。

## CI での使い方

今の `.github/workflows/deploy.yml` は `make deploy` だけなので、案 A なら `npm ci` を足すだけで済む。cf 側の推奨に寄せるなら、ビルドとデプロイを分けられる。

```yaml
- run: npm ci
  working-directory: moonbit/examples/blog/cloudflare
- run: npx cf build
  working-directory: moonbit/examples/blog/cloudflare
- run: npx cf deploy --prebuilt
  working-directory: moonbit/examples/blog/cloudflare
  env:
    CLOUDFLARE_API_TOKEN: ${{ secrets.CLOUDFLARE_API_TOKEN }}
    CLOUDFLARE_ACCOUNT_ID: ${{ vars.CLOUDFLARE_ACCOUNT_ID }}
    CF_SEND_TELEMETRY: "false"
```

ただしこの形でも、案 A の Wrangler ベースでは `build/content` の空ディレクトリ問題が残る。案 B の Vite ベースでも、Vite plugin にビルドを組み込むまでは事前の `make build` が必要になる。`cf deploy --dry-run` は credentials なしで動くので、deploy とは別の PR チェックにも使える。

## ほかの wrangler 設定

このリポジトリには本番用のほかにも wrangler 設定がある。

- `moonbit/examples/blog/cloudflare/wrangler.jsonc`: 本番の MoonBit 版 blog。最初に移行する対象。
- `go/examples/blog/workers/wrangler.jsonc`: 古い Go/TinyGo 版。`env.go` を持つので、cf では `--env` ではなく mode への書き換えが要る。同じ Worker 名 `blog` を使うので、移行とは関係なく最後に deploy したほうが本番になる。
- `moonbit/pkg/http/wasm/integration/wrangler.jsonc`: `make dev-echo` 用。
- `moonbit/experiments/**/wrangler*.json*`: spike 用。1 つのディレクトリに複数の設定ファイルがあると、`cf migrate --wrangler-config <path>` で 1 つずつ指定する必要がある。

全部を一度に移行する必要はない。`cf` の resource コマンドは未移行の Wrangler プロジェクトの中でも使えるが、`cf dev` / `cf build` / `cf deploy` は `cloudflare.config.ts` が無いと移行を要求する。本番用の 1 つだけ移行し、experiments は必要になったときでよい。

## 参考

- [Cloudflare CLI](https://developers.cloudflare.com/cf/)
- [cf for Wrangler users](https://developers.cloudflare.com/cf/wrangler/)
- [Migrate a Wrangler project](https://developers.cloudflare.com/cf/wrangler/migrate/)
- [Wrangler to cf reference](https://developers.cloudflare.com/cf/wrangler/reference/)
- [Develop, build, and deploy](https://developers.cloudflare.com/cf/projects/)
- [Use cf in CI](https://developers.cloudflare.com/cf/ci/)
- [Static Assets in the Vite plugin](https://developers.cloudflare.com/workers/vite-plugin/reference/static-assets/)
- [Vite Plugin API](https://vite.dev/guide/api-plugin.html)
- [Vite Environment API for Plugins](https://vite.dev/guide/api-environment-plugins)
- [`this.environment` in Hooks](https://vite.dev/changes/this-environment-in-hooks)
