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
| `RawTreeWriter` | チェーンにある TPC・PSA の生情報(全ヒット・全波形・時刻)を保存する | `TPC_RawTreeWriter/raw`, `run_info`、`PSA_RawTreeWriter/raw`, `run_info` |
| `TPC_CalcFADC` | FADC の波形からベースラインを引いて電荷を積分し、`TPC_Calibration` に渡す | なし |
| `TPC_Calibration` | アノード × カソードの同時計数と電荷、ゲインマップから反跳電子のエネルギー `Ke` | `TPC_Calibration/`: `Spectrum` など |
| `TPC_TOT_Skewness` | 飛跡から散乱点 `Pe`、電子の向き `Ve`、飛程 `Len` | `TOT_Skewness/tot_skewness`(TTree) |
| `TPC_ElectronDirectionPCA` | `Pe` の周り(`radius_mm`、既定 10 mm)の飛跡の点の 3 次元の主成分分析で電子の向き `Ve`。`Reconstruct.electron_direction` を `TPC_ElectronDirectionPCA` にしたときだけ使う | `ElectronDirectionPCA/pca`(TTree) |
| `PSA_CalcFADC` | 波形のペデスタルを引いてピークの周りを積分(`hg`, `lg`)。温度センサーの ADC の値を温度 [°C] に直す(`psa_param.csv` の係数) | `PSA_CalcFADC/HG_haNN`, `LG_haNN` |
| `PSA_CenterGravity` | 4 隅の信号の重心 `x_hg`, `y_hg`(`x_lg`, `y_lg`) | `PSA_CenterGravity/Map_haNN_chC` |
| `PSA_Calibration` | 位置の補正(64 点の薄板スプライン)、ピクセル (n, m)、エネルギー | `PSA_Calibration/Corrected_haNN_chC`, `PixelHG_haNN`, `Energy_haNN` |
| `PSA_TreeWriter` | PSA のヒットを 1 ヒット 1 行で書く | `PSA_TreeWriter/psa`(TTree) |
| `PSA_Event` | ピクセルとジオメトリから吸収点 `Pg` [mm]。使えるヒットの数に応じて、イベントに印 `PSA_SingleHit` / `PSA_MultiHit` / `PSA_NoHits` を付ける(ANLNext の evs。後ろのモジュールがこれを見る) | `PSA_Event/NHits`, `SingleHitEnergy` |
| `Reconstruct` | TPC と PSA を合わせたイベント再構成。エネルギーから散乱角と α(散乱ガンマ線と反跳電子のなす角)を出す。飛跡があれば、向きから求めた α と入射ガンマ線の方向も出す(2 つの α の差は事象を選ぶのに使う)。`source_position`(線源の位置)を書けば ARM(散乱角のずれ)と SPD(散乱面のずれ)も | `Reconstruct/single_hit`(TTree、`evt_id` = トリガーカウンタ) |

各パラメータの説明は、設定ファイルの中の `_doc`(単位は `_units`)にあります。
出力のディレクトリ名 `TOT_Skewness/`、`ElectronDirectionPCA/` は、モジュールの名前を変える前(2026-12-14 まで)と同じ名前のままです([notes.md](notes.md))。

### 動作の決まり

| 項目 | 動作・条件 |
| --- | --- |
| 実行順 | 設定ファイルの `chain` の順。TPC + PSA では `TPC_ReadData` → `PSA_ReadData` の順にする |
| イベントの同期 | `PSA_ReadData.sync_tpc: true` で TPC のトリガーカウンタに合わせる |
| TPC のゲインの較正 | `TPC_Calibration.NoCalData: false` でゲインマップを使う |
| 再構成の対象 | PSA が 1 ヒット、かつ TPC のエネルギーが有効なイベント |
| `TPC_TOT_Skewness.plane_hits` | 既定 true。散乱点と電子の向きを、飛跡のどのヒットから決めるか(下) |

### `TPC_TOT_Skewness.plane_hits`

散乱点 `Pe` と電子の向き `Ve` を、飛跡のどのヒットから決めるかを選びます。

- **true(既定。SMILE-2+ までの解析ソフト SMILE_tool_box と同じ)**
  - `Pe` を飛跡のどちらの端にするか(スキューネス): 生のヒット(ストリップ・クロックごと)の分布で決める。ToT の長いストリップほど重く数える
  - 向きの直線 fit: アノードとカソードの面ごとのヒット(x–z、y–z)でする
  - 向きの符号: 生のアノードのヒットの z で決める
- **false(2026-12-01 までの振る舞い)**: どれも 3 次元の点(同じクロックのアノード × カソードの組)で決める。
  同じクロックのストリップの組み合わせでできる偽の点が混じるので、向きが水平に寄る([ETCC_TrackDirection](../tutorials/3_Reconstruction/ETCC_TrackDirection.ipynb))

## raw ROOT の中身(第 1 段階の出力)

`RawTreeWriter` は、TPC の全ヒットと全チャンネルの波形、PSA の全ボードの波形と温度を、選別せずに保存します。閾値や選別は第 2 段階以降でかけます。
TPC と PSA は同じラン・同じイベント順で 1 つのファイルに書き、第 2 段階でイベント ID と連番が合うかを確かめます。

| ツリー | 中身 |
| --- | --- |
| `TPC_RawTreeWriter/raw` | 1 イベント 1 行。`hit_a/c_strip`, `hit_a/c_clock`(ヒット)、`fadc_ch`, `fadc_wave`(波形)、`anode_time`, `cathode_time`(時刻) |
| `TPC_RawTreeWriter/run_info` | ボードの ID と書いたときの設定(時刻の配列とボードの ID の対応) |
| `PSA_RawTreeWriter/raw` | 1 イベント 1 行。`board`(そのイベントのフレームがあるボードの ID、ヒットの無いフレームも含む)、`board_epoch`、`clk` [1 MHz]、`time` [s]、`hit_mask`(ビット ch)、`temp_raw`(ボードごとに 6 値、生の ADC)、`adc`(ボード → ch(6)→ サンプル(50)→ 信号(HG0–3、LG0–3)の順に並べた 2400 値、0–16383) |
| `PSA_RawTreeWriter/run_info` | `board_ids`、`schema_version`(2 = ch が ADC 番号。1 は 2026-11-19 までに作ったもの)、`n_sample = 50`、`n_sig = 8` |

第 2 段階では `TPC_ReadData.root_file`・`PSA_ReadData.root_file` に raw ROOT を指定します(`run_chain.py --root-input` が両方に入れる)。
このときは `data_dir`・`extra_data_dirs` を使いません。`reverse_TPC`・`event_id` は第 1 段階だけのパラメータで、第 2 段階では保存したストリップと ID を使います。

生データから直接流したときと raw ROOT を経由したときで結果が同じかは、`scripts/check/check_raw_replay.py --data-dir <ラン> --extra-data-dir <もう片方の storage のラン>` で確かめられます。

## PSA の raw ファイルの読み方とチャンネル番号

`PSA_ReadData`(`source/modules/PSA_ReadData/PSA_Board.cxx`)は、HA のボードごとの `ha<NN>_<番号>.dat` を次のように読みます。
形式は PSA の Python の解析(リポジトリ haru2510/QL の `PSA_analysis/src_onoda/` の `psa_decode.py`)と同じです。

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
DataCount のビットは逆順(ビット 5 が ch0、ビット 0 が ch5)なので、ch の印はビット (5 − ch) から取ります。

`psa_decode.py` の出力や、2026-11-19 までに作ったファイルとは ch の番号が違います。読み替え方は [notes.md の「PSA の ch の番号」](notes.md#psa-の-ch-の番号)にあります。
