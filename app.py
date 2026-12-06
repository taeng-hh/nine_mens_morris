from collections import Counter
from time import monotonic, sleep

import streamlit as st

from game import EDGES, POINTS, State, advance, legal_moves, moved_board, position_key, winner
from opponent import DIFFICULTIES, choose_move

st.set_page_config(page_title="나인 멘스 모리스", page_icon="○", layout="centered")

NAMES = {1: "흑", 2: "백"}
LOCAL = "로컬 2인 대전"
AI = "AI 대전"
AI_TURN_MIN_SECONDS = 1.0


def board_styles():
    positions = [(11 + row * 13, 11 + col * 13) for row, col in POINTS]
    sizes = []
    offsets = []
    for first, second in sorted(EDGES):
        y1, x1 = positions[first]
        y2, x2 = positions[second]
        span_x = abs(x2 - x1)
        span_y = abs(y2 - y1)
        width = f"{span_x}%" if span_x else "2px"
        height = f"{span_y}%" if span_y else "2px"
        # CSS positions each gradient in the space left over by its own size.
        left = (
            f"{min(x1, x2) * 100 / (100 - span_x)}%"
            if span_x else f"calc({x1}% + {x1 * 0.02:.2f}px - 1px)"
        )
        top = (
            f"{min(y1, y2) * 100 / (100 - span_y)}%"
            if span_y else f"calc({y1}% + {y1 * 0.02:.2f}px - 1px)"
        )
        sizes.append(f"{width} {height}")
        offsets.append(f"{left} {top}")

    point_positions = "\n".join(
        f".st-key-slot_{point}, .preview-point-{point} {{ top: {row}%; left: {col}%; }}"
        for point, (row, col) in enumerate(positions)
    )
    return f"""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Jua&display=swap');
    .stApp, .stApp :is(h1, h2, h3, p, label, button, input),
    [role="dialog"], [role="dialog"] :is(h1, h2, h3, p, button) {{
        font-family: "Jua", "Malgun Gothic", sans-serif;
    }}
    .st-key-home_screen {{
        min-height: max(0px, calc(100svh - 12rem));
        justify-content: center;
    }}
    .morris-home-title {{
        text-align: center;
        font-size: clamp(1.9rem, 6vw, 3.6rem);
        margin: 0 0 .35em;
    }}
    .morris-preview, .st-key-morris_board {{
        position: relative;
        width: min(100%, 440px) !important;
        aspect-ratio: 1;
        margin-inline: auto;
        border: 1px solid #cbd5e1;
        border-radius: 20px;
        background: {", ".join(["linear-gradient(#64748b, #64748b)"] * len(sizes))}, #f4f7fc;
        background-size: {", ".join(sizes)}, auto;
        background-position: {", ".join(offsets)}, center;
        background-repeat: no-repeat;
        box-shadow: 0 5px 16px #33415516;
    }}
    .st-key-morris_board [class*="st-key-slot_"], .morris-preview span {{
        position: absolute;
        width: 10%;
        aspect-ratio: 1;
        transform: translate(-50%, -50%);
    }}
    .morris-preview span {{
        width: 2.2%;
        border-radius: 50%;
        background: #334155;
    }}
    {point_positions}
    .st-key-morris_board [class*="st-key-owner_"],
    .st-key-morris_board .stButton {{
        width: 100% !important;
    }}
    .st-key-morris_board .stButton button {{
        width: 100%;
        min-height: 0;
        aspect-ratio: 1;
        border: 0;
        border-radius: 50%;
        padding: 0;
        box-shadow: none;
        background: radial-gradient(circle, #334155 0 11%, transparent 13%);
        opacity: 1;
    }}
    .st-key-morris_board .stButton button p {{
        font-size: 0;
    }}
    .st-key-morris_board [class*="st-key-owner_1"] button {{
        background: #263347;
        border: 1px solid #172133;
        box-shadow: 0 2px 3px #33415540;
    }}
    .st-key-morris_board [class*="st-key-owner_2"] button {{
        background: #ffffff;
        border: 1px solid #94a3b8;
        box-shadow: 0 2px 3px #33415540;
    }}
    .morris-preview .preview-black, .morris-preview .preview-white {{
        width: 8%;
        border: 1px solid #94a3b8;
        box-shadow: 0 2px 3px #33415540;
    }}
    .morris-preview .preview-black {{ background: #263347; }}
    .morris-preview .preview-white {{ background: #ffffff; }}
    .morris-preview .preview-marked {{ outline: 2px solid #235e61; outline-offset: 3px; }}
    .morris-preview .preview-blocked::after {{
        content: "×";
        position: absolute;
        top: 50%;
        left: 50%;
        transform: translate(-50%, -50%);
        color: #9f1239;
        background: #fff1f2;
        border: 1px solid currentColor;
        border-radius: 50%;
        font: bold .9rem/1rem sans-serif;
        width: 1rem;
        text-align: center;
    }}
    .morris-source {{
        position: fixed;
        right: .75rem;
        bottom: .5rem;
        z-index: 100;
        padding: .15rem .45rem;
        border-radius: .4rem;
        color: #334155;
        background: #f4f7fc;
        font-size: .85rem;
    }}
    .morris-turn {{
        padding: .65rem .95rem;
        border: 1px solid #94a3b8;
        border-radius: .75rem;
        color: #1e293b;
        background: #f1f5f9;
    }}
    .morris-turn-human {{
        color: #14532d;
        background: #dcfce7;
        border-color: #4ade80;
    }}
    .morris-turn-ai {{
        color: #78350f;
        background: #fef3c7;
        border-color: #fbbf24;
    }}
    .morris-turn strong {{
        display: block;
        font-size: 1.6rem;
    }}
    .morris-clock {{
        padding: .4rem .7rem;
        border: 2px solid transparent;
        border-radius: .6rem;
        color: inherit;
        font-variant-numeric: tabular-nums;
    }}
    .morris-clock-active {{
        border-color: #64748b;
        background: #f1f5f9;
        color: #1e293b;
    }}
    .morris-clock-active.morris-turn-human {{
        border-color: #4ade80;
        background: #dcfce7;
        color: #14532d;
    }}
    .morris-clock-active.morris-turn-ai {{
        border-color: #fbbf24;
        background: #fef3c7;
        color: #78350f;
    }}
    .morris-clock-white {{ text-align: right; }}
    .morris-clock strong {{ display: block; font-size: 1.55rem; }}
    .morris-preview.morris-example {{ width: min(100%, 245px) !important; }}
    .st-key-morris_board [class*="st-key-owner_0"] button[kind="primary"],
    .st-key-morris_board [class*="st-key-owner_0"] button:not(:disabled):hover {{
        background: radial-gradient(circle, #235e61 0 16%, transparent 18%);
    }}
    .st-key-morris_board [class*="st-key-owner_1"] button[kind="primary"],
    .st-key-morris_board [class*="st-key-owner_2"] button[kind="primary"],
    .st-key-morris_board button:focus-visible {{
        outline: 2px solid #235e61;
        outline-offset: 1px;
    }}
    </style>
    """


