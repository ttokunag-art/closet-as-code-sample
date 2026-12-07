# Closet as Code サンプル

所有品と購入候補をYAMLで管理し、ChatGPTでのコーディネート相談、プルリクエストでのデータ検証、退役予定の通知につなげるデモです。台帳のブランド、品名、日付、在庫確認先は架空です。

~~~mermaid
flowchart LR
    ChatGPT["ChatGPTで相談"] --> Ledger["mainのYAML台帳"]
    PR["プルリクエスト"] --> CI["pytestでデータ検証"]
    CI --> Ledger
    Ledger --> Report["退役予定レポート"]
    Report --> Issue["GitHub Issue"]
~~~

| ファイル | 内容 |
| --- | --- |
| [closet.yaml](closet.yaml) | 提案の前提、所有品、購入候補 |
| [brands.yaml](brands.yaml) | ブランド名の正規表記と表記ゆれ |
| [GPT_INSTRUCTIONS.md](GPT_INSTRUCTIONS.md) | ChatGPTプロジェクトに貼り付ける指示文 |
| [test/](test/) | ID、ブランド表記、購入候補の状態、退役期限の検証 |
| [validate.yml](.github/workflows/validate.yml) | プルリクエスト、mainへのpush、週次で検証 |
| [retirement-review.yml](.github/workflows/retirement-review.yml) | 月次または手動でレポートを出力 |

## 手元で試す

Python 3.12を想定しています。リポジトリのルートで実行します。

~~~bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r test/requirements.txt
python -m pytest
python scripts/retirement_report.py --base-date 2025-12-01 --days 90
~~~

レポートには期限超過のコットンボーダーTと、期限まで30日のクルーネックカーディガンが載ります。年だけ指定した場合は年末、年月を指定した場合は月末を見直し期限とします。期限を過ぎた品も、継続・退役を判断するまでは所有品です。明示的に期限を免除した革靴は抽出対象から外します。

## 更新の流れ

1. ChatGPTで相談するときは [指示文](GPT_INSTRUCTIONS.md) を使い、mainの台帳を参照します。
2. 購入を決めたら作業ブランチとプルリクエストを作ります。たとえば、ジャケットを買った場合はID「w01」を引き継いで、購入候補から所有品へ移します。
3. CIの結果と差分を確認してマージします。items と wishlist の両方に同じIDを残すとテストが失敗します。

一軍は、購入意思が強く、在庫確認日と確認先が揃った候補です。確認から30日を超えると再確認を促す警告を出します。二軍には比較中の候補を置きます。サンプルの在庫確認日は固定しているため、現在の日付で検証すると再確認の警告が出ます。

## GitHub Actions

毎週、データ整合性と在庫確認日の鮮度をチェックします。月次の退役レポートはActionsの実行サマリーに出力されます。

自分のリポジトリでIssue通知も試す場合は、Actionsのリポジトリ変数 **PUBLISH_RETIREMENT_ISSUE** を **true** に設定します。対象がある実行では、同じタイトルの未解決Issueを更新し、該当のIssueがなければ新規作成します。シークレットの追加は不要です。手動実行の **base_date** に **2025-12-01** を指定すると、ローカルのデモと同じ結果を確認できます。
