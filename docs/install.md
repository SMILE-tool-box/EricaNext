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

ROOT と ANLNext の環境(各自の設定スクリプト)を有効にしたあと、まず確認します。

```bash
# ビルドの前: ツール、Python の開発ヘッダー、ANLNext の import
python3 scripts/env/check_environment.py --mode build

# ビルドのあと: EricaPy と、較正・ノートブック用の依存関係も
python3 scripts/env/check_environment.py --mode all
```

`OK` / `NG` と対処の案内を表示し、NG があれば終了コード 1 になります。データは読まず、パッケージのインストールやビルドもしません。
Boost の検出・リンクや依存関係全体の整合は、実際の CMake のビルドで確かめます。

Python が複数ある場合は、用途ごとに指定できます。

```bash
python3 scripts/env/check_environment.py --mode all \
  --python "<チェーン実行用の Python のパス>" \
  --analysis-python "<解析用の Python のパス>"
```

- `--python`: ANLNext・EricaPy のビルドとチェーンの実行に使う Python。
- `--analysis-python`: PyROOT・numpy・scipy・matplotlib・Jupyter を使う Python。省略すると `--python` と同じ Python を確かめます。
- チェーンだけなら `--mode run`、解析用の Python だけなら `--mode notebook`。Jupyter のカーネル名「EricaNext」が登録されているかは、合否に入れません。

## 3. EricaNext をビルドする

```bash
export ANLNEXT_INSTALL=<ANLNext のインストール先>
bash scripts/env/build_ericanext.sh
```

`ANLNEXT_INSTALL` は、ANLNext をインストールしたディレクトリ(`include/anlnext/` と `lib/` がある場所)です。
ANLNext の環境の設定スクリプトがすでにこの変数を設定しているなら、1 行目は要りません(`echo $ANLNEXT_INSTALL` で確かめられます)。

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
