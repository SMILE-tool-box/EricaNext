# EricaNext

**SMILE-3 プロジェクトのデータパイプライン**

EricaNext は、SMILE-3 プロジェクトの検出器生データ（detector raw data）から、
天体解析が可能なイベント再構成（event reconstruction）までを一貫して処理する
パイプラインソフトウェアです。

ANLnext フレームワークをベースに構築されており、解析モジュールを組み合わせて
データ処理フローを構成します。

SMILE-3 の検出器の構成(μ-PIC の 4 分割、ストリップ 0.4 mm、MPPC の PSA)は
[`tutorials/0_Introduction`](tutorials/0_Introduction/Introduction.ipynb) にまとめています。

開発の引き継ぎ(環境の落とし穴、検証のやり方、残りの仕事)は [`AGENTS.md`](AGENTS.md) にあります。

## 目次

- [使い方(まずここ)](#使い方まずここ)
- [解析チェーン](#解析チェーン)
  - [設定ファイルからチェーンを組む](#設定ファイルからチェーンを組む)
  - [モジュールのつながり](#モジュールのつながり)
  - [PSA の raw ファイルの読み方とチャンネル番号](#psa-の-raw-ファイルの読み方とチャンネル番号)
- [依存関係](#依存関係)
- [インストール](#インストール)
  - [0. EricaNext を取ってくる](#0-ericanext-を取ってくる)
  - [1. ANLnext を入れる](#1-anlnext-を入れる)
  - [環境を確認する](#環境を確認する)
  - [2. EricaNext をビルドする](#2-ericanext-をビルドする)
  - [以前の main(2998ea7)から移る人へ](#以前の-main2998ea7から移る人へ)
- [データの置き場所](#データの置き場所)
- [リポジトリの構成](#リポジトリの構成)

## 使い方(まずここ)

ETCC（TPC＋PSA）の解析は、次の二段階を基本にします。
生データのデコードとイベント同期を一度行い、保存したROOTを積分・較正・飛跡解析・イベント再構成で繰り返し使います。

```text
TPC・PSAの生データ → ReadData・PSA_ReadData → RawTreeWriter → raw ROOT
raw ROOT → 波形の積分・検出器の較正 → TPCの飛跡解析・PSAの吸収点計算 → ETCCイベント再構成
```

ビルドは `bash scripts/env/build_ericanext.sh` で行います。
以下はリポジトリ直下で実行します。`<…>` は役割を示す仮のパスです。自分の環境のパスに書き換えてください。第2段階の入力には第1段階で出力したraw ROOTを指定します。

```bash
# 第1段階: 同じrunのTPC・PSAを読み、同期したヒット・波形・時刻を保存する
python3 run_script/run_chain.py smile3_etcc_raw \
    --data-dir "<入力rawのフォルダ（calltt）>" \
    --extra-data-dir "<入力rawの追加フォルダ（killua）>" \
    -o "<出力raw_ROOTのpath>"

# 第2段階: 保存済みROOTから積分・較正・飛跡解析・ETCCイベント再構成を行う
python3 run_script/run_chain.py smile3_reconstruct \
    --root-input "<入力raw_ROOTのpath>" \
    -o "<出力再構成ROOTのpath>"
```

出力先の親ディレクトリは自動作成します。
第1段階では共通の `RawTreeWriter` がTPC・PSAの生情報を同じROOTへ、同じイベント順で書きます。
第2段階は設定ファイルに指定した較正を適用します。測定に対応するTPC・PSAの較正ファイルを用意してください。
較正値や解析条件を変える場合は、第2段階を再実行します。

同じrunのファイルが `calltt` と `killua` など複数フォルダに分かれている場合は、
片方を `--data-dir`、残りを `--extra-data-dir` に指定します。
このデータ配置では `calltt` が `storage_g0`、`killua` が `storage_g1` に対応します。
フォルダ名は固定ではないので、実際にファイルがあるrunのディレクトリを指定してください。
事前にファイルをコピーしたり、1つのフォルダに集めたりする必要はありません。

3フォルダ以上に分かれている場合は、`--extra-data-dir <フォルダ>` を必要な回数繰り返します。
これらは**同じrunの分割先**を指定するオプションです。異なるrunはrunごとにROOTを作ってください。
フォルダの指定は第1段階だけで、第2段階は作成済みROOTを `--root-input` に指定します。

TPCだけ・PSAだけの測定も同じ二段階で処理できます。

| 対象 | 第1段階：生データ → ROOT | 第2段階：ROOT → 解析 |
| --- | --- | --- |
| ETCC（TPC＋PSA） | `smile3_etcc_raw` | `smile3_reconstruct --root-input <ROOT>` |
| TPCのみ | `smile3_tpc_raw` | `smile3_tpc_only --root-input <ROOT>` |
| PSAのみ | `smile3_psa_raw` | `smile3_psa --root-input <ROOT>` |

`--root-input` は1回の実行につき1ファイルです。複数runはrunごとに第1・第2段階を実行します。
ETCC再構成にはTPC・PSA両方の生情報を含むROOTが必要です。

較正・診断にも第1段階のROOTを使います。例えばTPCの1-hitスペクトルとFADC積算は次で作れます。

```bash
python3 scripts/calib/make_tpc_spec1hit.py \
    "<入力raw_ROOTのpath>" -o "<出力スペクトルROOTのpath>"
python3 scripts/analysis/make_tpc_fadc_hist.py \
    "<入力raw_ROOTのpath>" -o "<出力FADC積算ROOTのpath>"
```

TPC・PSAの較正と飛跡積算のノートブックは [Make_calibration](tutorials/4_MakeCalibration/README.md)、
FADC波形積算などの診断は [Diagnostics](tutorials/2_Diagnostics/) を参照してください。
入力には第1段階のROOTを指定します。同じ測定条件の複数runをまとめる場合は、各ノートブックの入力一覧に列挙します。

第1段階は全ヒット・レコード・全チャンネルの波形・時刻を保存します。閾値やイベント選別は第2段階以降で適用します。

第1・第2段階を実行するスクリプトは [`run_script/run_chain.py`](run_script/run_chain.py) です。
最初の引数に [`config/stage1/`](config/stage1/) または [`config/stage2/`](config/stage2/) に置いた設定の名前を渡します。

- 設定ファイルは名前(拡張子なし)で書くと `config/` 配下の段階別フォルダも含めて探します。`.json` のパスを直接書いても構いません。
- 値を変えるときは、設定ファイルをコピーして書き換えるか、`--set モジュール.パラメータ=値` でその場だけ上書きします。
- 設定ファイルの各モジュールには、全パラメータの説明(`_doc`)と単位(`_units`)を書いています。書き方は [`config/README.md`](config/README.md)。
- 失敗すると終了コード 1 で終わり、出力ファイルは残しません。
- スクリプトの詳しい使い方は [`run_script/README.md`](run_script/README.md)。

| `run_chain.py` の引数 | 意味 |
| --- | --- |
| `<設定>` | 設定ファイル(必須) |
| `-o` | 出力の ROOT ファイル(必須) |
| `-n` | 処理するイベント数。省略すると全イベント |
| `--data-dir` | ランのディレクトリ(設定ファイルの `ReadData.data_dir`、`PSA_ReadData.data_dir` を置き換える) |
| `--extra-data-dir <フォルダ>` | 同じrunのファイルがある追加フォルダ。`calltt`・`killua`などに分かれているときに指定。何回でも指定可能 |
| `--root-input <ROOT>` | 第1段階で作成したROOTを後段解析へ入力。`--data-dir`・`--extra-data-dir`とは併用しない |
| `--set モジュール.パラメータ=値` | パラメータの上書き(何回でも)。小数は `10.0` のように書く |

## 解析チェーン

### 設定ファイルからチェーンを組む

```mermaid
flowchart LR
  CFG["config/stage1/・stage2/<br>&lt;名前&gt;.json<br>chain: モジュールの順番<br>parameters: パラメータ(_doc, _units)"]
  EC["config/ericanext_config.py<br>{data_root} などを置き換え<br>_ で始まるキーを捨てる"]
  RUN["run_script/run_chain.py<br>--data-dir, --set で上書き"]
  CH["ANLNext の AnalysisChain<br>SaveFile → chain の順にモジュール"]
  OUT[("出力の ROOT ファイル<br>(成功したときだけ)")]
  CFG --> EC --> RUN --> CH --> OUT
```

モジュールの順番とパラメータはすべて設定ファイルに書き、スクリプトには書きません。
新しい解析の組み方を作るときは、`config/` に設定ファイルを足します(書き方は [`config/README.md`](config/README.md))。

#### 第1段階：生データ → raw ROOT（config/stage1）

| 設定ファイル | つなぐモジュール |
| --- | --- |
| [`smile3_etcc_raw`](config/stage1/smile3_etcc_raw.json) | `ReadData → PSA_ReadData → RawTreeWriter`（TPC＋PSA） |
| [`smile3_tpc_raw`](config/stage1/smile3_tpc_raw.json) | `ReadData → RawTreeWriter`（TPCのみ） |
| [`smile3_psa_raw`](config/stage1/smile3_psa_raw.json) | `PSA_ReadData → RawTreeWriter`（PSAのみ） |

#### 第2段階：raw ROOT → 積分・較正・再構成（config/stage2）

入力ROOTを `--root-input` で指定します。先頭のreaderは保存済みの生情報を読み戻します。

| 設定ファイル | つなぐモジュール |
| --- | --- |
| [`smile3_reconstruct`](config/stage2/smile3_reconstruct.json) | `ReadData → PSA_ReadData → PSA_CalcFADC → PSA_CenterGravity → PSA_Calibration → PSA_TreeWriter → CalcFADC → TPC_Calibration → PSA_Event → TOT_Skewness → ElectronDirectionPCA → Reconstruct`（TPC＋PSA） |
| [`smile3_tpc_only`](config/stage2/smile3_tpc_only.json) | `ReadData → CalcFADC → TPC_Calibration → TOT_Skewness`（TPCのみ） |
| [`smile3_psa`](config/stage2/smile3_psa.json) | `PSA_ReadData → PSA_CalcFADC → PSA_CenterGravity → PSA_Calibration → PSA_TreeWriter`（PSAのみ） |

### モジュールのつながり

第1段階はデコードとイベント同期、ROOTへの保存を行います。

```mermaid
%%{init: {"flowchart": {"wrappingWidth": 400}}}%%
flowchart TD
  RAW[("生データ<br>TPC: tpc_enc_a00〜a11, c00〜c11 *.raw<br>PSA: *.dat（MPPCの波形）")]
  subgraph L0["読み込み・同期"]
    RD["ReadData<br>TPC読み込み・ボード間同期"]
    PRD["PSA_ReadData<br>PSA読み込み・TPCと同期"]
  end
  subgraph L1["保存"]
    WR[RawTreeWriter]
  end
  ROOT[("raw ROOT<br>TPC・PSAの全生情報")]
  RAW --> RD
  RAW --> PRD
  RD -- "トリガーカウンタ(sync_tpc)" --> PRD
  RD -- "TPCのヒット・FADC波形" --> WR
  PRD -- "MPPCの波形" --> WR
  WR --> ROOT
```

第2段階はraw ROOTを読み、TPC・PSAそれぞれの積分・較正の結果をイベント再構成へ渡します。

```mermaid
%%{init: {"flowchart": {"wrappingWidth": 400}}}%%
flowchart TD
  ROOT[(raw ROOT)]
  subgraph L0["層0 読み戻し"]
    RD["ReadData<br>TPCを読み戻す"]
    PRD["PSA_ReadData<br>PSAを読み戻す"]
  end
  subgraph L1["層1 検出器ごとの処理"]
    CF[CalcFADC] --> TC[TPC_Calibration]
    TOT[TOT_Skewness]
    PCF[PSA_CalcFADC] --> PCG[PSA_CenterGravity] --> PCAL[PSA_Calibration] --> PEV[PSA_Event]
  end
  subgraph L2["層2 イベント再構成"]
    REC[Reconstruct]
  end
  subgraph L3["層3 出力"]
    OUT["Reconstruct/single_hit<br>再構成 TTree"]
    TOTT["TOT_Skewness/tot_skewness<br>電子飛跡の TTree"]
    PSAT["PSA_TreeWriter/psa<br>シンチレータのヒットの TTree"]
  end
  PRM["TPC較正ファイル<br>ゲイン・ドリフト速度"]
  PPRM["PSA較正ファイル<br>位置・温度・エネルギー・ジオメトリ"]

  ROOT --> RD
  ROOT --> PRD
  PRM -.-> TC
  PRM -.-> TOT
  PPRM -.-> PCF
  PPRM -.-> PCAL
  PPRM -.-> PEV
  RD -- "FADC 波形(48 ch × 2)" --> CF
  RD -- "TPC ヒット(パネル 0〜3)" --> TC
  RD -- "TPC ヒット・時刻" --> TOT
  PRD -- "MPPC の波形(ボード × 6 ch)" --> PCF
  CF -- "電荷" --> TC
  TC -- "Ke" --> REC
  TOT -- "Pe, Ve, Len" --> REC
  PEV -- "Eg, Pg(1 ヒットのイベント)" --> REC
  PCAL --> PSAT
  REC --> OUT
  TOT --> TOTT
```

実線はデータの受け渡し、点線は較正ファイルの読み込みです。

| 項目 | 動作・条件 |
| --- | --- |
| 実行順 | 設定ファイルの `chain` 順。TPC＋PSAでは `ReadData` → `PSA_ReadData` とする |
| イベント同期 | `PSA_ReadData.sync_tpc: true` でTPCのトリガーカウンタに合わせる |
| TPCゲイン較正 | `TPC_Calibration.NoCalData: false` でゲインマップを使う |
| 再構成の対象 | PSAが1ヒット、かつTPCエネルギーが有効なイベント |
| 追加の出力 | 飛跡があれば幾何のα・入射方向、`source_position` 指定時はARM・SPD |

較正ファイルとジオメトリの詳細・未確認事項は [PSA較正](calib/psa/README.md) を参照してください。

| モジュール | すること | 主な出力(`SaveFile` の ROOT ファイルの中) |
| --- | --- | --- |
| `SaveFile` | 出力の ROOT ファイルを開く(`run_chain.py` が先頭に必ずつなぐ) | |
| `ReadData` | 第1段階では生データのボード間同期、第2段階ではROOTからTPC情報を読み戻す | 波形・ヒットは `RawTreeWriter` で保存。積算・選別・描画は保存後に行う |
| `CalcFADC` | FADC 波形からベースラインを引いて電荷を積分し、`TPC_Calibration` に渡す | なし(ベースライン・電荷の分布と 1-hit スペクトルは、生データのツリーから `scripts/calib/make_tpc_spec1hit.py` で後段で作る) |
| `TPC_Calibration` | 電荷とゲインマップから反跳電子のエネルギー | `TPC_Calibration/`: `Spectrum` など |
| `TOT_Skewness` | 飛跡から散乱点 `Pe`、電子の方向 `Ve`、飛程 `Len`。`plane_hits`(既定 true、SMILE_tool_box と同じ)で、`Pe` の端を決めるスキューネスを生のヒット(ToT で重み付け)から、向きの直線 fit を面ごとのヒット(x–z、y–z)で、向きの符号を生のアノードのヒットの z で決める。false は 3 次元の点(アノード × カソードの組)で決める 2026-12-01 までの振る舞い | `TOT_Skewness/tot_skewness`(TTree) |
| `ElectronDirectionPCA` | `Pe` から `radius_mm`(既定 10 mm)以内の飛跡の点の 3 次元の主成分分析で電子の方向 `Ve`(点と直線の距離を最小にする直線。向きは `Pe` から点の重心の側)。`Reconstruct` の `electron_direction` を `ElectronDirectionPCA` にしたときだけ使う(既定は `TOT_Skewness` の `Ve`) | `ElectronDirectionPCA/pca`(TTree、`tot_skewness` と同じ行) |
| `PSA_ReadData` | PSA の生データ `ha<NN>_<番号>.dat` を全ボード読み、トリガーカウンタでイベントをそろえる(`ReadData` があればそれに合わせる)。別の storage は `extra_data_dirs` | `PSA_ReadData/HitPattern` |
| `PSA_CalcFADC` | 波形のペデスタルを引いてピークの周りを積分(`hg`, `lg`)、温度センサーの較正 | `PSA_CalcFADC/HG_haNN`, `LG_haNN` |
| `PSA_CenterGravity` | 4 隅の信号の重心 `x_hg`, `y_hg`(`x_lg`, `y_lg`) | `PSA_CenterGravity/Map_haNN_chC` |
| `PSA_Calibration` | 位置の補正(64 点の薄板スプライン)、ピクセル (n, m)、エネルギー | `PSA_Calibration/Corrected_haNN_chC`, `PixelHG_haNN`, `Energy_haNN` |
| `PSA_TreeWriter` | PSA のヒットを 1 ヒット 1 行で書く | `PSA_TreeWriter/psa`(TTree) |
| `PSA_Event` | ピクセルとジオメトリから吸収点 `Pg` [mm]、使えるヒットの数(`PSA_SingleHit` / `MultiHit` / `NoHits`)。`Reconstruct` に渡す | `PSA_Event/NHits`, `SingleHitEnergy` |
| `Reconstruct` | TPC と PSA(`PSA_Event`)を合わせたイベント再構成。運動学の角度、飛跡があれば幾何の α と入射ガンマ線の方向 | `Reconstruct/single_hit`(TTree、`evt_id` = トリガーカウンタ) |
| `RawTreeWriter` | チェーンにあるTPC・PSAの生情報を保存する。`ReadData`・`PSA_ReadData`の後につなぐ | `TPC_RawTreeWriter/raw`, `TPC_RawTreeWriter/run_info`(TTree) |

### PSA の raw ファイルの読み方とチャンネル番号

`PSA_ReadData`(`source/modules/PSA_ReadData/PSA_Board.cxx`)は、HA のボードごとの `ha<NN>_<番号>.dat` を次のように読みます。
形式は `psa_decode.py`(`analysis_sm3_FM/PSA_analysis/src_onoda`)と同じです。

| 場所 | 中身 |
| --- | --- |
| ヘッダー・フッター | `EB 90 19 64` から `75 50 49 43` までが 1 フレーム(1 トリガー) |
| `0x04` | トリガーカウンタ(`trig`) |
| `0x08` | クロック(1 MHz。`time` = (clock − 先頭の clock) / 10⁶ s) |
| `0x0D`〜`0x0E` の 16 ビットのビット 6〜11 | DataCount: どのチャンネルのデータがあるか。**ビット (5 − ch) が ch の印** |
| `0x14`〜`0x1F` | 温度センサー 6 個(TL, TR, ML, MR, BL, BR)の ADC 値 |
| `0x24` から 16 バイトずつ | 波形のブロック。先頭の 6 ビットが **ADC 番号**(1, 2, 4, 8, 16, 32 のどれか 1 ビット)、次がサンプル番号(1〜50)、続いて HG 4 つと LG 4 つ(14 ビットずつ、16383 で飽和) |

**チャンネル番号(ch)は ADC 番号から決めます: ADC 番号 1, 2, 4, 8, 16, 32 → ch 0, 1, 2, 3, 4, 5。**
これは HA の配置図(`calib/detector_coordinates/` の説明、`scripts/calib/make_psa_geometry.py` の `HA_LAYOUT`)の ch 0〜5 と同じ番号です。
DataCount のビットは逆順(ビット 5 が ch0、ビット 0 が ch5)なので、ch の印はビット (5 − ch) から取ります(全イベントで、印のビットと波形の ADC 番号がこの関係で一致することを確かめた)。

注意:

- `psa_decode.py` の出力(HDF5)の ch は、**5 − ADC 番号**(DataCount のビットの順)です(資料「PSA 解析」の「出力 ch = 5 − 内部チャンネル番号」)。EricaNext も 2026-11-19 まではこの番号でした。
  2026-11-20 に ADC 番号へ変えました。20261115 run03 のミューオンの飛跡で、飛跡の通った HA のブロックとヒットのあったブロックが、ADC 番号と配置図で 96 %(底面)・91 %(側面)一致し、5 − ADC 番号では配置図とモジュールが 180° 回った向きになったためです。
- `psa_decode.py` の出力や、2026-11-19 までに作った ch ごとのファイルと比べるときは、ch を 5 − ch に読み替えてください。`calib/psa/` の位置・エネルギーの表は付け替え済みです(各ファイルのコメントの行に書いた ch 番号は古い番号のまま)。
- raw ROOT(`PSA_RawTreeWriter`)の `run_info` の `schema_version` が 2 なら ch = ADC 番号、1(2026-11-19 までに作ったもの)なら ch = 5 − ADC 番号です。
  `PSA_ReadData` は schema 1 のファイルを読むときに ch を付け替える(警告を 1 行出す)ので、前の raw ROOT はそのまま使えます。
- 処理済みのツリー(`PSA_TreeWriter/psa`)は、同じディレクトリに `ch_numbering`(TNamed)があれば ch = ADC 番号です。無いもの(2026-11-19 までに作ったもの)は ch = 5 − ADC 番号なので、較正ファイルを作るのに使わないでください(`make_psa_*.py` はツリーの `ch` をそのまま使います)。

---

## 依存関係

| ソフト | 版 | |
| --- | --- | --- |
| [ANLnext](https://github.com/odakahirokazu/ANLNext) | c22eb3e で確認 | インストール先を `ANLNEXT_INSTALL` に指定 |
| [ROOT](https://root.cern/) | 6.36 で確認 | |
| [Boost](https://www.boost.org/) | 1.80.0 以降 | |
| CMake | 3.8 以降 | |
| C++ コンパイラ | C++17 | |
| [SWIG](https://www.swig.org/) | | Python 拡張の生成に必須 |
| Python 3 | | |

---

## インストール

### 0. EricaNext を取ってくる

```bash
git clone https://github.com/SMILE-tool-box/EricaNext.git      # SSH の鍵を登録していれば git@github.com:SMILE-tool-box/EricaNext.git
cd EricaNext
```

以下のコマンドは、このリポジトリの一番上のディレクトリで実行します。

### 1. ANLnext を入れる

先に ANLnext をインストールしておきます(手順は ANLnext のドキュメントを参照)。
既にインストール済みのANLNextがあれば、その環境を有効にして使用できます。
Geant4に依存する構成の場合は、Geant4のライブラリの環境も有効にしてください。

### 環境を確認する

使用するPythonとROOT・ANLNextの環境を有効にした後、まず確認します。
`~/opt/setup_ericanext.sh` は開発者環境の例で、このリポジトリには含まれません。
各自のROOT・ANLNextの設定スクリプトを使ってください。

```bash
# ビルド前：ツール、Python開発ヘッダー、ANLNextのimportを確認
python3 scripts/env/check_environment.py --mode build

# ビルド後：EricaPyと、較正・ノートブック用の依存関係も確認
python3 scripts/env/check_environment.py --mode all
```

`OK` / `NG` と対処の案内を表示し、NGがあれば終了コード1になります。
データを読まず、パッケージのインストールやビルドは行いません。
Boostの検出・リンクや依存関係全体の整合は、実際のCMakeビルドで確認します。

Pythonが複数ある場合は、用途ごとに明示できます（パスは各自のものに置き換えます）。

```bash
python3 scripts/env/check_environment.py --mode all \
  --python "<チェーン実行用Pythonのpath>" \
  --analysis-python "<解析用Pythonのpath>"
```

`--python` はANLNext・EricaPyのビルドとチェーン実行に使うPython、
`--analysis-python` はPyROOT・numpy・scipy・matplotlib・Jupyterを使うPythonです。
後者を省略すると前者と同じPythonを確認します。
チェーンだけなら `--mode run`、解析用Pythonだけなら `--mode notebook` で確認できます。
カーネル表示名「EricaNext」は登録済みであることを前提にしません。

### 2. EricaNext をビルドする

```bash
export ANLNEXT_INSTALL=<ANLnext のインストール先>      # setup_ericanext.sh を読んだなら不要
bash scripts/env/build_ericanext.sh
```

`build/` でビルドし、リポジトリの `install/` に入れます(`/usr/local` には入れないので `sudo` は要りません)。
`run_script/run_chain.py` は `install/lib/python` の `EricaPy` を自分で読み込むので、`PYTHONPATH` を設定しなくても動きます。
コードを直したあとも同じコマンドでビルドし直します。

手で実行するときは次と同じです。

```bash
mkdir build install && cd build
cmake ../source -DCMAKE_INSTALL_PREFIX=../install -DANLNEXT_INSTALL=$ANLNEXT_INSTALL -DPython3_EXECUTABLE=$(which python3)
make -j8 && make install
```

| オプション | 説明 |
| --- | --- |
| `-DCMAKE_INSTALL_PREFIX=../install` | インストール先。`run_script/run_chain.py` はリポジトリの `install/lib/python` を読むので、この場所のままにする(未指定だと `$HOME`) |
| `-DANLNEXT_INSTALL=...` | ANLnext の場所(未指定なら環境変数 `ANLNEXT_INSTALL`、それも無ければ `$HOME`) |
| `-DPython3_EXECUTABLE=...` | Python が何種類も入っている環境(conda / pyenv / system など)で、使う Python を固定する(`CreateSwigPython.cmake` は `find_package(Python3 ...)` を使う。ANLnext を入れたときと同じ Python にする) |
| `make -j8` | ビルドの並列数。使うコア数に合わせて変える |

`USE_PYTHON` は `source/CMakeLists.txt` で `ON` になっているので指定は要りません。

### 以前の main(2998ea7)から移る人へ

ビルドの手順と必要なライブラリは以前の main と同じです。`git pull` のあと、上と同じコマンドでビルドし直してください(`build_ericanext.sh` は `build/` と `install/` を作り直します)。
自分で書いたスクリプトや設定で、次のモジュール・パラメータを使っている場合は書き換えが必要です。

| 以前の main | 今 |
| --- | --- |
| `HA_CenterGravity`, `HA_Calc` | 削除。SMILE-2+ 用は `smile2p/` の `HA_CenterGravity_2p`, `HA_Calc_2p`(`ReadData_2p` など SMILE-2+ 用の一式と、設定例 [`config/smile2p/`](config/smile2p/) もある)。SMILE-3 の HA は `PSA_ReadData` → `PSA_CalcFADC` → `PSA_CenterGravity` → `PSA_Calibration`([`config/stage2/smile3_reconstruct.json`](config/stage2/smile3_reconstruct.json) の `chain`) |
| `ReadData` の `save_track_png`, `save_fadc_png`, `save_fadc_a_filter`, `save_fadc_c_filter`, `fadc_a_filter_min/max`, `fadc_c_filter_min/max` | 削除(設定するとエラーで止まる)。飛跡や波形の図は第1段階の ROOT から後段のスクリプトで描く([`run_script/README.md`](run_script/README.md)) |
| `TOT_Skewness` の既定 | `plane_hits = true` などのパラメータが増え、既定の再構成が変わった。同じ設定でも電子の向き(`Ve`)は以前と一致しない |

ビルドのあとは `python3 scripts/env/check_environment.py --mode all` で環境を確認できます。

---

## データの置き場所

読むランは、実行するときに `run_chain.py` の `--data-dir` で指定します。
SMILE-3 の設定ファイルの `ReadData.data_dir`・`PSA_ReadData.data_dir` は空にしてあり、`--data-dir` も `--root-input` も無いと、`run_chain.py` はエラーで止まります
(付け忘れて別のランを処理しないため)。

1 ランのディレクトリの中身:

```
<ラン>/
  tpc_enc_a<ボード>_<番号>.raw, tpc_enc_c<ボード>_<番号>.raw   TPC
  ha<ボード>_<番号>.dat                                         PSA
```

FM のデータのように同じランが 2 つの storage に分かれているときは、片方を `--data-dir`、もう片方を `--extra-data-dir` で渡します。
設定ファイルに `{data_root}` と書くと、環境変数 `SMILE3_DATA`(無ければリポジトリの `mount_data/`)に置き換わります(`config/ericanext_config.py`)。

## ETCC のカット比較

入力・カットの説明と図の表示は [ETCC_CutComparison チュートリアル](tutorials/3_Reconstruction/ETCC_CutComparison.ipynb) にあります。

再構成 ROOT の `Reconstruct/single_hit` と `TOT_Skewness/tot_skewness` から、
エネルギースペクトル、天頂を中心とする方向図、線源位置からの ARM と SPD を描きます。
SPD は `Reconstruct` の `spd` と同じ式(真の入射方向と散乱ガンマ線の面と、再構成の入射方向 `Vi` と散乱ガンマ線の面のなす符号付きの角度)です。

```bash
/usr/bin/python3 scripts/analysis/compare_etcc_cuts.py 'recon/*.part*.root' \
  --out figures/etcc --src 0 0 -152 --label '20261115 run03' --alpha 0.5 --bins 24
```

`--src` は線源の検出器座標 [mm]。追加カットなし、fiducial のみ、dE/dx のみ、両方、
両方に `|cosα_geo − cosα_kin| < 0.5` を加えた5条件を比較します。Eg の追加カットはありません。
スペクトルは E0 で絞らず、方向図と ARM・SPD は既定で E0 = 630–700 keV (`--emin` / `--emax`)です。
方向図のビン数は `--bins`（CLI既定45、チュートリアル24）。共通の色スケールと、各条件に合わせた版を保存します。
`--projection zenith` は天頂角を半径にする図（既定）、`--projection lambert` は Lambert 正積投影です。

fiducial は飛跡全体が外壁・ドリフト領域の両端から `--margin` (既定5 mm) 内側に入る条件です。
dE/dx は SMILE-2+ と同じ2気圧のため、Ke–Len の帯と飛程上限270 mmをそのまま使います（`--len-scale` 既定1.0）。
Ke = 5–400 keV の範囲カットは行いません。再構成の基準である Ke > 0 は維持します。この帯は SMILE-3 の実測で最適化したものではありません。
正確な式、入力ファイル、残存数は出力の `selection_summary.json` に保存します。
`dedx_cut_comparison.png` は Ke–飛程の分布に帯と境界を重ね、fiducial・dE/dx の前後を比較します（上段はE0窓なし、下段は方向図と同じ窓）。
天頂角を半径にした図は等立体角ビンではありません。Lambert は正積ですが、円周の部分ビンの面積と検出効率は補正していません。

飛跡の対応はファイルごとの `evt_id` で確認し、Pe も一致を検証します。
`evt_id`・`track_min`・`track_max` のない古い ROOT は再構成し直してください。
追加カットなしの図だけなら `--baseline-only` で古い ROOT も読めます。
TPC と PSA は同じ座標系と仮定しています。

## 電子の向きの決め方の比較

`scripts/analysis/compare_electron_direction.py` は、同じランを 2 通りに再構成した出力(reference と test)から、電子の向きの 3 通りの決め方を、カットの段ごとの Lambert 正積の方向図・SPD・ARM で比べます。
reference は今の既定(ToT 補正 + `TOT_Skewness` の直線 fit、`plane_hits = true`)。test は `TOT_Skewness.tot_correction=false`、`coincidence_window_clock=0`、`Reconstruct.electron_direction=ElectronDirectionPCA` で再構成したもので、その `single_hit` が PCA の向き、`tot_skewness` の `Ve` が補正なしの点群での直線 fit の向きです。

```bash
/usr/bin/python3 scripts/analysis/compare_electron_direction.py \
  --reference 'recon_ref/run03/*.root' --test 'recon_test/run03/*.root' \
  --reference 'recon_ref/run06/*.root' --test 'recon_test/run06/*.root' \
  --src -380 -1090 -1412 --label '20261116 run03+06' --out figures/direction
```

`--reference` と `--test` はランごとに組で渡します(Pe の比較はランの中でイベント ID を突き合わせる)。出力は `direction_comparison.png` と `direction_summary.json`(各段の件数、線源から 20° 以内の割合、Compton cone の同じ割合、SPD、ARM、PCA の向きの縦の偏りの確かめ、Pe の差)。
手順と結果は `tutorials/3_Reconstruction/ETCC_TrackDirection.ipynb`。

## リポジトリの構成

| 場所 | 中身 |
| --- | --- |
| [`source/`](source/) | モジュール(C++)と Python 拡張 `EricaPy` |
| [`config/`](config/README.md) | 設定ファイル(チェーンとパラメータ)と読み込み(`ericanext_config.py`) |
| [`tutorials/`](tutorials/README.md) | チュートリアル(まず `0_Introduction` で SMILE-3 の構成と座標系) |
| [`run_script/`](run_script/README.md) | 実行スクリプト(`run_chain.py`, `run_runs.sh`)と図を描くスクリプト |
| [`calib/`](calib/) | 較正ファイル: [`psa/`](calib/psa/README.md)(PSA)、[`tpc/`](calib/tpc/README.md)(TPC)、[`detector_coordinates/`](calib/detector_coordinates/README.md)(CAD と検出器の座標系) |
| [`scripts/calib/`](scripts/calib/) | 較正ファイルを作るスクリプト |
| [`scripts/env/`](scripts/env/) | ビルドのスクリプト |
