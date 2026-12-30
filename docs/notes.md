# 注意しておくこと

使っていて引っかかりやすいこと、前の版から変わったことのまとめです。
開発の経緯と検証の記録は [AGENTS.md](../AGENTS.md) にあります。

- [以前の main(2998ea7)から移る人へ](#以前の-main2998ea7から移る人へ)
- [モジュールの名前を変えた(2026-12-15)](#モジュールの名前を変えた2026-12-15)
- [PSA の ch の番号](#psa-の-ch-の番号)
- [PSA のピクセルの向き(u 軸)の修正(2026-12-30)](#psa-のピクセルの向きu-軸の修正2026-12-30)
- [PSA の LG1 ビット展開の修正(2026-12-30)](#psa-の-lg1-ビット展開の修正2026-12-30)
- [raw ROOT を NAS に直接書かない](#raw-root-を-nas-に直接書かない)
- [較正ファイル](#較正ファイル)
- [前の名前のファイル・なくなったパラメータ](#前の名前のファイルなくなったパラメータ)

## 以前の main(2998ea7)から移る人へ

ビルドの手順と必要なライブラリは以前の main と同じです。`git pull` のあと、同じコマンド(`bash scripts/env/build_ericanext.sh`)でビルドし直してください(`build/` と `install/` を作り直します)。
自分で書いたスクリプトや設定で、次のモジュール・パラメータを使っている場合は書き換えが必要です。

| 以前の main | 今 |
| --- | --- |
| `HA_CenterGravity`, `HA_Calc` | 削除。SMILE-2+ 用は `smile2p/` の `HA_CenterGravity_2p`, `HA_Calc_2p`(`ReadData_2p` など SMILE-2+ 用の一式と、設定例 [`config/smile2p/`](../config/smile2p/) もある)。SMILE-3 の HA は `PSA_ReadData` → `PSA_CalcFADC` → `PSA_CenterGravity` → `PSA_Calibration`([`smile3_reconstruct.json`](../config/stage2/smile3_reconstruct.json) の `chain`) |
| `ReadData` の `save_track_png`, `save_fadc_png`, `save_fadc_a_filter`, `save_fadc_c_filter`, `fadc_a_filter_min/max`, `fadc_c_filter_min/max` | 削除(設定するとエラーで止まる)。飛跡や波形の図は、第 1 段階の raw ROOT を読むスクリプト・ノートブックで描く |
| `TOT_Skewness` の既定 | `plane_hits = true` などのパラメータが増え、既定の再構成が変わった。同じ設定でも電子の向き(`Ve`)は以前と一致しない |
| モジュールの名前 | TPC だけのモジュールの頭に `TPC_` を付けた(次の節) |

ビルドのあとは `python3 scripts/env/check_environment.py --mode all` で環境を確認できます。

## モジュールの名前を変えた(2026-12-15)

| 前の名前 | 今の名前 |
| --- | --- |
| `ReadData` | `TPC_ReadData` |
| `CalcFADC` | `TPC_CalcFADC` |
| `TOT_Skewness` | `TPC_TOT_Skewness` |
| `ElectronDirectionPCA` | `TPC_ElectronDirectionPCA` |

- 前の名前で書いた設定ファイル(`chain`・`parameters`)、`--set`、`Reconstruct.electron_direction` の値は、警告を 1 回出して今の名前に読み替えます。前に作った設定ファイルはそのまま動きます。
- **出力の ROOT ファイルの中のディレクトリ名は変えていません**(`TOT_Skewness/tot_skewness`、`ElectronDirectionPCA/pca`)。前に作った出力も、解析のスクリプトもそのまま読めます。
- SMILE-2+ の `ReadData_2p` などは変えていません。

## PSA の ch の番号

EricaNext の PSA の ch は、2026-11-20 から **ADC 番号**(1, 2, 4, 8, 16, 32 → ch 0〜5)です(読み方は [data_format.md](data_format.md#チャンネル番号))。それより前のファイルや別のツールとは番号が違うので、比べるときは気をつけてください。

- PSA の Python の解析(リポジトリ haru2510/QL の `PSA_analysis/src_onoda/`)の `psa_decode.py` の出力(HDF5)の ch は **5 − ADC 番号**です(DataCount のビットの順)。EricaNext も 2026-11-19 まではこの番号でした。比べるときは ch を 5 − ch に読み替えます。
  - ADC 番号に変えたのは、20261115 run03 のミューオンの飛跡で、飛跡の通った HA のブロックとヒットのあったブロックが、ADC 番号と配置図で 96 %(底面)・91 %(側面)一致し、5 − ADC 番号では配置図と 180° 回った向きになったためです。
- `calib/psa/` の位置・エネルギーの表は付け替え済みです(各ファイルのコメントの行に書いた ch の番号は古い番号のまま)。
- raw ROOT(`PSA_RawTreeWriter/run_info`)の `schema_version` が 2 なら ch = ADC 番号、1(2026-11-19 までに作ったもの)なら ch = 5 − ADC 番号です。`PSA_ReadData` は schema 1 のファイルを読むときに ch を付け替える(警告を 1 行出す)ので、前の raw ROOT はそのまま使えます。
- 処理済みのツリー(`PSA_TreeWriter/psa`)は、同じディレクトリに `ch_numbering`(TNamed)があれば ch = ADC 番号です。無いもの(2026-11-19 までに作ったもの)は ch = 5 − ADC 番号なので、較正ファイルを作るのに使わないでください(`make_psa_*.py` はツリーの `ch` をそのまま使います)。

## PSA のピクセルの向き(u 軸)の修正(2026-12-30)

`calib/psa/geometry.csv`（および `scripts/calib/make_psa_geometry.py`）のブロック内ピクセル番号 `n` の単位ベクトル `u` を、全 18 ボードで反転しました（Issue #12）。

- MPPC 4 基板回路図・実機 FPGA HDL と `PSA_CenterGravity` の重心式 `x = (s0 − s1 − s2 + s3) / sum` を突合した結果、`+x`（`n` が増える向き）は `ch0 → ch1` の逆向き、`+y`（`m` が増える向き）は `ch0 → ch2` の向きであることが全 18 ボードで確定しています（ミューオン飛跡 `20261126_run00` および UVSOR ビームでも確認済み。詳細は [calib/detector_coordinates/README.md](../calib/detector_coordinates/README.md#4-ch-ごとのブロックを決める)）。
- 影響するのは第 2 段階（`PSA_Event` → `Reconstruct`）のみで、**第 1 段階の raw ROOT や `position_ha*.csv`・`energy_ha*.csv` の作り直しは不要**です。

## PSA の LG1 ビット展開の修正(2026-12-30)

`PSA_Board::Decode`（`source/modules/PSA_ReadData/PSA_Board.cxx`）の LG1（`v[5]`）下位 4 ビットの展開を `r4 >> 26` → `r4 >> 28` に修正しました（Issue #13）。

- 実機 FPGA HDL（`Formatter.vhd`）では `r4[31:28]` に LG1 下位 4 ビットが格納されます。修正前は `r4[31:30]` が捨てられ、LG2 の上位 2 ビット（`r4[27:26]`）が LG1 下位 2 ビットに混入していました（`LG1 & 3 == LG2 >> 12`）。
- 現行の第 2 段階ではエネルギー・重心位置ともに HG 主体で計算しており、LG1 は `PSA_CalcFADC` の LG 和ピーク位置（`peak_id`）判定にのみ関与するため、ARM などの再構成結果への実効影響は小さいです。
- 修正前に作成した既存 raw ROOT には `r4[31:30]` が残らないため、LG1 波形まで完全に反映するには第 1 段階（raw ROOT 生成）の再実行が必要です。

## raw ROOT を NAS に直接書かない

NAS に直接書いた大きな raw ROOT に、0 で埋まった穴ができたことがあります(2026-11-17、124 GB のファイルに 1〜2 kB の穴が 3 か所)。ROOT はそこを読めません。

- raw ROOT は、いったんローカルのディスクに書いてから NAS にコピーし、`scripts/check/check_root_holes.py` で穴が無いかを確かめてください(終了コード 0 = 穴なし、1 = あり)。
- `--root-input` で読むとき、読めない行があると、その行を飛ばして続けます(`WARNING: row N ... cannot be read; skipped` を最初の 20 行まで出し、終わりに飛ばした数を出す)。止めたいときは、設定ファイルの `TPC_ReadData`・`PSA_ReadData` のパラメータに `"root_skip_unreadable": false` を書き足します(既定は true)。

## 較正ファイル

- 第 2 段階は、設定ファイルに書いた較正ファイルを読みます。**測定に合った較正ファイルを指定してください。** 較正の値やジオメトリの値は推測で作らず、決まっていないものはファイルを置かずに警告で知らせます。
- 内容と作り方、未確認のことは [PSA の較正](../calib/psa/README.md)、[TPC の較正](../calib/tpc/README.md) にあります。

## 前の名前のファイル・なくなったパラメータ

- TPC の raw ROOT を保存するモジュールの名前は、`RawTreeWriter_sm3` → `TPC_RawTreeWriter` → `RawTreeWriter`(TPC と PSA をまとめた)と変わりました。保存のパス(`TPC_RawTreeWriter/raw` など)は変えていないので、前に作った raw ROOT もそのまま読めます(`scripts/` のスクリプトは古い名前の ROOT も見分けて読む)。
- `TPC_ReadData` から、飛跡・波形の積算、閾値による選別、PNG の保存(`Image_A_C`、`FADC_TH`、`save_track_png`、`save_fadc_png`、`save_fadc_*_filter` など)をなくしました。設定ファイルや `--set` に残っているとエラーで止まるので、取り除いてください。図は第 1 段階の raw ROOT を読むスクリプト・ノートブックで描きます(飛跡の積算は [TPC_DriftVelocity](../tutorials/4_MakeCalibration/TPC_DriftVelocity.ipynb)、イベントごとの飛跡・波形は [TPC_ReadData](../tutorials/1_DataIO/modules/1_TPC_ReadData/TPC_ReadData.ipynb))。
- `RawTreeWriter` の `save_hits`・`save_fadc`・`save_threshold` もなくしました(全ヒット・全波形を必ず保存する)。
