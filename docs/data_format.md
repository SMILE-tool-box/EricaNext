# データの形式

このページは、DAQ が書く生データのファイルと、第 1 段階で作る raw ROOT の中身のまとめです。
モジュールが何をするかは [modules.md](modules.md)、使い方は [README](../README.md) にあります。

## 生データのファイル

1 つのランのファイルは、2 つの storage(DAQ がデータを書く 2 台の計算機。`calltt` = storage_g0、`killua` = storage_g1)のランのディレクトリに分かれて書かれます。

| storage | TPC | PSA(HA のボード) |
| --- | --- | --- |
| `calltt`(storage_g0) | アノード `tpc_enc_a*` | ha06〜ha16 |
| `killua`(storage_g1) | カソード `tpc_enc_c*` | ha00〜ha05 |

`run_chain.py` には、片方を `--data-dir`、もう片方を `--extra-data-dir` で渡します。

どちらのファイルも、1 つのボードの 1 トリガー分が 1 フレームで、フレームが続けて並んでいます。数はビッグエンディアンです。

### TPC: `tpc_enc_a<NN>_<番号>.raw`、`tpc_enc_c<NN>_<番号>.raw`

読み取りは `TPC_ReadData`(`source/modules/TPC_ReadData/TPC_Encoder.cxx`)です。

- ファイルは読み出しボード(エンコーダー)ごとで、`a` がアノード、`c` がカソード、`<NN>` がボードの番号(00〜11)です。
  SMILE-3 の μ-PIC は 4 枚で、μ-PIC ごとにアノード 3 ボード・カソード 3 ボードです。
- 同じボードのファイルは `<番号>` の順に続けて読みます。`_00000.raw` があるボードだけを使います。
- DAQ はラン開始時に全ボードのファイルを作るので、データの来なかったボードは 0 バイトのファイルが残ります。`TPC_ReadData` は警告を出して、そのボードを読み飛ばします。

| 順 | 大きさ | 中身 |
| --- | --- | --- |
| 1 | 4 B | ヘッダ `eb 90 19 64` |
| 2 | 4 B × 3 | `N_trg`(トリガーカウンタ、全ボード共通)、`N_time`(時刻、1 カウント約 100 µs)、`N_gso`(`event_id: false` のときにイベント ID として使う値。下位 29 bit) |
| 3 | 4096 B | FADC 512 サンプル × 4 ch(1 サンプル 8 B、ch ごとに 10 bit)。1 ch は 32 本のストリップの信号の和 |
| 4 | 4 B | 使わない 1 語(読み飛ばす) |
| 5 | 20 B × 記録の数 | ヒットの記録。1 つの記録は 1 クロック分で、クロック(4 B)と、4 ch × 32 本のストリップが鳴ったかのビット(4 B × 4)。最大 1024 個 |
| 6 | 4 B | フッタ `uPIC` |

ヒットの無いボードは、2 の直後にフッタが来る 20 B のフレームになります。
ボードの中のストリップの番号は 32 × ch + bit(0〜127)です。`reverse_TPC: true` にすると、FADC とヒットの ch、ヒットのビットを別の順に並べ替えて読みます(SMILE-3 は false)。

`TPC_ReadData` は、全ボードのトリガーカウンタがそろったところを 1 イベントにし、ストリップに全体の通し番号を付けます。1 ボードが 128 本で、アノードとカソードで別々に数えます。

$$\mathrm{strip} = 128 \times \mathrm{board} + 32 \times \mathrm{ch} + \mathrm{bit}\qquad(0 \sim 1535),\qquad \mathrm{μPIC} = \mathrm{strip} / 384$$

詳しい読み方と図は [TPC_ReadData のノートブック](../tutorials/1_DataIO/modules/1_TPC_ReadData/TPC_ReadData.ipynb) にあります。

### PSA: `ha<NN>_<番号>.dat`

読み取りは `PSA_ReadData`(`source/modules/PSA_ReadData/PSA_Board.cxx`)です。
形式は PSA の Python の解析(リポジトリ haru2510/QL の `PSA_analysis/src_onoda/` の `psa_decode.py`)と同じです。

- ファイルは HA のボードごとで、`<NN>` がボードの番号です(`ha03` など)。同じボードのファイルは `<番号>` の順に続けて読みます。
- 1 つのボードには 6 ch(6 ブロック)の MPPC がつながっています。1 ch の信号は 4 隅に分けられ、それぞれ High Gain(HG)と Low Gain(LG)で読まれます。

| 場所 | 中身 |
| --- | --- |
| `0x00` | ヘッダ `eb 90 19 64` |
| `0x04` | トリガーカウンタ(`trig`、全ボード共通) |
| `0x08` | クロック(1 MHz。`time` = (clock − 先頭の clock) / 10⁶ s) |
| `0x0D`〜`0x0E` | 16 ビットのうちビット 6〜11 が DataCount: どの ch のデータがあるか。**ビット (5 − ch) が ch の印** |
| `0x14`〜`0x1F` | 32 ビット × 3: 温度センサー 6 個の生の値(14 ビットずつ) |
| `0x24` から 16 B ずつ | 波形のブロック（32 ビット語 `r1`〜`r4` の計 128 ビット）。データのある ch 1 つにつき 50 個(サンプル 1〜50)。先頭 16 ビットが **ADC 番号**(6 ビット: 1, 2, 4, 8, 16, 32 のどれか 1 ビット)とサンプル番号、続く 112 ビットに HG0〜3 と LG0〜3 が 14 ビットずつ隙間なく格納される（16383 で飽和）。末尾の `r4` は `[31:28]` が LG1 下位 4 ビット、`[27:14]` が LG2、`[13:0]` が LG3（実機 FPGA HDL `Formatter.vhd` 準拠） |
| 最後 | フッタ `75 50 49 43`(`uPIC`) |

- 長さは 40 + 800 × (データのある ch の数) バイトです。ヒットの無いボードも、ヘッダ・温度・フッタだけの 40 B のフレームを書くことがあります。
- 温度は `PSA_CalcFADC` が °C に直します。k 番目の値(`temp[k]`、k = 0〜5)には、`psa_param.csv` の `TL, TR, ML, MR, BL, BR` の列のうち 5 − k 番目の a, b を使います(`temp[0]` は BR、…、`temp[5]` は TL)。
- 2026-12-30 より前に作成した raw ROOT には LG1 下位 2 ビットのずれが残ります（詳細は [notes.md](notes.md#psa-の-lg1-ビット展開の修正2026-12-30)）。また、`psa_decode.py` 側に同様のずれが残っている場合は LG1 関連の値に差が出ます。

#### チャンネル番号

**チャンネル番号(ch)は ADC 番号から決めます: ADC 番号 1, 2, 4, 8, 16, 32 → ch 0, 1, 2, 3, 4, 5。**
これは HA の配置図(`calib/detector_coordinates/` の説明、`scripts/calib/make_psa_geometry.py` の `HA_LAYOUT`)の ch 0〜5 と同じ番号です。
DataCount のビットは逆順(ビット 5 が ch0、ビット 0 が ch5)なので、ch の印はビット (5 − ch) から取ります。

`psa_decode.py` の出力や、2026-11-19 までに作ったファイルとは ch の番号が違います。読み替え方は [notes.md の「PSA の ch の番号」](notes.md#psa-の-ch-の番号)にあります。

詳しい読み方と図は [PSA_ReadData のノートブック](../tutorials/1_DataIO/modules/2_PSA_ReadData/PSA_ReadData.ipynb) にあります。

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
