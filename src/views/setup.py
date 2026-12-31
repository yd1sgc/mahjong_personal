import cache_utils
import streamlit as st
def _set_view(v):
    import streamlit as st
    st.session_state.view = v

from datetime import datetime
import database2 as db
import calc
import game_logic
from constants import MEMBERS, INIT_SCORE, generate_rule_description


def _show_rules_expander(rule_config=None):
    with st.expander(" 適用中の詳細ルール確認"):
        rule_desc = generate_rule_description(rule_config)
        for category, rules in rule_desc.items():
            st.markdown(f"**{category}**  \n" + "  \n".join(rules))
            st.write("")



def show_setup():
    draft = st.session_state.get("draft_data")
    if draft and draft.get("game_active") and draft.get("game_mode") == "detail":
        draft_time = st.session_state.get("draft_time")
        time_str = draft_time.strftime("%m/%d %H:%M") if draft_time else "不明"
        st.warning(f"{time_str} の対局が中断されています。再開しますか？")
        cr, cd = st.columns(2)
        with cr:
            if st.button("再開する", type="primary", use_container_width=True, key="draft_resume"):
                for k, v in draft.items():
                    if k == "game_state_data":
                        st.session_state.game_state = game_logic.GameState.from_dict(v)
                    else:
                        st.session_state[k] = v
                st.session_state["draft_data"] = None
                st.session_state["draft_time"] = None
                st.rerun()
            if st.button("破棄する", use_container_width=True, key="draft_discard"):
                db.delete_draft()
                st.session_state["draft_data"] = None
                st.session_state["draft_time"] = None
                st.rerun()
        st.divider()

    st.write("")
    st.write("")
    _, c_center, _ = st.columns([1, 2, 1])
    with c_center:
        st.button(" ホーム", use_container_width=True, key="setup_back_home", on_click=_set_view, args=("home",))

    # ── グループ＆ルール選択 ──────────────────────────────────
    groups = cache_utils.get_groups()
    all_rules = cache_utils.get_rule_templates()
    
    def _rule_label(r):
        tag = "公式" if r.get("kind") == "official" else "カスタム"
        return f"【{tag}】{r['rule_name']}"

    rule_map = {r["rule_id"]: _rule_label(r) for r in all_rules}
    rule_config_map = {r["rule_id"]: r.get("config", {}) for r in all_rules}

    formatted_groups = []
    for g in groups:
        d_id = g.get("display_id", "G--")
        g_copy = dict(g)
        g_copy["group_name_disp"] = f"[{d_id}] {g['group_name']}"
        formatted_groups.append(g_copy)

    group_options = [
        {"group_id": "none", "group_name": "--- グループを選択してください ---", "group_name_disp": "--- グループを選択してください ---", "members": []},
        {"group_id": "all", "group_name": " グループ指定なし（クイック対局）", "group_name_disp": " グループ指定なし（クイック対局）", "members": [], "default_rule_id": "rule_shinseki"}
    ] + formatted_groups

    # セッション状態の初期化
    if "selected_group_id" not in st.session_state:
        st.session_state.selected_group_id = "none"
    if "active_rule_id" not in st.session_state:
        st.session_state.active_rule_id = all_rules[0]["rule_id"] if all_rules else "m_league"

    col_g, col_r = st.columns(2)
    with col_g:
        grp_names = [g["group_name_disp"] for g in group_options]
        cur_g_idx = next((idx for idx, g in enumerate(group_options) if g["group_id"] == st.session_state.selected_group_id), 0)
        sel_g_name_disp = st.selectbox(" グループ選択", options=grp_names, index=cur_g_idx, key="setup_grp_select")
        
        chosen_group = next((g for g in group_options if g["group_name_disp"] == sel_g_name_disp), group_options[0])
        if chosen_group["group_id"] != st.session_state.selected_group_id:
            st.session_state.selected_group_id = chosen_group["group_id"]
            if chosen_group.get("default_rule_id") and chosen_group["default_rule_id"] in rule_map:
                st.session_state.active_rule_id = chosen_group["default_rule_id"]
                st.session_state.setup_rule_select = chosen_group["default_rule_id"]
            st.rerun()

    with col_r:
        r_ids = [r["rule_id"] for r in all_rules]
        cur_r_idx = r_ids.index(st.session_state.active_rule_id) if st.session_state.active_rule_id in r_ids else 0
        sel_r_id = st.selectbox(" 適用ルール", options=r_ids, index=cur_r_idx, format_func=lambda x: rule_map.get(x, x), key="setup_rule_select")
        if sel_r_id != st.session_state.active_rule_id:
            st.session_state.active_rule_id = sel_r_id
            st.rerun()


    st.divider()

    if st.session_state.selected_group_id == "none":
        st.info(" まずは上部で「対局するグループ」と「適用ルール」を選択してください。")
        st.caption("グループとルールが決定するまで、メンバーは選択できません。")
        st.divider()
    else:
        # ── 席順スロット表示 ────────────────────────────────────
        selected = st.session_state.selected_players
        wind_labels = ["東", "南", "西", "北"]

        for row in range(2):
            cols = st.columns(2)
            for col_idx in range(2):
                i = row * 2 + col_idx
                wind = wind_labels[i]
                with cols[col_idx]:
                    if i < len(selected):
                        if st.button(f"{wind}: {selected[i]}", key=f"slot_{i}",
                                     type="primary", use_container_width=True):
                            selected.pop(i)
                            st.rerun()
                    else:
                        st.button(f"{wind}: —", key=f"slot_{i}",
                                   disabled=True, use_container_width=True)

        st.divider()

        # ── メンバーボタン一覧 ───────────────────────────────────
        all_members = cache_utils.get_all_members()
        target_members_ids = chosen_group.get("members", [])
        mem_name_map = {m["member_id"]: m["member_name"] for m in all_members}
        target_members_names = [mem_name_map[mid] for mid in target_members_ids if mid in mem_name_map]

        if chosen_group["group_id"] == "all" or not target_members_names:
            display_members = [m["member_name"] for m in all_members]
        else:
            show_all = st.checkbox("全登録メンバーを表示する", value=False, key="setup_show_all_mems")
            display_members = [m["member_name"] for m in all_members] if show_all else target_members_names

        # ID表記付きマップ
        mem_id_map = {m["member_name"]: f"#{m.get('display_no', idx):02d}" for idx, m in enumerate(all_members, 1)}

        grid = st.columns(2)
        for i, m in enumerate(display_members):
            with grid[i % 2]:
                is_sel = m in selected
                order = selected.index(m) + 1 if is_sel else None
                id_prefix = f"({mem_id_map[m]}) " if m in mem_id_map else ""
                label = f"[{order}] {id_prefix}{m}" if is_sel else f"{id_prefix}{m}"
                if st.button(label, key=f"sel_{m}",
                             type="primary" if is_sel else "secondary",
                             use_container_width=True):
                    if is_sel:
                        selected.remove(m)
                    elif len(selected) < 4:
                        selected.append(m)
                    st.rerun()

        guest_name = st.text_input(" メンバーその場追加", placeholder="メンバー名を入力して追加",
                                   key="guest_input")
        if guest_name:
            if st.button("メンバーを追加する",
                         disabled=(guest_name in selected)):
                db.add_member(guest_name.strip())
                st.cache_data.clear()
                if len(selected) < 4 and guest_name.strip() not in selected:
                    selected.append(guest_name.strip())
                st.rerun()

        st.divider()

    st.markdown("<div style='margin-bottom: 0.5rem;'>", unsafe_allow_html=True)
    sync_online = st.checkbox(" この対局をオンラインにも同期する", value=True, key="setup_sync_online")
    st.markdown("</div>", unsafe_allow_html=True)

    ready = (st.session_state.selected_group_id != "none") and (len(st.session_state.selected_players) == 4)
    c1, c2 = st.columns(2)
    with c1:
        if st.button("詳細モードで開始", type="primary",
                     disabled=not ready, use_container_width=True):
            selected = st.session_state.selected_players
            active_cfg = next((r["config"] for r in all_rules if r["rule_id"] == st.session_state.active_rule_id), {})
            init_score_val = active_cfg.get("basic", {}).get("init_score", active_cfg.get("init_score", INIT_SCORE))
            
            gs = game_logic.GameState(list(selected), init_score_val, active_cfg)
            st.session_state.game_state = gs
            
            mem_name_to_id = {m["member_name"]: m["member_id"] for m in all_members}
            st.session_state.player_member_ids = {m: mem_name_to_id.get(m) for m in selected}
            st.session_state.current_group_id = chosen_group["group_id"]
            st.session_state.current_rule_id = st.session_state.active_rule_id
            st.session_state.current_rule_config = active_cfg
            st.session_state.sync_target = 1 if sync_online else 0
            st.session_state.game_active = True
            st.session_state.game_mode = "detail"
            st.session_state.selected_players = []
            st.session_state.view = "game"
            game_logic.autosave_draft()
            st.rerun()
    with c2:
        if st.button("結果のみ入力", disabled=not ready, use_container_width=True):
            selected = st.session_state.selected_players
            active_cfg = next((r["config"] for r in all_rules if r["rule_id"] == st.session_state.active_rule_id), {})
            st.session_state.players = list(selected)
            mem_name_to_id = {m["member_name"]: m["member_id"] for m in all_members}
            st.session_state.player_member_ids = {m: mem_name_to_id.get(m) for m in selected}
            st.session_state.current_group_id = chosen_group["group_id"]
            st.session_state.current_rule_id = st.session_state.active_rule_id
            st.session_state.current_rule_config = active_cfg
            st.session_state.sync_target = 1 if sync_online else 0
            st.session_state.game_mode = "simple"
            st.session_state.game_active = True
            st.session_state.selected_players = []
            st.session_state.view = "simple_input"
            game_logic.autosave_draft()
            st.rerun()

            st.rerun()

    active_cfg = next((r["config"] for r in all_rules if r["rule_id"] == st.session_state.active_rule_id), {})
    _show_rules_expander(active_cfg)



