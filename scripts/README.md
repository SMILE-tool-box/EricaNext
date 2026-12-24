# scripts: 較正・解析・確認のスクリプト

チェーン(`run_script/run_chain.py`)の外で使うスクリプトです。どれも第 1 段階の raw ROOT か、第 2 段階の出力の ROOT を読みます。
使い方の詳しい説明は、各ファイルの先頭の説明(docstring)と、使っているノートブック([tutorials](../tutorials/README.md))にあります。

コマンドの例の `python3` は、PyROOT・numpy・matplotlib(スクリプトによっては scipy)の入った Python のことです。チェーンを流す Python と違うときは、そのパスに置き換えてください。コマンドはリポジトリの一番上で実行します。

| フォルダ | 中身 |
| --- | --- |
| [`env/`](env/) | ビルドと環境の確認([docs/install.md](../docs/install.md)) |
| [`calib/`](calib/) | 較正ファイル(`calib/psa/`、`calib/tpc/`)を作るスクリプトと、その部品 |
| [`analysis/`](analysis/) | 図や比較を作る解析のスクリプト |
| [`check/`](check/) | 結果が前や別の実装と同じかを確かめるスクリプトとテスト |

## env/

| スクリプト | 何をするか |
| --- | --- |
| `build_ericanext.sh` | EricaNext をビルドして `install/` に入れる |
| `check_environment.py` | ビルド・チェーン・ノートブックに要るものがそろっているかを確かめる |

## calib/

