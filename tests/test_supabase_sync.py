import os
import sqlite3
import tempfile
from decimal import Decimal
from unittest.mock import MagicMock, patch
import database2 as db


def _setup_temp_local_db(tmp_dir: str) -> str:
    db_path = os.path.join(tmp_dir, "test_local.db")
    db.init_config(is_local=True, sqlite_path=db_path)
    db.init_local_db()
    return db_path


def test_selective_push_and_backup_protection():
    """sync_target=1 の対局のみ REST API で Push され、sync_target=0 は Push されないこと"""
    with tempfile.TemporaryDirectory() as tmp_dir:
        db_path = _setup_temp_local_db(tmp_dir)

        m1 = db.add_member("プレイヤーA")
        m2 = db.add_member("プレイヤーB")
        m3 = db.add_member("プレイヤーC")
        m4 = db.add_member("プレイヤーD")
        grp_id = db.add_group("テストグループ", "m_league")

        parts1 = [
            {"seat": 1, "member_id": m1, "player_name_snapshot": "プレイヤーA", "final_score": 40000, "rank": 1, "point": 50.0},
            {"seat": 2, "member_id": m2, "player_name_snapshot": "プレイヤーB", "final_score": 30000, "rank": 2, "point": 10.0},
            {"seat": 3, "member_id": m3, "player_name_snapshot": "プレイヤーC", "final_score": 20000, "rank": 3, "point": -10.0},
            {"seat": 4, "member_id": m4, "player_name_snapshot": "プレイヤーD", "final_score": 10000, "rank": 4, "point": -30.0},
        ]

        g1 = {
            "group_id": grp_id, "rule_id": "m_league", "rule_name_snapshot": "Mリーグ",
            "rule_config_snapshot": {}, "played_at": "2026-09-07 10:00:00",
            "sync_target": 1
        }
        gid1 = db.save_game_record(g1, parts1, [])

        g2 = {
            "group_id": grp_id, "rule_id": "m_league", "rule_name_snapshot": "Mリーグ",
            "rule_config_snapshot": {}, "played_at": "2026-09-07 11:00:00",
            "sync_target": 0
        }
        gid2 = db.save_game_record(g2, list(parts1), [])

        sent_calls = []

        def fake_sb_request(endpoint, method="GET", payload=None, params=None, extra_headers=None, timeout=15):
            sent_calls.append((endpoint, method, payload))
            return []

        with patch("database2.IS_LOCAL", True), \
             patch("database2.SQLITE_PATH", db_path), \
             patch("database2._sb_request", side_effect=fake_sb_request):

            pushed = db.push_games_to_remote()
            assert pushed == 1, f"Expected 1 pushed game, got {pushed}"

            conn = sqlite3.connect(db_path)
            c = conn.cursor()
            c.execute("SELECT is_synced FROM games WHERE game_id = ?", (gid1,))
            assert c.fetchone()[0] == 1, "gid1 (sync_target=1) should be marked is_synced=1"

            c.execute("SELECT is_synced FROM games WHERE game_id = ?", (gid2,))
            assert c.fetchone()[0] == 0, "gid2 (sync_target=0) should remain is_synced=0"
            conn.close()

            pushed_gids = [
                payload["game_id"]
                for endpoint, method, payload in sent_calls
                if endpoint == "games" and method == "POST" and isinstance(payload, dict)
            ]
            assert gid1 in pushed_gids, "gid1 should be sent to remote"
            assert gid2 not in pushed_gids, "gid2 (local only) must NOT be sent to remote"


