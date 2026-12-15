# インストール

[README](../README.md#インストール) の短い手順の、詳しい説明です。以下のコマンドは、リポジトリの一番上のディレクトリで実行します。

## 依存関係

| ソフト | 版 | |
| --- | --- | --- |
| [ANLNext](https://github.com/odakahirokazu/ANLNext) | c22eb3e で確認 | インストール先を `ANLNEXT_INSTALL` に指定 |
| [ROOT](https://root.cern/) | 6.36 で確認 | |
| [Boost](https://www.boost.org/) | 1.80.0 以降 | |
| CMake | 3.8 以降 | |
| C++ コンパイラ | C++17 | |
| [SWIG](https://www.swig.org/) | | Python 拡張の生成に必須 |
| Python 3 | | |

## 0. EricaNext を取ってくる

```bash
git clone https://github.com/SMILE-tool-box/EricaNext.git      # SSH の鍵を登録していれば git@github.com:SMILE-tool-box/EricaNext.git
cd EricaNext
```

## 1. ANLNext を入れる

先に ANLNext をインストールしておきます(手順は ANLNext のドキュメント)。
インストール済みの ANLNext があれば、その環境を有効にして使えます。Geant4 に依存する構成の場合は、Geant4 のライブラリの環境も有効にしてください。

## 2. 環境を確認する

ROOT と ANLNext の環境(各自の設定スクリプト)を有効にしてから、足りないものが無いかを確かめます。データは読まず、何もインストールしません。

```bash
python3 scripts/env/check_environment.py --mode build   # ビルドの前
python3 scripts/env/check_environment.py --mode all     # ビルドのあと
```

項目ごとに `OK` / `NG` を出し、NG には対処の案内が付きます(NG が 1 つでもあれば終了コード 1)。

| `--mode` | 確かめること |
| --- | --- |
| `build` | cmake・make・swig・root-config、C++17 のコンパイラ、`ANLNEXT_INSTALL`、Python の開発ヘッダー、`import anlnext` |
| `run` | チェーンを流す Python で `import anlnext` と `import EricaPy`(ビルドのあと) |
| `notebook` | 解析の Python で `import ROOT`(PyROOT)・numpy・scipy・matplotlib・Jupyter |
| `all` | 上の全部 |

Boost が見つかるかは確かめません(ビルドのときに分かります)。

### Python を 2 つ使うとき

EricaNext は、Python を次の 2 つの用途に使います。

- **チェーンを流す Python**: `run_chain.py` を動かします。ANLNext と、ビルドした `EricaPy` を読み込みます。`EricaPy` はビルドに使った Python でしか読み込めません。
- **解析の Python**: ノートブックと `scripts/` のスクリプトを動かします。PyROOT・numpy・scipy・matplotlib・Jupyter を使います。

ふつうは 1 つの Python で両方をまかなえます。そのときは、Python を指定せずに `python3 scripts/env/check_environment.py --mode all` とすれば、`python3` を両方の用途として確かめます。

ANLNext を入れた Python に PyROOT が無いときなどは、用途ごとに別の Python を使えます(例: チェーンは conda の Python、解析は PyROOT の入ったシステムの Python)。
そのときは、確認にも 2 つの Python のパスを渡します。

```bash
python3 scripts/env/check_environment.py --mode all \
  --python <チェーンを流す Python のパス> \
  --analysis-python <解析の Python のパス>
```

- `--python` を省略すると、このスクリプトを動かした Python を確かめます。`--analysis-python` を省略すると、`--python` と同じ Python を確かめます。
- ビルド(次の節)も、チェーンを流す Python 向けにします。
- ノートブックでは、解析の Python をカーネルに選びます(カーネルが登録されているかは確かめません)。

## 3. EricaNext をビルドする

```bash
export ANLNEXT_INSTALL=<ANLNext のインストール先>
bash scripts/env/build_ericanext.sh
```

`ANLNEXT_INSTALL` は、ANLNext をインストールしたディレクトリ(`include/anlnext/` と `lib/` がある場所)です。
ANLNext の環境の設定スクリプトがすでにこの変数を設定しているなら、1 行目は要りません(`echo $ANLNEXT_INSTALL` で確かめられます)。

`EricaPy` は、`python3`(環境変数 `PYTHON` があればその Python)向けにビルドします。
チェーンを流す Python が `python3` でないときは、`PYTHON=<チェーンを流す Python のパス> bash scripts/env/build_ericanext.sh` とします。

`build/` でビルドし、リポジトリの `install/` に入れます(`/usr/local` には入れないので `sudo` は要りません)。
`run_script/run_chain.py` は `install/lib/python` の `EricaPy` を自分で読み込むので、`PYTHONPATH` を設定しなくても動きます。
コードを直したあとも同じコマンドでビルドし直します(`build/` と `install/` を作り直す)。

手で実行するときは次と同じです。

```bash
mkdir build install && cd build
cmake ../source -DCMAKE_INSTALL_PREFIX=../install -DANLNEXT_INSTALL=$ANLNEXT_INSTALL -DPython3_EXECUTABLE=$(which python3)
make -j8 && make install
```

| オプション | 説明 |
| --- | --- |
| `-DCMAKE_INSTALL_PREFIX=../install` | インストール先。`run_chain.py` はリポジトリの `install/lib/python` を読むので、この場所のままにする(未指定だと `$HOME`) |
| `-DANLNEXT_INSTALL=...` | ANLNext の場所(未指定なら環境変数 `ANLNEXT_INSTALL`、それも無ければ `$HOME`) |
| `-DPython3_EXECUTABLE=...` | Python が何種類も入っている環境(conda / pyenv / system など)で、使う Python を固定する。ANLNext を入れたときと同じ Python にする |
| `make -j8` | ビルドの並列数。使うコア数に合わせて変える |

`USE_PYTHON` は `source/CMakeLists.txt` で `ON` になっているので指定は要りません。

以前の main(2998ea7)から移る人は、[notes.md](notes.md#以前の-main2998ea7から移る人へ) も見てください。