def render_board(board, active, selected=None, pending=False):
    with st.container(key="morris_board"):
        for point, owner in enumerate(board):
            highlighted = point in active and (
                point == selected or pending or (owner == 0 and selected is not None)
            )
            name = NAMES.get(owner, "빈 점")
            with st.container(key=f"slot_{point}"):
                with st.container(key=f"owner_{owner}_{point}"):
                    st.button(
                        name,
                        key=f"point_{point}",
                        type="primary" if highlighted else "secondary",
                        disabled=point not in active,
                        use_container_width=True,
                        on_click=click_point,
                        args=(point,),
                    )



def start_game(mode, difficulty, human):
    state = State()
    st.session_state.update(
        game=state,
        mode=mode,
        difficulty=difficulty,
        human=human,
        selected=None,
        pending=None,
        result_acknowledged=False,
        history=Counter({position_key(state): 1}),
        elapsed={1: 0.0, 2: 0.0},
        turn_started=None if st.session_state.get("rules_open", False) else monotonic(),
    )


def finish_turn(move):
    data = st.session_state
    now = monotonic()
    if data.turn_started is not None:
        data.elapsed[data.game.player] += now - data.turn_started
    data.game = advance(data.game, move)
    data.turn_started = now
    data.history[position_key(data.game)] += 1
    data.selected = None
    data.pending = None


def click_point(point):
    data = st.session_state
    state = data.game

    if data.pending:
        for move in data.pending:
            if move.capture == point:
                finish_turn(move)
                return
        return

    if not any(state.stock) and state.board[point] == state.player:
        data.selected = None if data.selected == point else point
        return

    matching = [
        move for move in legal_moves(state)
        if move.source == data.selected and move.target == point
    ]
    if matching:
        if matching[0].capture is None:
            finish_turn(matching[0])
        else:
            data.pending = matching