def test_full_pull_restores_games():
    """リモートにあってローカルにない対局・役満記録が全件 Pull されること"""
    with tempfile.TemporaryDirectory() as tmp_dir:
        db_path = _setup_temp_local_db(tmp_dir)

        remote_gid = db.generate_uuid7()
        remote_yid = db.generate_uuid7()

        remote_tables = {
            "games": [{
                "game_id": remote_gid,
                "played_at": "2026-09-07 12:00:00",
                "group_id": "all",
                "rule_name_snapshot": "Mリーグ",
                "rule_config_snapshot": {},
                "game_mode": "detail"
            }],
            "game_participants": [
                {"game_id": remote_gid, "seat": 1, "member_id": "m1", "player_name_snapshot": "プレイヤーA", "final_score": 35000, "rank": 1, "point": Decimal("55.0"), "was_group_member": 1},
                {"game_id": remote_gid, "seat": 2, "member_id": "m2", "player_name_snapshot": "プレイヤーB", "final_score": 25000, "rank": 2, "point": Decimal("5.0"), "was_group_member": 1},
                {"game_id": remote_gid, "seat": 3, "member_id": "m3", "player_name_snapshot": "プレイヤーC", "final_score": 22000, "rank": 3, "point": Decimal("-18.0"), "was_group_member": 1},
                {"game_id": remote_gid, "seat": 4, "member_id": "m4", "player_name_snapshot": "プレイヤーD", "final_score": 18000, "rank": 4, "point": Decimal("-42.0"), "was_group_member": 1},
            ],
            "rounds": [],
            "round_seats": [],
            "yakuman_records": [{
                "id": remote_yid,
                "game_id": remote_gid,
                "round_id": None,
                "member_id": "m1",
                "yakuman_name": "国士無双",
                "created_at": "2026-09-07 12:30:00"
            }],
        }

        def fake_fetch_all(table_name, select="*", order=None):
            return remote_tables.get(table_name, [])

        with patch("database2.IS_LOCAL", True), \
             patch("database2.SQLITE_PATH", db_path), \
             patch("database2._sb_fetch_all", side_effect=fake_fetch_all):

            pulled = db.pull_games_from_remote(auto_backup=True)
            assert pulled == 1, f"Expected 1 pulled game, got {pulled}"

            conn = sqlite3.connect(db_path)
            c = conn.cursor()
            c.execute("SELECT COUNT(*) FROM games WHERE game_id = ?", (remote_gid,))
            assert c.fetchone()[0] == 1
            c.execute("SELECT COUNT(*) FROM game_participants WHERE game_id = ?", (remote_gid,))
            assert c.fetchone()[0] == 4
            c.execute("SELECT point FROM game_participants WHERE game_id = ? AND seat = 1", (remote_gid,))
            assert c.fetchone()[0] == 55.0
            c.execute("SELECT yakuman_name FROM yakuman_records WHERE game_id = ?", (remote_gid,))
            row = c.fetchone()
            assert row is not None and row[0] == "国士無双"
            conn.close()


def test_yakuman_records_sync_push():
    """ローカルの役満記録が正しく REST API 経由でリモートへ Push されること"""
    with tempfile.TemporaryDirectory() as tmp_dir:
        db_path = _setup_temp_local_db(tmp_dir)

        m1 = db.add_member("役満太郎")
        m2 = db.add_member("プレイヤーB")
        m3 = db.add_member("プレイヤーC")
        m4 = db.add_member("プレイヤーD")
        grp_id = db.add_group("テストグループ", "m_league")

        g1 = {
            "group_id": grp_id, "rule_id": "m_league", "rule_name_snapshot": "Mリーグ",
            "rule_config_snapshot": {}, "played_at": "2026-09-18 10:00:00",
            "sync_target": 1
        }
        parts1 = [
            {"seat": 1, "member_id": m1, "player_name_snapshot": "役満太郎", "final_score": 60000, "rank": 1, "point": 80.0},
            {"seat": 2, "member_id": m2, "player_name_snapshot": "プレイヤーB", "final_score": 25000, "rank": 2, "point": 5.0},
            {"seat": 3, "member_id": m3, "player_name_snapshot": "プレイヤーC", "final_score": 10000, "rank": 3, "point": -30.0},
            {"seat": 4, "member_id": m4, "player_name_snapshot": "プレイヤーD", "final_score": 5000, "rank": 4, "point": -55.0},
        ]
        gid = db.save_game_record(g1, parts1, [])

        yid = db.generate_uuid7()
        conn = sqlite3.connect(db_path)
        c = conn.cursor()
        c.execute("""
            INSERT INTO yakuman_records (id, game_id, round_id, member_id, yakuman_name)
            VALUES (?, ?, NULL, ?, ?)
        """, (yid, gid, m1, "大三元"))
        conn.commit()
        conn.close()

        sent_calls = []

        def fake_sb_request(endpoint, method="GET", payload=None, params=None, extra_headers=None, timeout=15):
            sent_calls.append((endpoint, method, payload))
            return []

        with patch("database2.IS_LOCAL", True), \
             patch("database2.SQLITE_PATH", db_path), \
             patch("database2._sb_request", side_effect=fake_sb_request):

            pushed = db.push_games_to_remote([gid])
            assert pushed == 1

            yakuman_posts = [
                payload
                for endpoint, method, payload in sent_calls
                if endpoint == "yakuman_records" and method == "POST"
            ]
            assert len(yakuman_posts) == 1, "yakuman_records should be pushed to remote"
            y_row = yakuman_posts[0][0]
            assert y_row["id"] == yid
            assert y_row["game_id"] == gid
            assert y_row["member_id"] == m1
            assert y_row["yakuman_name"] == "大三元"


