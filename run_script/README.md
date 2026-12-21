# run_script: チェーンを流すスクリプト

| スクリプト | 何をするか |
| --- | --- |
| [`run_chain.py`](run_chain.py) | 設定ファイルを指定してチェーンを流す。**通常はこれを使う** |
| [`run_runs.sh`](run_runs.sh) | 複数のランに `run_chain.py` を順に流す(1 ランに 1 ファイル) |
| [`plot_track3d.py`](plot_track3d.py) | `TOT_Skewness/tot_skewness` の点群から 1 イベントの飛跡を 3 次元で描く |
| [`psa_position_nm.py`](psa_position_nm.py) | PSA の Python の解析(リポジトリ haru2510/QL)の `peak_search.py` が書いた `position_haNN.csv` に、ピクセル番号 `n, m` を足して `calib/psa/` に書く(numpy の入った Python で実行)。今は `scripts/calib/make_psa_position.py` が `n, m` まで書くので、ふつうは使わない |
| [`anl_run.py`](anl_run.py) | `run_chain.py` が使う、失敗を終了コードにするための関数(直接は実行しない) |

基本の使い方(2 段階の流れ、設定の名前、パラメータの変え方)は [リポジトリの README](../README.md#使い方) にあります。このページは、`run_chain.py` の引数の一覧と、ほかのスクリプトの使い方です。

---

## run_chain.py

設定ファイルに書いた順番・パラメータでモジュールをつなぎ、チェーンを流します。
`install/lib/python` の `EricaPy` を自分で読み込むので、`PYTHONPATH` は要りません(先に `bash scripts/env/build_ericanext.sh` でビルドしておく)。

```bash
python3 run_script/run_chain.py <設定> (--data-dir <ラン> | --root-input <raw ROOT>) -o <出力> [-n <イベント数>]
```

### 引数

| 引数 | 意味 |
| --- | --- |
| `<設定>` | 設定の名前(拡張子なし、例 `smile3_tpc_only`。`config/` の下を探す)か、`.json` のパス |
| `-o`, `--output` | 出力の ROOT ファイル(必須)。親のディレクトリが無ければ作る |
| `--data-dir <ラン>` | 第 1 段階: 生データのランのディレクトリ(`tpc_enc_*.raw`、`ha*.dat` がある所)。設定ファイルの `TPC_ReadData.data_dir`・`PSA_ReadData.data_dir` に入る |
| `--extra-data-dir <ディレクトリ>` | 第 1 段階: 同じランの別のディレクトリ(FM では 2 つの storage のもう片方)。`extra_data_dirs` に足す。何回でも指定できる |
| `--root-input <raw ROOT>` | 第 2 段階: 第 1 段階の raw ROOT。`TPC_ReadData.root_file`・`PSA_ReadData.root_file` に入る。1 回に 1 ファイル。`--data-dir`・`--extra-data-dir`・`--raw` とは一緒に使えない |
| `-n`, `--n-events` | 処理するイベント数。省略すると全イベント。試しに流すときに使う |
| `--first-entry <N>` | `--root-input` と一緒に: raw ROOT の N 行目(0 から数える)から読む。`-n M` と合わせると N〜N+M−1 行目だけを読む(下の「1 つのランを分けて流す」) |
| `--raw` | 設定のチェーンを、読み込みと raw の保存だけ(`TPC_ReadData → RawTreeWriter`、SMILE-2+ は `ReadData_2p → RawTreeWriter_2p`)に置き換える。主に SMILE-2+ の設定から raw を作るときに使う。SMILE-3 は第 1 段階の設定(`smile3_tpc_raw`、`smile3_etcc_raw` など)を使う |
| `--compression <値>` | ROOT の圧縮(100 × アルゴリズム + レベル。505 = zstd 5)。-1 は ROOT の既定 |
| `--set モジュール.パラメータ=値` | パラメータをその場だけ上書きする(下の「その場で値を試す」) |

### ランの指定

- SMILE-3 の設定ファイルの `TPC_ReadData.data_dir`・`PSA_ReadData.data_dir` は空にしてあります。`--data-dir` も `--root-input` も無いと、`run_chain.py` はエラーで止まります(付け忘れて別のランを処理しないため)。
- 1 つのランのファイルは、FM では 2 つの storage(`calltt`、`killua`)に分かれています(どちらに何があるかは [docs/data_format.md](../docs/data_format.md#生データのファイル))。片方を `--data-dir`、もう片方を `--extra-data-dir` に渡します。コピーして 1 つのフォルダに集める必要はありません。`--extra-data-dir` は何回でも指定できます。
- `--extra-data-dir` は**同じランの分かれた先**を指定するものです。違うランは、ランごとに raw ROOT を作ってください。`--root-input` も 1 回に 1 ファイル(1 ラン)です。
- ETCC の再構成(`smile3_reconstruct`)には、TPC と PSA の両方を保存した raw ROOT(`smile3_etcc_raw` の出力)が要ります。

### 終了コード

- 0: データを最後まで読んだとき、`-n` で止めたとき。
- 1: ランのディレクトリが無いとき、モジュールの初期化や処理が失敗したとき。生データのファイル(`tpc_enc_*.raw`、`ha*.dat`)が、あるのに開けない(権限など)とき、途中で読めなくなったとき(ネットワークのマウントの I/O エラーなど)も 1 です。

TPC のファイルは、次の番号のファイルが無いところをランの終わりとします。次のときは、そこで(または読み始める前に)止まって 1 を返します。

- ファイルはあるのに開けない(権限など)、途中で読めない、リンク先が無いシンボリックリンク
- 番号が飛んでいる(`_00001` が無いのに `_00002` がある。PSA の `ha*.dat` も同じ)、`_00000` が無いのに後ろの番号のファイルがある
- ランの始めにあったファイルが、読む前に無くなった

以前はこれらをランの終わりと同じに扱い(PSA は開けないファイルや抜けた番号を飛ばして)、途中までの出力を書いて 0 を返していました。
最後のファイルがイベントの途中で切れているときは、そのイベントを書きません(以前は欠けたまま書いていました)。

出力はいったん `<出力>.part` に書き、成功したときだけ `<出力>` に名前を変えます。失敗したときは何も残しません。

### その場で値を試す(`--set`)

パラメータは、ふだんは設定ファイルを写して書き換えます([README](../README.md#パラメータを変える))。
1 回だけ値を変えて試すときは、`--set` で上書きできます(何回でも指定できる)。

```bash
python3 run_script/run_chain.py smile3_tpc_only --root-input <raw ROOT> -o test.root -n 10000 \
    --set TPC_CalcFADC.threshold=30.0
```

- 値は JSON として読みます。小数のパラメータは `30.0` のように書きます(`30` だと整数になり、型が合わずに止まる)。
- 文字列や配列は、シェルの引用符で囲みます(例 `--set 'Reconstruct.source_position=[0.0,0.0,-152.0]'`)。
- 試した値をあとでも使うときは、設定ファイルに書いてください(どの値で流したかが残るように)。

### 1 つのランを分けて流す

raw ROOT は 1 行が 1 イベントなので、行で分けて別々のプロセスで流せます。

```bash
python3 run_script/run_chain.py smile3_reconstruct --root-input <raw ROOT> --first-entry 0      -n 100000 -o part000.root
python3 run_script/run_chain.py smile3_reconstruct --root-input <raw ROOT> --first-entry 100000 -n 100000 -o part001.root
```

Python からまとめて分けて流すときは、`scripts/calib/parallel_chain.py` の `run_parallel` を使います(出力は `<名前>.partNNN.root`。使い方はファイルの先頭の説明)。

---

## run_runs.sh

複数のランに `run_chain.py` を順に流します。1 つのランが失敗しても次のランに進み、最後に失敗したランを表示します(1 つでも失敗すると終了コード 1)。

```bash
bash run_script/run_runs.sh <設定> <出力ディレクトリ> <ラン>... [-- <run_chain.py の引数>...]

# 例: 2026-06-18 のランをすべて
bash run_script/run_runs.sh smile3_tpc_raw root_data/raw_0618 mount_data/storage_g0/run_20260618*
```

出力は `<出力ディレクトリ>/output_<ラン名>.root` です。
各ランは `--data-dir` 1 つで渡すので、2 つの storage に分かれた FM のランには使えません(その場合は `run_chain.py` を `--extra-data-dir` 付きで流す)。

---

## plot_track3d.py

```bash
python3 run_script/plot_track3d.py <再構成の ROOT> [<エントリー番号>]
```

`TOT_Skewness/tot_skewness` の `<エントリー番号>` 行目(既定 0)を描き、今いるディレクトリに `track3d_entry<番号>.png` を書きます。`uproot`、`awkward`、`matplotlib` が要ります。
点群は `TPC_TOT_Skewness` のパラメータ `flag_save_cloud: true`(`smile3_tpc_only` の既定)で保存されます。
