# チュートリアル

モジュールの解説(`1_DataIO/modules/`)の番号は、第 2 段階の設定 `smile3_reconstruct` のチェーンの順です(12 は第 1 段階の raw の保存)。

| フォルダ | 中身 |
| --- | --- |
| [`0_Introduction`](0_Introduction/Introduction.ipynb) | SMILE-3 の検出器の構成(μ-PIC の 4 分割、ストリップ 0.4 mm、MPPC の PSA)と座標系 |
| `1_DataIO/modules/` | 各モジュールの解説 |
| ├ [`1_TPC_ReadData/`](1_DataIO/modules/1_TPC_ReadData/TPC_ReadData.ipynb) | TPC の生データの読み込みとボード間のイベント同期 |
| ├ [`2_PSA_ReadData/`](1_DataIO/modules/2_PSA_ReadData/PSA_ReadData.ipynb) | シンチレータ(PSA)の生データの読み込みとイベントの同期 |
| ├ [`3_PSA_CalcFADC/`](1_DataIO/modules/3_PSA_CalcFADC/PSA_CalcFADC.ipynb) | 波形の積分(hg, lg)、ピークの時刻、飽和、温度 |
| ├ [`4_PSA_CenterGravity/`](1_DataIO/modules/4_PSA_CenterGravity/PSA_CenterGravity.ipynb) | 4 隅の信号の重心(バタフライマップ) |
| ├ [`5_PSA_Calibration/`](1_DataIO/modules/5_PSA_Calibration/PSA_Calibration.ipynb) | 位置の補正とピクセル、温度補正、エネルギー |
| ├ [`6_PSA_TreeWriter/`](1_DataIO/modules/6_PSA_TreeWriter/PSA_TreeWriter.ipynb) | PSA のヒットの TTree の列と読み方 |
| ├ [`7_TPC_CalcFADC/`](1_DataIO/modules/7_TPC_CalcFADC/TPC_CalcFADC.ipynb) | TPC の FADC 波形 → 電荷、1-hit スペクトル |
| ├ [`8_TPC_Calibration/`](1_DataIO/modules/8_TPC_Calibration/TPC_Calibration.ipynb) | アノード × カソードの同時計数 → 反跳電子のエネルギー |
| ├ [`9_TPC_TOT_Skewness/`](1_DataIO/modules/9_TPC_TOT_Skewness/TPC_TOT_Skewness.ipynb) | 電子の飛跡(散乱点・方向・飛程) |
| ├ [`9a_TPC_ElectronDirectionPCA/`](1_DataIO/modules/9a_TPC_ElectronDirectionPCA/TPC_ElectronDirectionPCA.ipynb) | 散乱点付近の3次元PCAで電子方向を推定（入力・設定・出力・点群図） |
| ├ [`10_PSA_Event/`](1_DataIO/modules/10_PSA_Event/PSA_Event.ipynb) | 吸収点と 1 ヒットの判定(Reconstruct へ渡す) |
| ├ [`11_Reconstruct/`](1_DataIO/modules/11_Reconstruct/Reconstruct.ipynb) | TPC と PSA から作る、1 イベント 1 行の再構成のツリー(散乱角、α、入射方向、ARM・SPD)の列と式 |
| └ [`12_TPC_RawTreeWriter/`](1_DataIO/modules/12_TPC_RawTreeWriter/TPC_RawTreeWriter.ipynb) | `RawTreeWriter` が保存する TPC の raw のツリー(`TPC_RawTreeWriter/raw`)の中身 |
| [`2_Diagnostics/TPC_FADC_Accumulation`](2_Diagnostics/TPC_FADC_Accumulation.ipynb) | raw ROOT → TPC の FADC の波形を全ボード・全 ch で重ねた 2 次元ヒストグラムを、1 つの ROOT に保存(ボードごとの PNG も出せる) |
| [`2_Diagnostics/ETCC_MuonTracks`](2_Diagnostics/ETCC_MuonTracks.ipynb) | 点群つきで再構成したROOT → 長い直線の飛跡（ミューオンらしいもの）と同じイベントのHAのヒットの図（`scripts/analysis/plot_muon_tracks.py`）、ToT 補正あり・なしの点群の z と水平の厚さ（`scripts/analysis/muon_track_thickness.py`） |
| [`2_Diagnostics/ETCC_EnergyScale`](2_Diagnostics/ETCC_EnergyScale.ipynb) | ETCC の線源のラン → HA の温度（較正のランとの差）、Eg と Ke の 2 次元の分布、Ke の区間ごと・HA のボードごとの E0 のピーク（`scripts/analysis/etcc_energy_scale.py`） |
| [`3_Reconstruction/ETCC_CutComparison`](3_Reconstruction/ETCC_CutComparison.ipynb) | ETCC のカットごとのエネルギースペクトル・dE/dx 分布・Compton cone・ETCC 方向図・ARM・SPD、測定した散乱角と期待する散乱角の 2 次元の分布（`scripts/analysis/arm_angle_map.py`）。`Eg` にはカットをかけない |
| [`3_Reconstruction/ETCC_TrackDirection`](3_Reconstruction/ETCC_TrackDirection.ipynb) | 電子の向きの決め方（ToT 補正の有無、直線 fit と PCA、`TPC_TOT_Skewness.plane_hits`）ごとの方向図・SPD・ARM・PSF、真の電子の向きとの比較（`scripts/analysis/compare_electron_direction.py`、`compare_ve_truth.py`） |
| [`3_Reconstruction/SMILE2p_SMILE3_Comparison`](3_Reconstruction/SMILE2p_SMILE3_Comparison.ipynb) | SMILE-2+(2019 年の Per02)と SMILE-3(20261116 run03+06)に同じカットをかけ、スペクトル・SPD・ARM・HPR を比べる |
| [`3_Reconstruction/ETCC_PCAEndpoints`](3_Reconstruction/ETCC_PCAEndpoints.ipynb) | 点群の主成分(PCA)の軸の両端を散乱点の候補にし、その周りの PCA(局所 PCA)で向きを決める方法を試して、同じイベントで比べる |
| [`3_Reconstruction/ETCC_GraphEndpoints`](3_Reconstruction/ETCC_GraphEndpoints.ipynb) | 点群の近い点どうしをつないだグラフの道のりから散乱点の候補を求め、局所 PCA と比べる |
| [`3_Reconstruction/ETCC_PCACoincidence`](3_Reconstruction/ETCC_PCACoincidence.ipynb) | ToT 補正なし + PCA で、アノードとカソードのヒットを 3 次元の点に組むときのクロックの幅(同じクロックだけ / ±4 クロック)を、同じイベントで比べる |
| `4_MakeCalibration/` | 較正ファイルを作る(チェーンは作成済みの較正ファイルを読む) |
| ├ [`TPC_DriftVelocity`](4_MakeCalibration/TPC_DriftVelocity.ipynb) | raw ROOT → 飛跡を重ねた図・クロックの分布 → ドリフト速度 |
| ├ [`TPC_GainMap`](4_MakeCalibration/TPC_GainMap.ipynb) | raw ROOT → 1-hit のスペクトル・2 本の線の fit → TPC のゲインマップ |
| ├ [`PSA_Position`](4_MakeCalibration/PSA_Position.ipynb) | バタフライマップの 64 点 → `calib/psa/position_haNN.csv` |
| ├ [`PSA_TempGain`](4_MakeCalibration/PSA_TempGain.ipynb) | 温度ごとの相対ゲイン → `calib/psa/temp_gain_haNN.csv` |
| └ [`PSA_Energy`](4_MakeCalibration/PSA_Energy.ipynb) | ピクセルごとの hg_corr → keV(Cs-137 の 662 keV と Co-60 の 1173・1332 keV)→ `calib/psa/energy_haNN.csv` |

