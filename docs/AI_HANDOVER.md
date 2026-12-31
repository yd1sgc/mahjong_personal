# Directory Structure Map

- `app.py`: Streamlit アプリケーションのエントリーポイント
- `local_mahjong_v2_new.db`: 現行の本番SQLiteデータベース（正本）
- `src/`: アプリケーションのコアロジック（DB操作、計算、UIビュー）
- `tests/`: 自動テストスイート（テスト実行は `python tests/run_tests.py`）
- `scripts/`: 日常のデータ保守・バックアップ・同期運用スクリプト群
- `migrations/`: 本番・リモート向けDBスキーマ定義SQL
- `docs/`: システム設計・引継・仕様書
- `archive/`: 過去の不要なスクリプトや一時データ、過去DBの退避先（**AI探索・読込不要**）
  - `archive/db/`: 移行中間段階の過去DB
  - `archive/debug/`: 過去の調査ダンプ・一時ファイル
  - `archive/scratch/`: 過去の検証・分析スクリプト
  - `archive/scripts/`: 完了済み単発マイグレーションスクリプト
- `.gemini/`: AIエージェント設定（プロジェクト固有ルールとフック定義）

# AI Agent Testing & Safety Protocol (必読)
1. **コード変更後の全テスト実行義務**:
   - 変更を加えた後は、必ず `.venv\Scripts\python.exe tests/run_tests.py`（または `python tests/run_tests.py`）を実行し、全件 PASS することを確認すること。
2. **対局中断・セッション喪失対策（最重要）**:
   - 対局中の全アクション（和了、流局、リーチ、副露、Undo、履歴修正）は、すべて直ちにドラフト保存（`autosave_draft`）をトリガーすること。
   - ドラフト保存時は、再開時に画面が固まらないよう常に `view="game"`, `input_mode="normal"` で保存すること。
   - `tests/test_interruption_recovery.py` がこれらを自動検証しているため、対局状態や画面遷移を変更した際は本テストを絶対に落とさないこと。

# Current Status
- 現行ブランチは `main`。新DB構造（第3正規形・UUID v7・完全縦持ち）への移行（Phase 1〜5）は完了済み。
- 本アプリは別Webアプリ移行後の「オフライン（Wi-Fi無し環境）予備記録」および「データバックアップ用」として運用中。

# TODO (Next Actions)
- [x] バックアップ・予備記録の整合性バグ修正およびローカルDB全件診断
  - [x] `src/game_logic.py`: `build_v2_game_payload` のダブロン供託加算およびチョンボ親/子精算のゼロサム整合修正
  - [x] `src/database2.py` / `src/views/data_manage.py`: CSV取込のルール設定キー修正、基本情報編集の重複メンバー禁止・`init_score*4` 対応・同点起家優先ソート
  - [x] `src/views/stats.py` / `src/views/setup.py`: 連勝ソート順修正、未同期一覧の保存済みpt参照、シンプル入力の `init_score*4`・時刻付き日時対応
  - [x] 回帰テスト追加および `tests/run_tests.py` 全件 PASS 確認
  - [x] ローカルDB全335試合の読み取り専用整合性診断
- [x] オンラインバックアップ取り込みおよび `_sb_fetch_all` ページネーション順序バグ修正
  - [x] `src/database2.py`: `pull_games_from_remote` / `pull_masters_from_remote` / `sync_masters` の `_sb_fetch_all` 呼び出しに主キーを含む決定的な `order` を指定
  - [x] `tests/test_supabase_sync.py`: Pull 時の決定的ソート順指定を検証する回帰テストを追加
  - [x] `pull_backup_from_remote()` によるオンラインデータ取り込みおよび差分0件検証
  - [x] 全テスト（`tests/run_tests.py`）0 failed 確認
- [x] オフライン予備記録・バックアップ用途向けリファクタリング（案A: Pull/Push分離）
  - [x] `app.py`: 完全ローカルデフォルト化、`secrets.toml` 不在時の例外回避、起動時ブロッキング通信チェック廃止
  - [x] `src/database2.py`: `pull_masters_from_remote` / `pull_backup_from_remote`（リモート無変更）新設、Pull時のローカル未送信（`is_synced=0`）上書き保護、`check_connectivity` 短タイムアウト化
  - [x] `src/views/data_manage.py`: SQLite DBファイル直接ダウンロード・スナップショット作成追加、Pull（バックアップ取得）とPush（未送信送信）のUI分離、下部「戻る」ボタン遷移先修正
  - [x] `tests/test_supabase_sync.py`: REST API モックへの移行修復および Pull保護・ReadOnlyバックアップ・インターロック・オフライン起動の検証テスト拡充
  - [x] 全テスト（`tests/run_tests.py`）0 failed 確認（69 passed, 0 failed）、オフライン状態での Streamlit 描画確認、`README.md` / `AI_HANDOVER.md` 同期