def show_simple_input():
    st.title("スコア入力")
    players = st.session_state.get("players", [])
    if not players:
        st.session_state.view = "setup"
        st.rerun()
        return

    r_config = st.session_state.get("current_rule_config") or {}
    init_score_val = r_config.get("basic", {}).get("init_score", r_config.get("init_score", INIT_SCORE))
    expected_total = int(init_score_val) * 4

    st.caption(f"4人の合計が{expected_total:,}点になるよう入力してください")

    scores = {}
    for p in players:
        scores[p] = st.number_input(p, value=0, step=100, key=f"simple_{p}")

    total = sum(scores.values())
    remainder = expected_total - total
    st.caption(f"合計: {total:,}点　　残り: {remainder:,}点")

    ok = (total == expected_total)
    c1, c2 = st.columns(2)
    with c1:
        if st.button("記録する", type="primary", disabled=not ok,
                     use_container_width=True):
            sorted_p = sorted(players, key=lambda p: (-scores[p], players.index(p)))
            date_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            
            group_id = st.session_state.get("current_group_id", "all")
            groups = cache_utils.get_groups()
            chosen_group = next((g for g in groups if g["group_id"] == group_id), None)
            target_members_ids = chosen_group.get("members", []) if chosen_group else []
            
            player_was_group_member = {}
            for p in players:
                m_id = st.session_state.get("player_member_ids", {}).get(p)
                player_was_group_member[p] = 1 if (m_id and m_id in target_members_ids) else 0
                
            payload = game_logic.build_v2_game_payload(
                game_state=None,
                players=players,
                scores=scores,
                group_id=group_id,
                rule_id=st.session_state.get("current_rule_id", "m_league"),
                rule_config=r_config,
                player_member_ids=st.session_state.get("player_member_ids"),
                player_was_group_member=player_was_group_member,
                date_str=date_str
            )
            payload["sync_target"] = int(st.session_state.get("sync_target", 1))
            game_id = db.save_game_record(payload)

            st.cache_data.clear()

            result_rows = [
                {"rank": i + 1, "name": p, "score": scores[p],
                 "pt": calc.calc_special_point(scores[p], i + 1, rule_config=r_config)}
                for i, p in enumerate(sorted_p)
            ]
            st.session_state.last_result = {
                "game_id": game_id, "date": date_str, "rows": result_rows
            }
            game_logic.reset_game()
            st.session_state.view = "result"
            st.rerun()
    with c2:
        if st.button("キャンセル", use_container_width=True):
            game_logic.reset_game()
            st.rerun()



def show_result():
    result = st.session_state.get("last_result", {})
    st.title("対局結果")
    if result:
        st.caption(f"Game #{result['game_id']}　{result['date']}")
        st.divider()
        for row in result["rows"]:
            st.write(f"{row['rank']}位: **{row['name']}**　{row['score']:,}点　({row['pt']:+.1f}pt)")
    st.divider()
    st.button("閉じる", type="primary", use_container_width=True, on_click=_set_view, args=("home",))
