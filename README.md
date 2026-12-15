# SOX Trader

SOXL / SOXS 専用のペーパートレード。実口座への注文経路はありません。

## Linux VM への配備

1. 時刻同期を有効にして Docker Engine と Compose v2 を用意します。VM のファイアウォールまたは Proxmox 側で TCP 8080 の接続元を自宅 LAN に限定してください。認証なしで運用操作が可能です。ルーターのポート転送は設定しません。
2. `cp .env.example .env && chmod 600 .env`。POSTGRES_PASSWORD に `openssl rand -hex 32` 等で作った英数字を設定。LAN_IP は VM の LAN アドレスに変更します。
3. `docker compose up -d --build` で起動し、http://VMのLANアドレス:8080 を開きます。設定から初期資金、固定換算レート、上限、コスト、判断間隔、通知を選び「新規運用」を押します。
4. 相場のリアルタイム権限、模擬取引、保存、外部 AI 送信の許諾を各提供元で確認してください。OpenD は VM 上で認証し、専用ブリッジの 172.29.77.1:11111 のみにバインドします。VM の入力規則でこのブリッジ以外からの 11111 を拒否します。取引ロック解除は不要です。ネットワーク重複時は compose.yaml のサブネットとアドレスを変更してください。
5. .env に OPEND_HOST=172.29.77.1、OPENAI_API_KEY、米国経済カレンダーの利用権限がある FINNHUB_KEY、必要に応じて DISCORD_WEBHOOK を設定します。ニュースは Google ニュース RSS。INPUT_PER_M と OUTPUT_PER_M は gpt-6-luna の百万トークン当たりの入出力 USD 単価。未設定や使用量不明の場合は費用未集計です。`docker compose up -d engine` で反映します。
6. 概要の「開始」で「待機中」になります。通常市場で両銘柄の気配と確定足が揃い、引けまで15分超あるときに自動で稼働します。稼働中は翌営業日も継続します。元本・為替を変える場合は全決済停止後に新規運用します。

## 自動デプロイ

`main` に push すると、GitHub Actions が Docker Compose でビルドし、Web と API の応答を確認します。VM は約2分おきに `main` を確認し、同じコミットの検証が成功していれば更新します。VM の `.env` と PostgreSQL ボリュームを使い続け、起動確認に失敗した場合は直前の構成とイメージに戻します。

既存の `/home/koha/SOX_Trader` と Compose プロジェクト `sox_trader` を使う VM で、リポジトリルートから初回のみ実行します。

```bash
sudo install -m 0755 deploy/update.sh /usr/local/sbin/sox-trader-update
sudo install -m 0644 deploy/sox-trader-deploy.{service,timer} /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl start sox-trader-deploy.service
sudo journalctl -u sox-trader-deploy.service -n 30 --no-pager
```

`Deployed` と対象コミットを確認したら `sudo systemctl enable --now sox-trader-deploy.timer` で自動更新を有効にします。失敗したコミットを再試行するには、GitHub Actions で検証を再実行します。

## 停止と復旧

一時停止中は保護決済を継続します。計画停止時は「全決済停止」を選び、保有ゼロと停止表示を確認してから `docker compose stop`。未決済ではエンジンを動かしたまま接続を復旧してください。画面だけ止める場合は `docker compose stop web api`。

障害時は `docker compose ps` と `docker compose logs --tail 100 engine api db` で確認。DB、OpenD、VM 時刻、購読権限を確認し `docker compose up -d` で再開します。再起動時は保存済み残高と約定を照合します。不整合が続く場合はエンジンを停止して DB のバックアップと照合してください。永続ボリュームは削除しないでください。バックアップは `docker compose exec -T db pg_dump -U postgres -Fc sox > sox.dump` で取得し、リポジトリ外に保管します。
