# OptiTrackのRigid BodyをPythonで受信する

MotiveがNatNetで配信するRigid Bodyの位置・姿勢を，Pythonから取得する．Motive 3.5系とNatNet SDK 4.5.1の同梱Pythonサンプルを対象とする．最初はUnicastで接続する．

## UnicastとMulticastの違い

どちらもUDPで姿勢データを運ぶ．方式の違いは，Motiveがフレームを送る宛先にある．UnicastではMotiveが接続したクライアントごとにデータを送る．MulticastではMotiveが一つのグループアドレスに送信し，そのグループに参加したクライアントが同じ配信を受け取る．[OptiTrack公式のNatNet Streaming](https://docs.optitrack.com/motive/data-streaming#natnet-streaming)

| | Unicast | Multicast |
| --- | --- | --- |
| フレームの宛先 | クライアント個別のIPアドレスとUDPポート | 共通のグループアドレスとUDPポート．既定は `239.255.42.99:1511` |
| 受信側の動作 | Motiveに接続し，自分宛てのデータを受信する． | 指定した受信インターフェースでグループに参加する． |
| 利用場面 | Pythonで1台から受信する場合や，最初に受信を確認する場合． | 記録PCと可視化PCなど，複数台で同じ配信を受けたい場合． |

受信機が増えると，UnicastではMotive側の送信量も増える．MulticastではMotiveから各クライアントに同じデータを個別送信する必要がなく，グループ宛ての配信をネットワークが各受信先へ届ける．MotiveのUnicastにはクライアントごとにデータ種別や剛体を購読する機能もある．[OptiTrack公式のUnicast購読仕様](https://docs.optitrack.com/developer-tools/natnet-sdk/natnet-unicast-data-subscription-commands)

### フレーム配信とコマンド通信

NatNetには，接続やバージョン情報をやり取りするコマンド通信と，計測フレームの配信がある．SDK 4.5.1の同梱Pythonサンプルは，両方式でMotiveのIPアドレスのUDP `1510` に接続要求を送る．Unicastでは受信側のソケットにOSがポートを割り当てる．Multicastのデータソケットは受信側のUDPポート `1511` で待ち受け，指定した受信インターフェースで `239.255.42.99` に参加する．[Motiveのポートとグループの既定値](https://docs.optitrack.com/motive/data-streaming#natnet-settings)・[NatNet SDK 4.5.1配布ページ](https://www.acuity-inc.co.jp/support/download/820/)

## PC側のネットワーク設定

別PCで受信する場合は，まずMotive PCと受信PCを同じ有線LANにつなぎ，そのLANに接続したアダプターのIPv4アドレスを両PCで確認する．Motive PCにOptiTrackカメラ用と配信用のアダプターがある場合は，受信PCにつながる配信用のアダプターを選ぶ．[OptiTrack公式のLocal Interface設定](https://docs.optitrack.com/motive/data-streaming#natnet-settings)

### IPv4アドレスを確認する

| OS | 確認する画面 |
| --- | --- |
| Windows 11 | **設定 → ネットワークとインターネット → イーサネット** で接続中のネットワークを開き，IPv4アドレスを確認する．`ipconfig` でもアダプターごとのIPv4アドレスとサブネットマスクを確認できる． |
| macOS | **システム設定 → ネットワーク → 接続中のEthernetサービス → 詳細 → TCP/IP** でIPアドレスとサブネットマスクを確認する．USB-LANアダプターの場合は，その製品名で表示されるサービスを選ぶ． |

DHCPで両PCにIPv4アドレスが割り当てられていれば，その値を使う．DHCPのない専用LANで手動設定する場合は，同じサブネット内で重複しないアドレスを両PCに割り当てる．たとえば空いている `192.168.1.0/24` を専用LANに使う場合は，次のように設定する．[WindowsのIP割り当て](https://support.microsoft.com/ja-jp/windows/experience/connectivity-networking/essential-network-settings-and-tasks-in-windows)・[Windowsのipconfig](https://learn.microsoft.com/ja-jp/windows-server/administration/windows-commands/ipconfig)・[macOSのTCP/IP設定](https://support.apple.com/ja-jp/guide/mac-help/mh14129/mac)

| 項目 | Motive PC | Pythonを実行する受信PC |
| --- | --- | --- |
| IPv4アドレス | `192.168.1.100` | `192.168.1.101` |
| サブネットマスク | `255.255.255.0`（/24） | `255.255.255.0`（/24） |
| NatNetClientの設定 | サーバーアドレス | クライアントアドレス |

Windows 11で手動設定するときはイーサネット設定の **IP割り当て → 編集 → 手動** でIPv4を有効にする．macOSでは **TCP/IP → IPv4の設定 → 手入力** を選ぶ．上の例では，プレフィックス長の欄なら `24`，サブネットマスクの欄なら `255.255.255.0` を入力する．両PC間の通信だけに使う専用アダプターでは，ゲートウェイとDNSは空欄でよい．既存の研究室LANを使う場合は，そのLANのDHCP設定または指定されたIP設定を使う．[WindowsのIP割り当て](https://support.microsoft.com/ja-jp/windows/experience/connectivity-networking/essential-network-settings-and-tasks-in-windows)・[macOSのTCP/IP設定](https://support.apple.com/ja-jp/guide/mac-help/mh14129/mac)

### OS側の通信許可を確認する

受信できない場合は，Motive PCでは受信PCから宛先 **UDP 1510** への接続要求を，Multicastの受信PCではMotiveから宛先 **UDP 1511** へのデータを通せるか確認する．ファイアウォールで許可が必要なときは，対象アプリと計測LANに範囲を絞る．[OptiTrack公式のポート設定](https://docs.optitrack.com/motive/data-streaming#natnet-settings)

- **Windows 11** では **Windows セキュリティ → ファイアウォールとネットワーク保護** を開き，計測LANで使用中のプロファイルとMotiveまたはPythonの受信規則を確認する．[Microsoftのファイアウォール設定](https://support.microsoft.com/ja-jp/windows/security/windows-security/firewall-and-network-protection-in-the-windows-security-app)
- **macOS** ではファイアウォールが有効な場合に **システム設定 → ネットワーク → ファイアウォール → オプション** で受信アプリの設定を確認する．IDEなどのアプリから実行し，ローカルネットワークへのアクセス許可が求められた場合は **プライバシーとセキュリティ → ローカルネットワーク** で該当アプリを確認する．Appleのターミナルから実行するCLIには，ローカルネットワークへのアクセスが自動で許可される．[Appleのファイアウォール設定](https://support.apple.com/guide/mac-help/block-connections-to-your-mac-with-a-firewall-mh34041/mac)・[Appleのローカルネットワーク権限の解説](https://developer.apple.com/documentation/technotes/tn3179-understanding-local-network-privacy)

## Motiveの配信設定（Unicast）

Motiveで対象のRigid Bodyを定義し，追跡状態を確認する．次に **Application Settings → Streaming** で，次の項目を設定する．

| 項目 | 設定 |
| --- | --- |
| Enable | オン |
| Local Interface | Pythonを実行するPCと同じLANにつながる，Motive側のネットワークインターフェース |
| Transmission Type | Unicast |
| Rigid Bodies | オン |

別PCで受信する場合は，上で確認したMotive側のIPv4アドレスを **Local Interface** で選ぶ．同じPCで試す場合は，MotiveでLoopbackを選び，サーバーとクライアントの両アドレスに `127.0.0.1` を指定する．[OptiTrack公式のStreaming設定](https://docs.optitrack.com/motive/data-streaming#streaming-settings)

## Pythonで位置・姿勢を読む

[アキュイティーの配布ページ](https://www.acuity-inc.co.jp/support/download/820/)からNatNet SDK 4.5.1を取得する．展開した `NatNetSDK/Samples/PythonClient/` に `PythonSample.py` と，`NatNetClient.py`，`DataDescriptions.py`，`MoCapData.py` がある．公式の受信例はこのフォルダで `python PythonSample.py` を実行し，通信方式と両PCのIPv4アドレスを入力する．

自作のPythonコードでは，次のように `NatNetClient()` を生成し，`run()` の前にアドレス・通信方式・コールバックを設定する．以下は接続処理の抜粋である．

```python
from NatNetClient import NatNetClient


def on_frame(frame):
    for body in frame["mocap_data"].rigid_body_data.rigid_body_list:
        if body.tracking_valid:
            print(body.id_num, body.pos, body.rot)


client = NatNetClient()
client.set_server_address("192.168.1.100")
client.set_client_address("192.168.1.101")
client.set_use_multicast(False)
client.new_frame_with_data_listener = on_frame
client.run()
```

`new_frame_with_data_listener` には，受信したフレームの辞書が渡る．剛体の位置・姿勢は，Motiveで定義したピボットを基準とする．[OptiTrack公式のRigid Body解説](https://docs.optitrack.com/motive/rigid-body-tracking#tracking-a-rigid-body)

| フィールド | 意味 |
| --- | --- |
| `frame["frame_number"]` | フレーム番号 |
| `frame["timestamp"]` | Motive側のソフトウェア時刻（秒） |
| `body.id_num` | ストリーム上のRigid Body ID |
| `body.pos` | ピボットの位置 `(x, y, z)` |
| `body.rot` | 姿勢を表すクォータニオン `(qx, qy, qz, qw)` |
| `body.tracking_valid` | そのフレームで剛体の追跡が有効か |

## 補足　マーカー座標

MotiveのStreaming設定で **Labeled Markers** または **Unlabeled Markers** を有効にすると，点の座標は `frame["mocap_data"].labeled_marker_data.labeled_marker_list` の各要素の `pos` から読める．`marker.param & 0x10` が非ゼロの点がUnlabeled Markerである．判定はSDK同梱の `Samples/PacketClient/PacketClient.cpp` に従う．[OptiTrack公式のマーカー配信設定](https://docs.optitrack.com/motive/data-streaming#natnet-settings)

## Multicastの受信を確認する

両PCを同じ有線LANにつないだ状態で，Motiveの **Transmission Type** を **Multicast** に切り替え，**Multicast Interface** は `239.255.42.99`，**Data Port** は `1511`，**Command Port** は `1510`，**Multicast as Broadcast** はオフに設定する．Motiveの **Local Interface** は配信元PCのネットワークアダプターを指し，**Multicast Interface** は配信先のグループアドレスを指す．[OptiTrack公式のNatNet設定](https://docs.optitrack.com/motive/data-streaming#natnet-settings)

SDKサンプルではMulticastを選び，自作コードなら `set_use_multicast(True)` を指定する．受信側のアドレスに，グループへ参加するインターフェースのIPv4アドレスを設定する．両PCのアドレスは同じLANでUnicastを使う場合と共通である．

## 受信できないときの確認箇所

| 症状 | 確認する箇所 |
| --- | --- |
| Unicastでフレームが届かない | Motiveの **Enable** と **Transmission Type**，両PCで指定したIPv4アドレス，Motive側のUDP `1510` への接続要求とMotiveからの応答が通るかを確認する．複数のネットワークに接続しているPCでは，カメラ用やVPN用のアドレスと区別する． |
| Multicastで起動時に `Multicast Error` が出る | クライアントアドレスが受信PCで有効なIPv4アドレスか，そのインターフェースでグループに参加できるか，UDP `1511` を開けるかを確認する． |
| Unicastでは受信できるが，Multicastでフレームが届かない | Motiveのグループアドレスとデータポート，受信側ファイアウォール，両PC間のネットワークでグループ宛てUDPを受信できるかを確認する．Wi-FiアクセスポイントやVLANを経由する場合は，同じ有線LANで再確認するとネットワーク経路を切り分けやすい． |
| フレームは届くが有効なRigid Bodyが得られない | Motiveで **Rigid Bodies** の配信が有効で，対象が追跡できているかを確認する． |

Multicastのパケット自体を確かめる場合は，受信インターフェースをWiresharkで開き，表示フィルター `ip.dst == 239.255.42.99 && udp.dstport == 1511` で確認する．グループ宛てのUDPが受信ホストまで届いていることを，Pythonでのフレーム受信や剛体追跡の状態と照らし合わせる．[Wiresharkの表示フィルター仕様](https://www.wireshark.org/docs/man-pages/wireshark-filter.html)