def board_preview(
    black=(), white=(), marked=(), blocked=(), label="나인 멘스 모리스 게임판", example=False
):
    points = []
    for point in range(len(POINTS)):
        classes = [f"preview-point-{point}"]
        if point in black:
            classes.append("preview-black")
        elif point in white:
            classes.append("preview-white")
        if point in marked:
            classes.append("preview-marked")
        if point in blocked:
            classes.append("preview-blocked")
        points.append(f'<span class="{" ".join(classes)}"></span>')
    style = "morris-preview morris-example" if example else "morris-preview"
    st.html(f'<div class="{style}" role="img" aria-label="{label}">{"".join(points)}</div>')


RULES = (
    (
        "1. 말을 하나씩 놓기",
        "흑이 먼저 시작하고 두 사람이 한 번에 말 하나씩 번갈아 놓습니다. 각자 9개를 모두 배치하면 이동 단계로 넘어갑니다.",
        "윤곽이 있는 빈 점에 놓을 수 있습니다. ×가 붙은 백 말 자리처럼 이미 말이 있는 곳이나 선 중간에는 놓을 수 없습니다. 배치 중에는 놓아 둔 말을 움직일 수도 없습니다.",
        dict(black=(0, 10), white=(8, 23), marked=(2,), blocked=(8,),
             label="바깥쪽 오른쪽 위 빈 점은 배치 가능하고, 백 말이 있는 곳은 불가능합니다."),
    ),
    (
        "2. 밀을 만들면 상대 말 하나 제거하기",
        "정해진 가로·세로 한 줄의 점 세 개를 내 말로 채우면 밀이 완성됩니다. 배치나 이동으로 밀을 만들면 그 차례에 상대 말 하나를 제거합니다.",
        "윤곽이 있는 윗줄 세 말은 밀입니다. ×로 표시한 가운데의 흑 말은 서로 다른 줄에 있으므로 밀을 만들지 못합니다. 한 수로 밀 두 개가 생겨도 제거는 한 번입니다.",
        dict(black=(0, 1, 2, 8, 17, 20), white=(4, 12, 14), marked=(0, 1, 2),
             blocked=(8, 17, 20), label="바깥쪽 윗줄의 흑 말 세 개만 밀을 이룹니다."),
    ),
    (
        "3. 밀 안의 상대 말은 보호됩니다",
        "흑이 위쪽 바깥 줄에 밀을 완성했습니다. 백 말 중 가운데 사각형의 왼쪽 아래 말이 밀 밖에 있으므로 그 말만 제거할 수 있습니다.",
        "×가 붙은 백 말 세 개는 같은 밀 안에 있어서 고를 수 없습니다. 상대 말이 모두 밀 안에 있을 때는 그중 하나를 제거할 수 있습니다. 마지막 배치에서 밀을 만들었을 때도 제거한 뒤에 차례가 넘어갑니다.",
        dict(black=(0, 1, 2), white=(8, 9, 10, 14), marked=(14,), blocked=(8, 9, 10),
             label="제거할 수 있는 백 말 한 개와 보호되는 백 말 세 개가 표시되어 있습니다."),
    ),
    (
        "4. 연결된 빈 점으로 이동하기",
        "배치가 끝나고 말이 4개 이상이면 내 말을 골라 선 하나로 바로 이어진 빈 점으로 옮깁니다. 그림에서 왼쪽 위 흑 말은 그 옆의 윤곽 표시로 이동할 수 있습니다.",
        "×로 표시된 먼 빈 점으로 건너뛰거나, 말이 있는 점으로 옮길 수 없습니다. 선이 이어져 있어도 한 턴에 여러 칸을 움직일 수 없습니다.",
        dict(black=(0, 8, 16, 20), white=(4, 6, 7, 14), marked=(0, 1), blocked=(2, 7),
             label="왼쪽 위 흑 말의 옆 빈 점은 이동 가능하고, 먼 점과 점유된 점은 불가능합니다."),
    ),
    (
        "5. 말이 세 개 남으면 비행하기",
        "배치가 끝난 뒤 내 말이 정확히 3개라면 선으로 연결되지 않은 빈 점으로도 이동할 수 있습니다. 그림에서 왼쪽 위 흑 말은 오른쪽 아래의 윤곽 표시로 옮길 수 있습니다.",
        "비행할 때도 ×로 표시된 백 말 자리처럼 이미 말이 있는 점은 고를 수 없습니다. 말이 4개 이상일 때는 비행할 수 없습니다.",
        dict(black=(0, 8, 16), white=(4, 6, 12, 14), marked=(0, 20), blocked=(4,),
             label="흑 말 세 개가 남아 멀리 떨어진 빈 점으로 비행할 수 있습니다."),
    ),
    (
        "6. 패배하는 두 가지 경우",
        "배치가 끝난 뒤 내 차례에 말이 2개 이하이거나, 내 말 중 어느 것도 이동할 수 없으면 패배합니다.",
        "그림에서 흑은 말이 4개 있지만, 모서리마다 이웃한 두 점을 백이 차지하고 있습니다. 흑 차례라면 이동할 곳이 없어 백이 이깁니다.",
        dict(black=(0, 2, 4, 6), white=(1, 3, 5, 7), blocked=(1, 3, 5, 7),
             label="흑 말 네 개의 모든 이동 경로가 백 말로 막혀 있습니다."),
    ),
    (
        "7. 무승부가 되는 경우",
        "그림과 같은 배치의 보드가 다시 나왔을 때, 양쪽의 배치 대기 말 수와 현재 차례까지 같으면 같은 상태로 셉니다. 같은 상태가 세 번째 나오면 무승부입니다.",
        "말 제거 없이 이동이 100턴 이어져도 무승부입니다. 중간에 말을 제거하면 이 기록은 0부터 다시 셉니다. 같은 턴에 승패 조건까지 충족되면 승패를 먼저 판정합니다.",
        dict(black=(0, 3, 6, 11), white=(2, 5, 8, 14),
             label="같은 보드 상태가 반복되는 경우를 설명하는 예시 배치입니다."),
    ),
)


