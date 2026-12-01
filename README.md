# OptiTrack Motive Client

OptiTrack Motiveが配信するRigid BodyをPythonで受信するクライアント．NatNet SDK 4.5.1のPythonサンプルを使い，接続と受信スレッドの終了を管理する．GUIや制御ループは各自の周期で最新フレームを読める．

## インストール

Python 3.12以降の環境で使用する．配布タグがある場合は，利用側の `uv` プロジェクトでタグを指定して版を固定できる．

```sh
uv add git+https://github.com/takumi-nishimura/optitrack-motive-client.git
```

[公式配布ページ](https://www.acuity-inc.co.jp/support/download/820/)からNatNet SDK 4.5.1を取得する．利用するアプリごとにSDKの場所を決め，`OptiTrackClient` の必須引数 `sdk_path` に渡す．指定するのは，`NatNetClient.py`，`DataDescriptions.py`，`MoCapData.py` がある `NatNetSDK/Samples/PythonClient/` である．アプリの設定ファイルや起動引数で管理してもよい．MotiveとPCの設定は[NatNet SDKガイド](docs/natnet-sdk-guide.md)を参照する．

## UnicastでRigid Bodyを受け取る

Unicastはラッパーの既定の接続方式である．Motiveの **Transmission Type** を **Unicast** に設定する．2つのIPアドレスには，実際のMotive PCと受信PCのIPv4アドレスを指定する．

```python
from optitrack_motive_client import OptiTrackClient

with OptiTrackClient(
    "192.168.1.100",
    "192.168.1.101",
    sdk_path="/path/to/NatNetSDK/Samples/PythonClient",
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
    sdk_path="/path/to/NatNetSDK/Samples/PythonClient",
    transport="multicast",
) as client:
    frame = client.read_frame(timeout=5)
    print(frame.frame_number, frame.rigid_bodies)
```

### Multicastの受信を確認する

インストールすると，`optitrack-verify-multicast` コマンドが使える．`pip` でインストールした場合はそのPython環境を有効にし，`uv add` で追加した場合はコマンドの先頭に `uv run` を付ける．対象のRigid BodyをMotiveで追跡した状態で，IPアドレスとSDKのパスを実環境に合わせて実行する．

```sh
optitrack-verify-multicast 192.168.1.100 192.168.1.101 --sdk-path "/path/to/NatNetSDK/Samples/PythonClient" --timeout 5
```

コマンドはMulticastで受信したフレームに追跡中のRigid Bodyが含まれると `PASS` を表示する．フレームが届かない場合は受信インターフェースとUDP `1511` の通信許可を確認し，フレームだけ届く場合はMotiveで剛体の追跡状態と配信設定を確認する．詳細は[NatNet SDKガイドのトラブルシューティング](docs/natnet-sdk-guide.md#受信できないときの確認箇所)を参照する．

## GUI・制御ループで使う

`start()` で受信を開始し，PyQtならGUIスレッドの `QTimer`，制御アプリなら各制御tickで `latest_frame()` を呼ぶ．初回受信前と終了後は `None` を返す．初回や新着を待つ場合は `read_frame(timeout=5, after=previous.sequence)` を使う．待機期限に達すると `TimeoutError`，終了により待機が解除されると `RuntimeError` になる．アプリ終了時に `close()` を呼ぶ．再接続は新しいインスタンスで行う．

フレームは変更不能で，ラッパーが付ける `sequence`，Motiveの `frame_number` と `motive_timestamp_s`，`received_monotonic_ns`，剛体IDで引ける `rigid_bodies` を持つ．最新の1フレームを保持するため，読み取り間隔によって中間フレームは飛ぶ．各剛体の座標はMotiveの設定に従い，姿勢は `(qx, qy, qz, qw)`．追跡無効時の位置・姿勢は `None` になる．

制御用には，対象ID，追跡の有効性，`time.monotonic_ns() - frame.received_monotonic_ns` を各tickで確認する．受信時刻はSDKがフレームを解釈してコールバックに入った時点のローカル時刻である．

[Python単体の例](examples/receive_rigid_body.py)と[Doraで可視化する例](examples/dora/README.md)を同梱する．Unicast／Multicastの自動判定は，Motive実機で接続情報を照合する次の段階で扱う．

## 開発

```sh
uv run python -m unittest discover -s tests -v
uv build
```