- [x] 誤同期テストデータ（2026-09-18 オッチャン、リョウト、マサキ、ユウダイ 各+0.0pt）のローカル・リモート完全削除
  - [x] src/database2.py の delete_game に yakuman_records 削除追加
  - [x] ローカルおよびオンラインからの該当 game_id 特定と削除実行（物理バックアップ自動退避含む）
  - [x] 削除完了確認（残存0件）および tests/run_tests.py 全件 PASS 確認（65 passed, 0 failed）
- [x] タイムゾーン混在（Mixed timezones detected）不具合の修正
  - [x] src/database2.py の pull_games_from_remote における played_at の正規化（タイムゾーンオフセット除去）
  - [x] src/database2.py および src/views/stats.py での安全な naive datetime パース関数の適用（clean_datetime_series）
  - [x] tests/test_supabase_sync.py へのタイムゾーン混在パース検証テスト追加
  - [x] tests/run_tests.py 全件 PASS 確認（65 passed, 0 failed）
- [x] pull_games_from_remote における Decimal バインド不具合の修正
  - [x] src/database2.py への sqlite3.register_adapter(Decimal, float) 登録および明示的キャスト
  - [x] tests/test_supabase_sync.py への Decimal 型検証テスト追加
  - [x] tests/run_tests.py 全件 PASS 確認（64 passed, 0 failed）
- [x] 役満記録（yakuman_records）のオンライン双方向同期対応（Push / Pull）
  - [x] src/database2.py の push_games_to_remote / pull_games_from_remote への yakuman_records 送受信追加
  - [x] migrations/supabase_migration_v2.sql への yakuman_records 定義追記
  - [x] tests/test_supabase_sync.py への同期テスト追加
  - [x] tests/run_tests.py 全件 PASS 確認（64 passed, 0 failed）
- [x] ローカルDB（local_mahjong_v2_new.db）への役満記録テーブル（yakuman_records）追加および検証
  - [x] yakuman_records テーブルおよび3種インデックスの作成（第3正規形準拠）
  - [x] src/database2.py の init_local_db() への DDL 追記
  - [x] 過去の実績対局5件（ルイ:緑一色、リョウト:大三元×2、マサキ:四暗刻、オッチャン:大三元）の特定および本番登録
  - [x] 全テスト（tests/run_tests.py）の実行確認（63 passed, 0 failed）
- [ ] 役満記録機能のUIおよび集計ロジック実装（対局詳細表示・個人通算役満スタッツ）
- [x] リモートDB（Supabase）への yakuman_records マイグレーション適用（ユーザー手動適用完了）
- [x] ローカルDBのルールテンプレートをオンラインDB（Supabase）の7件および詳細設定に完全一致化
  - [x] 不要な5件のローカル独自ルールの削除
  - [x] オンライン側7件（詳細設定・レート換算・補足メモ含む）の一括インポート・Upsert
  - [x] 全テスト（tests/run_tests.py）の実行確認（63 passed, 0 failed）
- [x] ローカルDBおよびオンラインDBの同期整合性・二重記録（重複試合）調査
  - [x] ローカルDB（local_mahjong_v2_new.db）内の重複試合（同一日時・参加者・素点）の検出（重複0件確認）
  - [x] ローカルDB内の最新ルール一覧の確認（ローカル11件、リモート7件を検出）
  - [x] オンラインDB（Supabase）とのゲームID体系・未同期状態の照合（ID不一致重複0件、全27件完全一致、全ID UUID v7統一を確認）
- [x] AI段階的開示（Progressive Disclosure）向けドキュメント整備
  - [x] `src/README.md` のタイポ修正とV2モジュール責務の明記
  - [x] `scripts/README.md` の残存運用スクリプト全件網羅
  - [x] `archive/README.md` の新設（AI探索不要宣言と分類マップ）
  - [x] `README.md`（ルート）の拡充（システム概要、起動、テスト、フォルダー構造）
  - [x] `tests/run_tests.py` の実行確認（全件PASS）
