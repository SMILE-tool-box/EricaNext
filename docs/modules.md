# モジュール

EricaNext の解析は、ANLNext のモジュールを設定ファイル(`config/stage1/*.json`、`config/stage2/*.json`)の `chain` の順につないで流します。
このページは、各モジュールが何をして何を出すかのまとめです。使い方は [README](../README.md)、注意しておくことは [notes.md](notes.md) にあります。

## 名前の付け方

TPC だけのモジュールは頭に `TPC_`、PSA(シンチレータ)だけのモジュールは `PSA_` を付けます。両方を使うもの(`RawTreeWriter`、`Reconstruct`)と `SaveFile` は付けません。
SMILE-2+ 用のモジュールは、終わりに `_2p` を付けて `source/modules/smile2p/` に置いています。

## 設定ごとのチェーン

### 第 1 段階: 生データ → raw ROOT(`config/stage1/`)

![第1段階のモジュールのつながり](figures/stage1_flow.png)

| 設定 | つなぐモジュール |
| --- | --- |
| [`smile3_etcc_raw`](../config/stage1/smile3_etcc_raw.json) | `TPC_ReadData → PSA_ReadData → RawTreeWriter`(TPC + PSA) |
| [`smile3_tpc_raw`](../config/stage1/smile3_tpc_raw.json) | `TPC_ReadData → RawTreeWriter`(TPC だけ) |
| [`smile3_psa_raw`](../config/stage1/smile3_psa_raw.json) | `PSA_ReadData → RawTreeWriter`(PSA だけ) |

### 第 2 段階: raw ROOT → 積分・較正・再構成(`config/stage2/`)

![第2段階のモジュールのつながり](figures/stage2_flow.png)

矢印はデータの受け渡しです。各モジュールの箱の灰色の字は読む較正ファイル、緑の字は書く出力のツリーです。
図には既定で使う流れだけを描いています(`Reconstruct.electron_direction` で選ぶ `TPC_ElectronDirectionPCA` は省略)。

| 設定 | つなぐモジュール |
| --- | --- |
| [`smile3_reconstruct`](../config/stage2/smile3_reconstruct.json) | `TPC_ReadData → PSA_ReadData → PSA_CalcFADC → PSA_CenterGravity → PSA_Calibration → PSA_TreeWriter → TPC_CalcFADC → TPC_Calibration → PSA_Event → TPC_TOT_Skewness → TPC_ElectronDirectionPCA → Reconstruct`(TPC + PSA) |
| [`smile3_tpc_only`](../config/stage2/smile3_tpc_only.json) | `TPC_ReadData → TPC_CalcFADC → TPC_Calibration → TPC_TOT_Skewness`(TPC だけ) |
| [`smile3_tpc_energy`](../config/stage2/smile3_tpc_energy.json) | `TPC_ReadData → TPC_CalcFADC → TPC_Calibration`(全イベントの TPC のエネルギースペクトル) |
| [`smile3_psa`](../config/stage2/smile3_psa.json) | `PSA_ReadData → PSA_CalcFADC → PSA_CenterGravity → PSA_Calibration → PSA_TreeWriter`(PSA だけ) |

図の元は [`figures/*.dot`](figures/)(Graphviz)です。直したら、リポジトリの一番上で次を実行して PNG を作り直します。

```bash
for f in config_flow stage1_flow stage2_flow; do dot -Tpng -Gdpi=150 docs/figures/$f.dot -o docs/figures/$f.png; done
```

## モジュールの一覧

