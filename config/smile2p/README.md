# SMILE-2+用の設定

SMILE-2+(SMILE-3 の前の気球実験の ETCC)のデータを、SMILE-2+ 用のモジュール(名前の終わりが `_2p`、[source/modules/smile2p](../../source/modules/smile2p/))で解析する設定です。
SMILE-3 の第1段階・第2段階の設定は、それぞれ [stage1](../stage1/)・[stage2](../stage2/) にあります。

| 設定 | 用途 |
| --- | --- |
| [smile2p_20190701_Per02.json](smile2p_20190701_Per02.json) | 2019-07-01 の地上較正のラン Per02 の再構成 |
| [smile2p_20190701_Per03.json](smile2p_20190701_Per03.json) | 同じく Per03 の再構成 |
| [smile2p_sim_d10_recon.json](smile2p_sim_d10_recon.json) | シミュレーションで作った raw データの再構成 |
| [tpc_caldata_2017_Ba133.json](tpc_caldata_2017_Ba133.json) | 2017-12 の Ba-133 の TPC 較正データ(TPC のゲインマップ用。ランごとに流す) |

## データの場所

設定ファイルの中の `{data_top}`・`{tpc_caldata}`・`{sim_data}` は、環境変数 `SMILE2P_DATA` のディレクトリの下に置き換わります(無ければ研究室の NAS のディレクトリ。`config/ericanext_config.py` の `DATA_DIR_2P`)。
別の場所にコピーしたデータを使うときは、NAS と同じフォルダの並びのまま置き、`SMILE2P_DATA` にそのディレクトリを書きます。どのファイルを読むかは、各設定ファイルの `_comment` にあります。

## 流し方

Per02・Per03 はラン(`ReadData_2p.data_dir`)が設定ファイルに書いてあるので、`--data-dir` は要りません。コマンドはリポジトリの一番上で実行します。

```bash
python3 run_script/run_chain.py smile2p_20190701_Per02 -o per02_recon.root                 # 再構成
python3 run_script/run_chain.py smile2p_20190701_Per02 -o per02_raw.root --raw --compression 505   # raw ROOT を作る
```

- `smile2p_sim_d10_recon` と `tpc_caldata_2017_Ba133` は、読むランのディレクトリを `--data-dir <ラン>` で渡します。
- SMILE-2+ の設定は、SMILE-3 のような 2 段階(`--root-input`)には対応していません。`--raw` は、読み込みと raw の保存だけのチェーン(`ReadData_2p → RawTreeWriter_2p`)に置き換えて流します。
- 設定名だけで指定できます(`config/` の下を探す)。ファイルのパスで `config/smile2p/<設定名>.json` と書いても同じです。
