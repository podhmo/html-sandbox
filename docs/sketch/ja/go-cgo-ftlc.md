# GoのcgoをFTLCへ置き換えられるか

2027-01-01。Goのcgoが抱える、C toolchain依存・cross compileの難しさ・dynamic link・C側build時間といった欠点を、[FTLC](https://github.com/rysana-os/ftlc)でC部分をbuildすることで解消できるかを、空のworkspaceで試した記録。比較対象として、[ebitengine/purego](https://github.com/ebitengine/purego)的な運用と`modernc.org/sqlite`も視野に入れる。

## 結論

**2027-01-01時点では、cgoのC compilerとしてFTLCへ置き換えられない。** これはflagの非互換だけではなく、FTLCの`-c`が通常のmachine code objectを作らないことが根本的な理由である。cgoはC compilerが作るrelocatable object、symbol table、relocation、DWARFを前提にしている。FTLCのobjectはELF containerだが、中身はsource textとbuild情報を持つFTLC専用translation unitで、Go linkerや通常のbinutils linkerへ渡せるものではない。

そのため、FTLC自体のstandalone buildは非常に速く、static executableを作れるものの、その利点はcgoへ持ち込めない。purego・modernc sqliteを選ぶ理由も、今回の範囲では変わらなかった。

## 調査環境

- Ubuntu 22.04.5 LTS、x86_64、8 CPU、31 GiB RAM
- Go 1.27.1 linux/amd64
- GCC 11.4.0
- FTLC 0.5.11 (x64-linux)
- FTLC source snapshot: `7dbc80beed41797a759c321a46f36f93f3bf7b3f`

## FTLCの前提

FTLCのdocumentには、通常のC compilerと似たcommand lineを持つ一方で、次の制約が明示されている。

- `ftlc -c util.c`は「あとでFTLCがlinkするためだけ」のobjectを作る（[command-line.md](https://github.com/rysana-os/ftlc/blob/7dbc80beed41797a759c321a46f36f93f3bf7b3f/docs/command-line.md)）。
- そのobjectとarchiveはsource text、absolute path、`-D`定義を保持し、「sourceとして扱え」「FTLCだけがlinkできる」と書かれている。
- FTLCはprebuiltな`.o`、`.a`、`.so`をlinkしない（[differences.md](https://github.com/rysana-os/ftlc/blob/7dbc80beed41797a759c321a46f36f93f3bf7b3f/docs/differences.md)）。
- shared libraryも書き出せない。`-shared`はない（[shared-libraries.md](https://github.com/rysana-os/ftlc/blob/7dbc80beed41797a759c321a46f36f93f3bf7b3f/docs/shared-libraries.md)）。
- targetごとに別compiler binaryで、`-target` optionはない（[targets.md](https://github.com/rysana-os/ftlc/blob/7dbc80beed41797a759c321a46f36f93f3bf7b3f/docs/targets.md)）。

つまりFTLCは、GCCやClangのような「object fileを生産するtoolchain部品」ではなく、whole programを自分のruntimeへlinkするcompilerとして設計されている。

実際に次の1関数だけを`ftlc -c`したobjectを見ると、ELFではあるがsectionは`.ftlc.tu`と`.shstrtab`だけだった。`.text`、`.symtab`、relocationはない。

```c
int add32(int a, int b) { return a + b; }
```

```console
$ readelf -S add-ftlc.o
[ 1] .ftlc.tu  PROGBITS  ...
[ 2] .shstrtab STRTAB     ...
```

これが、cgoとの相性を決定づける事実である。

## cgoでそのまま置き換えた結果

最小のcgo programを用意した。

```go
package main

/*
#include <stdint.h>

static int32_t add32(int32_t a, int32_t b) {
	return a + b;
}
*/
import "C"

import "fmt"

func main() {
	fmt.Println(C.add32(20, 22))
}
```

### 1. `CC=ftlc` そのまま

```console
$ CGO_ENABLED=1 CC=/home/ubuntu/.ftlc/bin/ftlc go build -x -o app-ftlc .
```

`runtime/cgo`のcompileで失敗した。最初のerrorは、Goが渡す`-frandom-seed=<random>`をFTLCが知らないことだった。

```text
ftlc: error: '-frandom-seed=...': not an option FTLC knows
```

Go側はGCC互換compilerを期待してprobeしつつこのflagを渡す。FTLCは未知の`-f` optionをerrorにするため、ここで止まる。

### 2. wrapperで`-frandom-seed`を外す

`-frandom-seed=*`だけを取り除くwrapperを`CC`に指定すると、compileは進んだが、今度は`runtime/cgo/linux_syscall.c`で次のerrorになった。

```text
linux_syscall.c:67:13: error: use of undeclared identifier 'setresgid'
linux_syscall.c:73:13: error: use of undeclared identifier 'setresuid'
```

Goのruntime/cgoは、Linuxのsetxid系wrapperが全pthreadへPOSIX semanticsで伝播するglibc/NPTLの仕組みを前提にしている。FTLCのlibc headerではこれらが見えていない。宣言だけ強制includeすればcompile自体は通る可能性があるが、これは「runtime/cgoが期待するlibc semanticsをFTLC libcが持つか」という別問題を示している。

### 3. 宣言も足すとどこまで進むか

`setresgid`と`setresuid`のprototypeをforce-includeし、`.S` compileにはそのheaderを挿入しないwrapperへ修正した。すると`runtime/cgo`の各fileはcompileされ、Goのinternal linking testも一旦success扱いになった。

ただしこれは通常のobject linkに成功したという意味ではない。Goはcompilerへ`_cgo_main.o`や`_x001.o`などを渡してlink testをするが、FTLCは自分専用object同士をlinkできるため、拡張子が`.o`のままの`_cgo_.o`へexecutableを書いて成功を返したように見える。実際、別途`ftlc -o linked-as.o add-ftlc.o mainadd-ftlc.o`を試すと、出力はrelocatable objectではなくstatic executableだった。

その後、user package側のcgo処理で次のerrorになった。

```text
cgo: cannot load DWARF output from $WORK/b001/_cgo_2.o: decoding dwarf section info at offset 0x0: too short
```

cgoはC compilerの出すobjectからDWARFを読み、型や符号を決める。FTLCの`-c`出力は通常のdebuggable machine code objectではないので、この前提が成立しない。つまり、flagやmissing declarationをwrapperで回避しても、cgoのobject modelへ入らない。

## standalone Cでの計測

cgoへ入る前に失敗するので、「FTLCへ置き換えたcgo binary」の性能は測れない。そこで、FTLCの利点だけを切り分けるため、SQLite amalgamation 3.50.4の`sqlite3.c`と`shell.c`をstandalone executableとしてbuildした。これはcgoではなく、FTLCが真価を持つ使い方である。

commandは両者で同じ最適化・target指定にした。

```console
$ gcc -O3 -march=x86-64 -DSQLITE_THREADSAFE=1 -DSQLITE_ENABLE_FTS5 \
    src/sqlite3.c src/shell.c -o sqlite3-gcc -lm -ldl -lpthread

$ ftlc -O3 -march=x86-64 -DSQLITE_THREADSAFE=1 -DSQLITE_ENABLE_FTS5 \
    src/sqlite3.c src/shell.c -o sqlite3-ftlc -lm -ldl -lpthread
```

結果は次のとおり。

| compiler / build | build wall time | user CPU time | binary size | link |
| --- | ---: | ---: | ---: | --- |
| GCC dynamic | 36.19 s | 35.74 s | 2.0 MiB（strip後1.9 MiB） | dynamic (`libm`, `libc`) |
| GCC `-static` | 40.36 s | 39.88 s | 3.1 MiB（strip後2.9 MiB） | static |
| FTLC | 0.52 s | 2.43 s | 2.6 MiB | static、section headerなし |

SQLite shellとしては、FTLCのbuild wall timeはGCC dynamic比で約70倍速かった。FTLCの「all cores」「direct to machine code」という特徴は、このwhole-program buildでは確かに強い。

ただしGCC `-static`では、static glibc binary中の`dlopen`と`getpwuid`についてlinker warningが出た。static化は可能でも、glibcの一部機能はruntimeにshared objectを要求し得る、という従来の注意点は残る。

### SQLite shellの実行速度

100,000行をrecursive CTEで入れてindexを作り、集計とpoint lookupをするSQLを`:memory:`へ12回ずつ交互実行した。両者の出力は一致した。

| binary | median | mean | best |
| --- | ---: | ---: | ---: |
| GCC dynamic | 0.0521 s | 0.0557 s | 0.0468 s |
| FTLC static | 0.0553 s | 0.0579 s | 0.0489 s |

median比はFTLC/GCCで1.06倍。実行速度はほぼ同じか、このmicrobenchmarkではFTLC側がわずかに遅かった。少なくとも「FTLCにすれば実行が常に速くなる」という結果ではない。大きな利点はbuild時間とstatic outputである。

## Go SQLite wrapperでの比較

次に、実際のGoアプリケーションに近い形として、`database/sql`から`:memory:` DBへ100,000行をprepared statementでinsertし、集計するprogramを2系統でbuildした。

- cgo: `github.com/mattn/go-sqlite3` v1.14.55、`CGO_ENABLED=1 CC=gcc`
- pure Go: `modernc.org/sqlite` v1.64.0、`CGO_ENABLED=0`

build cacheは毎回新規の`GOCACHE`を使い、module download cacheは共有した。Go標準libraryと依存packageのcompileを含むcold buildである。

| package | cold build wall | user CPU | max RSS | binary size | link |
| --- | ---: | ---: | ---: | ---: | --- |
| mattn/go-sqlite3 (cgo) | 40.98 s | 50.72 s | 428,360 KiB | 7.1 MiB（strip後3.88 MiB） | dynamic (`libc`) |
| modernc.org/sqlite (pure Go) | 16.54 s | 48.72 s | 739,372 KiB | 9.9 MiB（strip後6.70 MiB） | static |

cgo版のwall timeが長い主因は、大きな`sqlite3-binding.c`を1つのC translation unitとしてGCCが通すことだ。一方、modernc版はC compilerを使わないのでwall timeは短いが、Go compileのtotal CPU時間はほぼ同じで、最大メモリは大きかった。pure Goは「無条件にbuildが軽い」わけではなく、C compilerの仕事をGo compilerへ移している面がある。

### 生成binaryの形

cgo版のdefault buildはdynamic executableで、`ldd`には`libc.so.6`とdynamic loaderが出た。pure Go版はそのままstatic executableだった。

cgo版も次のようにすればstatic executableを作れた。

```console
$ go build -ldflags '-linkmode=external -extldflags -static' -o app-static .
```

生成物は8.2 MiB（strip後4.91 MiB）で動作した。ただしlink時にSQLite側の`dlopen`について、static glibc applicationではruntimeに同じglibc versionのshared libraryが必要になるという警告が出た。staticにできることと、完全にno-dependencyになることは別である。

### cross compile

`GOOS=linux GOARCH=arm64 CGO_ENABLED=1 CC=gcc`でcgo版をbuildすると、x86_64用GCCがarm64 assemblyを読めず`gcc_arm64.S`で失敗した。これはGCCが悪いというより、cgoではtarget向けC cross-compilerが必要という構造的な制約である。

同じprogramのmodernc版は、`GOOS=linux GOARCH=arm64 CGO_ENABLED=0`でarm64のstatic executableをそのまま作れた。pure Go側が解決しているのは主にこの体験である。

FTLCもtargetごとのcompiler binaryはあるが、`-target`で切り替える形ではない。さらに今回のobject format問題があるため、そもそもcgo cross compileのdrop-in replacementにはならない。

### 実行速度

100,000行insertと集計をprogram内で計測し、15回ずつ交互実行した。

| implementation | median | mean | best |
| --- | ---: | ---: | ---: |
| mattn/go-sqlite3 (cgo) | 0.1212 s | 0.1253 s | 0.1012 s |
| modernc.org/sqlite (pure Go) | 0.1460 s | 0.1566 s | 0.1137 s |

median比ではmodernc版が約1.21倍の時間だった。ばらつきが大きいmicrobenchmarkなので厳密な性能評価ではないが、少なくともこの workloadではpure Go化に実行速度上のコストがあった。cgoの呼び出し境界やSQLite本体の最適化は、C compilerを変えるだけでは消えない。

## cgoの欠点が解消されるか

| cgoの欠点 | FTLCで解消するか | 今回の整理 |
| --- | --- | --- |
| C compilerとlibc headerのinstallが必要 | **解消しない** | そもそも`CC=ftlc`ではbuildできない。仮に動いてもruntime/cgoはglibc/NPTL前提の部分がある。 |
| cross compileが難しい | **解消しない** | cgoはtarget向けC toolchainを要求する。FTLCにも`-target`はなく、object formatがcgoと合わない。 |
| dynamic libc依存になりやすい | **解消しない** | standalone FTLCはstatic executableを作るが、その出力をGo binaryへ組み込めない。 |
| C依存のbuildが遅い | **cgoでは解消しない** | standalone SQLite shellでは36.19 s→0.52 sと大きな差があったが、cgo object modelへ入らないため受益できない。 |
| binary配布が難しい | **解消しない** | FTLCはstatic executableを作れるが、Go linkerとobjectを共有できない。gcc static linkという従来手段は残るがglibc warningもある。 |
| puregoで必要なshared libraryを用意する | **悪い方向に効く** | FTLCはshared libraryを書き出せない。puregoはruntimeに`.so` / `.dll` / `.dylib`を`dlopen`する方式なので、FTLCは供給側になれない。 |
| cgo call overhead | **関係ない** | call overheadはGo runtimeとcgo ABIの話で、C compilerの生成code品質の話ではない。 |
| C側のmemory safety | **解消しない** | FTLCはC/C++ compilerであり、hardening optionがあってもunsafeなCをsafeにするものではない。 |
| 再現性・hermetic build | **限定的** | FTLCはzero dependencyをうたうが、objectへabsolute pathとsourceを保持する設計であり、通常のobject/cache ecosystemとも違う。cgoでは使えない。 |

## 考察

FTLCは「速いGCC互換compiler」として見ると期待を外すが、これは単なる未完成さというより設計の違いである。通常のUnix toolchainは、compilerがmachine code入りrelocatable objectを作り、linkerが複数言語・複数toolchainのobjectを混ぜる。FTLCはsource textを保持する独自translation unitを作り、whole program optimizationと自分のruntime linkをFTLC自身が行う。cgoは前者の世界に強く依存している。

したがって、FTLCをcgoで使うには少なくとも次のどちらかが必要になる。

1. FTLCが通常のmachine code object、symbol table、relocation、DWARFを出力し、Go runtime/cgoが期待するlibc ABIとthread semanticsを満たす。
2. Go側が、C compilerにwhole-program ownershipを持たせる新しいforeign toolchain modelを持つ。

後者はGo linkerが最終binaryを作る現在の構造と大きく衝突するので、現実的には前者が必要だろう。ただしそれはFTLCの現在の設計利点を削る変更でもある。

puregoとmoderncは別の方向へ問題を避けている。

- puregoはcompile時のcgoを避けるが、runtimeにshared libraryが要る。FTLCはそのshared libraryを作れないので、補助にならない。
- modernc sqliteはCをGoへ変換したものを使い、C toolchain自体を外す。今回もcross compileとstatic binaryの体験はこちらがよかった。代わりにbinaryは大きく、build時メモリは多く、簡単なinsert benchmarkではcgo版より遅かった。

FTLCが今の形で向いているのは、C/C++ program全体をsourceから自分でbuildし、standalone static executableとして配る場合である。SQLite shellのbuild時間が0.52 sだったのはかなり強い。ただし、それはGo process内にC libraryを埋め込むcgoとは別の使い方である。どうしてもFTLCを使いたい場合は、in-process bindingではなく、FTLCでbuildしたhelper executableやserviceへIPCする設計なら成立し得る。

## 再現メモ

実験は`/home/ubuntu/repos/ftlc-cgo-blank`以下で行い、html-sandboxのsourceやbuildには混ぜていない。主要なversionと結果だけをこのメモへ残し、実験用のwrapperや生成binaryは記録対象にしない。

試した置き換えの流れだけ残す。

```console
# そのまま: -frandom-seed未対応で失敗
CGO_ENABLED=1 CC=$HOME/.ftlc/bin/ftlc go build -x -o app-ftlc .

# wrapperで-frandom-seed=*を除去: setresgid/setresuid未定義で失敗
CGO_ENABLED=1 CC=./ftlc-cc-wrapper.py go build -x -o app-ftlc .

# さらにsetresgid/setresuidのprototypeをforce-include:
# runtime/cgoのFTLC link testまでは進むが、cgoがDWARFを読めず失敗
cgo: cannot load DWARF output from $WORK/b001/_cgo_2.o: decoding dwarf section info at offset 0x0: too short
```

結論として、FTLC自体は注目に値するが、**cgoの欠点を解決するdrop-in replacementではない**。現状では、in-process integrationが要るならGCC/Clang系のobjectを出すtoolchain、cross compile中心なら`zig cc`のような通常objectを出すcross toolchain、C toolchainを外せるならmodernc系、runtime shared libraryが許せるならpurego、という住み分けになる。