## よく出てくる言葉

| 言葉 | 意味 |
| --- | --- |
| `Ke` | TPC で測った反跳電子のエネルギー [keV] |
| `Eg` | シンチレータ(HA)で測った散乱ガンマ線のエネルギー [keV] |
| `E0` | 入射ガンマ線のエネルギー `Eg + Ke`。Cs-137 の線源なら 662 keV の付近に山ができる |
| `Pe`, `Ve`, `Len` | TPC の飛跡から求めた散乱点、反跳電子の向き、飛跡の長さ |
| `Pg` | 散乱ガンマ線の吸収点(HA のピクセル) |
| α | 散乱ガンマ線と反跳電子のなす角。エネルギーから求めた値(運動学)と、`Pe`・`Ve`・`Pg` から求めた値(幾何)を比べ、差の大きい事象を除く(α のカット) |
| ARM | 散乱角のずれ。線源の向きから求めた散乱角 − エネルギーから求めた散乱角 |
| SPD | 散乱面のずれ。線源の向きから求めた散乱面と、再構成した散乱面の角度 |
| PSF、HPR | 再構成した入射方向の、線源の方向のまわりの広がり。HPR は線源からの角度の中央値(半分の事象が入る角度) |
| fiducial | 飛跡全体が TPC の壁とドリフト領域の端から一定の距離(既定 5 mm)より内側にある事象だけを使うカット |
| dE/dx | 飛跡の長さ `Len` と `Ke` が、TPC の中で止まった電子に期待される帯に入る事象だけを使うカット |
| ToT 補正 | 1 本のストリップに続けて来たヒット(Time over Threshold)を、z の 1 点にまとめる処理 |