def test_mixed_timezones_pull_and_query_safety():
    """タイムゾーン付き日時とタイムゾーンなし日時が混在しても get_games_data や get_results_data がクラッシュしないこと"""
    with tempfile.TemporaryDirectory() as tmp_dir:
        db_path = _setup_temp_local_db(tmp_dir)
        remote_gid = db.generate_uuid7()

        m1 = db.add_member("プレイヤーA")
        m2 = db.add_member("プレイヤーB")
        m3 = db.add_member("プレイヤーC")
        m4 = db.add_member("プレイヤーD")
        grp_id = db.add_group("テストグループ", "m_league")

        g1 = {
            "group_id": grp_id, "rule_id": "m_league", "rule_name_snapshot": "Mリーグ",
            "rule_config_snapshot": {}, "played_at": "2026-09-18 10:00:00",
            "sync_target": 1
        }
        parts1 = [
            {"seat": 1, "member_id": m1, "player_name_snapshot": "プレイヤーA", "final_score": 40000, "rank": 1, "point": 50.0},
            {"seat": 2, "member_id": m2, "player_name_snapshot": "プレイヤーB", "final_score": 30000, "rank": 2, "point": 10.0},
            {"seat": 3, "member_id": m3, "player_name_snapshot": "プレイヤーC", "final_score": 20000, "rank": 3, "point": -10.0},
            {"seat": 4, "member_id": m4, "player_name_snapshot": "プレイヤーD", "final_score": 10000, "rank": 4, "point": -30.0},
        ]
        db.save_game_record(g1, parts1, [])

        remote_tables = {
            "games": [{
                "game_id": remote_gid,
                "played_at": "2026-09-18 12:00:00+00:00",
                "group_id": "all",
                "rule_name_snapshot": "Mリーグ",
                "rule_config_snapshot": {},
                "game_mode": "detail"
            }],
            "game_participants": [
                {"game_id": remote_gid, "seat": 1, "member_id": m1, "player_name_snapshot": "プレイヤーA", "final_score": 35000, "rank": 1, "point": Decimal("55.0"), "was_group_member": 1},
                {"game_id": remote_gid, "seat": 2, "member_id": m2, "player_name_snapshot": "プレイヤーB", "final_score": 25000, "rank": 2, "point": Decimal("5.0"), "was_group_member": 1},
                {"game_id": remote_gid, "seat": 3, "member_id": m3, "player_name_snapshot": "プレイヤーC", "final_score": 22000, "rank": 3, "point": Decimal("-18.0"), "was_group_member": 1},
                {"game_id": remote_gid, "seat": 4, "member_id": m4, "player_name_snapshot": "プレイヤーD", "final_score": 18000, "rank": 4, "point": Decimal("-42.0"), "was_group_member": 1},
            ],
            "rounds": [],
            "round_seats": [],
            "yakuman_records": [],
        }

        def fake_fetch_all(table_name, select="*", order=None):
            return remote_tables.get(table_name, [])

        with patch("database2.IS_LOCAL", True), \
             patch("database2.SQLITE_PATH", db_path), \
             patch("database2._sb_fetch_all", side_effect=fake_fetch_all):

            pulled = db.pull_games_from_remote(auto_backup=False)
            assert pulled == 1

            conn = sqlite3.connect(db_path)
            c = conn.cursor()
            c.execute("SELECT played_at FROM games WHERE game_id = ?", (remote_gid,))
            saved_date_str = c.fetchone()[0]
            assert saved_date_str == "2026-09-18 12:00:00"

            # 強制的に +00:00 混在状態を作っても DataFrame 取得が落ちないこと
            c.execute("UPDATE games SET played_at = '2026-09-18 12:00:00+00:00' WHERE game_id = ?", (remote_gid,))
            conn.commit()
            conn.close()

            df_games = db.get_games_data()
            assert len(df_games) == 2
            assert df_games["date"].dtype.kind == "M"

            df_results = db.get_results_data()
            assert len(df_results) == 8
            assert df_results["date"].dtype.kind == "M"


