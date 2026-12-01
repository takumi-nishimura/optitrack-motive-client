# DoraでRigid Bodyを表示する

Motiveから受信した剛体の位置を，`dora-rerun` で時系列表示する．[ライブラリの導入ガイド](../../README.md)に従ってNatNet SDKを取得し，[Dora CLI 0.5.0](https://github.com/dora-rs/dora/releases/tag/v0.5.0)を用意する．

`dataflow.yml` にSDKの `Samples/PythonClient` の絶対パス，Motiveと受信PCのIPv4アドレス，対象のRigid Body IDを設定する．Unicastが既定．Multicastで使う場合はMotiveと `MOTIVE_TRANSPORT` をそろえる．リポジトリのルートで起動する．

```sh
uv run --locked --group dora dora run examples/dora/dataflow.yml
```

`position_series` に `x, y, z` を出力し，剛体が不在または追跡無効のときは欠測とする．`rigid_body` には姿勢，Motive時刻，フレーム番号，追跡状態も入る．Doraノードは20 msのtickごとに新着の最新フレームを読み，同じフレームの再送は省く．
