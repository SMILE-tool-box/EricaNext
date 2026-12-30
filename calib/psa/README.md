# PSA の較正ファイル

PSA（シンチレータの HA）の較正ファイルの置き場です。較正のランから `scripts/calib/` のスクリプトで作ったファイルをここに置き、解析チェーンはそれを読むだけにします。

`NN` は HA の番号（00〜16）です。どのファイルも `#` で始まる行はコメントで、作ったスクリプトが入力ファイルと条件を書いています。

## ファイル

| ファイル | 中身 | 読むモジュール（設定） | 作り方 |
| --- | --- | --- | --- |
| `psa_param.csv` | HA ごとのボードのシリアル番号、IP、HV、DAC と、温度センサー 6 個（TL, TR, ML, MR, BL, BR）の較正係数（`_A`, `_B`）。`CAL_NOTE` 列は仮の値の印 | `PSA_CalcFADC`（`psa_param_file`） | PSA の Python の解析(リポジトリ haru2510/QL)の `PSA_analysis/param/psa_param_20261029.csv` のコピー |
| `position_haNN.csv` | ピクセルの位置。列は `ch,No,x,y,z,n,m`。ch（0〜5）ごとに 8 × 8 = 64 点で、バタフライマップ上の (x, y) とピクセルの番号 (n, m) の対応 | `PSA_Calibration`（`position_dir`） | `make_psa_position.py`、[PSA_Position.ipynb](../../tutorials/4_MakeCalibration/PSA_Position.ipynb) |
| `temp_gain_haNN.csv` | 温度によるゲインの変化。列は `ch,temp,gain,photopeak,hits`。1 °C ごとの相対ゲイン（基準の温度で 1） | `PSA_Calibration`（`temp_gain_dir`） | `make_psa_temp_gain.py`、[PSA_TempGain.ipynb](../../tutorials/4_MakeCalibration/PSA_TempGain.ipynb) |
| `energy_haNN.csv` | ピクセルごとのエネルギーの係数。列は `ch,n,m,p0,p1,src,…`。エネルギー = `p0` + `p1` × 温度補正後の波高。`src` は係数の求め方 | `PSA_Calibration`（`energy_dir`） | `make_psa_energy.py`、[PSA_Energy.ipynb](../../tutorials/4_MakeCalibration/PSA_Energy.ipynb) |
| `geometry.csv` | シンチレータのブロックの位置と向き。列は `board,ch,x0,y0,z0,ux,uy,uz,vx,vy,vz,pitch`。座標は EricaNext の座標（[detector_coordinates](../detector_coordinates/README.md)） | `PSA_Event`（`geometry_file`） | `make_psa_geometry.py`（CAD の STEP から） |
| `geometry_template.csv` | `geometry.csv` の書式の見本（列の意味の説明だけ） | 使わない | — |
| `qa/` | 作るときに出る確認の図（`position_haNN.png`, `temp_gain_haNN.png`, `energy_haNN.png`）。使う前に必ず見る | 使わない | 各スクリプトが書く |

## 作る順番

1. 位置（`position_haNN.csv`）と、使うなら温度ゲイン（`temp_gain_haNN.csv`）を作る
2. その2つを置いた状態で線源のランを流し直す
3. エネルギー（`energy_haNN.csv`）を作る（温度補正後の波高とピクセルを使うため）

`geometry.csv` は CAD から作るので、ほかのファイルとは関係なく作れます。

## ファイルが無いボード

- `position_haNN.csv` が無いボードは、ピクセルを求めません。
- `temp_gain_haNN.csv` が無いボードは、温度の補正をしません。
- `energy_haNN.csv` が無いボードは、エネルギーが -1 になり、`PSA_Event` はそのヒットを使いません。

## 今あるファイルと注意

