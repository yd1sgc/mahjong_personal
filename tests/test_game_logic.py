import sys
import streamlit as st
import game_logic

class TestGameLogic:
    def setup_method(self):
        st.session_state.clear()
        cfg = {
            "basic": {"init_score": 25000},
            "detail": {
                "noten_bappu_pt": 3000,
                "mangan_base_pt": 8000,
                "chombo_rule": "mangan_pay",
                "renchan_rule": "tenpai"
            }
        }
        st.session_state.current_rule_config = cfg
        gs = game_logic.GameState(["P1", "P2", "P3", "P4"], 25000, cfg)
        st.session_state.game_state = gs
        st.session_state.game_active = True

    def test_ryukyoku_default_bappu(self):
        self.setup_method()
        st.session_state.game_state.round_history.append({
            "kyoku_name": "東1局",
            "win_type": "ryukyoku",
            "tenpai": ["P1", "P2"]
        })
        st.session_state.game_state.recalculate_state()
        # テンパイ2人、ノーテン2人。1人1500点移動
        assert st.session_state.game_state.scores["P1"] == 26500
        assert st.session_state.game_state.scores["P3"] == 23500
        
    def test_ryukyoku_custom_bappu(self):
        self.setup_method()
        # 罰符を 4000 に変更
        st.session_state.current_rule_config["detail"]["noten_bappu_pt"] = 4000
        st.session_state.game_state.round_history.append({
            "kyoku_name": "東1局",
            "win_type": "ryukyoku",
            "tenpai": ["P1"] # 1人テンパイ
        })
        st.session_state.game_state.recalculate_state()
        # テンパイ1人に4000、他3人が-1333 (4000 // 3 = 1333)
        assert st.session_state.game_state.scores["P1"] == 29000
        assert st.session_state.game_state.scores["P2"] == 23667

    def test_chombo_mangan_pay(self):
        self.setup_method()
        st.session_state.game_state.round_history.append({
            "kyoku_name": "東1局",
            "win_type": "chombo",
            "winner": "P2" # 子のチョンボ
        })
        st.session_state.game_state.recalculate_state()
        # 子が親(P1)に4000、子(P3,P4)に2000
        assert st.session_state.game_state.scores["P2"] == 17000
        assert st.session_state.game_state.scores["P1"] == 29000
        assert st.session_state.game_state.scores["P3"] == 27000

    def test_chombo_custom_mangan_base(self):
        self.setup_method()
        st.session_state.current_rule_config["detail"]["mangan_base_pt"] = 12000
        st.session_state.game_state.round_history.append({
            "kyoku_name": "東1局",
            "win_type": "chombo",
            "winner": "P1" # 親のチョンボ
        })
        st.session_state.game_state.recalculate_state()
        # 親が子全員に 12000 // 2 = 6000 支払い (合計 18000)
        assert st.session_state.game_state.scores["P1"] == 7000
        assert st.session_state.game_state.scores["P2"] == 31000

    def test_check_game_end_tobi(self):
        self.setup_method()
        st.session_state.game_state.scores["P4"] = -100
        # tobi_end: under_zero (default) -> should return tobi reason
        res = st.session_state.game_state.check_game_end()
        assert res is not None
        assert "飛び終了" in res

    def test_check_game_end_tobi_boundary_zero(self):
        """0点ちょうどのトビ境界値テスト (under_zero / zero_or_less)"""
        self.setup_method()
        # 1. under_zero (0点未満で終了): 0点ちょうどは続行可能
        st.session_state.current_rule_config["detail"]["tobi_end"] = "under_zero"
        st.session_state.game_state.scores["P4"] = 0
        assert st.session_state.game_state.check_game_end() is None

        # -100点で終了
        st.session_state.game_state.scores["P4"] = -100
        res = st.session_state.game_state.check_game_end()
        assert res is not None and "飛び終了" in res

        # 2. zero_or_less (0点以下で終了): 0点ちょうどで終了
        st.session_state.current_rule_config["detail"]["tobi_end"] = "zero_or_less"
        st.session_state.game_state.scores["P4"] = 0
        res = st.session_state.game_state.check_game_end()
        assert res is not None and "飛び終了" in res

    def test_zero_sum_score_conservation_invariant(self):
        """リーチ・流局・和了・チョンボ・Undoを通じ、総点（持ち点合計＋供託）が10万点を維持する不変量テスト"""
        self.setup_method()
        gs = st.session_state.game_state

        def assert_100k():
            total = sum(gs.scores.values()) + gs.riichi_stick * 1000
            assert total == 100000, f"Score conservation broken: total={total}, scores={gs.scores}, stick={gs.riichi_stick}"

        assert_100k()

        # 1. P1リーチ宣言
        gs.declare_riichi("P1")
        assert_100k()

        # 2. 流局（P1, P2テンパイ）
        gs.apply_ryukyoku(["P1", "P2"])
        assert_100k()

        # 3. 東1局1本場: P2リーチ宣言
        gs.declare_riichi("P2")
        assert_100k()

        # 4. P3が放銃、P1がロン和了（3900点 + 供託2本回収 + 1本場300点）
        gs.apply_win("P1", "ron", {"total": 3900}, loser="P3")
        assert_100k()

        # 5. 東1局2本場: P4ツモ和了 (2000オール + 2本場)
        gs.apply_win("P4", "tsumo", {"total": 6000})
        assert_100k()

        # 6. P3チョンボ (満貫払い)
        gs.apply_chombo("P3")
        assert_100k()

        # 7. Undo で巻き戻し
        assert gs.undo_last() is True
        assert_100k()

    def test_check_game_end_agari_yame(self):
        self.setup_method()
        st.session_state.game_state.round_idx = 7 # 南4局
        st.session_state.game_state.scores = {"P1": 31000, "P2": 25000, "P3": 24000, "P4": 20000}
        st.session_state.current_rule_config["basic"]["return_score"] = 30000
        st.session_state.current_rule_config["detail"]["agari_yame"] = True
        # P4が親だが、トップはP1のケース -> P4和了でも終了しない。ここではP4(親)がトップになったケースを作る。
        st.session_state.game_state.scores = {"P1": 25000, "P2": 25000, "P3": 20000, "P4": 31000}
        # 親が和了した履歴を作る
        st.session_state.game_state.round_history = [{
            "kyoku_name": "南4局",
            "win_type": "ron",
            "winner": "P4",
            "loser": "P1",
            "score": 1000
        }]
        res = st.session_state.game_state.check_game_end()
        assert res is not None
        assert "アガリやめ" in res

    def test_check_game_end_west_extension_sudden_death(self):
        self.setup_method()
        st.session_state.game_state.round_idx = 7 # 南4局終了時
        st.session_state.game_state.scores = {"P1": 29000, "P2": 28000, "P3": 23000, "P4": 20000}
        st.session_state.current_rule_config["detail"]["west_extension"] = "under_30000"
        st.session_state.current_rule_config["basic"]["return_score"] = 30000
        # トップが30000未満なので西入するはず（Noneを返す）
        res = st.session_state.game_state.check_game_end()
        assert res is None

        # 西1局（round_idx=8）でトップが30000を超えた場合
        st.session_state.game_state.round_idx = 8
        st.session_state.game_state.scores["P1"] = 32000
        res = st.session_state.game_state.check_game_end()
        assert res is not None
        assert "サドンデス終了" in res or "終了" in res

    def test_apply_mid_ryukyoku(self):
        self.setup_method()
        st.session_state.current_rule_config["detail"]["kyushu"] = "renchan"
        st.session_state.game_state.apply_mid_ryukyoku("kyushu")
        # renchanなら本場が1つ増え、局は進まない
        assert st.session_state.game_state.honba == 1
        assert st.session_state.game_state.round_idx == 0

        # ryukyoku設定なら親流れ（局が進む）
        self.setup_method()
        st.session_state.current_rule_config["detail"]["kyushu"] = "ryukyoku"
        st.session_state.game_state.apply_mid_ryukyoku("kyushu")
        assert st.session_state.game_state.honba == 1
        assert st.session_state.game_state.round_idx == 1

    def test_apply_multi_win_dubron_kyotaku(self):
        self.setup_method()
        st.session_state.game_state.round_history.append({
            "kyoku_name": "東1局",
            "win_type": "ryukyoku",
            "tenpai": ["P1", "P2", "P3", "P4"],
            "riichi_players": ["P1"] # P1がリーチして流局した（供託1本持ち越し）
        })
        st.session_state.game_state.recalculate_state()
        
        # P3が放銃、P1(親)とP2がダブロン
        wins_data = [
            {"winner": "P1", "points_data": {"total": 5800}},
            {"winner": "P2", "points_data": {"total": 3900}}
        ]
        st.session_state.game_state.apply_multi_win(wins_data, loser="P3")
        # 上家取り: 放銃者P3から見て、順番は P4 -> P1 -> P2。このうち和了者はP1とP2なので、P1が一番近い(上家)。
        # P1に供託が入るはず。
        # 1本場なので、各和了点に+300点が加算される
        assert st.session_state.game_state.scores["P3"] == 25000 - 5800 - 300 - 3900 - 300
        assert st.session_state.game_state.scores["P1"] == 25000 + 5800 + 300 + 1000 - 1000 # 供託含む。直前リーチで-1000
        assert st.session_state.game_state.scores["P2"] == 25000 + 3900 + 300
        # 親(P1)が和了したので連荘するはず
        assert st.session_state.game_state.round_idx == 0
        assert st.session_state.game_state.honba == 2 # 1本場からさらに連荘で2本場へ

    def test_renchan_rule(self):
        self.setup_method()
        st.session_state.current_rule_config["detail"]["renchan_rule"] = "agari"
        # テンパイ流局の場合、アガリ連荘なら親流れになるはず
        # 親はP1
        st.session_state.game_state.apply_ryukyoku(["P1", "P2"])
        assert st.session_state.game_state.round_idx == 1 # 局が進む

        self.setup_method()
        st.session_state.current_rule_config["detail"]["renchan_rule"] = "tenpai"
        # テンパイ連荘なら連荘するはず
        st.session_state.game_state.apply_ryukyoku(["P1", "P2"])
        assert st.session_state.game_state.round_idx == 0 # 局は進まない
        assert st.session_state.game_state.honba == 1

    def test_draft_autosave_and_restore(self):
        self.setup_method()
        saved_payloads = []
        import database2 as db
        original_save = getattr(db, "save_draft", None)
        try:
            db.save_draft = lambda payload: saved_payloads.append(payload)
            # 1. リーチ宣言でドラフト保存されること
            st.session_state.game_state.declare_riichi("P2")
            assert len(saved_payloads) >= 1
            last_draft = saved_payloads[-1]
            assert "game_state_data" in last_draft
            assert "current_rule_config" in last_draft
            assert last_draft.get("view") == "game"
            assert last_draft.get("input_mode") == "normal"

            # 2. 和了でドラフト保存されること
            st.session_state.game_state.apply_win("P1", "ron", {"total": 3900}, loser="P2")
            assert len(saved_payloads) >= 2
            draft_after_win = saved_payloads[-1]
            assert draft_after_win.get("view") == "game"
            assert draft_after_win.get("input_mode") == "normal"

            # 3. セッションをクリアしてドラフトから復元できること
            st.session_state.clear()
            assert "game_state" not in st.session_state
            assert "current_rule_config" not in st.session_state

            game_logic.restore_state_from_draft(draft_after_win)
            assert "game_state" in st.session_state
            assert isinstance(st.session_state.game_state, game_logic.GameState)
            assert st.session_state.game_state.scores["P1"] == 25000 + 3900 + 1000  # 供託1本含む
            assert st.session_state.current_rule_config["detail"]["noten_bappu_pt"] == 3000
        finally:
            if original_save is not None:
                db.save_draft = original_save

    def test_build_v2_payload_multi_ron_kyotaku_and_chombo_zero_sum(self):
        """build_v2_game_payload でダブロン供託加算とチョンボ親/子精算のゼロサムが成立すること"""
        # 1. ダブロン + 持ち越し供託1本 + 当該局リーチ1本
        self.setup_method()
        gs = st.session_state.game_state
        gs.round_history = [
            {
                "kyoku_name": "東1局",
                "win_type": "ryukyoku",
                "tenpai": ["P1", "P2", "P3", "P4"],
                "riichi": ["P1"],
                "furo": [],
            },
            {
                "kyoku_name": "東1局",
                "win_type": "multi_ron",
                "winner": "P1",
                "loser": "P3",
                "score": 0,
                "multi_wins": [
                    {"winner": "P1", "points_data": {"total": 5800}},
                    {"winner": "P2", "points_data": {"total": 3900}},
                ],
                "riichi": ["P4"],
                "furo": [],
                "tenpai": [],
            },
        ]
        gs.recalculate_state()
        payload = game_logic.build_v2_game_payload(
            game_state=gs,
            players=gs.players,
            scores=gs.scores,
            group_id="g1",
            rule_id="r1",
            rule_config=gs.rule_config,
        )
        r2_seats = {s["seat"]: s for s in payload["rounds"][1]["seats"]}
        # P3放銃に対する頭ハネはP1（席1）。供託2本（+2000）がP1に加算される
        assert r2_seats[1]["kyotaku_point"] == 2000
        assert r2_seats[2]["kyotaku_point"] == 0
        assert r2_seats[4]["kyotaku_point"] == -1000
        # round_seats 収支の合計が最終スコア増分と完全一致する
        for idx, p in enumerate(gs.players, start=1):
            total_delta = sum(rd["seats"][idx - 1]["score_delta"] for rd in payload["rounds"])
            assert gs.init_score + total_delta == gs.scores[p], f"Mismatch for {p}: {gs.init_score + total_delta} != {gs.scores[p]}"

        # 2. 親チョンボ (mangan_base=8000 -> 親 -12000, 子各 +4000, 合計 0)
        self.setup_method()
        gs = st.session_state.game_state
        gs.apply_chombo("P1")
        payload_oya = game_logic.build_v2_game_payload(gs, gs.players, gs.scores, "g1", "r1", gs.rule_config)
        seats_oya = {s["seat"]: s for s in payload_oya["rounds"][0]["seats"]}
        assert seats_oya[1]["penalty_point"] == -12000
        assert seats_oya[2]["penalty_point"] == 4000
        assert seats_oya[3]["penalty_point"] == 4000
        assert seats_oya[4]["penalty_point"] == 4000
        assert sum(s["score_delta"] for s in seats_oya.values()) == 0

        # 3. 子チョンボ (P2 -> 子 -8000, 親P1 +4000, 他子P3/P4 +2000, 合計 0)
        self.setup_method()
        gs = st.session_state.game_state
        gs.apply_chombo("P2")
        payload_ko = game_logic.build_v2_game_payload(gs, gs.players, gs.scores, "g1", "r1", gs.rule_config)
        seats_ko = {s["seat"]: s for s in payload_ko["rounds"][0]["seats"]}
        assert seats_ko[2]["penalty_point"] == -8000
        assert seats_ko[1]["penalty_point"] == 4000
        assert seats_ko[3]["penalty_point"] == 2000
        assert seats_ko[4]["penalty_point"] == 2000
        assert sum(s["score_delta"] for s in seats_ko.values()) == 0

        # 4. pt_penalty ルールのチョンボ (点棒移動なし, is_loser=1 のみ)
        self.setup_method()
        gs = st.session_state.game_state
        gs.rule_config["detail"]["chombo_rule"] = "pt_penalty"
        gs.apply_chombo("P2")
        payload_pt = game_logic.build_v2_game_payload(gs, gs.players, gs.scores, "g1", "r1", gs.rule_config)
        seats_pt = {s["seat"]: s for s in payload_pt["rounds"][0]["seats"]}
        assert all(s["penalty_point"] == 0 for s in seats_pt.values())
        assert seats_pt[2]["is_loser"] == 1
        assert seats_pt[1]["is_loser"] == 0