@st.dialog("게임 결과", dismissible=False)
def show_winner(victor):
    piece = "●" if victor == 1 else "○"
    st.subheader(f"{piece} {NAMES[victor]} 승리!")
    if st.button("확인", type="primary", key="confirm_winner"):
        st.session_state.result_acknowledged = True
        st.rerun()


@st.dialog("게임 규칙", dismissible=False)
def show_rules():
    slide = st.session_state.rules_slide
    title, description, example_note, diagram = RULES[slide]
    st.subheader(title)
    board_preview(**diagram, example=True)
    st.write(description)
    st.write(example_note)

    previous, progress, following, confirm = st.columns([2, 1, 2, 2], vertical_alignment="center")
    previous.button("← 이전", disabled=slide == 0, on_click=change_slide, args=(-1,))
    progress.caption(f"{slide + 1} / {len(RULES)}")
    following.button(
        "다음 →", disabled=slide == len(RULES) - 1, on_click=change_slide, args=(1,)
    )
    if confirm.button("확인", type="primary", help="규칙을 닫고 게임을 시작합니다."):
        st.session_state.rules_open = False
        st.session_state.turn_started = monotonic()
        st.rerun()


def change_slide(step):
    st.session_state.rules_slide += step


def open_rules():
    st.session_state.rules_open = True
    st.session_state.rules_slide = 0
    st.session_state.turn_started = None



@st.dialog("AI 난이도 설정")
def select_ai_difficulty():
    difficulty = st.radio("난이도", tuple(DIFFICULTIES), key="home_ai_difficulty")
    if st.button("게임 규칙 보기 →", type="primary"):
        enter_match(AI, difficulty)


def enter_match(mode, difficulty=None):
    open_rules()
    start_game(mode, difficulty, 1)
    st.switch_page(match_page)


def show_home():
    with st.container(key="home_screen"):
        st.html('<h1 class="morris-home-title">나인 멘스 모리스</h1>')
        board_preview()
        ai_column, local_column = st.columns(2)
        if ai_column.button(AI, use_container_width=True):
            select_ai_difficulty()
        if local_column.button(LOCAL, use_container_width=True):
            enter_match(LOCAL)


def turn_style(mode, player, human):
    if mode == AI:
        return "morris-turn-human" if player == human else "morris-turn-ai"
    return ""


def show_turn(state, mode, human, pending, selected):
    side = NAMES[state.player]
    style = turn_style(mode, state.player, human)
    if mode == AI:
        is_human = state.player == human
        title = "내 차례" if is_human else "AI 차례"
    else:
        is_human = True
        title = f"{side} 차례"

    if not is_human:
        instruction = "AI가 수를 고르고 있어요."
    elif pending:
        instruction = "밀 완성! 강조된 상대 말 중 하나를 제거하세요."
    elif any(state.stock):
        instruction = "말 놓기"
    elif selected is not None:
        instruction = "이동할 점을 선택하세요."
    elif state.board.count(state.player) == 3:
        instruction = "비행할 말을 선택하세요."
    else:
        instruction = "이동할 말을 선택하세요."

    detail = f"{side} · {instruction}" if mode == AI else instruction
    st.html(
        f'<div class="morris-turn {style}" role="status">'
        f'<strong>{title}</strong><span>{detail}</span></div>'
    )