- [x] 大規模開発終了に伴うフォルダー整理と最新DBバックアップ
  - [x] 最新本番DB（local_mahjong_v2_new.db）および旧V1バックアップを OneDrive (C:\Users\segu1\OneDrive\mahjong_personal\麻雀バックアップ) へコピー退避
  - [x] 0バイト空DB（local_mahjong.db, mahjong_local.db, src/local_mahjong.db）およびキャッシュの削除
  - [x] 過去中間DB（local_mahjong_v2.db, local_mahjong_v2_fixed.db, local_mahjong_v2_new.db.bak）を archive/db/ へ移動
  - [x] 一時ファイル・調査データ（game_257_data.json, memberships.txt, check_remote.py）を archive/debug/ へ移動
  - [x] scratch/ 配下の検証ファイル群を archive/scratch/ へ移動
  - [x] scripts/ 配下の単発移行スクリプトを archive/scripts/ へ移動
  - [x] tests/run_tests.py の実行確認（全件PASS）

# Changelog (Recent History)
- 2026-12-31: バックアップ・予備記録の整合性バグ修正およびローカルDB全335試合の読み取り専用診断を実施。(1) `src/game_logic.py`: `build_v2_game_payload()` で `multi_ron` の頭ハネ供託加算漏れを修正し、`chombo` の親/子精算および `pt_penalty` 判定を `recalculate_state()` と一致させゼロサム整合を確保。(2) `src/database2.py`: `update_game_basic_info()` に重複メンバー禁止および `rule_config_snapshot` の `init_score * 4` による合計点検証を追加。(3) `src/views/data_manage.py`: CSV取込時のルール設定キー参照ミス（`config_json`→`config` フォールバック）修正、基本情報編集の重複メンバー拒否および同点時の席順（起家優先）ソートを明示。(4) `src/views/stats.py`: 連勝記録ソート順を `["date", "game_id"]` に修正、未同期一覧のpt表示をDB保存済み `p{i}_point` 優先へ変更。(5) `src/views/setup.py`: シンプル入力の合計点検証を `init_score * 4` 対応にし、`played_at` を時刻付き（`YYYY-MM-DD HH:MM:SS`）へ変更。(6) 回帰テスト2件を追加し `tests/run_tests.py` 全72件 PASS（0 failed）を確認。(7) ローカルDB全335試合（詳細84試合）診断で参加者4名・席順・重複メンバー・ゼロサム・順位逆転・`round_seats` 恒等式・重複試合はすべて異常0件（`2026-09-22`〜`2026-09-23` の同期済み4試合のみトップへの未回収供託相当 `+1000`/`+2000` 差あり、`A`/`B`/`C` は0試合、`コウタロウ` は6試合）。
- 2026-12-31: オンライン（Supabase）からのバックアップ取り込み（`pull_backup_from_remote()`）と、`_sb_fetch_all` ページネーション順序バグの修正を実施。(1) `src/database2.py`: `round_seats`（3,808行）等の `OFFSET` ページネーションで主キーを含まないソート順が原因となり `UNIQUE constraint failed: round_seats.round_id, round_seats.seat` が発生していたため、`pull_games_from_remote` / `pull_masters_from_remote` / `sync_masters` の全 `_sb_fetch_all` 呼び出しに主キーを含む決定的 `order` を指定。(2) `tests/test_supabase_sync.py`: Pull 時の決定的ソート順指定を検証する回帰テスト（`test_pull_uses_deterministic_primary_key_ordering`）を追加。(3) `pull_backup_from_remote()` をリモート無変更（GETのみ）で実行し、事前スナップショット（`archive/db/backup_before_edit_20261231_140219.db`）退避のうえ86試合（新規45件・修正反映13件）・マスタ（members=21, groups=4, group_memberships=19, rule_templates=8）を取り込み。ローカル総対局335件（同期済み86件・ローカル限定249件・未送信0件）、`round_seats` 3,808行一致、`yakuman_records` 5件維持、リモート86試合との差分0件を確認。(4) `tests/run_tests.py` 全70件 PASS（0 failed）を確認。
- 2026-12-04: オフライン（Wi-Fi無し環境）予備記録およびデータバックアップ用途向けにリファクタリング（案A: Pull/Push分離）を実施。(1) `app.py`: デフォルト完全ローカル起動化、`st.secrets` 例外安全化、起動時のブロッキング通信チェック（最大23秒待ち）を廃止。(2) `src/database2.py`: リモート無変更のバックアップ専用取得API（`pull_masters_from_remote`, `pull_backup_from_remote`）を新設、Pull時にローカル未送信（`sync_target=1 AND is_synced=0`）の対局を上書き保護および事前自動スナップショット取得を追加、`check_connectivity` を短タイムアウト（3秒）REST API 単独判定へ簡素化。(3) `src/views/data_manage.py`: SQLite DBファイルの直接ダウンロード・手動スナップショット退避ボタンを追加、Pull（バックアップ取得）とPush（未送信対局送信）の操作を分離、下部「戻る」ボタンの遷移先バグ（`setup`→`home`）を修正。(4) `tests/test_supabase_sync.py`: 旧 `psycopg2` モックにより全滅していた4テストを REST API モックへ修復し、Pull未送信保護・ReadOnlyバックアップ・Push前ゼロサムインターロック・オフライン疎通チェックの4テストを追加。`tests/run_tests.py` 全69件 ALL PASS（0 failed）およびオフライン環境での Streamlit 画面描画（Home / DataManage / Stats）を確認。
- 2026-09-24: コミット `ff8d92e` にて、対局編集環境の整備・役満引継ぎ・Supabase REST API同期移行およびPush前安全性インターロックを実装。
- 2026-09-18: 誤同期テストデータ（2026-09-18 オッチャン、リョウト、マサキ、ユウダイ 各+0.0pt、game_id: `f30c5a5d-3672-4056-86da-df973ac5d368`）をローカルDBおよびオンラインDB（Supabase）から完全削除。(1) `src/database2.py`: `delete_game` 関数に `yakuman_records` 削除処理を追加。(2) ローカルDB事前スナップショット（`archive/db/backup_before_edit_20260918_230917.db`）を自動作成。(3) ローカル・リモート双方の当該ゲームレコードおよび子レコード（participants, rounds, round_seats）を不可分削除（残存0件確認）。tests/run_tests.py 全65件 ALL PASS を確認。
- 2026-09-18: タイムゾーン混在（Mixed timezones detected）によるパース不具合を修正。(1) `src/database2.py`: `clean_datetime_series` ヘルパーを新設し、`get_games_data` および `get_results_data` でタイムゾーン表記（`+00:00`, `Z` 等）を除去して一貫した naive datetime にパース、`pull_games_from_remote` でローカル保存時に `played_at` を `YYYY-MM-DD HH:MM:SS` に正規化。(2) `src/views/stats.py`: 未同期一覧の日時パースを `clean_datetime_series` へ統一。(3) `tests/test_supabase_sync.py`: タイムゾーン混在日時の Pull および DataFrame 取得がクラッシュしないテスト（`test_mixed_timezones_pull_and_query_safety`）を追加。tests/run_tests.py 全65件 ALL PASS を確認。
- 2026-09-18: pull_games_from_remote における Decimal 型バインド不具合を修正。(1) `src/database2.py`: `sqlite3.register_adapter(Decimal, float)` を登録し、`game_participants` 挿入時の `point` 列および各数値列を明示的に型キャスト。(2) `tests/test_supabase_sync.py`: モックに Decimal 型を設定し Pull 処理の型適応を自動検証。tests/run_tests.py 全64件 ALL PASS を確認。
- 2026-09-18: 役満記録（yakuman_records）のオンライン双方向同期対応を実施。(1) `src/database2.py`: `push_games_to_remote` に該当対局の役満送信およびリモート側事前削除処理を追加、`pull_games_from_remote` にリモートからの役満受信およびローカル保存（`ON CONFLICT (id) DO NOTHING`）を追加。(2) `migrations/supabase_migration_v2.sql` に `yakuman_records` テーブルおよび3種の外部キーインデックス定義を追記。(3) `DESIGN.md` のデータモデルに 3.9 `yakuman_records` を追加。(4) `tests/test_supabase_sync.py` に役満同期のPush/Pull検証テストを追加し、`tests/run_tests.py` の全64件 ALL PASS（0 failed）を確認。