| モジュール | すること | 主な出力(出力の ROOT ファイルの中) |
| --- | --- | --- |
| `SaveFile` | 出力の ROOT ファイルを開く(`run_chain.py` が先頭に必ずつなぐ) | |
| `TPC_ReadData` | 第 1 段階では TPC の生データを読み、ボード同士をトリガーカウンタでそろえる。第 2 段階では raw ROOT から読み戻す | (波形・ヒットは `RawTreeWriter` が保存する) |
| `PSA_ReadData` | PSA の生データ `ha<NN>_<番号>.dat` を全ボード読み、トリガーカウンタでそろえる(`TPC_ReadData` があればそれに合わせる)。第 2 段階では raw ROOT から読み戻す | `PSA_ReadData/HitPattern` |
| `RawTreeWriter` | チェーンにある TPC・PSA の生データ(全ヒット・全波形・時刻)を raw ROOT に保存する | `TPC_RawTreeWriter/raw`, `run_info`、`PSA_RawTreeWriter/raw`, `run_info` |
| `TPC_CalcFADC` | FADC の波形からベースラインを引いて電荷を積分し、`TPC_Calibration` に渡す | なし |
| `TPC_Calibration` | アノード × カソードの同時計数と電荷、ゲインマップから反跳電子のエネルギー `Ke` | `TPC_Calibration/`: `Spectrum` など |
| `TPC_TOT_Skewness` | 飛跡から散乱点 `Pe`、電子の向き `Ve`、飛程 `Len` | `TOT_Skewness/tot_skewness`(TTree) |
| `TPC_ElectronDirectionPCA` | `Pe` の周り(`radius_mm`、既定 10 mm)の飛跡の点の 3 次元の主成分分析で電子の向き `Ve`。`Reconstruct.electron_direction` を `TPC_ElectronDirectionPCA` にしたときだけ使う | `ElectronDirectionPCA/pca`(TTree) |
| `PSA_CalcFADC` | 波形のペデスタルを引いてピークの周りを積分(`hg`, `lg`)。温度センサーの ADC の値を温度 [°C] に直す(`psa_param.csv` の係数) | `PSA_CalcFADC/HG_haNN`, `LG_haNN` |
| `PSA_CenterGravity` | 4 隅の信号の重心 `x_hg`, `y_hg`(`x_lg`, `y_lg`) | `PSA_CenterGravity/Map_haNN_chC` |
| `PSA_Calibration` | 位置の補正(64 点の薄板スプライン)、ピクセル (n, m)、エネルギー | `PSA_Calibration/Corrected_haNN_chC`, `PixelHG_haNN`, `Energy_haNN` |
| `PSA_TreeWriter` | PSA のヒットを 1 ヒット 1 行で書く | `PSA_TreeWriter/psa`(TTree) |
| `PSA_Event` | ピクセルとジオメトリから吸収点 `Pg` [mm]。使えるヒットの数に応じて、イベントに印 `PSA_SingleHit` / `PSA_MultiHit` / `PSA_NoHits` を付ける(evs: ANLNext のイベントごとの印。後ろのモジュールがこれを見る) | `PSA_Event/NHits`, `SingleHitEnergy` |
| `Reconstruct` | TPC と PSA を合わせたイベント再構成。エネルギーから散乱角と α(散乱ガンマ線と反跳電子のなす角)を出す。飛跡があれば、向きから求めた α と入射ガンマ線の方向も出す(2 つの α の差は事象を選ぶのに使う)。`source_position`(線源の位置)を書けば ARM(散乱角のずれ)と SPD(散乱面のずれ)も | `Reconstruct/single_hit`(TTree、`evt_id` = トリガーカウンタ) |

各パラメータの説明は、設定ファイルの中の `_doc`(単位は `_units`)にあります。
出力のディレクトリ名 `TOT_Skewness/`、`ElectronDirectionPCA/` は、モジュールの名前を変える前(2026-12-14 まで)と同じ名前のままです([notes.md](notes.md))。

### 動作の決まり

| 項目 | 動作・条件 |
| --- | --- |
| 実行順 | 設定ファイルの `chain` の順。TPC + PSA では `TPC_ReadData` → `PSA_ReadData` の順にする(`PSA_ReadData` は、`TPC_ReadData` がそのイベントで読んだトリガーカウンタ・行に合わせるため。逆の順だと `PSA_ReadData` が初期化で止まる) |
| イベントの同期 | `PSA_ReadData.sync_tpc: true` で TPC のイベントに合わせる(生データはトリガーカウンタ、raw ROOT は行) |
| TPC のゲインの較正 | `TPC_Calibration.NoCalData: false` でゲインマップを使う |
| 再構成の対象 | PSA が 1 ヒット、かつ TPC のエネルギーが有効なイベント |
| `TPC_TOT_Skewness.plane_hits` | 既定 true。散乱点と電子の向きを、飛跡のどのヒットから決めるか(下) |

### `TPC_TOT_Skewness.plane_hits`

散乱点 `Pe` と電子の向き `Ve` を、飛跡のどのヒットから決めるかを選びます。

- **true(既定。SMILE-2+ までの解析ソフト SMILE_tool_box と同じ)**
  - `Pe` を飛跡のどちらの端にするか(スキューネス): 生のヒット(ストリップ・クロックごと)の分布で決める。ToT(Time over Threshold: 1 本のストリップが続けて鳴ったクロックの数)の長いストリップほど重く数える
  - 向きの直線 fit: アノードとカソードの面ごとのヒット(x–z、y–z)でする
  - 向きの符号: 生のアノードのヒットの z で決める
- **false(2026-12-01 までの振る舞い)**: どれも 3 次元の点(同じクロックのアノード × カソードの組)で決める。
  同じクロックのストリップの組み合わせでできる偽の点が混じるので、向きが水平に寄る([ETCC_TrackDirection](../tutorials/3_Reconstruction/ETCC_TrackDirection.ipynb))

## ファイルの形式

生データのファイル(TPC の `tpc_enc_*.raw`、PSA の `ha<NN>_*.dat`)の読み方と PSA の ch の番号、raw ROOT(第 1 段階の出力)の中身は [data_format.md](data_format.md) にあります。
