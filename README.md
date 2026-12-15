# EricaNext

SMILE-3 の ETCC(電子飛跡検出型コンプトンカメラ)の生データから、イベント再構成までを処理するソフトウェアです。
ETCC は、反跳電子の飛跡を測るガス TPC と、それを囲むシンチレータ(HA)でできています。HA の読み出し(MPPC の波形)を PSA と呼び、モジュールやファイルの名前にも使っています。
[ANLNext](https://github.com/odakahirokazu/ANLNext) のモジュールを設定ファイル(JSON)の順につなぎ、`run_script/run_chain.py` で流します。

- 検出器の構成と座標系: [tutorials/0_Introduction](tutorials/0_Introduction/Introduction.ipynb)
- 開発の引き継ぎ(経緯、検証、残りの仕事): [AGENTS.md](AGENTS.md)

## 目次

- [インストール](#インストール)
- [使い方](#使い方)
- [パラメータを変える](#パラメータを変える)
- [次に読むもの](#次に読むもの)
- [リポジトリの構成](#リポジトリの構成)

## インストール

ANLNext・ROOT・Boost・SWIG が入っている前提です。詳しい手順と依存関係は [docs/install.md](docs/install.md) にあります。

```bash
git clone https://github.com/SMILE-tool-box/EricaNext.git
cd EricaNext
export ANLNEXT_INSTALL=<ANLNext のインストール先>
bash scripts/env/build_ericanext.sh                    # build/ と install/ を作る(sudo は要らない)
python3 scripts/env/check_environment.py --mode all    # 環境の確認
```

## 使い方

解析は 2 段階です。生データを一度 raw ROOT(生データの全ヒット・全波形をそのまま入れた ROOT ファイル)に変換し(第 1 段階)、その raw ROOT を何度でも解析します(第 2 段階)。
較正や解析の条件を変えたときは、第 2 段階だけを流し直します。コマンドはリポジトリの一番上で実行します。

### 第 1 段階: 生データ → raw ROOT

TPC と PSA の生データを読み、イベントをそろえて、全ヒット・全波形を 1 つの ROOT ファイルに保存します。

```bash
python3 run_script/run_chain.py smile3_etcc_raw \
    --data-dir <ランのディレクトリ(calltt)> \
    --extra-data-dir <同じランのディレクトリ(killua)> \
    -o <raw ROOT>
```

DAQ は 1 つのランのファイルを 2 つの storage(データを書く 2 台の計算機 `calltt`、`killua`)に分けて書きます。片方のランのディレクトリを `--data-dir`、もう片方を `--extra-data-dir` に渡します(どちらに何があるかは [docs/data_format.md](docs/data_format.md#生データのファイル)、ランの渡し方の決まりは [run_script/README.md](run_script/README.md#ランの指定))。

![第1段階のモジュールのつながり](docs/figures/stage1_flow.png)

### 第 2 段階: raw ROOT → 解析

raw ROOT を読み、波形の積分、検出器の較正、TPC の飛跡、PSA の吸収点を出して、ETCC のイベントを再構成します。

```bash
python3 run_script/run_chain.py smile3_reconstruct --root-input <raw ROOT> -o <再構成の ROOT>
```

![第2段階のモジュールのつながり](docs/figures/stage2_flow.png)

### 設定の名前

最初の引数が設定の名前です(設定ファイルは [`config/stage1/`](config/stage1/)、[`config/stage2/`](config/stage2/))。TPC だけ・PSA だけの測定も同じ 2 段階で流します。

| 対象 | 第 1 段階 | 第 2 段階 |
| --- | --- | --- |
| ETCC(TPC + PSA) | `smile3_etcc_raw` | `smile3_reconstruct` |
| TPC だけ | `smile3_tpc_raw` | `smile3_tpc_only`(エネルギーと飛跡)。TPC のエネルギーの補正を作るときは `smile3_tpc_energy` |
| PSA だけ | `smile3_psa_raw` | `smile3_psa` |

較正ファイルを作るときや、波形・スペクトルを見るときも、第 1 段階の raw ROOT を使います(手順は [チュートリアル](tutorials/README.md))。

## パラメータを変える

パラメータ(較正ファイル、閾値など)は設定ファイル(JSON)に書いてあります。変えるときは、設定ファイルを写して書き換え、そのファイルを渡します。

```bash
cp config/stage2/smile3_reconstruct.json my_reconstruct.json    # "parameters" の値を書き換える
python3 run_script/run_chain.py my_reconstruct.json --root-input <raw ROOT> -o <再構成の ROOT>
```

各パラメータの説明は、設定ファイルの中の `_doc`(単位は `_units`)にあります。設定ファイルの書き方は [config/README.md](config/README.md) です。
Python やノートブックからは、`config/ericanext_config.py` の `write_config` で同じこと(写して書き換えて保存する)ができます([config/README.md](config/README.md#python-から設定ファイルを写して書き換える))。

## 次に読むもの

| 知りたいこと | 場所 |
| --- | --- |
| モジュールごとの役割と出力 | [docs/modules.md](docs/modules.md) |
| 生データのファイルと raw ROOT の中身(PSA の ch の番号など) | [docs/data_format.md](docs/data_format.md) |
| 注意しておくこと(前の版から変わったこと、PSA の ch の番号など) | [docs/notes.md](docs/notes.md) |
| `run_chain.py` のほかの引数(イベント数、並列で流す、`--set` など) | [run_script/README.md](run_script/README.md) |
| 設定ファイルの書き方 | [config/README.md](config/README.md) |
| チュートリアル(ノートブック) | [tutorials/README.md](tutorials/README.md) |
| 較正・解析・確認のスクリプトの一覧と使い方 | [scripts/README.md](scripts/README.md) |
| 較正ファイル | [calib/psa/README.md](calib/psa/README.md)、[calib/tpc/README.md](calib/tpc/README.md) |
| 検出器の座標系、CAD と `geometry.csv` の作り方 | [calib/detector_coordinates/README.md](calib/detector_coordinates/README.md) |
| SMILE-2+ のデータを解析する | [config/smile2p/README.md](config/smile2p/README.md) |
| インストールの詳しい手順 | [docs/install.md](docs/install.md) |

## リポジトリの構成

| 場所 | 中身 |
| --- | --- |
| [`source/`](source/) | モジュール(C++)と Python 拡張 `EricaPy` |
| [`config/`](config/README.md) | 設定ファイル(チェーンとパラメータ)と読み込み(`ericanext_config.py`) |
| [`run_script/`](run_script/README.md) | 実行スクリプト(`run_chain.py`、`run_runs.sh`) |
| [`calib/`](calib/) | 較正ファイル: [`psa/`](calib/psa/README.md)(PSA)、[`tpc/`](calib/tpc/README.md)(TPC)、[`detector_coordinates/`](calib/detector_coordinates/README.md)(CAD と検出器の座標系) |
| [`scripts/`](scripts/README.md) | 較正ファイルを作る(`calib/`)、解析(`analysis/`)、確認(`check/`)、ビルド(`env/`)のスクリプト |
| [`tutorials/`](tutorials/README.md) | チュートリアル(まず `0_Introduction` で SMILE-3 の構成と座標系) |
| [`docs/`](docs/) | 説明(モジュール、データの形式、注意すること、インストール)と図 |