## 入力は第 1 段階の raw ROOT

較正・診断・解析のノートブックは、どれも第 1 段階で作った raw ROOT を入力にします([リポジトリの README](../README.md#使い方))。
生データの変換は 1 回だけで、波形の積算・スペクトル・ゲイン・ドリフト速度の計算や再構成では、raw ROOT を読み直します。
TPC だけなら `smile3_tpc_raw`、TPC と PSA は `smile3_etcc_raw` で作ります。流れの例は [`RawROOT_Pipeline.ipynb`](1_DataIO/RawROOT_Pipeline.ipynb) にあります。

## 解析のスクリプト

ノートブックの中で使っているスクリプトは、コマンドラインからも流せます。下の `python3` は、PyROOT・numpy・matplotlib の入った Python のことです(チェーンを流す Python と違うときは、そのパスに置き換える)。

### ETCC のカット比較(`scripts/analysis/compare_etcc_cuts.py`)

再構成の ROOT の `Reconstruct/single_hit` と `TOT_Skewness/tot_skewness` から、カットの段ごと(追加なし、fiducial、dE/dx、両方、両方 + α)のエネルギースペクトル、方向図、線源の位置からの ARM と SPD を描きます。手順と図は [ETCC_CutComparison](3_Reconstruction/ETCC_CutComparison.ipynb)。

```bash
python3 scripts/analysis/compare_etcc_cuts.py 'recon/*.part*.root' \
  --out figures/etcc --src 0 0 -152 --label '20261115 run03' --alpha 0.5 --bins 24
```

- `--src` は線源の位置(検出器の座標 [mm])。方向図・ARM・SPD は E0 = 630〜700 keV(`--emin` / `--emax`)、スペクトルは E0 で絞らない。Eg の追加のカットはしない。
- fiducial は、飛跡全体が外壁・ドリフト領域の両端から `--margin`(既定 5 mm)内側にあること。dE/dx は SMILE-2+ と同じ 2 気圧の帯と飛程の上限 270 mm(`--len-scale` 既定 1.0。SMILE-3 で最適化したものではない)。
- `--projection zenith`(既定、天頂角を半径にする)か `lambert`(Lambert 正積)。正確な式・入力・残った事象の数は出力の `selection_summary.json`。
- `evt_id`・`track_min`・`track_max` の無い古い ROOT は再構成し直す(追加のカットなしの図だけなら `--baseline-only`)。TPC と PSA は同じ座標系と仮定している。

### 電子の向きの決め方の比較(`scripts/analysis/compare_electron_direction.py`)

同じランを 2 通りに再構成した出力(reference と test)から、電子の向きの決め方ごとに、カットの段ごとの方向図・SPD・ARM を比べます。手順と結果は [ETCC_TrackDirection](3_Reconstruction/ETCC_TrackDirection.ipynb)。

```bash
python3 scripts/analysis/compare_electron_direction.py \
  --reference 'recon_ref/run03/*.root' --test 'recon_test/run03/*.root' \
  --reference 'recon_ref/run06/*.root' --test 'recon_test/run06/*.root' \
  --src -380 -1090 -1412 --label '20261116 run03+06' --out figures/direction
```

- reference は今の既定、test は `TPC_TOT_Skewness.tot_correction = false`、`coincidence_window_clock = 0`、`Reconstruct.electron_direction = TPC_ElectronDirectionPCA` で再構成したもの。
- `--reference` と `--test` はランごとに組で渡す。出力は `direction_comparison.png` と `direction_summary.json`。

## 準備

1. EricaNext をビルドしておく(`bash scripts/env/build_ericanext.sh`)。
2. Jupyterでは、PyROOT・numpy・scipyと解析に必要なライブラリを利用できるPythonカーネルを選びます。
   ノートブックはリポジトリの中のどこから開いても、リポジトリの場所を自分で探します。
   `scripts/` のスクリプトは、ノートブックからはこのカーネルの Python(`sys.executable`)で流します。説明の中のコマンド例の `python3 scripts/...` も、同じ PyROOT・numpy の入った Python のことです。
3. 入力と出力: 各ノートブックの冒頭のセル「入力と出力」に絶対パスで書きます。データ量が大きいので、どちらもリポジトリの外(NAS など)に置きます。
   `<書き換え>` が残っているとエラーで止まるので、自分の環境のパスに書き換えてから実行してください。
4. データ(入力の既定値):

   | 使うノートブック | データ | 場所(冒頭のセルで書き換える) |
   | --- | --- | --- |
   | PSA のモジュール、4_MakeCalibration | 2026-11-03 の UVSOR の HA_cal(Cs-137 の `20261103_run01`〜`11`、Co の `run12`) | `DATA = /mnt/d/UVSOR2026_late`。解析用の計算機の D ドライブ |
   | TPC のモジュール(1, 7, 8, 9, 12) | 2026-06-23 の TPC_cal(`run_20260623T072649Z`、23 ボード、約 4 GB) | `RUN_DIR`(`<書き換え>`。ランのディレクトリ `run_20260623T072649Z`) |
   | 10_PSA_Event、11_Reconstruct | 2026-11-02 の ETCC(`20261102_run04`、TPC + PSA) | `DATA = /mnt/nas_eureka/SMILE-3FM_data`。研究室の NAS |

チェーンの出力は冒頭のセルの `CACHE`(既定は `/mnt/nas_eureka/<書き換え>/EricaNext_tutorial`)に置き、ノートブックの間で共有します。
共有するので、全ノートブックで同じ `CACHE` を指定してください。
最初に実行したノートブックがチェーンを流し、以降は再利用します。

チュートリアル専用の関数は使わず、実際に使うときと同じ手順で書いています。
パラメータを変えて流すところは、`--set` を使わず、設定ファイルを写して値を書き換えたもの(`ericanext_config.write_config`)を出力のフォルダに保存してから、そのファイルを `run_chain.py` に渡します。どの値で流したかは、その JSON に残ります。

2026-12-15 にこの形に変えたので、`PSA_Energy` と `TPC_EnergyCalibration` は、前に作った出力があるフォルダで流し直すと「条件が違う」と止まります(結果は同じ)。別の出力先にするか、前の出力を消してから流してください。

- チェーンの実行: `run_script/run_chain.py`(設定ファイル `config/stage1/*.json, config/stage2/*.json` を指定)をノートブックから `subprocess` で実行
- 較正ファイルを作る: `scripts/calib/*.py` を `subprocess` で実行
- 結果の読み込み・計算: ROOT の `RDataFrame` と numpy で各ノートブックに直接記述

TPC の較正のノートブック(TPC_DriftVelocity、TPC_GainMap、TPC_EnergyCalibration)も、第 1 段階の raw ROOT を入力にします。入力のパスと出力先は冒頭のセルに書きます。raw ROOT を作るコマンドの例は、TPC_DriftVelocity と TPC_GainMap にあります。線源、線のエネルギー、fit の範囲は、測定に合わせて書き換えてください。