| スクリプト | 何をするか | 使うノートブック |
| --- | --- | --- |
| `make_psa_position.py` | PSA の位置の表 `position_haNN.csv`(バタフライマップの 64 点) | PSA_Position |
| `make_psa_temp_gain.py` | PSA の温度ゲインの表 `temp_gain_haNN.csv` | PSA_TempGain |
| `make_psa_energy.py` | PSA のエネルギーの表 `energy_haNN.csv`(Cs と Co) | PSA_Energy |
| `psa_calib_common.py` | 上の PSA のスクリプトの共通部分(直接は実行しない) | |
| `make_psa_geometry.py` | CAD の STEP から `calib/psa/geometry.csv`([calib/detector_coordinates](../calib/detector_coordinates/README.md#geometrycsv-の作り方)) | PSA_Event |
| `step_reader.py` | STEP ファイルの組み立てを読む(`make_psa_geometry.py` が使う。単独で流すと部品の一覧を出す) | |
| `plot_detector_coordinates.py` | 再構成で使う位置の図(`calib/detector_coordinates/*.png`) | |
| `make_tpc_spec1hit.py` | TPC の 1-hit スペクトル(ゲインマップの材料) | TPC_GainMap、TPC_CalcFADC |
| `plot_tpc_gas_gain.py` | `gain_map.dat` からガス増幅率のマップ | TPC_GainMap |
| `make_tpc_drift_velocity.py` | TPC のドリフト速度 `drift_velocity.dat` | TPC_DriftVelocity |
| `tpc_energy_calibration.py` | TPC 全体のエネルギーの二次補正の計算(ノートブックが読み込む) | TPC_EnergyCalibration |
| `parallel_chain.py` | 1 つのランを行で分けて `run_chain.py` を並列に流す(`run_parallel`。[run_script/README.md](../run_script/README.md#1-つのランを分けて流す)) | PSA_Energy |

## analysis/

| スクリプト | 何をするか | 使うノートブック |
| --- | --- | --- |
| `tpc_raw_io.py` | TPC の raw ROOT のツリーの場所(新旧の名前)を見分ける(ほかのスクリプトが読み込む) | TPC のノートブック |
| `make_tpc_fadc_hist.py` | TPC の FADC の波形を全ボード・全 ch で重ねた 2 次元ヒストグラム | TPC_FADC_Accumulation |
| `plot_tpc_long_tracks.py` | raw ROOT から長い TPC の飛跡を選んで描く(μPIC ごとのローカルな座標) | |
| `compare_drift_edge.py` | SMILE-2+ と SMILE-3 の、ドリフトケージの壁の近くの飛跡の分布の比較 | TPC_DriftVelocity |
| `plot_etcc_event.py` | 1 イベントの事象表示(飛跡の点、`Pe`・`Ve`、HA のヒット) | ETCC_CutComparison |
| `plot_muon_tracks.py` | 突き抜けた直線の飛跡(ミューオン)と HA のヒット | ETCC_MuonTracks |
| `muon_track_thickness.py` | ミューオンの飛跡の点群の z と水平の厚さ(ToT 補正あり・なし) | ETCC_MuonTracks |
| `etcc_energy_scale.py` | ETCC の線源のランのエネルギーのスケール(HA の温度、Eg と Ke、E0 のピーク) | ETCC_EnergyScale |
| `compare_etcc_cuts.py` | カットの段ごとのスペクトル・方向図・ARM・SPD(下) | ETCC_CutComparison |
| `arm_angle_map.py` | 測定した散乱角と期待する散乱角の 2 次元の分布 | ETCC_CutComparison |
| `source_centred_map.py` | 線源を中心にした方向図(2 次元の PSF) | |
| `compare_electron_direction.py` | 電子の向きの決め方の比較(下) | ETCC_TrackDirection |
| `compare_ve_truth.py` | `Ve` と、線源と運動学から求めた真の電子の向きの比較 | ETCC_TrackDirection |
| `plot_pca_track_examples.py` | PCA で使った点と向きの例の図 | ETCC_TrackDirection、TPC_ElectronDirectionPCA |
| `try_pca_endpoints.py` | PCA の軸の両端を散乱点の候補にする試み | ETCC_PCAEndpoints |
| `weighted_local_pca.py`、`scan_pca_radius.py` | 散乱点を固定して、PCA の半径と距離の重みを変える調べ | |
| `graph_track_endpoints.py`、`compare_endpoint_trials.py` | 点群のグラフから端を探す試みと、端の試みどうしの比較 | ETCC_GraphEndpoints |
| `try_pca_coincidence.py`、`replay_pca_coincidence.py` | 3 次元の点に組むときのクロックの幅を変えた比較 | ETCC_PCACoincidence |
| `compare_smile2p_smile3.py`、`fit_smile_comparison_arm.py`、`decompose_smile_psf.py` | SMILE-2+ と SMILE-3 の比較、ARM のピークの fit、PSF の誤差の内訳 | SMILE2p_SMILE3_Comparison |

## check/

| スクリプト | 何をするか |
| --- | --- |
| `compare_psa_python.py` | EricaNext の PSA のツリーと、PSA の Python の解析(`psa_decode.py` + `pixel_id.py`)をヒットごとに比べる |
| `check_raw_replay.py` | 生データから直接流した結果と、raw ROOT を経由した結果が同じかを確かめる |
| `check_root_holes.py` | ROOT ファイルの 0 で埋まった穴と、それで読めなくなる行を探す([docs/notes.md](../docs/notes.md#raw-root-を-nas-に直接書かない)) |
| `test_*.py` | TPC の raw の読み込み、1-hit の選別、ゲインマップの誤差、エネルギーの補正の計算のテスト |

## 使い方の例

### ETCC のカット比較(`scripts/analysis/compare_etcc_cuts.py`)

再構成の ROOT の `Reconstruct/single_hit` と `TOT_Skewness/tot_skewness` から、カットの段ごと(追加なし、fiducial、dE/dx、両方、両方 + α)のエネルギースペクトル、方向図、線源の位置からの ARM と SPD を描きます。手順と図は [ETCC_CutComparison](../tutorials/3_Reconstruction/ETCC_CutComparison.ipynb)。

```bash
python3 scripts/analysis/compare_etcc_cuts.py 'recon/*.part*.root' \
  --out figures/etcc --src 0 0 -152 --label '20261115 run03' --alpha 0.5 --bins 24
```

- `--src` は線源の位置(検出器の座標 [mm])。方向図・ARM・SPD は E0 = 630〜700 keV(`--emin` / `--emax`)、スペクトルは E0 で絞らない。Eg の追加のカットはしない。
- fiducial は、飛跡全体が外壁・ドリフト領域の両端から `--margin`(既定 5 mm)内側にあること。dE/dx は SMILE-2+ と同じ 2 気圧の帯と飛程の上限 270 mm(`--len-scale` 既定 1.0。SMILE-3 で最適化したものではない)。
- `--projection zenith`(既定、天頂角を半径にする)か `lambert`(Lambert 正積)。正確な式・入力・残った事象の数は出力の `selection_summary.json`。
- `evt_id`・`track_min`・`track_max` の無い古い ROOT は再構成し直す(追加のカットなしの図だけなら `--baseline-only`)。TPC と PSA は同じ座標系と仮定している。

### 電子の向きの決め方の比較(`scripts/analysis/compare_electron_direction.py`)

同じランを 2 通りに再構成した出力(reference と test)から、電子の向きの決め方ごとに、カットの段ごとの方向図・SPD・ARM を比べます。手順と結果は [ETCC_TrackDirection](../tutorials/3_Reconstruction/ETCC_TrackDirection.ipynb)。

```bash
python3 scripts/analysis/compare_electron_direction.py \
  --reference 'recon_ref/run03/*.root' --test 'recon_test/run03/*.root' \
  --reference 'recon_ref/run06/*.root' --test 'recon_test/run06/*.root' \
  --src -380 -1090 -1412 --label '20261116 run03+06' --out figures/direction
```

- reference は今の既定、test は `TPC_TOT_Skewness.tot_correction = false`、`coincidence_window_clock = 0`、`Reconstruct.electron_direction = TPC_ElectronDirectionPCA` で再構成したもの。
- `--reference` と `--test` はランごとに組で渡す。出力は `direction_comparison.png` と `direction_summary.json`。