def test_pull_preserves_local_unsynced_edits():
    """ローカルで編集済み・未送信（sync_target=1, is_synced=0）の対局が Pull で上書き消失しないこと"""
    with tempfile.TemporaryDirectory() as tmp_dir:
        db_path = _setup_temp_local_db(tmp_dir)

        m1 = db.add_member("プレイヤーA")
        m2 = db.add_member("プレイヤーB")
        m3 = db.add_member("プレイヤーC")
        m4 = db.add_member("プレイヤーD")
        grp_id = db.add_group("テストグループ", "m_league")

        local_parts = [
            {"seat": 1, "member_id": m1, "player_name_snapshot": "プレイヤーA", "final_score": 45000, "rank": 1, "point": 55.0},
            {"seat": 2, "member_id": m2, "player_name_snapshot": "プレイヤーB", "final_score": 25000, "rank": 2, "point": 5.0},
            {"seat": 3, "member_id": m3, "player_name_snapshot": "プレイヤーC", "final_score": 20000, "rank": 3, "point": -10.0},
            {"seat": 4, "member_id": m4, "player_name_snapshot": "プレイヤーD", "final_score": 10000, "rank": 4, "point": -50.0},
        ]
        gid = db.save_game_record({
            "group_id": grp_id, "rule_name_snapshot": "Mリーグ",
            "rule_config_snapshot": {}, "played_at": "2026-09-20 10:00:00",
            "sync_target": 1
        }, local_parts, [])

        # リモート側に同じ game_id で古い点数が存在する状況を再現
        remote_tables = {
            "games": [{
                "game_id": gid,
                "played_at": "2026-09-20 10:00:00",
                "group_id": grp_id,
                "rule_name_snapshot": "Mリーグ",
                "rule_config_snapshot": {},
                "game_mode": "detail"
            }],
            "game_participants": [
                {"game_id": gid, "seat": 1, "member_id": m1, "player_name_snapshot": "プレイヤーA", "final_score": 25000, "rank": 1, "point": 0.0, "was_group_member": 1},
                {"game_id": gid, "seat": 2, "member_id": m2, "player_name_snapshot": "プレイヤーB", "final_score": 25000, "rank": 2, "point": 0.0, "was_group_member": 1},
                {"game_id": gid, "seat": 3, "member_id": m3, "player_name_snapshot": "プレイヤーC", "final_score": 25000, "rank": 3, "point": 0.0, "was_group_member": 1},
                {"game_id": gid, "seat": 4, "member_id": m4, "player_name_snapshot": "プレイヤーD", "final_score": 25000, "rank": 4, "point": 0.0, "was_group_member": 1},
            ],
            "rounds": [],
            "round_seats": [],
            "yakuman_records": [],
        }

        with patch("database2.IS_LOCAL", True), \
             patch("database2.SQLITE_PATH", db_path), \
             patch("database2._sb_fetch_all", side_effect=lambda t, **kw: remote_tables.get(t, [])):

            pulled = db.pull_games_from_remote(auto_backup=False)
            assert pulled == 0, "Unsynced local game must be skipped during Pull"

            conn = sqlite3.connect(db_path)
            c = conn.cursor()
            c.execute("SELECT final_score FROM game_participants WHERE game_id = ? AND seat = 1", (gid,))
            assert c.fetchone()[0] == 45000, "Local unsynced score must not be overwritten by remote"
            c.execute("SELECT is_synced FROM games WHERE game_id = ?", (gid,))
            assert c.fetchone()[0] == 0, "Local unsynced flag must remain 0"
            conn.close()


def test_pull_backup_is_read_only_on_remote():
    """pull_backup_from_remote() がリモートに対して GET のみ発行し、書き込みを行わないこと"""
    with tempfile.TemporaryDirectory() as tmp_dir:
        db_path = _setup_temp_local_db(tmp_dir)
        methods_called = []

        def fake_sb_request(endpoint, method="GET", payload=None, params=None, extra_headers=None, timeout=15):
            methods_called.append((endpoint, method))
            return []

        with patch("database2.IS_LOCAL", True), \
             patch("database2.SQLITE_PATH", db_path), \
             patch("database2._sb_request", side_effect=fake_sb_request):

            res = db.pull_backup_from_remote()
            assert res["pulled"] == 0
            assert len(methods_called) > 0
            assert all(m == "GET" for _, m in methods_called), f"Non-GET request detected: {methods_called}"