@st.fragment(run_every="1s")
def show_clocks(playing):
    data = st.session_state
    elapsed = data.elapsed.copy()
    if playing and data.turn_started is not None:
        elapsed[data.game.player] += monotonic() - data.turn_started

    left, right = st.columns(2)
    for player, column in ((1, left), (2, right)):
        minutes, seconds = divmod(int(elapsed[player]), 60)
        label = NAMES[player]
        if data.mode == AI:
            role = "플레이어" if player == data.human else "AI"
            label = f"{label} {role}"
        label += " 사용 시간"
        classes = ["morris-clock"]
        if player == 2:
            classes.append("morris-clock-white")
        if playing and player == data.game.player:
            label += " · 현재 차례"
            classes.extend(("morris-clock-active", turn_style(data.mode, player, data.human)))
        with column:
            st.html(
                f'<div class="{" ".join(classes)}">{label}'
                f'<strong>{minutes:02d}:{seconds:02d}</strong></div>'
            )


def show_match():
    data = st.session_state
    if "game" not in data or "elapsed" not in data:
        open_rules()
        start_game(data.get("mode", LOCAL), data.get("difficulty"), data.get("human", 1))

    st.page_link(home_page, label="← 처음으로")
    st.title(data.mode)
    if st.button("다시하기", disabled=data.rules_open):
        start_game(data.mode, data.difficulty, data.human)

    with st.sidebar:
        st.header("게임 설정")
        difficulty = data.difficulty
        human = data.human
        if data.mode == AI:
            difficulty = st.selectbox("AI 난이도", tuple(DIFFICULTIES), index=tuple(DIFFICULTIES).index(data.difficulty))
            color = st.radio("내 색상", ("흑 · 선공", "백 · 후공"))
            human = 2 if color == "백 · 후공" else 1
        if st.button("새 게임", type="primary", disabled=data.rules_open):
            start_game(data.mode, difficulty, human)
        if (difficulty, human) != (data.difficulty, data.human):
            st.caption("새 게임을 누르면 선택한 설정이 적용돼요.")

    state = data.game
    victor = winner(state)
    repeated = data.history[position_key(state)] >= 3
    draw = repeated or state.quiet_turns >= 100
    ai_turn = data.mode == AI and state.player != data.human and not (
        victor or draw or data.rules_open
    )

    if data.mode == AI:
        st.caption(f"{data.mode} · {data.difficulty} · 내 말 {NAMES[data.human]}")

    show_clocks(not (victor or draw or data.rules_open))

    if victor:
        st.success(f"{NAMES[victor]} 승리!")
    elif draw:
        reason = (
            "같은 상태가 세 번 반복됐어요."
            if repeated
            else "말 제거 없이 이동이 100턴 이어졌어요."
        )
        st.info(f"무승부 · {reason}")
    elif not data.rules_open:
        show_turn(state, data.mode, data.human, data.pending, data.selected)

    visible_board = state.board
    visible_stock = list(state.stock)
    active = set()

    if data.pending:
        move = data.pending[0]
        visible_board = moved_board(state, move)
        if move.source is None:
            visible_stock[state.player - 1] -= 1
        active = {move.capture for move in data.pending}
    elif not (victor or draw or ai_turn or data.rules_open):
        moves = legal_moves(state)
        active = {move.target for move in moves if move.source == data.selected}
        active.update(move.source for move in moves if move.source is not None)

    st.caption(
        f"● 흑 · 보드 {visible_board.count(1)}개 / 배치 대기 {visible_stock[0]}개"
        f"　|　○ 백 · 보드 {visible_board.count(2)}개 / 배치 대기 {visible_stock[1]}개"
    )
    render_board(visible_board, active, data.selected, bool(data.pending))

    if data.rules_open:
        show_rules()
        return

    if victor and not data.get("result_acknowledged", False):
        show_winner(victor)
        return

    if ai_turn:
        started = monotonic()
        move = choose_move(state, data.difficulty, data.history)
        remaining = AI_TURN_MIN_SECONDS - (monotonic() - started)
        if remaining > 0:
            sleep(remaining)
        if move is not None:
            finish_turn(move)
            st.rerun()


home_page = st.Page(show_home, title="처음", default=True)
match_page = st.Page(show_match, title="대전", url_path="match")
page = st.navigation([home_page, match_page], position="hidden")
st.html(board_styles())
st.html('<footer class="morris-source">[게임 출처 : 데블스 플랜 1]</footer>')
page.run()
