# Nexus-Agent

[English](README.md) · [한국어](README_KO.md) · [日本語](README_JA.md)

[![CI](https://github.com/parkain707/nexus-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/parkain707/nexus-agent/actions/workflows/ci.yml)
[![MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

Nexus-Agent は、ターミナルとローカルの Web ダッシュボードで使える Python 製コーディングエージェントです。モデルが選んだツールを実行し、結果をモデルに返して次の処理を決めます。オフラインでも、用意した応答を使って同じ流れを試せます。

## API キーなしで試す

Python 3.10〜3.12 の仮想環境を作成して有効にし、次のコマンドを実行します。

```sh
git clone https://github.com/parkain707/nexus-agent.git
cd nexus-agent
python -m pip install .
python examples/quickstart.py
```

サンプルは一時ディレクトリに Python ファイルを書き込み、読み戻します。`1 | print('Hello from Nexus-Agent!')` と表示されれば、両方のツールが動作しています。実行手順はあらかじめ指定してあります。

```sh
nexus-agent tools
nexus-agent run --provider mock "hello"
nexus-agent web --no-browser
```

最後のコマンドが表示した URL（通常は `http://127.0.0.1:8000`）を開きます。**Mock** を選び、`hello` と入力して実行します。ステータスが **COMPLETED** になれば完了です。Ctrl+C でサーバーを停止します。

> **隔離した作業環境で実行してください。** モックでも、ファイルの変更、Git 操作、シェルコマンドの実行にはユーザーの権限が使われます。コマンドのフィルターにプロセスを隔離する機能はありません。ダッシュボードには認証がなく、接続中のすべてのクライアントにイベントが届きます。外部には公開せず、外部モデルを利用する際はツールの出力も送信できる内容か確認してください。

## モデルに接続する

CLI またはダッシュボードの起動前に、プロバイダーに対応する環境変数を設定します。外部 API の利用には料金が発生する場合があります。最初は使い捨ての作業環境で反復回数を少なく設定してください。

| プロバイダー | 既定のモデル | 設定 |
| --- | --- | --- |
| `mock` | 用意した応答 | キー不要 |
| [`groq`](https://console.groq.com/docs/openai) | `llama-3.3-70b-versatile` | `GROQ_API_KEY` |
| `openai` | `gpt-4o` | `OPENAI_API_KEY` |
| [`deepseek`](https://api-docs.deepseek.com/) | `deepseek-flash` | `DEEPSEEK_API_KEY` |
| [`ollama`](https://docs.ollama.com/api/openai-compatibility) | `llama3.2` | ローカルポート 11434 |
| `vllm` | `--model` で指定 | ローカルポート 8000 |

```sh
nexus-agent run --provider groq --max-iters 3 "README_JA.md を読み、インストール手順を要約してください"
```

`--model` でモデルを指定できます。`nexus-agent config --provider groq` を実行すると、CLI の設定が平文の `.env` に保存されます。できるだけ作業ディレクトリの外に保管し、公開しないでください。`nexus-agent run --env-file .env "hello"` で読み込むのは信頼できるファイルに限ります。プロバイダーはコマンドラインの指定が、キーは環境変数がファイルより優先されます。ダッシュボードはサーバーの環境変数を使用します。

Gemini と Anthropic のアダプターは現在テキストのみを返します。Gemini のキーを設定していると、Anthropic へのリクエストが Gemini に切り替わる場合があります。ツールを使うには[関数呼び出し](https://console.groq.com/docs/tool-use/local-tool-calling)に対応したモデルを選んでください。

## 実行の流れ

1. エージェントが目標と利用可能なツールの定義をモデルに送ります。
2. 各呼び出しに結果を対応付けます。ファイルが見つからない場合、書き込み時に Python の構文チェックが失敗した場合、コマンドの終了コードが 0 以外の場合は、モデルにエラーを返します。次の処理はモデルの応答によって決まります。
3. 同じ呼び出しは 3 回目から省略し、理由をモデルに伝えます。最終回答を受け取るか反復回数の上限に達すると終了します。

ローカルの SQLite ファイル `nexus_memory.db` にエラーやファイルのスナップショットが残る場合があります。外部に共有しないでください。変更を取り込む前に `git diff` とプロジェクトのテストで確認します。

## 開発とテスト

```sh
python -m pip install -e ".[dev]"
python -m pytest -q
nexus-agent bench
```

[結合テスト](tests/e2e/test_autonomous_coding.py)では、コマンドの失敗、エラーの記録、指定した修正、再実行の成功までを確認します。[プロバイダーのテスト](tests/test_schema_and_llm.py)は HTTP 応答を模擬するため、実際のキーは不要です。CI ではパッケージをインストールし、リポジトリの外からダッシュボードも検証します。

[貢献の手引き](CONTRIBUTING.md) · [変更履歴](CHANGELOG.md) · [カスタムツールの例](examples/custom_tool.py) · [未解決の課題](https://github.com/parkain707/nexus-agent/issues) · [MIT ライセンス](LICENSE)