def test_push_interlock_rejects_broken_zero_sum():
    """持ち点合計が規定値（100,000点）と一致しない対局は Push 前インターロックで中断されること"""
    with tempfile.TemporaryDirectory() as tmp_dir:
        db_path = _setup_temp_local_db(tmp_dir)

        m1 = db.add_member("A")
        m2 = db.add_member("B")
        m3 = db.add_member("C")
        m4 = db.add_member("D")
        broken_parts = [
            {"seat": 1, "member_id": m1, "player_name_snapshot": "A", "final_score": 50000, "rank": 1, "point": 50.0},
            {"seat": 2, "member_id": m2, "player_name_snapshot": "B", "final_score": 30000, "rank": 2, "point": 10.0},
            {"seat": 3, "member_id": m3, "player_name_snapshot": "C", "final_score": 20000, "rank": 3, "point": -10.0},
            {"seat": 4, "member_id": m4, "player_name_snapshot": "D", "final_score": 10000, "rank": 4, "point": -50.0},
        ]
        gid = db.save_game_record({
            "group_id": "all", "rule_name_snapshot": "Mリーグ",
            "rule_config_snapshot": {}, "played_at": "2026-09-21 10:00:00",
            "sync_target": 1
        }, broken_parts, [])

        mock_req = MagicMock()
        with patch("database2.IS_LOCAL", True), \
             patch("database2.SQLITE_PATH", db_path), \
             patch("database2._sb_request", mock_req):

            raised = False
            try:
                db.push_games_to_remote([gid])
            except ValueError as e:
                raised = "持ち点合計" in str(e)
            assert raised, "Push interlock should raise ValueError for broken zero-sum"
            assert mock_req.call_count == 0, "Remote API must not be called when interlock fails"


def test_offline_connectivity_check_returns_false_fast():
    """オフラインや設定未初期化時に check_connectivity() が例外を投げずに False を返すこと"""
    with patch("database2._sb_request", side_effect=RuntimeError("offline")):
        assert db.check_connectivity(timeout=1) is False


def test_pull_uses_deterministic_primary_key_ordering():
    """Pull 時の _sb_fetch_all 呼び出しが主キーを含む決定的なソート順を指定していること"""
    with tempfile.TemporaryDirectory() as tmp_dir:
        db_path = _setup_temp_local_db(tmp_dir)
        remote_gid = db.generate_uuid7()

        remote_tables = {
            "games": [{
                "game_id": remote_gid,
                "played_at": "2026-12-30 12:00:00",
                "group_id": "all",
                "rule_name_snapshot": "Mリーグ",
                "rule_config_snapshot": {},
                "game_mode": "detail",
            }],
            "game_participants": [],
            "rounds": [],
            "round_seats": [],
            "yakuman_records": [],
            "members": [],
            "groups": [],
            "group_memberships": [],
            "rule_templates": [],
        }

        game_orders = {}
        master_orders = {}

        def make_fake_fetch(store):
            def fake_fetch(table_name, select="*", order=None):
                store[table_name] = order
                return remote_tables.get(table_name, [])
            return fake_fetch

        with patch("database2.IS_LOCAL", True), \
             patch("database2.SQLITE_PATH", db_path), \
             patch("database2._sb_fetch_all", side_effect=make_fake_fetch(game_orders)):
            pulled = db.pull_games_from_remote(auto_backup=False)
            assert pulled == 1

        assert game_orders == {
            "games": "game_id.asc",
            "game_participants": "game_id.asc,seat.asc",
            "rounds": "round_index.asc,round_id.asc",
            "round_seats": "round_id.asc,seat.asc",
            "yakuman_records": "id.asc",
        }, f"Unexpected game fetch ordering: {game_orders}"

        with patch("database2.IS_LOCAL", True), \
             patch("database2.SQLITE_PATH", db_path), \
             patch("database2._sb_fetch_all", side_effect=make_fake_fetch(master_orders)):
            db.pull_masters_from_remote()

        assert master_orders == {
            "members": "member_id.asc",
            "groups": "group_id.asc",
            "group_memberships": "group_id.asc,member_id.asc",
            "rule_templates": "rule_id.asc",
        }, f"Unexpected master fetch ordering: {master_orders}"
