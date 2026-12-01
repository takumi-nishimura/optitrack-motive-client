# OptiTrack Motive Client

OptiTrack Motiveが配信するRigid BodyをPythonで受信するクライアント．NatNet SDK 4.5.1のPythonサンプルを使い，接続と受信スレッドの終了を管理する．GUIや制御ループは各自の周期で最新フレームを読める．

## インストール

Python 3.12以降の環境で使用する．配布タグがある場合は，利用側の `uv` プロジェクトでタグを指定して版を固定できる．

```sh
uv add git+https://github.com/takumi-nishimura/optitrack-motive-client.git
```

[公式配布ページ](https://www.acuity-inc.co.jp/support/download/820/)からNatNet SDK 4.5.1を取得する．`sdk_path` には，`NatNetClient.py`，`DataDescriptions.py`，`MoCapData.py` がある `NatNetSDK/Samples/PythonClient/` を指定する．MotiveとPCの設定は[NatNet SDKガイド](docs/natnet-sdk-guide.md)を参照する．

## PythonでRigid Bodyを受け取る

Motiveの **Transmission Type** を **Unicast** に設定する．2つのIPアドレスには，実際のMotive PCと受信PCのIPv4アドレスを指定する．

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

Multicastを使う場合は，MotiveをMulticastに切り替え，同じコンストラクターに `transport="multicast"` を渡す．グループとポートはSDKの既定値を使う．Multicastデータを受信できるかは[検証スクリプト](examples/verify_multicast.py)で確認できる．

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