- 2026-09-17: ローカルDB（local_mahjong_v2_new.db）へ第3正規形準拠の新テーブル `yakuman_records` および3種の外部キーインデックスを作成。過去の役満対局5件（2024-01-04 ルイ:緑一色、2025-01-01 リョウト:大三元、2025-01-02 マサキ:四暗刻、2025-01-05 リョウト:大三元、2026-09-05 オッチャン:大三元[東2局3本場]）を特定し、正式にレコード登録を完了。全63件の自動テスト（tests/run_tests.py）が ALL PASS することを確認。
- 2026-09-13: オンラインDB（Supabase）の最新ルール7件（麻雀部v4、親族麻雀v4、連盟公式、Mリーグ等）および詳細設定（本場点・立直棒・ノーテン罰符・ダブロン・途中流局・レート換算・ハウスルール補足メモ等）をローカルDB（local_mahjong_v2_new.db）へ不可分反映。ローカル独自だった未同期5件を安全に削除し、ローカルとオンラインのルールテンプレート構成を完全一致させた。全63件の自動テスト（tests/run_tests.py）が ALL PASS することを確認。
- 2026-09-13: ローカルDB（local_mahjong_v2_new.db）およびオンラインDB（Supabase）の同期状態・二重記録・ルールの調査を実施。(1) ローカルDB内276試合の対局日時・参加者・素点照合により、重複登録（二重記録）は0件であることを確認。(2) ゲームIDはローカル・リモート共に旧整数IDは全廃されており、全件UUID v7に統一済み。(3) オンライン登録済みの27試合はローカルの同期済み27試合とUUID・内容ともに完全一致しており、IDズレによる二重記録は発生していない。(4) ルールテンプレートはローカル11件、リモート7件を検出。未同期のルール5件（一般10-30、ゴットー (5-10)、ノーウマ・オカなし、一般アリアリ（ゴットー）、最高位戦日本プロ麻雀協会）は全体同期実行により安全にUpsert同期可能であることを確認。
- 2026-09-09: データ管理および過去対局の局修正機能を新V2正規化スキーマ（UUID v7・`round_seats` 縦持ち）に完全追従・刷新。全テスト数を全58件から全63件（0 failed）へ拡充。(1) `src/database2.py`: 局修正用不可分置換API（`update_game_record_atomic`）、基本情報不可分更新API（`update_game_basic_info`）、CSV取込時のUUID自動解決およびウマオカpt自動算出（`import_games_from_df`）、局詳細CSV出力（`load_all_rounds` -> `get_rounds_data`）、DB更新直前の自動物理スナップショット退避（`backup_local_db_snapshot`）、およびオンラインへの不可分上書きPush（`push_games_to_remote`）を実装。(2) `src/views/round_edit.py`: UUID対応、ダブロン（複数和了）の入力・復元・連鎖再計算対応、10万点ゼロサム検証および差分プレビュー表示を実装。(3) `src/views/data_manage.py`: 局修正および基本情報編集UIの正式統合、オンライン環境（`IS_LOCAL == False`）における編集操作制限と案内メッセージ設置。(4) `tests/`: 局修正ダブロン再計算、CSV取込UUID解決、局詳細エクスポート、基本情報不可分更新の単体・統合テストを追加し全63件 ALL PASS を確認。
- 2026-09-09: 点数計算・対局進行・統計集計のエッジケースおよび不変量テストを徹底補強し、テスト数を全43件から全58件（0 failed）へ拡充。(1) `tests/test_calc.py` に端数切り上げツモ（40符の700/1300、400/700、1300オール）、七対子25符（400/800、1600、2400）、高符（50符）、および切り上げ満貫境界（4翻30符・3翻60符が原則通り7700点/11600点、4翻40符が満貫8000点/12000点）の検証テストを追加。(2) `tests/test_game_logic.py` に0点ちょうどのトビ境界テスト（0点未満終了ルールでの続行確認、0点以下終了ルールでのトビ確認）、および連続対局進行における点棒の10万点ゼロサム不変量テスト（`test_zero_sum_score_conservation_invariant`）を追加。(3) `tests/test_stats_and_transactions.py` にデータ空・和了0・放銃0時のゼロ除算耐性テスト（`test_zero_division_and_empty_stats_safety`）を追加。tests/run_tests.py 全58件 ALL PASS を確認。
- 2026-09-09: テストスイートの欠落・死蔵を解消し、テスト数を全38件から全43件へ拡充。(1) pytest fixture 依存で死蔵されていた `tests/test_database2.py` をスタンドアロン関数形式へ改修し現行V2スキーマ対応。(2) 新規 `tests/test_stats_and_transactions.py` を新設し、不可分保存トランザクション・ドラフト確実消去、半荘成績SQL集計、局スタッツSQL集計、およびグループ・ゲスト絞り込みフィルターの検証テストを追加。(3) `tests/run_tests.py` に両テストを統合し、全43件 ALL PASS（0 failed）を達成。
- 2026-09-08: AIエージェント段階的開示（Progressive Disclosure）向けドキュメント体系を再整備。(1) `src/README.md` のタイポを修正しV2スキーマ対応各モジュールの責務を明確化。(2) `scripts/README.md` に残存運用スクリプト5件（safety_hook, backup, check, sync等）の仕様・実行方法を網羅。(3) `archive/README.md` を新設し「AI探索不要」の原則と隔離内容を明記。(4) ルートの `README.md` を1行から正式ドキュメント（起動手順・テスト・全体マップ・開発ガイドライン）へ全面拡充。(5) `docs/AI_HANDOVER.md` の Directory Structure Map を最新のフォルダー構成に更新。tests/run_tests.py 全38件 ALL PASS を確認。
- 2026-09-08: 大規模開発（V2移行・同期エンジン・UI/グラフ最適化）完了に伴うフォルダー構造の整理および最新DBバックアップを実施。(1) 最新のローカル本番DB（local_mahjong_v2_new.db: 868KB）および旧V1バックアップを OneDrive (C:\Users\segu1\OneDrive\mahjong_personal\麻雀バックアップ\) へ安全にコピー退避。(2) 0バイト空DB（local_mahjong.db, mahjong_local.db, src/local_mahjong.db）および一時キャッシュの完全破棄。(3) 過去中間DB（archive/db/）、デバッグ用データ・スクリプト（archive/debug/）、検証ファイル群（archive/scratch/）、単発移行スクリプト群（archive/scripts/）を archive/ 配下に系統的に隔離・分類。scripts/ には日常運用スクリプト（safety_hook, backup, sync, check等）のみを保持。全38件のテスト（tests/run_tests.py）が ALL PASS することを確認。
- 2026-09-08: オンラインDB（PostgreSQL）で NUMERIC カラムが Decimal 型として返されることに起因する2つの不具合を修正。(1) 総合ポイント推移グラフで `Decimal is not JSON serializable` による描画破撻を解消するため、`database2.py` の `_fetch_df` および `get_results_data`、`stats.py` のチャート生成処理で `float` キャストを一貫して保証。(2) 相性マトリクスでデータ型不一致により `background_gradient` の着色が完全に無効化されていた問題を解消し、初期表示メンバーを五十音順から対戦数（試合数）上位5名に変更、0pt差を白とする正負対称カラーバー（`vmin=-max_abs, vmax=max_abs`）を適用。tests/run_tests.py 全38件 ALL PASS を確認。
- 2026-09-07: Supabase本番DBへ V2 スキーマ（UUID v7・完全縦持ち）を適用。旧全9テーブル（479レコード）をローカルに完全バックアップ（archive/supabase_v1_backup.json）後、オンラインに存在していた27件のみを選択的Push同期し、ローカルの249件はローカル限定として保護。app.py の参照DBパス修正および成績画面での未同期データ表示クラッシュを修正。tests/run_tests.py 全38件 ALL PASS を確認。
- 2026-09-07: 新DB構造（local_mahjong_v2_new.db）対応ブランチ `feature/app-v2-migration` を作成し、アプリ全面刷新仕様書 `docs/APPLICATION_V2_SPECIFICATION.md` を策定。
- 2026-09-05: 対局進行中にドラフト自動保存が呼ばれずデータ消失する不具合を修正。全アクション（リーチ・副露・和了・流局・チョンボ・Undo・修正）での保存トリガー、およびドラフト復元時の `normal` 画面固定・カスタムルール保持を実装。対局中断復元テスト（`tests/test_interruption_recovery.py`）を新設。
- 2026-08-25: AIエージェント用のプロジェクト固有ルール（`.gemini/rules/user_global.md`）の動作緩和と、重要操作の強制確認フック（`.gemini/hooks.json`, `scripts/safety_hook.py`）を導入。
- 2026-08-25: テスト用のgame_id 15を削除し、本番データ(元16)を15に繰り上げるDBメンテナンス（Supabase側）を実施。
- 2026-08-25: ファイルを src, tests, scripts, archive に分離整理。AI用の誘導仕組みを導入。
- 2026-08-25: UIの親番表示（★マーク）追加、西場サドンデス判定のメッセージ修正、ダブロン（multi_ron）時の距離計算バグを修正。過去データ（ゲームID 2〜15）の適用ルールを最新の親族麻雀ルール（アガリやめなし・飛びなし等）に統一するDB更新を実施。
- 2026-08-25: 対局画面（game.py）のUI操作ラグを解消するため、主要ボタンの処理を st.rerun() から on_click コールバック方式へ全面最適化。また、起動用batに MAHJONG_FORCE_LOCAL 環境変数を追加し、本番データと分離した安全なローカルDB開発環境を確立。