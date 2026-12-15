# 設定ファイルの書き方

ここには `run_script/run_chain.py` が読む設定ファイルを置いています。第1段階は `stage1/`、第2段階は `stage2/` に分けています。設定名はフォルダを省略して指定できます。
このページでは設定ファイルの書き方だけを説明します。使い方は [リポジトリの README](../README.md)、引数は [`run_script/README.md`](../run_script/README.md)、モジュールは [`docs/modules.md`](../docs/modules.md) にあります。

![設定ファイルからチェーンを組む](../docs/figures/config_flow.png)

モジュールの順番とパラメータはすべて設定ファイルに書き、スクリプトには書きません。新しい解析の組み方を作るときは、ここに設定ファイルを足します。

## 第1段階：生データの保存（stage1/）

| ファイル | チェーン |
| --- | --- |
| [`smile3_etcc_raw.json`](stage1/smile3_etcc_raw.json) | `TPC_ReadData → PSA_ReadData → RawTreeWriter` |
| [`smile3_tpc_raw.json`](stage1/smile3_tpc_raw.json) | `TPC_ReadData → RawTreeWriter` |
| [`smile3_psa_raw.json`](stage1/smile3_psa_raw.json) | `PSA_ReadData → RawTreeWriter` |

## 第2段階：ROOTから解析（stage2/）

`--root-input` で第1段階のROOTを指定します。

| ファイル | チェーン |
| --- | --- |
| [`smile3_reconstruct.json`](stage2/smile3_reconstruct.json) | `TPC_ReadData → PSA_ReadData → PSA_CalcFADC → PSA_CenterGravity → PSA_Calibration → PSA_TreeWriter → TPC_CalcFADC → TPC_Calibration → PSA_Event → TPC_TOT_Skewness → TPC_ElectronDirectionPCA → Reconstruct` |
| [`smile3_tpc_energy.json`](stage2/smile3_tpc_energy.json) | `TPC_ReadData → TPC_CalcFADC → TPC_Calibration`（全イベントのエネルギースペクトル。ゲインマップを指定） |
| [`smile3_tpc_only.json`](stage2/smile3_tpc_only.json) | `TPC_ReadData → TPC_CalcFADC → TPC_Calibration → TPC_TOT_Skewness` |
| [`smile3_psa.json`](stage2/smile3_psa.json) | `PSA_ReadData → PSA_CalcFADC → PSA_CenterGravity → PSA_Calibration → PSA_TreeWriter` |

スクリプトには、名前(拡張子なし)かファイルのパスを渡します。

## 共通の決まり

- 書式は JSON です。数は単位を付けずに書くので、単位は下の `_units` で確かめてください。
- **`_` で始まるキーはコメント** で、読み込むときに捨てます(モジュールには渡りません)。`_comment`、`_note` など自由に使えます。
- 各モジュールのパラメータには、次の 2 つを付けます。**パラメータを足したときは、この 2 つにも書いてください。**

  | キー | 中身 |
  | --- | --- |
  | `_doc` | `{パラメータ名: 説明}`。全パラメータに書く |
  | `_units` | `{パラメータ名: 単位}`。単位のあるパラメータに書く(例 `"threshold": "ADU (above the baseline)"`) |

- 文字列の中の次の置き換え文字は、読み込むときに実際のディレクトリに置き換わります(`ericanext_config.py`)。
  置き換え文字を使わずに絶対パスを書いても構いません。

  | 置き換え文字 | 置き換わるもの |
  | --- | --- |
  | `{data_root}` | 生データの一番上(`storage_g0/` などがある所): 環境変数 `SMILE3_DATA`、無ければリポジトリの `mount_data/` |
  | `{repo}` | このリポジトリの一番上 |

  今の SMILE-3 の設定ファイルは `{data_root}` を使っていません(ランは `run_chain.py` の `--data-dir` で渡す)。
  SMILE-2+ の設定([`smile2p/`](smile2p/README.md))は、`{data_top}`・`{tpc_caldata}`・`{sim_data}`(環境変数 `SMILE2P_DATA` のディレクトリの下)を使います。

- 実際に使われる値(置き換え後、コメントを除いたもの)は、次で確かめられます。

  ```bash
  cd config
  python3 -c "import ericanext_config as ec, json; print(json.dumps(ec.load('smile3_tpc_only'), indent=1))"
  ```

## 第1段階の設定例

```json
{
  "_comment": [
    "第1段階: TPC生データを全情報保存する設定例"
  ],
  "chain": [
    "TPC_ReadData",
    "RawTreeWriter"
  ],
  "parameters": {
    "TPC_ReadData": {
      "data_dir": "",
      "extra_data_dirs": [],
      "TPC_Only": true,
      "event_id": true,
      "_doc": {
        "data_dir": "同じrunの入力rawフォルダ。空にしておき、run_chain.py の --data-dir で指定する",
        "extra_data_dirs": "同じrunの追加rawフォルダ(run_chain.py の --extra-data-dir でも足せる)",
        "TPC_Only": "true: TPCの生データを読む",
        "event_id": "true: トリガーカウンタでボード間のイベントをそろえる"
      }
    }
  }
}
```

| キー | 中身 |
| --- | --- |
| `chain` | つなぐモジュールの順番。`SaveFile` は `run_chain.py` が先頭に必ずつなぐので書かない |
| `parameters` | `{モジュール名: {パラメータ名: 値}}`。書かなかったパラメータはモジュールの既定値になる |

- 値の型はモジュールのパラメータの型に合わせます。小数のパラメータは `30.0` のように書きます(`30` だと整数になり、型が合わずに止まる)。
- パラメータの名前は、各モジュールの `mod_define()` の `define_parameter("名前", ...)` です。
- 実行すると、ANLNext が全モジュールのパラメータの値(既定値を含む)を表示するので、何が使われたかはそこでも確かめられます。

較正ファイルの内容・作成方法は [PSA較正](../calib/psa/README.md) と [TPC較正](../calib/tpc/README.md) を参照してください。

## Python から設定ファイルを写して書き換える

ノートブックやスクリプトでは、`ericanext_config.write_config(元の設定, 変える値, 保存先)` で、設定ファイルを写して一部の値を書き換えたものを保存できます。
保存した JSON を `run_chain.py` に渡します。変えた値は `_comment` に書かれるので、出力と一緒に置けば、どの値で流したかが残ります。

```python
import sys; sys.path.insert(0, "<リポジトリ>/config")
import ericanext_config as ec
cfg = ec.write_config("smile3_reconstruct",
                      {"TPC_TOT_Skewness": {"flag_save_cloud": True},          # "parameters" と同じ入れ子
                       "Reconstruct": {"source_position": [0.0, 0.0, -152.0]}},
                      "<出力のフォルダ>/smile3_reconstruct_cloud.json")
# python3 run_script/run_chain.py <cfg> --root-input <raw ROOT> -o <出力>
```

- 小数のパラメータは `30.0` のように書きます。チェーンに無いモジュールの値を書くとエラーで止まります。
- `{repo}` などの置き換え文字は、写したファイルにもそのまま残ります(読み込むときに置き換わる)。

## 第 2 段階の入力

第 2 段階の設定では、`TPC_ReadData.root_file`・`PSA_ReadData.root_file` に第 1 段階の raw ROOT を指定します(ふつうは `run_chain.py --root-input` で渡すので、設定ファイルでは空のまま)。
raw ROOT の中身は [`docs/data_format.md`](../docs/data_format.md#raw-root-の中身第-1-段階の出力) にあります。