- 位置・エネルギーの表は、20261115 の HA_cal から作った 12 ボード(ha01〜07、09、10、12、13、15)のものです(2026-11-18 に、`smile3_reconstruct.json` が使っていた NAS のファイルをコピーした)。ha00 と ha16 の表はありません。
- **位置**: Co の run07 から `--method grid` で作りました(トリガーの時刻のヒット(peak_id 26〜29)、3 万 ≤ hg ≤ 50 万、飽和なし)。全ボードの全 ch があり、補正後に 8 × 8 に入るヒットの割合は 94.5〜97.6 % です。
- **エネルギー**: Cs-137 の 662 keV(run04〜06)と Co-60 の 1173・1332 keV(run07)の 3 点で、ピクセルごとに作りました。4608 ピクセルのうち 4230 は 3 点(`src` = `pixel`)、378 は Co が使えず ch の和とピクセルの Cs から決めたもの(`src` = `cs+ch`)です。
  - ha01 の ch0・ch2、ha09 の ch4、ha13 の ch5 は、ch の和の Co のピークが確認に通らなかったので、Cs の 1 点だけです(`p0 = 0`)。1 MeV 付近では低めに出ます。
- **温度**: エネルギーは温度ゲインの表を使わずに作った(`hg_corr = hg`)ので、温度ゲインの表 `temp_gain_haNN.csv` は置いていません(設定ファイルの `temp_gain_dir` も空)。Co の run07 は Cs のランより 1〜2 °C 低く、この差も係数に入っています。較正のランと温度の違う測定では、エネルギーがずれます。
- `psa_param.csv` の ha09、ha10、ha12、ha13、ha15 の温度センサーの較正は、別のボードの値を写した仮のものです(`CAL_NOTE` 列)。
- ファイルのコメントの行(`#`)に書いた ch の番号は、2026-11-19 までの古い番号(5 − ADC 番号)です。表の中の ch は今の番号(ADC 番号)に付け替えてあります([docs/notes.md の「PSA の ch の番号」](../../docs/notes.md#psa-の-ch-の番号))。
- 前の UVSOR(20261103)の表と温度ゲインの表は、git の履歴(コミット `91afdbd` など)にあります。

## 設定との対応

第2段階の `config/stage2/smile3_psa.json`・`smile3_reconstruct.json` で、
`PSA_CalcFADC.psa_param_file`、`PSA_Calibration.position_dir`・`temp_gain_dir`・`energy_dir`、
`PSA_Event.geometry_file` に較正ファイルの場所を指定します。

作り方の手順は [較正ファイルを作るノートブック](../../tutorials/4_MakeCalibration/README.md) にあります。
生データを `smile3_psa_raw` で一度 raw ROOT にしておけば、較正ファイルを変えたあとは `smile3_psa --root-input` で第 2 段階だけを流し直せます。
`psa_param.csv` が無いボードは、温度センサー係数の既定値（a = 3.9258、b = 1230.30）を使います。

## geometry.csv

1 行に 1 ブロック(HA のボード `board` と ch 0〜5)で、単位は mm です。座標は EricaNext の座標([detector_coordinates](../detector_coordinates/README.md#ericanext-の座標系)。原点は μ-PIC の中央、X は西 → 東、Y は北 → 南、Z は下向き)です。

```
board,ch,x0,y0,z0,ux,uy,uz,vx,vy,vz,pitch
```

| 列 | 中身 |
| --- | --- |
| `x0, y0, z0` | 8 × 8 のブロックの中心(深さの向きは結晶の厚さの真ん中) |
| `ux, uy, uz` | ピクセル番号 n(1〜8)が増える向きの単位ベクトル |
| `vx, vy, vz` | m が増える向きの単位ベクトル |
| `pitch` | ピクセルの間隔 |

ピクセル (n, m) の吸収点は `(x0, y0, z0) + pitch × ((n − 4.5) u + (m − 4.5) v)` です。`#` で始まる行はコメントです。
n, m の向きは MPPC 4 基板の配線と `PSA_CenterGravity` の重心式 `x_hg`, `y_hg` の符号で決まり、`u`（n が増える向き）は `ch0 → ch1` の逆向き、`v`（m が増える向き）は `ch0 → ch2` の向きです（回路図・HDL とミューオン飛跡で確認済み）。

作り方(CAD の STEP と配置図から `scripts/calib/make_psa_geometry.py` で作る)と確認状況の詳細は、[detector_coordinates の「geometry.csv の作り方」](../detector_coordinates/README.md#geometrycsv-の作り方) にあります。
