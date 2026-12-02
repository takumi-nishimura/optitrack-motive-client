# DoraでRigid Bodyを表示する

Motiveから受信した剛体の位置を，`dora-rerun` で時系列表示する．[ライブラリの導入ガイド](../../README.md#natnet-sdkを登録する)に従い，リポジトリのルートでNatNet SDKを登録する．[Dora CLI 0.5.0](https://github.com/dora-rs/dora/releases/tag/v0.5.0)も用意する．

`dataflow.yml` にMotiveと受信PCのIPv4アドレス，対象のRigid Body IDを設定する．展開済みSDKを直接使う場合は，`MOTIVE_SDK_PATH` にその絶対パスを指定できる．Unicastが既定で，Multicastを使う場合はMotiveと `MOTIVE_TRANSPORT` をそろえる．リポジトリのルートで起動する．

```sh
uv run --locked --group dora dora run examples/dora/dataflow.yml
```

`position_series` に `x, y, z` を出力し，剛体が不在または追跡無効のときは欠測とする．`rigid_body` には姿勢，Motive時刻，フレーム番号，追跡状態も入る．Doraノードは20 msのtickごとに新着の最新フレームを読み，同じフレームの再送は省く．

## 連続記録とDora 1.1への移行

現行の可視化例は最新フレームのみを20 ms周期で取得する．連続記録ノードでは，`frame_buffer_capacity` を設定して `read_frames(after=cursor, timeout=0)` を使用し，フレームごとの時刻・sequence・Motive frame_number・追跡状態を保持する．バッファ脱落数を記録し，Dora側のキューや記録経路の欠損も別に監視する．

更新対象は [Dora CLI v1.1.0](https://github.com/dora-rs/dora/releases/tag/v1.1.0) と [Python Node API 1.1.0](https://pypi.org/project/dora-rs/1.1.0/)（2026-10-08リリース）．現時点の例は0.5.0のまま維持している．移行時には `dora-rerun` の互換性を確認し，必要に応じて1.1対応のPython可視化ノードに置き換える．依存関係を更新して `uv lock` を再生成し，データフロー検証・起動・Arrow型の送受信・停止を確認してから切り替える．
