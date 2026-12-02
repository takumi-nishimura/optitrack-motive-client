# OptiTrack Motive Client

OptiTrack Motiveが配信するRigid BodyをPythonで受信するクライアント．NatNet SDK 4.5.1のPythonサンプルを使い，接続と受信スレッドの終了を管理する．GUIや制御ループは各自の周期で最新フレームを読める．

## インストール

Python 3.12以降の環境で使用する．配布タグがある場合は，利用側の `uv` プロジェクトでタグを指定して版を固定できる．

```sh
uv add git+https://github.com/takumi-nishimura/optitrack-motive-client.git
```

## NatNet SDKを登録する

[OptiTrackの利用条件](https://www.optitrack.com/about/legal/eula)を確認し，[アキュイティーのNatNet SDK配布ページ](https://www.acuity-inc.co.jp/support/download/820/)からWindows版のZIPを取得する．ZIPは展開せず，ダウンロード先に置いたままでよい．

ターミナルで，ライブラリを追加したアプリのプロジェクトディレクトリに移動する．以下は，ホームディレクトリの `Downloads/` にZIPを保存した場合の例である．保存先が異なる場合は `--from-zip` に実際のパスを渡す．

```sh
cd "/path/to/my-app"
uv run optitrack-setup --from-zip "$HOME/Downloads/NatNet_SDK_4.5.1_windows.zip"
```

`pip` でインストールした場合は，そのPython環境を有効にして `uv run` を省く．`--version` の既定値は `latest` で，ラッパーが確認した範囲の最新版（現在は4.5.1）を指す．4.5.0を使う場合は，4.5.0のZIPを取得して `--version 4.5.0` を付ける．

セットアップはZIPのSHA-256を照合し，必要なPythonファイルとライセンスをアプリ内の `.optitrack/<ZIPのSHA-256>/` に展開する．使用する版とSHA-256は `.optitrack/sdk.json` に記録される．登録後は元のZIPを移動しても，次にセットアップを実行するまで同じSDKを使える．

`OptiTrackClient` と検証コマンドは，既定で現在の作業ディレクトリに登録されたSDKを使う．別のディレクトリから起動するアプリは `project_dir`，検証コマンドは `--project-dir` でアプリのディレクトリを指定できる．展開済みSDKを直接使う場合は，`sdk_path` または `--sdk-path` に `NatNetSDK` のルートか `Samples/PythonClient` を渡すと登録より優先される．MotiveとPCの設定は[NatNet SDKガイド](docs/natnet-sdk-guide.md)を参照する．

## UnicastでRigid Bodyを受け取る

Unicastはラッパーの既定の接続方式である．Motiveの **Transmission Type** を **Unicast** に設定する．2つのIPアドレスには，実際のMotive PCと受信PCのIPv4アドレスを指定する．

```python
from optitrack_motive_client import OptiTrackClient

with OptiTrackClient(
    "192.168.1.100",
    "192.168.1.101",
) as client:
    frame = client.read_frame(timeout=5)
    for body in frame.rigid_bodies.values():
        if body.tracking_valid:
            print(body.id, body.position_xyz, body.orientation_xyzw)
```

## MulticastでRigid Bodyを受け取る

記録PCと可視化PCなどで同じ配信を受けるには，MotiveをMulticastに切り替え，各受信アプリで `transport="multicast"` を指定する．ラッパーは受信側のインターフェースでMulticastグループに参加する．フレームはUnicastと同じ `read_frame()` と `latest_frame()` で読める．

Motiveの **Application Settings → Streaming** で次のように設定する．グループアドレスとポートには，ラッパーが使用するNatNet SDKの既定値を指定する．[OptiTrack公式の配信設定](https://docs.optitrack.com/motive/data-streaming#natnet-settings)

| Motiveの項目 | 設定 |
| --- | --- |
| Enable / Rigid Bodies | いずれもオン |
| Local Interface | 受信PCと同じLANにつながるMotive PC側のインターフェース |
| Transmission Type | Multicast |
| Multicast Interface | `239.255.42.99` |
| Data Port / Command Port | UDP `1511` / `1510` |
| Multicast as Broadcast | オフ |

`server_ip` にはMotive PCの配信用IPv4アドレスを，`client_ip` にはグループに参加する受信PCのIPv4アドレスを渡す．同じLANでUnicastから切り替える場合は，両方のIPアドレスをそのまま使える．`239.255.42.99` はMotiveの **Multicast Interface** に設定するグループアドレスである．

```python
from optitrack_motive_client import OptiTrackClient

with OptiTrackClient(
    server_ip="192.168.1.100",
    client_ip="192.168.1.101",
    transport="multicast",
) as client:
    frame = client.read_frame(timeout=5)
    print(frame.frame_number, frame.rigid_bodies)
```

### Multicastの受信を確認する

SDKを登録したプロジェクトディレクトリで，`optitrack-verify-multicast` を実行する．`pip` でインストールした場合はそのPython環境を有効にし，`uv add` で追加した場合はコマンドの先頭に `uv run` を付ける．対象のRigid BodyをMotiveで追跡した状態で，IPアドレスを実環境に合わせて実行する．

```sh
optitrack-verify-multicast 192.168.1.100 192.168.1.101 --timeout 5
```

コマンドはMulticastで受信したフレームに追跡中のRigid Bodyが含まれると `PASS` を表示する．フレームが届かない場合は受信インターフェースとUDP `1511` の通信許可を確認し，フレームだけ届く場合はMotiveで剛体の追跡状態と配信設定を確認する．詳細は[NatNet SDKガイドのトラブルシューティング](docs/natnet-sdk-guide.md#受信できないときの確認箇所)を参照する．

## GUI・制御ループで使う

`start()` で受信を開始し，PyQtならGUIスレッドの `QTimer`，制御アプリなら各制御tickで `latest_frame()` を呼ぶ．初回受信前と終了後は `None` を返す．初回や新着を待つ場合は `read_frame(timeout=5, after=previous.sequence)` を使う．待機期限に達すると `TimeoutError`，終了により待機が解除されると `RuntimeError` になる．アプリ終了時に `close()` を呼ぶ．再接続は新しいインスタンスで行う．

フレームは変更不能で，ラッパーが付ける `sequence`，Motiveの `frame_number` と `motive_timestamp_s`，`received_monotonic_ns`，剛体IDで引ける `rigid_bodies` を持つ．最新の1フレームを保持するため，読み取り間隔によって中間フレームは飛ぶ．各剛体の座標はMotiveの設定に従い，姿勢は `(qx, qy, qz, qw)`．追跡無効時の位置・姿勢は `None` になる．

制御用には，対象ID，追跡の有効性，`time.monotonic_ns() - frame.received_monotonic_ns` を各tickで確認する．受信時刻はSDKがフレームを解釈してコールバックに入った時点のローカル時刻である．

[Python単体の例](examples/receive_rigid_body.py)と[Doraで可視化する例](examples/dora/README.md)を同梱する．Unicast／Multicastの自動判定は，Motive実機で接続情報を照合する次の段階で扱う．

## 連続フレームの記録

制御用途には従来の `latest_frame()` を利用する．連続記録では，必要なフレーム数を見積もって `frame_buffer_capacity` を設定し，`read_frames(after=..., timeout=...)` で取得する．

```python
from optitrack_motive_client import OptiTrackClient

with OptiTrackClient(
    "192.168.1.100",
    "192.168.1.101",
    frame_buffer_capacity=1024,
) as client:
    cursor = 0
    while True:
        batch = client.read_frames(after=cursor, timeout=5)
        if batch.missed_frames:
            raise RuntimeError(f"Buffer overrun: {batch.missed_frames} frames")
        for frame in batch.frames:
            # Replace this with the recording sink.
            print(frame.sequence, frame.frame_number, frame.motive_timestamp_s)
        cursor = batch.frames[-1].sequence
```

この読み取りはバッファを消費しないため，制御と記録で独立した読み取り位置を持てる．バッファ容量の既定値は1で，満杯時は最も古いフレームを破棄する．`missed_frames` は指定したローカルの sequence より後で，読み取り前にバッファから脱落したフレーム数である．Motive側のフレーム番号の飛びやネットワーク・SDKでの受信前の欠損とは区別する．全フレームの保存を保証するAPIではないため，記録側では両方を監視し，試行の有効性を判断する．

## 開発

```sh
uv run python -m unittest discover -s tests -v
uv build
```
