# TPC の較正ファイル

TPC の較正ファイルの置き場です。

今ある SMILE-3 の較正ファイル(2026-11-18 に、`config/stage2/smile3_reconstruct.json` が使っていた NAS のファイルをコピーした):

| ファイル | 中身 | 読むモジュール | 元のラン |
| --- | --- | --- | --- |
| `gain_map.dat`(`gain_map.json` に作り方・fit の結果・誤差) | 1 行に `アノード ch  カソード ch  Ka [keV/(ADU × sample)]  Kb [keV]`。ch は FADC のチャンネル(= ストリップ / 32、0〜47)。較正できなかった組は Ka = Kb = 0 | `TPC_Calibration`(`ParameterFile`、`NoCalData: false`) | 20261113 run13〜17(TPC_GainMap.ipynb) |
| `tpc_energy_correction.dat`(`tpc_energy_correction.json` に係数の共分散・fit の結果) | ゲインマップ適用後のイベント全体のエネルギーの二次補正 | `TPC_Calibration`(`energy_correction_file`) | 20261113 run13〜17(TPC_EnergyCalibration.ipynb) |
| `drift_velocity.dat` | `clock_offset <クロック>` と `velocity <mm/クロック>` の 2 行(`#` はコメント)。z = velocity × (クロック − clock_offset) + `z_gem_mm` | `TPC_TOT_Skewness`(`drift_velocity_file`) | 20261115 run03(ETCC。下の注意) |

`qa/` は作ったときの確認の図のコピー(git には入れない)。

`drift_velocity.dat` の注意:
- クロックの分布の天板側の端がなだらか(端の幅 36.7 クロック)で、スクリプトの確認には通っていません。`--force` で書いたものです。仮の値と考えてください。
- 2026-11-20 に、GEM の位置を 10 mm から 5 mm(今の構成)に直して作り直しました。端のクロック(`clock_offset` など)は同じで、`velocity` だけが変わります。

## ドリフト速度の決め方

μ-PIC から GEM 面までは 5 mm(`z_gem_mm`)、天板までは 317 mm です(寸法は [detector_coordinates](../detector_coordinates/README.md#ericanext-の座標系))。
ドリフト速度は、全ヒットのクロックの分布（箱の形）から決めます。GEM 側の端を `clock_offset` とし、天板側の端までのクロック数で 317 − 5 = 312 mm を割ったものを `velocity` にします。

## 作り方

入力はどちらも第 1 段階の raw ROOT(`smile3_tpc_raw` か `smile3_etcc_raw` の出力)です。

- **ゲインマップ**: [TPC_GainMap.ipynb](../../tutorials/4_MakeCalibration/TPC_GainMap.ipynb)
  - 1-hit スペクトルを `scripts/calib/make_tpc_spec1hit.py` で作り、確認した2本の線をガウス＋直線の背景でフィットして係数を決めます。
  - 線源・エネルギー・フィット範囲はノートブックで指定します。較正できなかった組は 0 にし、作り方とフィット結果は別の JSON に保存します。
  - SMILE-3 の電荷は pC ではなく ADU × sample なので、係数の単位（keV/(ADU × sample)）に注意してください。
  - ガス増幅率のマップは、`gain_map.dat` から `scripts/calib/plot_tpc_gas_gain.py` で描けます（G = Q(E) × W / E / e / G_board。電荷の換算・W・G_board は SMILE-2+ の値）。
- **ドリフト速度**: [TPC_DriftVelocity.ipynb](../../tutorials/4_MakeCalibration/TPC_DriftVelocity.ipynb)、または次のコマンド(PyROOT と numpy の入った Python で)

  ```bash
  python3 scripts/calib/make_tpc_drift_velocity.py -o calib/tpc/drift_velocity.dat raw.root   # qa/drift_velocity.png も書く
  ```

  クロックの分布が箱の形でない（天板側の端が見えない）など、確認に通らないときはファイルを書きません（`--force` で書く）。

## TPC 全体のエネルギーの補正

`tpc_energy_correction.dat` は、ゲインマップを使ったあとのイベント全体のエネルギー(`TPC_Calibration` が全部の ch 組を足したもの)を、線源の線のエネルギーに合わせる二次式の補正です。

- **作り方**: [TPC_EnergyCalibration](../../tutorials/4_MakeCalibration/TPC_EnergyCalibration.ipynb)。`smile3_tpc_energy` でイベント全体のエネルギーのスペクトルを作り(1-hit の選別はしない)、3 本の線(Cu の Kα 8.04 keV、Ba-133 の約 30.85 keV の X 線、81.0 keV)の位置から係数を決めます。線のエネルギーの値と fit の結果を確かめるまで、ファイルは書きません。
- **使い方**: `TPC_Calibration.energy_correction_file` にこのファイルを書きます(`NoCalData: false` のときだけ効く)。空なら補正しません。
- 3 本の線の間は二次式、その外側は端の傾きのまま直線で延ばします。補正したエネルギーが負になれば 0 にします。
- ゲインマップで較正できなかった ch 組(Ka = Kb = 0)はエネルギーに寄与しません。そういう組を含むイベントも捨てません。
- 係数の誤差(共分散)は `tpc_energy_correction.json` にあります。
